"""Readiness gate: the "all dishes served, start eating" rule.

Each source system lands its files in raw/<set>/<system>/ and then writes a marker,
raw/<set>/<system>/_SUCCESS, describing what it delivered. On every marker the gate:

  1. lists which expected systems have a marker for that set
  2. if any is missing: does nothing (waits)
  3. if all are present: writes raw/<set>/manifest.yaml from the markers, then
     claims the set by creating raw/<set>/_CLAIMED *only if absent*. Exactly one
     caller wins the claim, so a set runs once even with duplicate or concurrent events.

Pure logic, no cloud: storage is the same interface the pipeline uses.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone

import yaml

from scorecard.sources import SOURCES
from scorecard.worker.storage import Storage

MARKER = "_SUCCESS"
CLAIM = "_CLAIMED"


@dataclass
class Decision:
    delivery_set: str
    action: str                      # "wait" | "run" | "already-claimed" | "ignored"
    present: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)


def parse_marker_key(key: str) -> tuple[str, str] | None:
    """'raw/<set>/<system>/_SUCCESS' -> (set, system); anything else -> None."""
    parts = key.split("/")
    if len(parts) == 4 and parts[0] == "raw" and parts[3] == MARKER:
        return parts[1], parts[2]
    return None


def status(storage: Storage, delivery_set: str, expected: list[str] | None = None) -> tuple[list[str], list[str]]:
    expected = sorted(expected or SOURCES)
    present = [s for s in expected if storage.exists(f"raw/{delivery_set}/{s}/{MARKER}")]
    return present, [s for s in expected if s not in present]


def build_manifest(storage: Storage, delivery_set: str, systems: list[str]) -> dict:
    markers = {s: yaml.safe_load(storage.read_text(f"raw/{delivery_set}/{s}/{MARKER}")) for s in systems}
    kinds = {m["data_kind"] for m in markers.values()}
    return {
        "delivery_set": delivery_set,
        "data_kind": kinds.pop() if len(kinds) == 1 else "mixed",
        "period_start": min(m["period_start"] for m in markers.values()),
        "period_end": max(m["period_end"] for m in markers.values()),
        "files": {f"{s}/{f}": meta for s, m in markers.items() for f, meta in m["files"].items()},
    }


def on_marker(storage: Storage, key: str, expected: list[str] | None = None) -> Decision:
    parsed = parse_marker_key(key)
    if not parsed:
        return Decision(delivery_set="", action="ignored")
    delivery_set, _ = parsed
    present, missing = status(storage, delivery_set, expected)
    if missing:
        return Decision(delivery_set, "wait", present, missing)
    storage.write_text(f"raw/{delivery_set}/manifest.yaml",
                       yaml.safe_dump(build_manifest(storage, delivery_set, present), sort_keys=False))
    claim = json.dumps({"claimed_at": datetime.now(timezone.utc).isoformat()}).encode()
    won = storage.create_exclusive(f"raw/{delivery_set}/{CLAIM}", claim)
    return Decision(delivery_set, "run" if won else "already-claimed", present, [])


def overdue(storage: Storage, expected: list[str] | None = None) -> dict[str, list[str]]:
    """Sets that have started arriving but are incomplete and unclaimed: set -> missing systems."""
    sets = sorted({k.split("/")[1] for k in storage.list("raw") if k.endswith(MARKER)})
    out = {}
    for s in sets:
        if storage.exists(f"raw/{s}/{CLAIM}"):
            continue
        _, missing = status(storage, s, expected)
        if missing:
            out[s] = missing
    return out
