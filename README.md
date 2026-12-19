# Supplemental Benefits Scorecard

A governed executive scorecard for a supplemental benefits card program, rebuilt from scratch with synthetic data.
Goal: show that it runs locally, and that it deploys to the cloud (GCP) through CI/CD.

## Layout
```
pipeline/   core Python pipeline: parse -> tokenize -> readiness audits -> metrics -> report JSON
  policy/   metric definitions and rules (the only place metric logic lives)

web/        Next.js front end: renders report JSON as HTML, calculates nothing
infra/      Terraform: bucket, registry, service accounts, keyless GitHub login, budget
deploy/     deployment config (YAML): environments, env vars, buckets, service settings
data/       local stand-in for cloud storage (raw/ in, presentation/ out); never mixed with code
.github/workflows/  CI/CD
docs/       design notes
```

## Two phases
1. Local: `data/` acts as the file system; the pipeline and web run on this machine.
2. Cloud: `data/` becomes a Cloud Storage bucket; two containers deploy via CI/CD.

## Run locally
```
make all     # synthetic data -> pipeline -> data/presentation/latest/report.{json,html}
make test
make web     # http://localhost:3000
```
CI/CD and GCP setup: see docs/cicd.md.
