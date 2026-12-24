"""Stage 5: compute metrics exactly as the policy says. No estimates: missing -> null + reason."""
from __future__ import annotations

NATIONAL = "ALL"


def _agg(op: str, rows: list[dict], field: str):
    if op == "sum":
        return round(sum(r[field] for r in rows), 2)
    if op == "count_distinct":
        return len({r[field] for r in rows})
    raise ValueError(op)


def compute(policy: dict, model: dict) -> list[dict]:
    facts, values = model["facts"], []
    markets = [NATIONAL] + model["markets"]
    cache: dict[tuple, float | None] = {}
    for m in policy["metrics"]:
        for mk in markets:
            for p in model["periods"]:
                v, reason = None, None
                if m["op"] in ("sum", "count_distinct"):
                    table, field = m["source"].split(".")
                    rows = [r for r in facts[table] if r["period"] == p and (mk == NATIONAL or r["market"] == mk)]
                    v = _agg(m["op"], rows, field)
                elif m["op"] == "ratio":
                    n, d = cache.get((m["numerator"], mk, p)), cache.get((m["denominator"], mk, p))
                    if n is None or not d:
                        reason = "denominator is zero or inputs unavailable"
                    else:
                        v = round(n / d * m.get("scale", 1), 1 if m.get("scale") else 4)
                else:
                    reason = m.get("reason", "not yet sourced")
                cache[(m["id"], mk, p)] = v
                values.append({"metric_id": m["id"], "market": mk, "period": p, "value": v, "reason": reason})
    return values
