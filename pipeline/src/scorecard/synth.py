"""Synthetic raw deliveries: one week, five source-system folders. Fake by construction."""
from __future__ import annotations

import csv
import io
import random
from datetime import date, timedelta

import yaml

from scorecard.sources import SOURCES
from scorecard.worker.storage import Storage

MARKETS = ["AZ", "CA", "FL", "IL", "TX"]
CATEGORIES = ["OTC", "Groceries", "Utilities", "Dental", "Vision", "Transportation"]
ACTIVITIES = ["Annual wellness visit", "Flu shot", "Diabetic eye exam", "Mammogram"]
CALL_REASONS = ["Balance question", "Card declined", "Lost card", "Benefit question", "Activation help"]


def _csv(rows: list[dict], fields: list[str]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fields)
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def _calls(rng, mid, start, n_days, prefix, other):
    out = []
    for _ in range(rng.choices([0, 1, 2], [80, 15, 5])[0]):
        transfer = other if rng.random() < 0.2 else ""
        out.append({"call_id": f"{prefix}{rng.randrange(10**9):09d}", "member_id": mid,
                    "call_date": (start + timedelta(days=rng.randrange(n_days))).isoformat(),
                    "reason": rng.choice(CALL_REASONS),
                    "resolved": "N" if transfer else rng.choice("YYYYN"), "transferred_to": transfer})
    return out


def land_marker(storage: Storage, delivery_set: str, system: str, files: dict, start: date, end: date) -> None:
    """What a source does after its files land: write raw/<set>/<system>/_SUCCESS."""
    marker = {"system": system, "data_kind": "synthetic", "period_start": start.isoformat(),
              "period_end": end.isoformat(), "files": files}
    storage.write_text(f"raw/{delivery_set}/{system}/_SUCCESS", yaml.safe_dump(marker, sort_keys=False))


def generate(storage: Storage, delivery_set: str = "synthetic-2026-W48", start: date = date(2026, 11, 23),
             days: int = 7, members_per_market: int = 400, seed: int = 7,
             systems: list[str] | None = None) -> str:
    """Write one synthetic week. `systems` limits which sources signal done (to simulate late arrivals)."""
    rng = random.Random(seed)
    end = start + timedelta(days=days - 1)
    t: dict[str, list[dict]] = {f"{s}/{tb}": [] for s, tbs in SOURCES.items() for tb in tbs}
    for m in MARKETS:
        spend_p = {"AZ": .55, "CA": .65, "FL": .7, "IL": .5, "TX": .6}[m]
        for i in range(members_per_market):
            mid, cid = f"M{m}{i:05d}", f"C{m}{i:05d}"
            frm = start - timedelta(days=rng.randint(0, 300))
            to = end if rng.random() > 0.03 else start + timedelta(days=rng.randrange(days))
            t["eligibility/members"].append({"member_id": mid, "market": m, "plan_id": f"P{rng.randint(1, 3)}",
                                             "group_id": "", "eligible_from": frm.isoformat(),
                                             "eligible_to": to.isoformat()})
            activated = rng.random() < 0.8
            t["card_processor/card_accounts"].append({
                "card_id": cid, "member_id": mid, "issued_on": frm.isoformat(),
                "activated_on": (frm + timedelta(days=rng.randint(1, 20))).isoformat() if activated else ""})
            t["card_processor/allowance_loads"].append({"card_id": cid, "load_date": start.isoformat(),
                                                        "amount": rng.choice([25, 50])})
            if activated:
                for _ in range(rng.randint(0, 3)):
                    if rng.random() < spend_p:
                        t["card_processor/transactions"].append({
                            "txn_id": f"T{len(t['card_processor/transactions']):07d}", "card_id": cid,
                            "txn_date": (start + timedelta(days=rng.randrange(days))).isoformat(),
                            "category": rng.choice(CATEGORIES), "amount": round(rng.uniform(5, 25), 2)})
            if rng.random() < 0.08:
                t["rewards/rewards_earned"].append({
                    "reward_id": f"R{rng.randrange(10**9):09d}", "member_id": mid,
                    "earned_date": (start + timedelta(days=rng.randrange(days))).isoformat(),
                    "activity": rng.choice(ACTIVITIES), "amount": rng.choice([25, 50])})
            t["card_service_desk/calls"] += _calls(rng, mid, start, days, "D", "contact_center")
            t["contact_center/calls"] += _calls(rng, mid, start, days, "K", "card_service_desk")

    base = f"raw/{delivery_set}"
    by_system: dict[str, dict] = {}
    for key, rows in t.items():
        src, tb = key.split("/")
        storage.write_text(f"{base}/{src}/{tb}.csv", _csv(rows, list(SOURCES[src][tb])))
        by_system.setdefault(src, {})[f"{tb}.csv"] = {"rows": len(rows)}
    for src in (list(by_system) if systems is None else systems):  # each source signals "my dish is served"
        land_marker(storage, delivery_set, src, by_system[src], start, end)
    return base


if __name__ == "__main__":
    import os, sys
    from scorecard.worker.storage import from_env
    print(generate(from_env(os.environ.get("DATA_ROOT", "./data")), *sys.argv[1:2]))
