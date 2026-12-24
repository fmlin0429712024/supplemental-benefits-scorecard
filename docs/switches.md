# Switches — every manual trigger in one place

Everything below is optional. With none of them used, the project still builds, tests, deploys and checks itself.

| Want to… | Do this | Where | Costs |
|---|---|---|---|
| Get an AI code review on a PR | add label **`claude-review`** to the PR | PR → Labels | a few cents (Haiku) |
| Turn workshop notes into a drafted issue | **Actions → Intake · notes → issue → Run workflow** | Actions | cents (Sonnet, one call) |
| Have Claude implement an issue | add label **`ready`** to the issue | Issue → Labels | more (Sonnet); opens a PR you review |
| Run shift-left UAT (business scenarios) on a throwaway copy | **Actions → UAT → Run workflow** (faults: `none`, or e.g. `missing-states`) | Actions | a few cents (judge checks) |
| Run UAT on a PR | add label **`uat`** to the PR | PR → Labels | same |
| Send a delivery to prod now (ops demo) | **Actions → Ops · data deliveries → Run workflow** (`none` or `missing-states`) | Actions | free |
| Ship to prod | **Review deployments → prod → Approve** on the newest CD run | Actions → CD | free |

Automatic, no switch: CI on every PR · CD on every merge (dev → qa → prod waits) · Ops delivery every day at 08:17 Chicago (Mondays planted bad) · Infra plan/apply when `infra/` changes.

Planted faults (for `qa/faults.py`, UAT and Ops): `missing-states` · `partial-week` · `resent-file` · `calls-missing-states` · `repeated-call-id`. All five are blocked by data contracts; CI proves it on every PR.
