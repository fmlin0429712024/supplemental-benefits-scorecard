"""Stage 4: map source tables onto one conformed model.
Every fact row has member_token, market and period (ISO week), so any KPI can be cut by week and state."""
from __future__ import annotations

from datetime import date, timedelta


# Which source systems feed each conformed fact table. Weekly card state needs eligibility too.
FACT_SYSTEMS = {
    "eligibility": ["Eligibility"],
    "cards": ["Card processor", "Eligibility"],
    "activated_cards": ["Card processor", "Eligibility"],
    "loads": ["Card processor"],
    "transactions": ["Card processor"],
    "rewards": ["Rewards"],
    "earner_spenders": ["Rewards", "Card processor"],
    "calls": ["Contact center"],
    "resolved_calls": ["Contact center"],
    "transferred_calls": ["Contact center"],
}


def iso_week(d: str) -> str:
    y, w, _ = date.fromisoformat(d).isocalendar()
    return f"{y}-W{w:02d}"


def weeks(lo: str, hi: str) -> list[tuple[str, str, str]]:
    """(period, week_start, week_end) for every Monday-start week in lo..hi."""
    d, end, out = date.fromisoformat(lo), date.fromisoformat(hi), []
    d -= timedelta(days=d.weekday())
    while d <= end:
        out.append((iso_week(d.isoformat()), d.isoformat(), (d + timedelta(days=6)).isoformat()))
        d += timedelta(days=7)
    return out


def conform(manifest: dict, t: dict[str, list[dict]]) -> dict:
    wks = weeks(manifest["period_start"], manifest["period_end"])
    periods = {p for p, _, _ in wks}
    market_of = {r["member_token"]: r["market"] for r in t["eligibility.members"]}
    owner_of = {r["card_id"]: r["member_token"] for r in t["card_processor.card_accounts"]}
    card_of = {r["member_token"]: r for r in t["card_processor.card_accounts"]}

    def tag(rows, date_field, member=lambda r: r["member_token"]):
        out = [{**r, "member_token": member(r), "market": market_of[member(r)], "period": iso_week(r[date_field])}
               for r in rows]
        return [r for r in out if r["period"] in periods]

    # Weekly state: who is eligible, and of them who holds / has activated a card by week end.
    eligibility, cards = [], []
    for r in t["eligibility.members"]:
        tok, mk = r["member_token"], r["market"]
        c = card_of.get(tok)
        for p, lo, hi in wks:
            if r["eligible_from"] <= hi and r["eligible_to"] >= lo:
                eligibility.append({"member_token": tok, "market": mk, "period": p})
                if c and c["issued_on"] and c["issued_on"] <= hi:
                    cards.append({"member_token": tok, "market": mk, "period": p,
                                  "activated": bool(c["activated_on"]) and c["activated_on"] <= hi})

    by_card = lambda r: owner_of[r["card_id"]]
    transactions = tag(t["card_processor.transactions"], "txn_date", by_card)
    rewards = tag(t["rewards.rewards_earned"], "earned_date")
    calls = tag(t["contact_center.calls"], "call_date")
    spent = {(r["member_token"], r["period"]) for r in transactions}
    facts = {
        "eligibility": eligibility,
        "cards": cards,
        "activated_cards": [r for r in cards if r["activated"]],
        "loads": tag(t["card_processor.allowance_loads"], "load_date", by_card),
        "transactions": transactions,
        "rewards": rewards,
        "earner_spenders": [r for r in rewards if (r["member_token"], r["period"]) in spent],
        "calls": calls,
        "resolved_calls": [r for r in calls if r["outcome"] == "resolved"],
        "transferred_calls": [r for r in calls if r["outcome"] == "transferred"],
    }
    return {"periods": [p for p, _, _ in wks], "markets": sorted(set(market_of.values())), "facts": facts}
