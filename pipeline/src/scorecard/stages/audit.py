"""Stage 3: readiness audits. Blocking failures stop the run; warnings go in the report."""
from __future__ import annotations

from scorecard.stages.contracts import check_contracts


class AuditFailed(Exception):
    def __init__(self, message: str, results: list[dict]):
        super().__init__(message)
        self.results = results  # every check, passed or not: the evidence for whoever must fix it


def _check(name, level, passed, detail):
    return {"check": name, "level": level, "passed": bool(passed), "detail": detail}


def audit(manifest: dict, t: dict[str, list[dict]]) -> list[dict]:
    res = []
    for path, meta in manifest["files"].items():
        key = path.removesuffix(".csv").replace("/", ".")
        if key not in t:  # retired source, skipped at ingest
            continue
        n = len(t.get(key, []))
        res.append(_check(f"row_count:{key}", "blocking", n == meta["rows"], f"manifest {meta['rows']}, loaded {n}"))
    for key, col in {"eligibility.members": "member_token", "card_processor.card_accounts": "card_id",
                     "card_processor.transactions": "txn_id"}.items():
        vals = [r[col] for r in t[key]]
        res.append(_check(f"unique_key:{key}.{col}", "blocking", len(vals) == len(set(vals)),
                          f"{len(vals) - len(set(vals))} duplicates"))
    cards = {r["card_id"] for r in t["card_processor.card_accounts"]}
    orphans = sum(r["card_id"] not in cards for r in t["card_processor.allowance_loads"] + t["card_processor.transactions"])
    res.append(_check("join:card_id", "blocking", orphans == 0, f"{orphans} rows with unknown card"))
    members = {r["member_token"] for r in t["eligibility.members"]}
    unknown = sum(r["member_token"] not in members for k in
                  ("card_processor.card_accounts", "rewards.rewards_earned", "contact_center.calls")
                  for r in t[k])
    res.append(_check("join:member", "blocking", unknown == 0, f"{unknown} rows with unknown member"))
    lo, hi = manifest["period_start"], manifest["period_end"]
    out = sum(not lo <= r["txn_date"] <= hi for r in t["card_processor.transactions"])
    res.append(_check("window:transactions", "warning", out == 0, f"{out} rows outside {lo}..{hi}"))
    neg = sum(r["amount"] < 0 for r in t["card_processor.transactions"])
    res.append(_check("amount:non_negative", "warning", neg == 0, f"{neg} negative amounts"))
    res += check_contracts({**t, "_period_end": hi})  # each source's promises, in business language
    failed = [r for r in res if r["level"] == "blocking" and not r["passed"]]
    if failed:
        raise AuditFailed("; ".join(f"{r['check']} ({r['detail']})" for r in failed), res)
    return res
