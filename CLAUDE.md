# Notes for AI assistants working on this repo

**This is a showcase, not a production system.** Optimise for: simple, demo-able, easy to explain, easy for the next AI to pick up.
- Prefer the textbook, mainstream approach, kept small. Don't add production-grade machinery unless it makes the story clearer.
- Fewer switches is better. Every manual trigger is listed in `docs/switches.md`; keep it current.
- One issue = one PR; the human merges and signs off prod. AI never merges or deploys.
- Synthetic data only. No real company names, schemas or metric definitions.

Map: `pipeline/` (data + business logic) · `web/` (sign-in, RBAC, UI) · `infra/` (Terraform) · `intake/` (business notes → drafted issues) · `qa/` (UAT scenarios, planted faults) · `ops/` (delivery checks → issues) · `docs/` (start at `pipeline.md`).

**Workflows vs skills.** `.github/workflows/` = deterministic orchestration (when, in what order). `.claude/skills/` = LLM judgment (how), each with a clear input → output. Scripts are plumbing only; no prompt text in workflows or scripts.

**Step back at every milestone.** When a milestone closes, propose one structural improvement unprompted: "if an expert rewrote this repo, what would they change first?"
