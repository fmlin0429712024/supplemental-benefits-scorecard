"""Stage 1: raw files (CSV / JSON lines) -> typed records, one table per source/table."""
from __future__ import annotations

import csv
import io
import json

import yaml

from scorecard.sources import SOURCES
from scorecard.worker.storage import Storage


def _parse(name: str, text: str) -> list[dict]:
    if name.endswith(".csv"):
        return list(csv.DictReader(io.StringIO(text)))
    if name.endswith((".jsonl", ".ndjson")):
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    raise ValueError(f"unsupported file type: {name}")


def ingest(storage: Storage, base: str) -> tuple[dict, dict[str, list[dict]]]:
    manifest = yaml.safe_load(storage.read_text(f"{base}/manifest.yaml"))
    tables: dict[str, list[dict]] = {}
    for path in manifest["files"]:
        src, fname = path.split("/")
        if src not in SOURCES:  # a retired source in an old delivery: not part of the contract
            continue
        tb = fname.rsplit(".", 1)[0]
        schema = SOURCES[src][tb]
        rows = _parse(fname, storage.read_text(f"{base}/{path}"))
        typed = []
        for i, r in enumerate(rows):
            missing = set(schema) - set(r)
            if missing:
                raise ValueError(f"{path} row {i}: missing {sorted(missing)}")
            typed.append({k: t(r[k]) for k, t in schema.items()})
        tables[f"{src}.{tb}"] = typed
    return manifest, tables
