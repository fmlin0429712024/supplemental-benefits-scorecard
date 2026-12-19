"""Stage 4: map source tables onto one conformed model; every fact gets member_token, market, period."""
from __future__ import annotations

from datetime import date


def iso_week(d: str) -> str:
    y, w, _ = date.fromisoformat(d).isocalendar()
    return f"{y}-W{w:02d}"


def conform(manifest: dict, t: dict[str, list[dict]]) -> dict:
    lo, hi = manifest["period_start"], manifest["period_end"]
    period = iso_week(lo)
    market_of = {r["member_token"]: r["market"] for r in t["eligibility.members"]}
    owner_of = {r["card_id"]: r["member_token"] for r in t["card_processor.card_accounts"]}

    def tag(rows, date_field, member=lambda r: r["member_token"]):
        return [{**r, "member_token": member(r), "market": market_of[member(r)], "period": iso_week(r[date_field])}
                for r in rows]

    by_card = lambda r: owner_of[r["card_id"]]
    facts = {
        "eligibility": [{"member_token": r["member_token"], "market": r["market"], "period": period}
                        for r in t["eligibility.members"] if r["eligible_from"] <= hi and r["eligible_to"] >= lo],
        "loads": tag(t["card_processor.allowance_loads"], "load_date", by_card),
        "transactions": tag(t["card_processor.transactions"], "txn_date", by_card),
        "rewards": tag(t["rewards.rewards_earned"], "earned_date"),
        "calls": tag([{**r, "desk": "card_service_desk"} for r in t["card_service_desk.calls"]]
                     + [{**r, "desk": "contact_center"} for r in t["contact_center.calls"]], "call_date"),
    }
    return {"periods": [period], "markets": sorted(set(market_of.values())), "facts": facts}
