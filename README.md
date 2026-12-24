# Supplemental Benefits Scorecard

*A portfolio reference implementation, informed by hands-on experience with Medicare Advantage supplemental benefits programs. Built independently from scratch with fully synthetic data. It contains no employer or client data, code, or confidential information.*

**A governed executive scorecard for a Medicare Advantage supplemental benefits card — taken from proof of concept to production on Google Cloud by one engineer.**

**Live: [prod](https://scorecard-web-prod-51058313466.us-central1.run.app) · [dev](https://scorecard-web-dev-51058313466.us-central1.run.app)** · synthetic data · v0.5 · sign in as `david` (national) or `eric` (Texas), password `12345`

**Delivery:** every change reaches production through automated gates and one human approval — [see the pipeline](docs/pipeline.md).

## The problem

Health plans give eligible members a card loaded with allowances (groceries, OTC, utilities) and rewards for healthy activities. The data behind it sits in **separate systems run by different teams and vendors** — eligibility, card processor, rewards. Each sees part of the story; none can answer the executive question: *is the program working?*

This project joins the feeds into one funnel — **Reach → Earn → Use**, nine KPIs, by week and state — in one report where **every number traces to a source field and a written rule**. Where the data cannot support a number, the scorecard shows "—" and says why.

```mermaid
flowchart LR
  subgraph Sources["3 source systems"]
    E[Eligibility] --- C[Card processor] --- R[Rewards]
  end
  Sources --> G{"Readiness gate<br/>all 3 landed?"}
  G --> P["Pipeline<br/>parse · tokenize · audit · map · compute"]
  P --> J[("report.json<br/>the contract")]
  J --> W["Scorecard<br/>executive + detail views"]
```

## From POC to production: Build · Ship · Run

| | What it shows | Read |
|---|---|---|
| **Build** | Code, config and data kept apart · raw → staging → presentation · a readiness gate that runs the pipeline exactly once, only when every source has landed · JSON-Schema contract between pipeline and front end · tests for every promise | [build.md](docs/build.md) |
| **Ship** | Shift-left testing: CI tests on every PR, live smoke test after every deploy ([testing.md](docs/testing.md)) · CD to Cloud Run with keyless (OIDC) login · GitOps: Terraform planned on the PR, applied on merge · branch protection, CODEOWNERS, issues → PRs → releases | [ship.md](docs/ship.md) |
| **Secure** | Sign-in stub (swap point for SSO) · role-based access filtered on the server: David sees the nation, Eric only Texas · signed sessions, key in Secret Manager · proven by a CI security test | [security.md](docs/security.md) |
| **Run** | GCP platform as code · one least-privilege identity per job · event-driven trigger (Eventarc) · late-delivery alert · access as code | [run.md](docs/run.md) |

Business logic — KPI definitions and source-to-metric mapping — lives in [metrics.md](docs/metrics.md). How changes are made: [CONTRIBUTING.md](CONTRIBUTING.md).

## Design patterns used
- **Pipeline**: raw → staging → presentation, one stage feeding the next.
- **Event-driven trigger**: a readiness gate (Eventarc) runs the pipeline exactly once, when every source has landed.
- **Contract between back end and front end**: the pipeline produces `report.json` against a JSON Schema; the web app renders it and calculates nothing.
- **Generator + critic**: an optional AI reviewer comments on pull requests, and a human approves every promotion to prod.

## How I work

- **Domain first** — understand the operation and the decisions people make before building.
- **Deterministic first** — code computes, rules are explicit, nothing is estimated.
- **AI does the work, a human approves** — every change goes through review, CI and a readable plan.

**Stack:** Python · Next.js/TypeScript · Terraform · GitHub Actions · GCP (Cloud Run, Cloud Storage, Eventarc, Secret Manager)

## Run it

```bash
make all     # synthetic data -> pipeline -> data/presentation/latest/report.{json,html}
make test    # pipeline test suite
make web     # Next.js scorecard at http://localhost:3000
```
Or just open `data/presentation/latest/report.html` after `make all`: one static page, data embedded.

## Repository map

```
pipeline/            Python: the whole data path, packaged as one container
  sources/           source-system schemas (config)       ┐
  policy/            metric definitions and rules (config) ├ change behaviour without code
  contract/          JSON Schema of report.json            ┘
  src/scorecard/     stages, worker (container entrypoint), storage adapter
  tests/
web/                 Next.js: renders report.json, calculates nothing (second container)
data/                local stand-in for cloud storage: raw/ → staging/ → presentation/
deploy/              what runs in the cloud: Cloud Run job + service, per-environment settings
infra/               Terraform: bucket, registry, identities, keyless GitHub login
.github/workflows/   ci.yml · cd.yml · infra.yml (plan on PR, apply on merge)
scripts/             one-time GCP bootstrap (the imperative twin of infra/)
docs/                pipeline.md · ai-in-the-loop.md · build.md · ship.md · run.md · testing.md · metrics.md · security.md
```

## Status

| Release | Delivered |
|---|---|
| v0.1 | Pipeline, contract, web, CI/CD to Cloud Run (one area — *Use* — fully computed; five laid out) |
| v0.2 | Event-driven run: readiness gate, Eventarc trigger, deadline alert; Terraform under GitOps |
| v0.3 | Business logic: one executive funnel, Reach → Earn → Use — nine KPIs, 8 weeks, by state ([metrics.md](docs/metrics.md)) |
| v0.4 | Security: sign-in and role-based access, national vs. state ([security.md](docs/security.md)) |
| v0.5 | Release: dev on every merge, then the same images promoted to prod after human approval ([ship.md](docs/ship.md)) |
