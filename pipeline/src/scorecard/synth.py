"""Synthetic raw deliveries: an 8-week rolling extract, three source-system folders. Fake by construction."""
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
CALL_REASONS = ["balance", "declined", "not_received", "activation", "other"]
ACTIVITIES = ["Annual wellness visit", "Flu shot", "Diabetic eye exam", "Mammogram"]
WEEKLY_LOAD = 25  # dollars loaded per activated card per week


def _csv(rows: list[dict], fields: list[str]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fields)
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def land_marker(storage: Storage, delivery_set: str, system: str, files: dict, start: date, end: date) -> None:
    """What a source does after its files land: write raw/<set>/<system>/_SUCCESS."""
    marker = {"system": system, "data_kind": "synthetic", "period_start": start.isoformat(),
              "period_end": end.isoformat(), "files": files}
    storage.write_text(f"raw/{delivery_set}/{system}/_SUCCESS", yaml.safe_dump(marker, sort_keys=False))


def generate(storage: Storage, delivery_set: str = "synthetic-2026-W48", end: date = date(2026, 11, 29),
             weeks: int = 8, members_per_market: int = 400, seed: int = 7,
             systems: list[str] | None = None) -> str:
    """Write one delivery covering the last `weeks` weeks to `end` (a Sunday).
    `systems` limits which sources signal done (to simulate late arrivals)."""
    rng = random.Random(seed)
    calls_rng = random.Random(seed + 1)  # separate stream: adding calls leaves every other synthetic number unchanged
    start = end - timedelta(days=7 * weeks - 1)
    days = (end - start).days + 1
    t: dict[str, list[dict]] = {f"{s}/{tb}": [] for s, tbs in SOURCES.items() for tb in tbs}
    for m in MARKETS:
        # Each market leaks at a different funnel step, so the story differs by state.
        activate_p, earn_p, spend_p = {"AZ": (.75, .10, .55), "CA": (.85, .14, .70), "FL": (.80, .12, .75),
                                       "IL": (.65, .08, .50), "TX": (.78, .11, .60)}[m]
        call_p = .12 if m == "IL" else .05                                   # Illinois struggles most
        reason_w = [2, 2, 2, 6, 1] if m == "IL" else [3, 3, 2, 2, 2]         # ...mostly "how do I activate"
        for i in range(members_per_market):
            mid, cid = f"M{m}{i:05d}", f"C{m}{i:05d}"
            frm = start - timedelta(days=rng.randint(-days // 2, 300))      # some join during the window
            to = end if rng.random() > 0.04 else start + timedelta(days=rng.randrange(days))
            t["eligibility/members"].append({"member_id": mid, "market": m, "eligible_from": frm.isoformat(),
                                             "eligible_to": to.isoformat()})
            issued = frm + timedelta(days=rng.randint(3, 30)) if rng.random() < .95 else None  # some never mailed
            act = issued + timedelta(days=rng.randint(2, 21)) if issued and rng.random() < activate_p else None
            t["card_processor/card_accounts"].append({"card_id": cid, "member_id": mid,
                                                      "issued_on": issued.isoformat() if issued else "",
                                                      "activated_on": act.isoformat() if act else ""})
            for w in range(weeks):
                wk = start + timedelta(days=7 * w)
                if wk > to or wk + timedelta(days=6) < frm:
                    continue
                if act and act <= wk:
                    t["card_processor/allowance_loads"].append({"card_id": cid, "load_date": wk.isoformat(),
                                                                "amount": WEEKLY_LOAD})
                    if rng.random() < spend_p:
                        for _ in range(rng.randint(1, 2)):
                            t["card_processor/transactions"].append({
                                "txn_id": f"T{len(t['card_processor/transactions']):07d}", "card_id": cid,
                                "txn_date": (wk + timedelta(days=rng.randrange(7))).isoformat(),
                                "category": rng.choice(CATEGORIES), "amount": round(rng.uniform(5, 18), 2)})
                if rng.random() < earn_p:
                    t["rewards/rewards_earned"].append({
                        "reward_id": f"R{rng.randrange(10**9):09d}", "member_id": mid,
                        "earned_date": (wk + timedelta(days=rng.randrange(7))).isoformat(),
                        "activity": rng.choice(ACTIVITIES), "amount": rng.choice([25, 50])})

            for w in range(weeks):  # contact center: some eligible members call about the card each week
                wk = start + timedelta(days=7 * w)
                if wk > to or wk + timedelta(days=6) < frm or calls_rng.random() >= call_p:
                    continue
                reason = calls_rng.choices(CALL_REASONS, weights=reason_w)[0]
                t["contact_center/calls"].append({
                    "call_id": f"K{len(t['contact_center/calls']):07d}", "member_id": mid,
                    "call_date": (wk + timedelta(days=calls_rng.randrange(7))).isoformat(), "reason": reason,
                    "outcome": "transferred" if calls_rng.random() < (.35 if reason == "declined" else .15) else "resolved"})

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
