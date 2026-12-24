"""UAT runner: sign in as each business persona, read what they see, run the acceptance scenarios.

    python qa/uat.py --base-url http://localhost:3000 --out qa-results          # rule + judge
    python qa/uat.py --base-url http://localhost:3000 --out qa-results --no-judge
    python qa/uat.py --base-url https://<live dev> --release    # release gate: clean data, all must pass

Rule checks are deterministic code. Judge checks ask Claude (ANTHROPIC_API_KEY) one question
about the persona's data and get back pass/fail with evidence. Every failure is written as a
drafted issue (label from-qa); a human decides whether it is a real defect.
"""
from __future__ import annotations

import argparse
import http.cookiejar
import json
import os
import sys
import urllib.parse
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import yaml

HERE = Path(__file__).parent
PASSWORD = "12345"   # demo users only; published on the sign-in page (authentication stub)
MODEL = os.environ.get("UAT_MODEL", "claude-haiku-5-5")


# ---------- talking to the app, as a user would ----------
def session_report(base: str, user: str) -> dict:
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    opener.open(f"{base}/api/login", data=urllib.parse.urlencode({"username": user, "password": PASSWORD}).encode())
    with opener.open(f"{base}/api/report") as r:
        return json.load(r)


def table(report: dict, metric_ids: list[str] | None = None) -> str:
    """Compact CSV the judge reads: metric, unit, market, then one column per week."""
    periods = report["filters"]["periods"]
    idx = {(v["metric_id"], v["market"], v["period"]): v["value"] for v in report["values"]}
    lines = ["kpi,name,unit,market," + ",".join(periods)]
    for m in report["metrics"]:
        if metric_ids and m["id"] not in metric_ids:
            continue
        for mk in report["filters"]["markets"]:
            vals = [idx.get((m["id"], mk, p)) for p in periods]
            lines.append(f'{m["id"]},{m["name"]},{m["unit"]},{"National" if mk == "ALL" else mk},'
                         + ",".join("" if v is None else str(v) for v in vals))
    return "\n".join(lines)


# ---------- rule checks: deterministic ----------
def funnel_never_widens(rep: dict) -> tuple[bool, str]:
    idx = {(v["metric_id"], v["market"], v["period"]): v["value"] for v in rep["values"]}
    bad = []
    for (mid, mk, p), val in idx.items():
        if mid == "REACH-02" and val is not None and val > (idx.get(("REACH-01", mk, p)) or 0):
            bad.append(f"{mk} {p}: issued {val} > eligible")
        unit = next(m["unit"] for m in rep["metrics"] if m["id"] == mid)
        if unit == "ratio" and val is not None and not 0 <= val <= 1:
            bad.append(f"{mid} {mk} {p}: rate {val} outside 0–100%")
    return (not bad, "; ".join(bad[:5]) or "all funnel steps narrow; all rates within 0–100%")


def every_kpi_explained(rep: dict) -> tuple[bool, str]:
    missing = [m["id"] for m in rep["metrics"]
               if not (m.get("unit") and m.get("formula") and m.get("rule") and m.get("systems"))]
    return (not missing, f"missing explanation: {', '.join(missing)}" if missing
            else f"{len(rep['metrics'])} KPIs, each with unit, formula, rule and source systems")


def sees_only_own_state(rep: dict) -> tuple[bool, str]:
    markets = {v["market"] for v in rep["values"]} | set(rep["filters"]["markets"])
    return (markets == {"TX"}, f"markets visible: {', '.join(sorted(markets))}")


def contracts_met(rep: dict) -> tuple[bool, str]:
    promises = [a for a in rep.get("audits", []) if a["check"].startswith("contract:")]
    broken = [a["detail"] for a in promises if not a["passed"]]
    if not promises:
        return False, "no data-contract results found with this report"
    return (not broken, "; ".join(broken) if broken
            else f"{len(promises)} promises kept: " + "; ".join(a["detail"] for a in promises))


def member_service_card(rep: dict) -> tuple[bool, str]:
    ms = {m["id"]: m for m in rep["metrics"] if m["domain"] == "service"}
    want = {"SERVICE-01", "SERVICE-02", "SERVICE-03"}
    if set(ms) != want:
        return False, f"Member service KPIs found: {', '.join(sorted(ms)) or 'none'}"
    bad = [i for i, m in ms.items() if m["status"] != "provisional" or not (m["rule"] and m["systems"])]
    idx = {(v["metric_id"], v["market"], v["period"]): v["value"] for v in rep["values"]}
    off = [f"{mk} {p}" for (mid, mk, p), r in idx.items() if mid == "SERVICE-02" and r is not None
           and abs(r + (idx.get(("SERVICE-03", mk, p)) or 0) - 1) > 0.0002]
    problems = ([f"not provisional or unexplained: {', '.join(bad)}"] if bad else []) + \
               ([f"resolved + transferred is not 100%: {', '.join(off[:5])}"] if off else [])
    return (not problems, "; ".join(problems) or "3 provisional KPIs, each with rule and source; resolved + transferred = 100%")


RULES = {f.__name__: f for f in (funnel_never_widens, every_kpi_explained, sees_only_own_state, contracts_met,
                                 member_service_card)}


# ---------- judge checks: Claude ----------
JUDGE = """You are {name}, {title} for a Medicare Advantage benefits-card program. You see: {scope}.
You are doing user acceptance testing of your executive scorecard. Answer ONE question about the data below.

Question: {question}

Data (CSV; values by week, oldest to newest; ratios are 0-1; usd in dollars):
{data}

Be strict and fair: fail only with concrete evidence from the data. Reply with JSON only:
{{"verdict": "pass" | "fail", "finding": "<one sentence a manager would understand>",
  "evidence": "<the specific numbers, KPI, state and week>"}}"""


def judge(persona: dict, question: str, data: str) -> dict:
    body = {"model": MODEL, "max_tokens": 1500,
            "messages": [{"role": "user", "content": JUDGE.format(question=question, data=data, **persona)}]}
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=json.dumps(body).encode(), headers={
        "x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01", "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            text = "".join(b.get("text", "") for b in json.load(r)["content"])
    except urllib.error.HTTPError as e:  # surface the API's reason, not just the status
        raise SystemExit(f"Claude API error {e.code}: {e.read().decode()[:500]}") from None
    try:
        return json.loads(text[text.index("{"): text.rindex("}") + 1])
    except ValueError:  # no JSON: report it as an inconclusive check, never as a pass
        print(f"judge reply was not JSON: {text[:300]!r}", file=sys.stderr)
        return {"verdict": "error", "finding": "judge reply was not JSON", "evidence": text[:300]}


def cell(text: str) -> str:
    """Make free text safe inside a Markdown table cell."""
    return str(text or "").replace("|", "\\|").replace("\n", " ")


# ---------- run ----------
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://localhost:3000")
    ap.add_argument("--out", default="qa-results")
    ap.add_argument("--no-judge", action="store_true", help="run rule checks only")
    ap.add_argument("--release", action="store_true",
                    help="release gate on the deployed system: clean data, every scenario must pass")
    a = ap.parse_args()
    spec = yaml.safe_load((HERE / "scenarios.yaml").read_text())
    out = Path(a.out)
    (out / "drafts").mkdir(parents=True, exist_ok=True)
    seen = {u: session_report(a.base_url, u) for u in spec["personas"]}
    results = []
    for s in spec["scenarios"]:
        persona, rep = spec["personas"][s["persona"]], seen[s["persona"]]["report"]
        if s["check"] == "rule":
            ok, detail = RULES[s["rule"]](rep)
            res = {"verdict": "pass" if ok else "fail", "finding": detail, "evidence": ""}
        elif a.no_judge:
            res = {"verdict": "skipped", "finding": "judge disabled", "evidence": ""}
        else:
            res = judge(persona, s["question"], table(rep))
        row = {k: s.get(k) for k in ("id", "persona", "check", "title", "given", "when", "then", "expected", "fault")}
        if a.release:  # no faults on a shared environment: everything is expected to pass
            row.update(expected="pass", fault=None)
        results.append({**row, **res})
        print(f'{s["id"]} {res["verdict"]:7} {s["title"]}')

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    (out / "results.json").write_text(json.dumps(results, indent=2))
    md = [f"## {'Release UAT · ' + a.base_url if a.release else 'UAT run'} · {stamp}", "", "| # | Persona | Check | Scenario | Result | Expected |", "|---|---|---|---|---|---|"]
    for r in results:
        icon = {"pass": "✅ pass", "fail": "❌ fail", "skipped": "⏭ skipped"}.get(r["verdict"], "⚠️ error")
        md.append(f'| {r["id"]} | {spec["personas"][r["persona"]]["title"]} | {r["check"]} | {r["title"]} | {icon} | {r["expected"]} |')
    md += ["", "### Scenarios", "Expand a scenario to read it in full.", ""]
    for r in results:
        who = spec["personas"][r["persona"]]
        icon = {"pass": "✅", "fail": "❌", "skipped": "⏭"}.get(r["verdict"], "⚠️")
        md += [f'<details><summary>{icon} <b>{r["id"]} — {r["title"]}</b> · {who["title"]}</summary>', "",
               f'**Given** {r["given"]}  ', f'**When** {r["when"]}  ', f'**Then** {r["then"]}', "",
               "| | |", "|---|---|",
               f'| Expected | {r["expected"]} |', f'| Result | {icon} {r["verdict"]} |',
               f'| What was seen | {cell(r["finding"])} |', f'| Evidence | {cell(r["evidence"]) or "—"} |',
               f'| Checked by | {"code (rule)" if r["check"] == "rule" else "Claude, as " + who["name"] + " (judgment)"} |']
        if r.get("fault"):
            md.append(f'| Planted fault | `{r["fault"]}` |')
        md += ["", "</details>", ""]
    for r in results:
        if r["verdict"] == "fail":
            (out / "drafts" / f'{r["id"]}.md').write_text(
                f'<!-- title: fix: {r["title"].lower()} ({r["id"]}) -->\n'
                f'## Found by UAT\nScenario **{r["id"]} — {r["title"]}**, as the {spec["personas"][r["persona"]]["title"]}.\n\n'
                f'**Finding:** {r["finding"]}\n\n**Evidence:** {r["evidence"]}\n\n'
                + (f'**Injected fault:** `{r["fault"]}` (re-run with `qa/faults.py --faults {r["fault"]}`)\n\n' if r.get("fault") else "")
                + "## Triage (human)\n- [ ] Real defect → keep, remove `needs-triage`, add to a milestone\n"
                  "- [ ] False alarm → close, and tighten the scenario wording\n\n"
                  "## Done when\nThe same UAT scenario passes with the same injected data.\n")
    (out / "report.md").write_text("\n".join(md) + "\n")
    mismatches = [r["id"] for r in results if r["verdict"] != "skipped" and r["verdict"] != r["expected"]]
    print("matches expectation" if not mismatches else f"differs from expectation: {', '.join(mismatches)}")
    if a.release and any(r["verdict"] != "pass" for r in results):
        print("RELEASE UAT FAILED: prod is blocked")
        return 1
    if a.release:
        print("RELEASE UAT PASSED: ready for sign-off")
    return 0


if __name__ == "__main__":
    sys.exit(main())
