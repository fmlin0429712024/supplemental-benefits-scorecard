# Supplemental Benefits Scorecard — an AI-driven SDLC, end to end

*Portfolio reference implementation. Built independently with fully synthetic data; contains no employer or client data, code or confidential information.*

**One business request in → working feature in production → feedback back in.** Requirements, build, QA, release and operations run as one loop on GitHub and Google Cloud. AI does the work at each stage, and a human signs off at each gate.

**Live:** [prod](https://scorecard-web-prod-51058313466.us-central1.run.app) · [dev](https://scorecard-web-dev-51058313466.us-central1.run.app) · sign in as `david` (national) or `eric` (Texas), password `12345`

## The loop

```mermaid
flowchart LR
  B["Business notes"] -->|AI drafts| I["Issue"]
  I -->|"human: ready"| D["AI builds PR"]
  D --> CI["CI<br/>tests · data contracts"]
  CI -->|"human: merge"| DEV["Dev + release QA<br/>(UAT scenarios)"]
  DEV -->|"human: sign-off"| PROD["Prod"]
  PROD --> OPS["Ops<br/>daily delivery checks"]
  OPS -->|"from-data issue"| I
  DEV -->|"from-qa issue"| I
```

| Stage | What happens | Human gate | Read |
|---|---|---|---|
| **Requirements** | Workshop notes → drafted issue with KPIs, data contract and done-when | Triage, add `ready` | [requirements.md](docs/requirements.md) |
| **Build** | Issue → branch → PR; CI runs tests and blocks every planted bad delivery | Review, merge | [build.md](docs/build.md) · [testing.md](docs/testing.md) |
| **QA** | Same Given/When/Then scenarios run twice: shift-left on the PR, release QA on live dev | — (must all pass) | [qa.md](docs/qa.md) |
| **Release** | Same image promoted dev → prod; newer runs replace older ones (small PRs, batched releases) | Prod sign-off | [ship.md](docs/ship.md) |
| **Operate** | Simulated daily vendor delivery; broken data contract opens an issue, escalates, auto-closes | Owner fixes | [data-contracts.md](docs/data-contracts.md) · [run.md](docs/run.md) |

Full walk-through: [pipeline.md](docs/pipeline.md). Every manual trigger and its cost: [switches.md](docs/switches.md).

## AI-driven SDLC

AI is a layer on top of an ordinary GitHub flow. Remove it and the same issues, PRs and gates still work by hand.

| Use | Trigger | What AI does | Limit |
|---|---|---|---|
| Intake | button | Business notes → drafted issue | Labelled `needs-triage` |
| Developer | `ready` label | Issue → code → PR, CI started | Never edits workflows; human merges |
| Reviewer | `claude-review` label | Comments on a PR | Comment only |
| QA judge | every release | Judges scenarios rules can't check | A bad reply fails, never passes |

Worked example and guardrails: [ai-in-the-loop.md](docs/ai-in-the-loop.md).

## The case: an executive scorecard

A Medicare Advantage supplemental-benefits card (groceries, OTC, rewards) whose data sits in separate vendor systems. The pipeline joins them into one funnel, **Reach → Earn → Use**, by week and state. Every number traces to a source field and a written rule; where the data can't support a number, the scorecard shows "—" and says why. Role-based access: David sees the nation, Eric only Texas.

Definitions: [metrics.md](docs/metrics.md) · access: [security.md](docs/security.md).

## Quick start

```bash
make all     # synthetic data → pipeline → data/presentation/latest/report.{json,html}
make test    # pipeline tests
make web     # scorecard at http://localhost:3000
```

**Stack:** Python · Next.js/TypeScript · Terraform · GitHub Actions · Anthropic API · GCP (Cloud Run, Cloud Storage, Eventarc, Secret Manager)

## Repository map

```
intake/      business notes → drafted issues
pipeline/    data path and business logic (sources, policy, contract, stages)
web/         sign-in, role-based access, UI — renders report.json, calculates nothing
qa/          UAT scenarios (Given/When/Then), planted faults, runner
ops/         daily delivery checks → issues
infra/       Terraform
.github/     CI, CD (dev → qa → prod), AI workflows, issue templates
docs/        start at pipeline.md
```

## Releases

v0.1 pipeline + CI/CD · v0.2 event-driven run · v0.3 business logic · v0.4 security · v0.5 dev → prod promotion · v0.6 QA stage · v0.7 data contracts · v0.8 ops loop · v0.9 AI in the loop (intake → PR → prod).
