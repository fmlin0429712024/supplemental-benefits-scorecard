# Metrics

The business logic. One file holds it: `pipeline/policy/metrics.yaml`.

## Six domains

| Domain | Executive question |
|---|---|
| Reach | Are eligible members getting and activating cards? |
| Earn | Are members earning rewards for healthy activities? |
| Use | Are members using the dollars on their card? |
| Care Gaps | Is the card helping close care gaps? |
| Member Service | Is the service experience good? |
| Overall Engagement | Across all areas, is the program working? |

## One metric = one entry

```yaml
- id: USE-03
  domain: use
  name: Utilization rate
  unit: ratio            # usd | count | ratio
  op: ratio              # sum | count_distinct | ratio
  numerator: USE-02      # dollars spent
  denominator: USE-01    # dollars issued
  rule: Dollars spent / dollars issued in the period.
  status: confirmed      # confirmed | provisional | unavailable
```

## Status

| Status | Shown | Meaning |
|---|---|---|
| confirmed | value | rule agreed, source solid |
| provisional | value + label | computed, rule not yet signed off |
| unavailable | "—" + reason | no source or rule yet — never a guess |

## Rules of the game

- Every value carries its rule text and source fields.
- Ratio with zero denominator → `null` + reason.
- Changing a rule = PR to `metrics.yaml`; tests run on it.
- Eligible members = denominator for every rate.

## Implemented (Hello World)

| ID | Metric | Op | Status |
|---|---|---|---|
| USE-01 | Dollars issued | sum `loads.amount` | confirmed |
| USE-02 | Dollars spent | sum `transactions.amount` | confirmed |
| USE-03 | Utilization rate | USE-02 ÷ USE-01 | confirmed |
| USE-04 | Members who spent | distinct `transactions.member_token` | confirmed |
| USE-05 | Eligible members | distinct `eligibility.member_token` | confirmed |
| USE-06 | Spender rate | USE-04 ÷ USE-05 | provisional |
| REACH-01 · EARN-01 · GAP-01 · SVC-01 · ALL-01 | one placeholder per domain | — | unavailable |

Next: the full KPI set and source mapping for all six domains.
