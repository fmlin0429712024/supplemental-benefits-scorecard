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

A broken promise blocks the run with a message a business reader understands:

> Card processor: no card accounts for IL, TX (expected 5 states, received 3)

This is the "we cover 11 states, why did only 7 arrive?" problem, caught at the door instead of discovered on the report.

## Three layers, one contract

| Layer | Where | Data | Status |
|---|---|---|---|
| 1 · Shift-left | CI, on every PR | a planted bad delivery (`missing-states`) must be **blocked** | ✅ v0.7 |
| 2 · QA stage | live dev, before sign-off | the delivery behind the live report must **meet every contract** (scenario Q7) | ✅ v0.7 |
| 3 · Operations | production, every real delivery | each arrival checked; a broken promise becomes an issue for the source owner | next |

Code is tested once; data arrives new every week. That is why layer 3, the operations layer, matters most for data. It is the next step.

## Who owns what

- **The source owner** owns the promise and fixes a broken one.
- **The business** confirms the promises. The FDE drafts them from what the source really sends; the business corrects them, rather than writing them from a blank page.
- **The pipeline** checks every delivery against them, and never guesses.

## Adding a promise
Add a line to the source's `contract:` list (promise text + check kind). New check kinds live in `pipeline/src/scorecard/stages/contracts.py`.
