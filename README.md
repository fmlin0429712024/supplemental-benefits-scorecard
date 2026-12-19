# Supplemental Benefits Scorecard

**An executive scorecard for a Medicare Advantage supplemental benefits card, built end to end by one engineer: from raw vendor files to a governed report on Google Cloud.**

Health plans give eligible members a card loaded with allowances (groceries, OTC, utilities) and rewards for healthy activities. The data behind it sits in five separate systems run by different teams and vendors, so executives get five partial reports and no single answer to *"Is the program working?"*

This project turns those five feeds into one validated report where **every number traces to a source field and a written rule**, and anything the data cannot support shows "—" with the reason. All data here is synthetic.

```mermaid
flowchart LR
  subgraph Sources["5 source systems"]
    E[Eligibility] --- C[Card processor] --- D[Card service desk] --- R[Rewards] --- K[Contact center]
  end
  Sources --> P["Pipeline<br/>parse · tokenize · audit · map · compute"]
  P --> J[("report.json<br/>the contract")]
  J --> W["Scorecard<br/>executive + detail views"]
```

## Build · Ship · Run

The project is organized the way the work is: build it, ship it, run it.

| | What it covers | Read |
|---|---|---|
| **Build** | Local development. Code, configuration and data kept apart; a five-stage pipeline; a JSON contract between pipeline and front end; tests. | [docs/build.md](docs/build.md) |
| **Ship** | CI/CD. Every push is tested; every merge to `main` builds two containers and deploys them to Google Cloud with no stored keys. | [docs/ship.md](docs/ship.md) |
| **Run** | Operating it in the cloud. Infrastructure as code, least-privilege identities, access control, observing a run. | [docs/run.md](docs/run.md) |

The business logic (KPI definitions, the mapping from source fields to metrics) is in [docs/metrics.md](docs/metrics.md).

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
.github/workflows/   ci.yml, cd.yml
scripts/             one-time GCP bootstrap (the imperative twin of infra/)
docs/                build.md · ship.md · run.md · metrics.md
```

## Status

| | |
|---|---|
| Build | Hello World complete: 5 source systems, 1 week, Use domain fully computed, 5 domains laid out |
| Ship | CI and CD green; deploys to Cloud Run on every merge |
| Run | Running in GCP; Terraform written, applied by bootstrap script |
| Next | Business logic: the full KPI set and mapping for all six domains |
