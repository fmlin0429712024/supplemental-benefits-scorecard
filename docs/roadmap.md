# Build Roadmap

## Phase 1: Local
1. Synthetic data generator for the five domains + manifest
2. Storage adapter (local folder first)
3. Pipeline stages: ingest → tokenize → audit → compute → validate
4. Metric policy with a first handful of metrics, then expand
5. Report JSON contract + tests
6. Worker CLI that runs the whole thing
7. Next.js app rendering the executive view, then operational views

## Phase 2: Cloud
8. Dockerfiles for backend and frontend
9. GCS storage adapter
10. Deploy config YAML per environment
11. GitHub Actions workflow with Workload Identity Federation
12. Deploy to dev, then prod with approval; IAP sign-in

## Done means
- `make run` locally produces a valid report and the web app shows it
- A merge to main deploys both containers with no manual steps
- The test suite gates every deploy
