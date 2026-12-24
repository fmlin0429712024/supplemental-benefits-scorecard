"""Data contracts: each source's plain-language promises, checked on every delivery.

The contract lives with the source's schema (pipeline/sources/<system>.yaml). Each promise names
a check kind implemented here. Messages are written for business readers: what is missing, where.
"""
from __future__ import annotations

from datetime import date, timedelta

from scorecard.sources import CONTRACTS

NAMES = {"eligibility": "Eligibility", "card_processor": "Card processor", "rewards": "Rewards",
         "contact_center": "Contact center"}


def _expected(contracts) -> list[str]:
    return contracts["eligibility"]["expected_markets"]


def markets_expected(system, promise, t, contracts):
    expected = set(_expected(contracts))
    seen = {r["market"] for r in t["eligibility.members"]}
    missing = sorted(expected - seen)
    return not missing, (f"{NAMES[system]}: no members for {', '.join(missing)} "
                         f"(expected {len(expected)} states, received {len(seen & expected)})" if missing
                         else f"{NAMES[system]}: all {len(expected)} states present")


def covers_markets(system, promise, t, contracts):
    expected = set(_expected(contracts))
    market_of = {r["member_token"]: r["market"] for r in t["eligibility.members"]}
    rows = t[f"{system}.{promise['table']}"]
    if rows and "member_token" not in rows[0]:
        return True, "not applicable"
    seen = {market_of.get(r["member_token"]) for r in rows}
    missing = sorted(expected - seen)
    return not missing, (f"{NAMES[system]}: no {promise['table'].replace('_', ' ')} for {', '.join(missing)} "
                         f"(expected {len(expected)} states, received {len(seen & expected)})" if missing
                         else f"{NAMES[system]}: all {len(expected)} states present")


def covers_period(system, promise, t, contracts):
    """Activity must reach the end of the delivery window (within `slack_days`), else the last week is half-loaded."""
    end = date.fromisoformat(t["_period_end"])
    rows = t[f"{system}.{promise['table']}"]
    latest = max((r[promise["date_field"]] for r in rows), default=None)
    floor = (end - timedelta(days=promise.get("slack_days", 2))).isoformat()
    label = promise["table"].replace("_", " ")
    ok = latest is not None and latest >= floor
    return ok, (f"{NAMES[system]}: {label} stop at {latest}, before the week ends on {end} (latest week is incomplete)"
                if not ok else f"{NAMES[system]}: {label} reach the end of the period ({latest})")


def no_resends(system, promise, t, contracts):
    """A re-sent file repeats records under new IDs: same content, different key. Count those repeats."""
    rows = t[f"{system}.{promise['table']}"]
    key_field = promise["key"]
    seen, repeats = set(), 0
    for r in rows:
        k = tuple(sorted((c, v) for c, v in r.items() if c != key_field))
        repeats += k in seen
        seen.add(k)
    label = promise["table"].replace("_", " ")
    return not repeats, (f"{NAMES[system]}: {repeats} {label} repeat earlier ones under new IDs (file re-sent?)"
                         if repeats else f"{NAMES[system]}: no repeated {label}")


def unique_ids(system, promise, t, contracts):
    """An id must never appear twice, even if the whole row is identical (a re-sent file)."""
    ids = [r[promise["key"]] for r in t[f"{system}.{promise['table']}"]]
    repeats = len(ids) - len(set(ids))
    label = promise["table"].replace("_", " ")
    return not repeats, (f"{NAMES[system]}: {repeats} {label} sent more than once ({promise['key']} repeated)"
                         if repeats else f"{NAMES[system]}: every {promise['key']} appears once")


def allowed_values(system, promise, t, contracts):
    """Every row's field must be one of the agreed values."""
    rows = t[f"{system}.{promise['table']}"]
    bad = []
    for field, allowed in promise["fields"].items():
        found = sorted({r[field] for r in rows} - set(allowed))
        if found:
            bad.append(f"{field} {', '.join(repr(f) for f in found)} (agreed: {', '.join(allowed)})")
    label = promise["table"].replace("_", " ")
    return not bad, (f"{NAMES[system]}: {label} with values not agreed: {'; '.join(bad)}" if bad
                     else f"{NAMES[system]}: all {label} use the agreed values")


CHECKS = {f.__name__: f for f in (markets_expected, covers_markets, covers_period, no_resends,
                                  unique_ids, allowed_values)}


def check_contracts(t: dict[str, list[dict]], contracts: dict = CONTRACTS) -> list[dict]:
    res = []
    for system, c in contracts.items():
        for promise in c["contract"]:
            ok, detail = CHECKS[promise["check"]](system, promise, t, contracts)
            res.append({"check": f"contract:{system}:{promise['id']}", "level": "blocking", "passed": bool(ok),
                        "detail": detail, "promise": promise["promise"]})
    return res
