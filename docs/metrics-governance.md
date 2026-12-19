# Metric Governance

## Policy file
All metrics live in `pipeline/policy/metrics.yaml`. Each entry:
```yaml
- id: ENG-01
  name: Activation rate
  domain: card_ops
  numerator: count distinct card_ops.card_id where activated_at in period
  denominator: count distinct eligibility.member_id eligible in period
  unit: ratio
  status: confirmed          # confirmed | provisional | unavailable
  owner: program-ops
  notes: Cards activated within the reporting window.
```

## Rules
- A metric with no defined source or rule is published as **unavailable**: value `null`, displayed "—", with the reason.
- **Provisional** metrics are computed but labelled as such in the UI.
- Changing a rule means changing the policy file through a pull request; tests run on every change.
- Every published value carries its rule text and source fields (lineage).

## Readiness audits (before any metric is computed)
- Required files present, per the manifest
- Schema and types match
- Row counts reconcile with the manifest
- Keys are unique; joins don't drop or multiply rows unexpectedly
- Dates fall inside the reporting window
A failed blocking audit stops the run; a warning is carried into the report.

## Starter metric families (~60 rows when expanded by market)
Eligibility, card issuance and activation, benefit utilization and spend, rewards earned and redeemed, call volume and resolution, data quality.
