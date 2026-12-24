# Testing strategy

**Shift left:** every check is code, runs automatically, and runs as early as it can.
A human checks only what a machine cannot judge.

| Layer | Question it answers | Where | When | Classic name |
|---|---|---|---|---|
| Unit + integration | Is the code right? | `pipeline/tests/` (15 tests), local files | Every PR and push — `ci.yml` | Unit / integration test |
| End-to-end (offline) | Does the whole line run? synth → gate → pipeline → report | `ci.yml` e2e step | Every PR and push | System test |
| Security (web) | Can only the right people see the right states? | `scripts/web-auth-test.sh` | Every PR — `ci.yml` web job | Security / access test |
| UAT (AI personas) | Is it right for the business user? | `qa/` · [qa.md](qa.md) | On demand — `uat.yml` | User acceptance test |
| Smoke (post-deploy) | Does the *live* system work? | `scripts/smoke-test.sh` | Last step of every dev deploy — `cd.yml` | Deployment verification |
| Acceptance | Is it what the business needs? Are the numbers right? | People, against the live site | Each release | UAT |

## How to read a failure
- **CI red** → the code is wrong. Nothing merges, nothing deploys.
- **CD red at smoke** → the code passed, but the cloud wiring broke (Eventarc, IAM, gate, job). Fix before the next release.

## The smoke test
Uses its own delivery name (`smoke-<timestamp>`), so real weeks are never touched.
1. Land 2 of 3 sources → assert: no `_CLAIMED`, no new run.
2. Land the 3rd → assert: `manifest.yaml` + `_CLAIMED`, a report in `presentation/<set>/`, **exactly one** new run.

Run it by hand: `scripts/smoke-test.sh dev us-central1 <bucket>`

## Rules
- A bug found by hand gets a test before the fix (TDD on bugs).
- Test names are the test plan: `test_partial_markers_wait_last_one_runs` says what it proves.
