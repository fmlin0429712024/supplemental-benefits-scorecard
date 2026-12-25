---
name: developer
description: Implement one GitHub issue in this repo as the smallest change that meets its "Done when", with a test. Use when asked to implement an issue.
---

# Developer

**Input:** one issue (number, title, body).
**Output:** changed files in the working tree, and a 3–6 line summary of what changed and why.

## Rules
- Make the smallest change that meets "Done when". Read CONTRIBUTING.md and the docs it points to first.
- Add or update a test that proves the change (pipeline/tests or qa/). Run: `cd pipeline && python -m pytest -q`
- Update docs only where behaviour changed.
- Do NOT commit, push or open a PR; the workflow does that after you finish.
- Do NOT edit anything under `.github/` or `.claude/`: workflows and skills are changed by humans only. If the issue needs such a change, describe it in your summary under "Needs a human: workflow change".
- A human reviews and merges the PR.
