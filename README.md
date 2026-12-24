# Supplemental Benefits Scorecard — an AI-driven SDLC, end to end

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
| **Requirements** | Workshop notes → drafted issue with KPIs, data contract and done-when | Triage, add `ready` | [requirements.md](docs/requirements.md) |
| **Build** | Issue → branch → PR; CI runs tests and the data contracts | Review, merge | [build.md](docs/build.md) · [testing.md](docs/testing.md) |
| **QA** | Behaviour scenarios + data guardrails (below) | — (must all pass) | [qa.md](docs/qa.md) |
| **Release** | Same image promoted dev → prod; newer runs replace older ones (small PRs, batched releases) | Prod sign-off | [ship.md](docs/ship.md) |
| **Operate** | Simulated daily vendor delivery checked against the contracts | Feed owner fixes | [run.md](docs/run.md) |

Full walk-through: [pipeline.md](docs/pipeline.md). Every manual trigger and its cost: [switches.md](docs/switches.md).

### Inside the loop: two kinds of quality

QA and Ops guard two different things, and a failure goes to a different person.

**1 · Behaviour QA: is the code right?**
- Business-readable **Given / When / Then** scenarios (Q1–Q7) in one file.
- Run twice: **shift-left** on every PR (throwaway stack, planted faults), then **release QA** on live dev (clean data, all must pass).
- The sign-off page is the CD run summary, one expandable row per scenario.
- A failure opens a `from-qa` issue → a **code fix**.

**2 · Data guardrails: is the data right?**
- Each vendor feed carries a **data contract**: written promises (every expected state, a full week, no resent files) and a named owner.
- Checked in three places:
  - **CI** proves each planted bad delivery is blocked, for the right reason;
  - **release QA** (Q7) confirms live data keeps every promise;
  - **Ops** checks every daily delivery in prod.
- A broken promise opens a `from-data` issue for the **feed owner**, escalates if it repeats, and closes itself when a good delivery lands. The scorecard never shows the bad numbers.

Read: [qa.md](docs/qa.md) · [data-contracts.md](docs/data-contracts.md).

### Inside the loop: AI-driven SDLC use cases

Where AI does the work in the loop above, and the limit on each.

AI is a layer on top of an ordinary GitHub flow. Remove it and the same issues, PRs and gates still work by hand.

| Use case | Trigger | What AI does | Limit |
|---|---|---|---|
| **Intake** | button | Business notes → drafted issue | Labelled `needs-triage` |
| **Developer** | `ready` label | Issue → code → PR, CI started | Never edits workflows; human merges |
| **Reviewer** | `claude-review` label | Comments on a PR | Comment only |
| **QA judge** | every release | Judges the scenarios that fixed rules can't check | A bad reply fails, never passes |

Worked example and guardrails: [ai-in-the-loop.md](docs/ai-in-the-loop.md).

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
