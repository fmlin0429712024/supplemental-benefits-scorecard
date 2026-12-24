"""Orchestrates the stages and writes the validated report JSON."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

import jsonschema
import yaml

from scorecard.stages.audit import AuditFailed, audit
from scorecard.stages.compute import NATIONAL, compute
from scorecard.stages.conform import FACT_SYSTEMS, conform
from scorecard.stages.ingest import ingest
from scorecard.stages.tokenize import tokenize
from scorecard.worker.storage import Storage

log = logging.getLogger("scorecard")
ROOT = Path(__file__).resolve().parents[2]  # pipeline/
POLICY = ROOT / "policy" / "metrics.yaml"
SCHEMA = ROOT / "contract" / "report.schema.json"
METRIC_FIELDS = ("id", "domain", "name", "unit", "status", "rule", "formula", "systems", "headline")


def formula(m: dict, names: dict[str, str]) -> str:
    """Human-readable calculation, derived from the policy, so the text can never drift from the logic."""
    if m["op"] == "ratio":
        return f"{names[m['numerator']]} ÷ {names[m['denominator']]}"
    verb = {"sum": "sum of", "count_distinct": "distinct count of"}[m["op"]]
    return f"{verb} {m['source']}"


def systems(m: dict, by_id: dict[str, dict]) -> list[str]:
    """Source systems behind a KPI; a ratio inherits its inputs' systems."""
    if m["op"] == "ratio":
        found = systems(by_id[m["numerator"]], by_id) + systems(by_id[m["denominator"]], by_id)
    else:
        found = FACT_SYSTEMS[m["source"].split(".")[0]]
    return list(dict.fromkeys(found))  # de-duplicated, order kept


def latest_set(storage: Storage) -> str:
    sets = sorted({k.split("/")[1] for k in storage.list("raw") if k.endswith("manifest.yaml")})
    if not sets:
        raise FileNotFoundError("no delivery sets under raw/")
    return sets[-1]


def build_report(storage: Storage, delivery_set: str, env: str = "local") -> dict:
    policy = yaml.safe_load(POLICY.read_text())
    manifest, tables = ingest(storage, f"raw/{delivery_set}")
    tables = tokenize(tables)
    stage = f"staging/{delivery_set}"
    for key, rows in tables.items():  # traceability: tokenized source tables as JSON
        src, tb = key.split(".")
        storage.write_text(f"{stage}/{src}/{tb}.json", json.dumps(rows))
    try:
        audits = audit(manifest, tables)
    except AuditFailed as e:  # record why the delivery was blocked, then stop: latest/ keeps the last good report
        storage.write_text(f"{stage}/audits.json", json.dumps(e.results, indent=2))
        raise
    storage.write_text(f"{stage}/audits.json", json.dumps(audits, indent=2))
    model = conform(manifest, tables)
    for name, rows in model["facts"].items():
        storage.write_text(f"{stage}/conformed/{name}.json", json.dumps(rows))
    values = compute(policy, model)
    names = {m["id"]: m["name"] for m in policy["metrics"]}
    by_id = {m["id"]: m for m in policy["metrics"]}
    shown = [{**m, "formula": formula(m, names), "systems": systems(m, by_id)} for m in policy["metrics"] if not m.get("helper")]  # helpers feed ratios; not reported
    now = datetime.now(timezone.utc)
    return {
        "contract_version": "1",
        "run": {"run_id": now.strftime("%Y%m%dT%H%M%SZ"), "program": policy["program"],
                "data_kind": manifest["data_kind"], "delivery_set": delivery_set, "env": env,
                "generated_at": now.isoformat()},
        "filters": {"markets": [NATIONAL] + model["markets"], "periods": model["periods"]},
        "domains": policy["domains"],
        "metrics": [{k: m[k] for k in METRIC_FIELDS if k in m} for m in shown],
        "values": [v for v in values if v["metric_id"] in {m["id"] for m in shown}],
        "audits": audits,
    }


def render_html(report: dict) -> str:
    """Single static page with the report JSON embedded. Opens anywhere, no server needed."""
    tpl = (Path(__file__).parent / "templates" / "report.html").read_text()
    data = json.dumps(report).replace("</", "<\\/")
    return tpl.replace("__TITLE__", report["run"]["program"]).replace("__REPORT_JSON__", data)


def validate(report: dict) -> None:
    jsonschema.validate(report, json.loads(SCHEMA.read_text()))


def run(storage: Storage, delivery_set: str = "latest", env: str = "local") -> str:
    if delivery_set == "latest":
        delivery_set = latest_set(storage)
    report = build_report(storage, delivery_set, env)
    validate(report)
    body = json.dumps(report, indent=2)
    html = render_html(report)
    for folder in (f"presentation/{delivery_set}", "presentation/latest"):
        storage.write_text(f"{folder}/report.json", body)
        storage.write_text(f"{folder}/report.html", html)
    key = f"presentation/{delivery_set}/report.json"
    log.info("delivery %s -> %d values", delivery_set, len(report["values"]))
    return key
