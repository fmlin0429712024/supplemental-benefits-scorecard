# Supplemental Benefits Scorecard: Design Notes

A generic design summary for an open, synthetic-data rebuild. It contains no employer names, systems, data or decisions.

## Purpose
One governed executive scorecard for a supplemental benefits card program, replacing separate team reports.
Every number traces to a source field and a written rule. Nothing is estimated: a metric with no support shows "—" and gives the reason.

## Users
| User | Needs |
|---|---|
| Executives | Program performance by market and period, with an honest evidence status |
| Operations teams | Several operational views behind the executive view |
| Administrators | Publish reports, manage access (two roles via identity groups) |

## Scope (v1)
In: an executive view plus several operational views; multiple markets; weekly reporting windows; metrics from several source domains; provisional rules, clearly labelled.
Out for now: page layout changes; per-market access scoping; presenting provisional rules as confirmed; an in-product AI assistant; plan/group filters.

## How it works
```
source deliveries -> raw/<set>/ -> pipeline: parse, tokenize, readiness audits
  -> metrics under a policy file -> validated report JSON -> scorecard page
```
- One workflow for any data. Synthetic, mixed and real sets take the same path; a manifest labels the data kind, and the logic never changes.
- Metric logic lives only in the pipeline and its policy file. The page presents and never calculates.
- Evidence status is honest for each metric. A banner states whether the data is real or synthetic.
- Privacy: member identifiers are tokenized at ingestion and never reach the report.

## Source domains (generic, to be designed by us)
- Card operations: cards issued, activations, reward reasons
- Rewards and engagement
- Call center interactions
- Eligibility: eligible members (the denominator for engagement rates)

## Metrics
About 60 governed report rows plus about 20 dashboard rules, defined in a policy file and covered by tests.
The key metric is eligible members, which is also the denominator for the engagement rate and other rates.

## Engineering principles
- Python pipeline, reconciled row for row against the source extracts
- Next.js front end that renders the report JSON
- Role-based sign-in, managed identity, secrets in a vault
- Heavy automated testing; CI/CD to the cloud

## Deployment design (our own, GCP)
Code and data are deliberately separate. The data root is a setting, never hard-coded:
local = `./data`, cloud = a Cloud Storage bucket.

Two containers:
- **Backend**: pipeline + worker, run as a Cloud Run Job. It reads `raw/` from the bucket, writes report JSON (and HTML) back to `presentation/`.
- **Frontend**: Next.js on a Cloud Run service. It reads the report JSON from the bucket and renders it.

Three deployment pieces (the standard pattern):
1. **CI/CD workflow** (`.github/workflows/`): test, build images, push to Artifact Registry, deploy to Cloud Run. Authenticates with Workload Identity Federation, so no stored keys.
2. **Deploy config YAML** (`deploy/`): per-environment settings such as project, region, bucket, env vars and service accounts.
3. **Worker** (`worker/`): the container entrypoint. It reads env vars and config, resolves where the data lives, then calls the pipeline. The pipeline itself knows nothing about the cloud.
