# Solution Architecture

## 1. Problem
A supplemental benefits card program (members get a card loaded with allowances and rewards) is reported by several teams, each from its own system, in its own format. Executives get conflicting numbers and no way to tell which are solid.

## 2. Solution in one sentence
A single governed pipeline turns raw source deliveries into one validated report JSON; a thin web app renders it. Every number traces to a source field and a written rule, and anything unsupported shows "—" with the reason.

## 3. Design principles
1. **Deterministic first.** Code computes; nothing is estimated or invented.
2. **One place for metric logic.** The pipeline and its policy file. The web app never calculates.
3. **Honest evidence status.** Each metric carries a status (confirmed / provisional / unavailable) and a reason.
4. **Same path for any data.** Synthetic, mixed and real data run through identical code; a manifest labels which is which, and the UI shows a banner.
5. **Privacy at the door.** Member identifiers are tokenized at ingestion and never reach the report.
6. **Code and data are separate.** The data root is configuration: a local folder or a cloud bucket.
7. **Tested like production.** Unit, contract and reconciliation tests gate every deploy.

## 4. Logical flow
```
 source deliveries
       │
       ▼
 raw/<delivery_set>/        raw files + manifest.yaml (data kind, period, files)
       │
       ▼
 ┌──────────── pipeline ────────────┐
 │ 1 ingest     parse + schema check │
 │ 2 tokenize   hash member IDs      │
 │ 3 audit      readiness checks     │
 │ 4 compute    metrics per policy   │
 │ 5 validate   report contract      │
 └───────────────────────────────────┘
       │
       ▼
 presentation/<set>/report.json + report.html   (+ audit.json, lineage.json)
       │
       ▼
 web app → executive view + operational views
```

## 5. Components
| Component | Tech | Responsibility |
|---|---|---|
| Synthetic data generator | Python | Realistic fake deliveries for all domains |
| Pipeline | Python, pandas/DuckDB, pydantic | Ingest, tokenize, audit, compute, validate |
| Metric policy | YAML | Metric definitions, rules, status, thresholds |
| Worker | Python CLI | Container entrypoint; reads config/env, resolves storage, runs pipeline |
| Storage adapter | Python (local fs / GCS) | One interface over a local folder and a cloud bucket |
| Web app | Next.js + TypeScript | Renders report JSON; role-based views |
| CI/CD | GitHub Actions | Test, build, push, deploy |

## 6. Source domains (synthetic)
| Domain | Example content | Key fields |
|---|---|---|
| Eligibility | Eligible members by market and month | member_id, market, plan, eligible_from/to |
| Card operations | Cards issued, activations, loads | card_id, member_id, issued_at, activated_at |
| Benefit spend | Transactions by benefit category | txn_id, card_id, category, amount, txn_at |
| Rewards & engagement | Rewards earned and redeemed, reasons | member_id, reward_type, reason, earned_at |
| Call center | Member contacts and outcomes | call_id, member_id, reason, resolved, called_at |

Eligibility supplies the denominator for every rate.

## 7. Report contract (report.json)
```json
{
  "run": {"run_id": "...", "data_kind": "synthetic", "period": "2026-W50", "generated_at": "..."},
  "markets": ["..."],
  "metrics": [
    {"id": "ENG-01", "name": "Activation rate", "market": "TX", "period": "2026-W50",
     "value": 0.62, "unit": "ratio", "status": "confirmed",
     "rule": "activated cards / eligible members", "sources": ["card_ops.activated_at", "eligibility.member_id"],
     "reason": null}
  ],
  "audits": [...]
}
```
The contract is a versioned schema; the pipeline must pass it to publish, and the web app reads only this.

## 8. Views
- **Executive:** headline KPIs by market and period, trend, evidence status, data-kind banner.
- **Operational:** eligibility, card lifecycle, benefit spend, rewards, call center, data quality.

## 9. Security (cloud)
Sign-in through Google identity (IAP) with two roles (viewer, admin); service accounts with least privilege; no keys in code; secrets in Secret Manager.

## 10. Source systems (generic model)
| Generic system | What it provides | Feeds domains |
|---|---|---|
| Card processor | Card issuance, activation, loads, daily transactions | Reach, Use |
| Card processor service desk | Card-related member calls (lost card, declines, balance) | Member Service |
| Rewards platform | Rewards earned for healthy activities, and redemptions | Earn, Care Gaps |
| Enterprise contact center | General member calls; transfers to and from the card service desk | Member Service |
| Eligibility system | Eligible members, market, plan and group | Denominator for every rate |

Calls can transfer between the two service desks, so a member issue is counted once, by contact chain, not once per desk.
