"""Fault injection for UAT: write a synthetic delivery with named defects planted in the DATA.

Defects live in data, not code, so the same scenario can be injected again and again:
before a fix it shows the failure; after a fix it shows the guard holding (regression).

    DATA_ROOT=./data python qa/faults.py --set uat --faults missing-states
"""
from __future__ import annotations

import argparse
import csv
import io
from datetime import date, timedelta

from scorecard.synth import generate, land_marker
from scorecard.worker.storage import from_env

END = date(2026, 11, 29)   # same window as scorecard.synth defaults
WEEKS = 8


def _read(storage, key):
    return list(csv.DictReader(io.StringIO(storage.read_text(key))))


def _write(storage, key, rows, fields):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fields)
    w.writeheader()
    w.writerows(rows)
    storage.write_text(key, buf.getvalue())


def partial_week(storage, base):
    """A source system delivered the latest week only up to Wednesday."""
    cut = (END - timedelta(days=3)).isoformat()            # keep Mon–Wed of the last week
    for key, field in (("card_processor/transactions.csv", "txn_date"),
                       ("card_processor/allowance_loads.csv", "load_date"),
                       ("rewards/rewards_earned.csv", "earned_date")):
        rows = _read(storage, f"{base}/{key}")
        fields = list(rows[0])
        _write(storage, f"{base}/{key}", [r for r in rows if r[field] < cut], fields)


def resent_file(storage, base):
    """The rewards vendor re-sent one week of Texas rewards twice, with new IDs: each reward counted three times."""
    lo = (END - timedelta(days=20)).isoformat()             # 2026-11-09 .. 2026-11-15
    hi = (END - timedelta(days=14)).isoformat()
    tx = {r["member_id"] for r in _read(storage, f"{base}/eligibility/members.csv") if r["market"] == "TX"}
    rows = _read(storage, f"{base}/rewards/rewards_earned.csv")
    week = [r for r in rows if r["member_id"] in tx and lo <= r["earned_date"] <= hi]
    dupes = [{**r, "reward_id": f"{tag}{r['reward_id'][1:]}"} for tag in ("D", "E") for r in week]
    _write(storage, f"{base}/rewards/rewards_earned.csv", rows + dupes, list(rows[0]))


def missing_states(storage, base):
    """The card vendor's delivery silently leaves out two states (IL, TX). Breaks a data contract."""
    gone_states = {"IL", "TX"}
    gone = {r["member_id"] for r in _read(storage, f"{base}/eligibility/members.csv") if r["market"] in gone_states}
    accounts = _read(storage, f"{base}/card_processor/card_accounts.csv")
    cards = {r["card_id"] for r in accounts if r["member_id"] in gone}
    _write(storage, f"{base}/card_processor/card_accounts.csv",
           [r for r in accounts if r["member_id"] not in gone], list(accounts[0]))
    for key in ("card_processor/allowance_loads.csv", "card_processor/transactions.csv"):
        rows = _read(storage, f"{base}/{key}")
        _write(storage, f"{base}/{key}", [r for r in rows if r["card_id"] not in cards], list(rows[0]))


def calls_missing_states(storage, base):
    """The contact center's call extract has no calls for two states (IL, TX). Breaks a data contract."""
    gone = {r["member_id"] for r in _read(storage, f"{base}/eligibility/members.csv") if r["market"] in {"IL", "TX"}}
    rows = _read(storage, f"{base}/contact_center/calls.csv")
    _write(storage, f"{base}/contact_center/calls.csv", [r for r in rows if r["member_id"] not in gone], list(rows[0]))


def repeated_call_id(storage, base):
    """The contact center's file repeats some calls (same call id twice). Breaks a data contract."""
    rows = _read(storage, f"{base}/contact_center/calls.csv")
    _write(storage, f"{base}/contact_center/calls.csv", rows + rows[:5], list(rows[0]))


FAULTS = {"partial-week": partial_week, "resent-file": resent_file, "missing-states": missing_states,
          "calls-missing-states": calls_missing_states, "repeated-call-id": repeated_call_id}


def inject(storage, delivery_set: str, faults: list[str]) -> None:
    base = generate(storage, delivery_set, systems=[])     # files only, no "done" markers yet
    for f in faults:
        FAULTS[f](storage, base)
        print(f"injected: {f}")
    start = END - timedelta(days=7 * WEEKS - 1)
    files: dict[str, dict] = {}
    for key in storage.list(base):
        if key.endswith(".csv"):
            system, name = key[len(base) + 1:].split("/")
            files.setdefault(system, {})[name] = {"rows": len(_read(storage, key))}
    for system, fs in files.items():                       # now each source signals "done"
        land_marker(storage, delivery_set, system, fs, start, END)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="uat")
    ap.add_argument("--faults", default="none", help="comma list, or 'none'")
    a = ap.parse_args()
    chosen = [] if a.faults == "none" else [f.strip() for f in a.faults.split(",") if f.strip()]
    unknown = set(chosen) - set(FAULTS)
    if unknown:
        raise SystemExit(f"unknown fault(s): {', '.join(sorted(unknown))}; known: {', '.join(FAULTS)}")
    inject(from_env(), a.set, chosen)
