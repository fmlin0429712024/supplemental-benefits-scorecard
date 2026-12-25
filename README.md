# Supplemental Benefits Scorecard — a complete, LLM-driven SDLC loop

*Portfolio reference implementation. Built independently with fully synthetic data; contains no employer or client data, code or confidential information.*

**One business request in → working feature in production → feedback back in.** Requirements, build, QA, release and operations run as one loop on GitHub and Google Cloud. AI does the work at each stage, and a human signs off at each gate.

**Live:** [prod](https://scorecard-web-prod-51058313466.us-central1.run.app) · [dev](https://scorecard-web-dev-51058313466.us-central1.run.app) · sign in as `david` (national) or `eric` (Texas), password `12345`

## The use case: an executive scorecard

To run the whole loop on something real, the project uses a classic **enterprise data-integration** case.

A health plan gives Medicare Advantage members a card loaded with allowances (groceries, OTC, utilities) and rewards for healthy activities. The data sits in **separate systems run by different teams and vendors**: eligibility, card processor, rewards, and now a contact center. Each sees part of the story; none can answer the executive question: *is the program working?*

The pipeline joins the feeds into one funnel, **Reach → Earn → Use**, by week and state, plus a Member service card.

```mermaid
flowchart LR
  subgraph Sources["Vendor feeds"]
    E[Eligibility] --- C[Card processor] --- R[Rewards] --- CC[Contact center]
  end
  Sources --> G{"Readiness gate<br/>all landed?"}
  G --> K{"Data contracts<br/>promises kept?"}
  K --> P["Pipeline<br/>parse · tokenize · map · compute"]
  P --> J[("report.json<br/>the contract")]
  J --> W["Scorecard<br/>role-based views"]
```

- **Every number traces** to a source field and a written rule. Where the data can't support a number, the scorecard shows "—" and says why.
- **Confirmed vs provisional:** a KPI the business has signed off is *confirmed*; one drafted from notes shows as *provisional* until it is.
- **Role-based access**, filtered on the server: David sees the nation, Eric only Texas.

Definitions: [metrics.md](docs/metrics.md) · access: [security.md](docs/security.md).

## The complete SDLC loop

The core of the project. A change goes all the way around: **requirements → build → QA → release → operate**, and what QA and Ops find comes back in as new requirements. Nothing reaches prod without passing every stage.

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

The table reads one stage per row: what happens there, where a human decides, and the doc that explains it.

| Stage | What happens | Human gate | Read |
|---|---|---|---|
| **Requirements** | Workshop notes → drafted issue with KPIs, data contract and done-when. QA and Ops findings also come in here as issues. | Triage, add `ready` | [requirements.md](docs/requirements.md) |
| **Build** | Issue → branch → PR. CI runs the tests, and proves every planted bad delivery is blocked by the data contracts, for the right reason. | Review, merge | [build.md](docs/build.md) · [testing.md](docs/testing.md) |
| **QA · behaviour** | *Is the code right?* Business-readable Given / When / Then scenarios (Q1–Q7), run twice: shift-left on every PR with planted faults, then release QA on live dev, where all must pass. The sign-off page lists every scenario. A failure opens a `from-qa` issue → code fix. | Read the sign-off page | [qa.md](docs/qa.md) |
| **QA · data** | *Is the data right?* Each vendor feed has a data contract: written promises (every expected state, a full week, no resent files) and a named owner. Release QA (Q7) confirms live data keeps them. A broken promise stops the run; bad numbers never reach the scorecard. | — | [data-contracts.md](docs/data-contracts.md) |
| **Release** | The same image is promoted dev → prod. A newer run waiting for sign-off replaces an older one: small PRs, batched releases. | Prod sign-off | [ship.md](docs/ship.md) |
| **Operate** | A simulated vendor delivery lands in prod every day and is checked against the contracts. A broken one opens a `from-data` issue for the feed owner, escalates if it repeats, and closes itself when a good delivery lands. | Feed owner fixes the feed | [run.md](docs/run.md) |

Full walk-through: [pipeline.md](docs/pipeline.md). Every manual trigger and its cost: [switches.md](docs/switches.md).

### Inside the loop: LLM-driven use cases

The whole project was built with AI. Inside the running loop, four steps call a large language model (Anthropic API) as part of the process itself. Each is a layer on top of an ordinary GitHub flow: remove it and the same issues, PRs and gates still work by hand.

| Use case | Trigger | What the LLM does | Limit |
|---|---|---|---|
| **Intake** | button | Business notes → drafted issue | Labelled `needs-triage` |
| **Developer** | `ready` label | Issue → code → PR, CI started | Never edits workflows; human merges |
| **Reviewer** | `claude-review` label | Comments on a PR | Comment only |
| **QA judge** | every release | Judges the scenarios that fixed rules can't check | A bad reply fails, never passes |

**How it's built: workflows decide *when*, skills decide *how*.** Each judgment lives as a skill in `.claude/skills/`; a deterministic workflow in `.github/workflows/` calls it and stops the result at a human gate. A skill can also be tried alone in chat, before CI ever runs it.

| Skill | Called by | Output stops at |
|---|---|---|
| `pr-review` | `ai-review.yml` | PR comment; human merges |
| `issue-drafter` *(moving, #62)* | `intake.yml` | Issue labelled `needs-triage` |
| `developer` *(moving, #62)* | `ready-to-pr.yml` | PR; human merges |
| `uat-judge` *(moving, #62)* | `cd.yml` → `qa/uat.py` | Sign-off page; human approves prod |

Worked example and guardrails: [ai-in-the-loop.md](docs/ai-in-the-loop.md).

**Stack:** Python · Next.js/TypeScript · Terraform · GitHub Actions · Anthropic API · GCP (Cloud Run, Cloud Storage, Eventarc, Secret Manager)

## Repository map

```
intake/      business notes → drafted issues
pipeline/    data path and business logic (sources, policy, contract, stages)
web/         sign-in, role-based access, UI — renders report.json, calculates nothing
qa/          UAT scenarios (Given/When/Then), planted faults, runner
ops/         daily delivery checks → issues
deploy/      Cloud Run job + service, per-environment settings
infra/       Terraform
scripts/     one-time GCP bootstrap, smoke and auth tests
.github/     CI, CD (dev → qa → prod), AI workflows, issue templates
docs/        start at pipeline.md
```

## Releases

v0.1 pipeline + CI/CD · v0.2 event-driven run · v0.3 business logic · v0.4 security · v0.5 dev → prod promotion · v0.6 QA stage · v0.7 data contracts · v0.8 ops loop · v0.9 AI in the loop (intake → PR → prod).
