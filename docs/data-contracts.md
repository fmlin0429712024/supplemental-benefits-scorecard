# Data contracts

The scorecard's logic is simple. What goes wrong in practice is the **data the source systems send**:
a state left out, a week half-delivered, a file sent twice. A data contract makes each source's
promises explicit, and the pipeline checks them on every delivery.

## One contract per source

Each source's contract lives with its schema in `pipeline/sources/<system>.yaml`, written as plain-language promises:

| Source | Promise | If broken |
|---|---|---|
| Eligibility | covers every state the program operates in (AZ, CA, FL, IL, TX) | run blocked |
| Card processor | card accounts are sent for members in every state | run blocked |
| Rewards | rewards are sent for members in every state | run blocked |
| Rewards | each reward is sent once (no re-sent file under new IDs) | run blocked |
| Card processor | purchases run to the end of the latest week | run blocked |
| Rewards | rewards run to the end of the latest week | run blocked |
| Contact center | calls are sent for members in every state | run blocked |
| Contact center | each call is sent once (a call id never appears twice) | run blocked |
| Contact center | calls run to the end of the latest week | run blocked |
| Contact center | every call has an agreed reason and an outcome of resolved or transferred | run blocked |

A broken promise blocks the run with a message a business reader understands:

> Card processor: no card accounts for IL, TX (expected 5 states, received 3)

This is the "we cover 11 states, why did only 7 arrive?" problem, caught at the door instead of discovered on the report.

## Three layers, one contract

| Layer | Where | Data | Status |
|---|---|---|---|
| 1 · Shift-left | CI, on every PR | a planted bad delivery (`missing-states`) must be **blocked** | ✅ v0.7 |
| 2 · QA stage | live dev, before sign-off | the delivery behind the live report must **meet every contract** (scenario Q7) | ✅ v0.7 |
| 3 · Operations | production, every real delivery | each arrival checked; a broken promise becomes an issue for the source owner | ✅ v0.8 |

Code is tested once; data arrives new every week. That is why layer 3, the operations layer, matters most for data.

## Who owns what

- **The source owner** owns the promise and fixes a broken one.
- **The business** confirms the promises. The FDE drafts them from what the source really sends; the business corrects them, rather than writing them from a blank page.
- **The pipeline** checks every delivery against them, and never guesses.

## Adding a promise
Add a line to the source's `contract:` list (promise text + check kind). New check kinds live in `pipeline/src/scorecard/stages/contracts.py`.

## Layer 3 · Operations — the loop nobody has to run

`.github/workflows/ops.yml` simulates the four source systems: once a day it drops a delivery into **prod**.
On Mondays the card vendor "forgets" two states (a planted fault). You can also send one by hand: Actions → *Ops · data deliveries* → *Run workflow*.

```
delivery lands ─► gate ─► pipeline ─► contracts checked
                                         ├─ all kept  → report updated; any open from-data issue closes itself ("fixed by …")
                                         └─ broken    → delivery blocked, live report keeps last good data
                                                        → issue opened, assigned to the source OWNER, with the evidence
                                                        → still broken on the next delivery → label `escalated`, business contact notified
```

| Who | Does | When |
|---|---|---|
| The system | detects, blocks, opens the issue, notifies, closes when fixed | every delivery |
| Source owner | re-sends a good delivery | when assigned |
| Business contact (PM) | coordinates; this is when a meeting is worth having | only on escalation |
| FDE | keeps the contracts and owners correct | when sources change |

No triage step: contract checks are deterministic rules, so they don't raise false alarms. (AI-judged findings, like UAT judge checks, do get triaged by a human.)

Owners live in each contract: `owner` (fixes it) and `business_contact` (escalation), as GitHub users.
Code: `ops/data_incidents.py` turns one delivery's contract results into issue actions and prints a source-health table into the run summary.
