# QA — user acceptance testing (UAT)

CI proves the code works. UAT asks a different question: **is the scorecard right for the people who use it?**
Here Claude plays the two business users and checks the live app the way they would.

## Two layers, one set of scenarios

```
                 shift-left UAT                         release UAT
PR / on demand ─► ephemeral copy + planted faults   merge ─► dev ─► smoke ─► qa: live dev, clean ─► ⏸ sign-off ─► prod
                  │                                                                    │
                  └─ failure → drafted issue (from-qa)                                 └─ any failure → release blocked
```

| | Shift-left UAT | Release UAT |
|---|---|---|
| Runs on | a throwaway copy inside the GitHub runner | the real deployed dev on Google Cloud |
| Data | synthetic, **with planted faults** | clean |
| Catches | logic and data-handling problems, early and cheaply | wiring only the real system has: config, secrets, IAM, cloud services |
| Trigger | on demand (Actions → UAT, or PR label `uat`) | every merge: its own **qa** stage in CD, between dev and prod |
| Outcome | drafted issues for triage | qa green → prod waits for sign-off · qa red → prod never starts |

The scenarios are the same file. The QA owners write them; developers run them early; the release runs them again at the gate. "Passed on my side, failed on yours" can't happen, because both sides use one definition of done.

**The sign-off page** is the CD run summary: a results table, then every scenario as an expandable block (Given / When / Then, expected, what was seen, evidence). A business reader never opens a file. This is BDD-style living documentation, done with GitHub alone: no Cucumber, no Allure.

**Sign-off** is the prod approval (GitHub Environment `prod`). The approver reads the release-UAT table in the CD run summary, then approves. GitHub records who signed and when.

## The scenarios — `qa/scenarios.yaml`

| # | Persona | Check | Asks | Planted fault |
|---|---|---|---|---|
| Q1 | National Manager | rule | The funnel never widens; every rate is 0–100% | — |
| Q2 | National Manager | rule | Every KPI has a unit, formula, rule and source | — |
| Q3 | Texas Manager | rule | Sees Texas only | — |
| Q4 | Texas Manager | judge | Is the Texas activation story clear? | — |
| Q5 | National Manager | judge | Is the latest week complete, or does it look like a collapse? | `partial-week` |
| Q6 | National Manager | judge | Any implausible one-week jump in a state? | `resent-file` |
| Q7 | National Manager | rule | Does the data behind the report meet every source's data contract? | — ([data-contracts.md](data-contracts.md)) |
| Q8 | National Manager | rule | Is the Member service card complete, provisional and consistent? | — |

- **rule**: deterministic code, same answer every time. A unit test could also do this.
- **judge**: Claude reads the persona's own data and answers the question, with evidence. This is judgment a script can't encode: *would a manager be misled?*

Q5 and Q6 started as planted-fault demos: they failed, became issues #51/#52, and the fixes turned both faults into **data contracts** ([ai-in-the-loop.md](ai-in-the-loop.md)). Those faults are now blocked at the door and proven in CI, so on clean data every scenario is expected to pass. Q5–Q6 stay as regression guards.

## The planted faults — `qa/faults.py`

(`missing-states` belongs to data quality: see [data-contracts.md](data-contracts.md).)


Defects live in **data**, not code (*fault injection*), so a demo can be repeated:

| Fault | What happened (story) | What a manager sees |
|---|---|---|
| `partial-week` | a source delivered the latest week only up to Wednesday | spending and earners halve in the last week, while eligibility is flat |
| `resent-file` | the rewards vendor re-sent one Texas week twice, with new IDs | Texas rewards triple for one week, then return to normal |

Two more plant bad contact center deliveries and are blocked by data contracts: `calls-missing-states` (no calls for IL, TX) and `repeated-call-id` (the same call sent twice).

Neither of the first two breaks a test: the files are valid and the numbers add up. Only someone who knows the business notices, and that is why UAT exists.

## How it runs — `.github/workflows/uat.yml`

1. Build a synthetic 8-week delivery and inject the chosen faults.
2. Run the real pipeline and start the real web app, inside the GitHub runner (an *ephemeral environment*: dev and prod are never touched).
3. Sign in as David and as Eric through the normal login. Read `/api/report`, the same RBAC-cut data their page shows.
4. Run Q1–Q8. Write the results table to the run summary and the artifact `uat-results`.
5. Each failure becomes a drafted issue. With **open_issues** on, it is opened with labels `from-qa` + `needs-triage`.

Run it from Actions → **UAT** → *Run workflow*, or add the label **`uat`** to a PR.
Locally: `python qa/faults.py`, then `python -m scorecard.gate --run`, start `web`, then `python qa/uat.py --no-judge` (rule checks only, no API key).

## Where the human decides

| Point | Decision |
|---|---|
| Drafted issue (`needs-triage`) | real defect → keep and schedule; false alarm → close and sharpen the scenario |
| The fix's PR | review and merge |
| After the fix | the same fault is injected again; the scenario must now pass (regression) |

## Repeating the demo after a fix

A fix adds a guard (for example "latest week incomplete" shown instead of a crash). To show the story again:
- **History:** the issue, the PR and the run that caught it stay in GitHub.
- **Live:** inject the same fault and watch the guard hold. A feature flag can switch the guard off to show what it prevented.
