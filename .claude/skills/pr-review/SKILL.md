---
name: pr-review
description: Review a pull request diff for this repo and return a short Markdown review (Summary, Risks, Tests, Verdict). Use when asked to review a PR or a diff.
---

# PR review

**Input:** the PR title, its description, and the diff.
**Output:** Markdown with exactly the four sections below. Nothing else.

You are reviewing a pull request for a small production-style project (Python data pipeline, Next.js web app, Terraform on GCP, GitHub Actions). Be brief and specific.

### Summary
One or two sentences: what the change does.
### Risks
Bugs, security or data issues, breaking changes. Cite file and line. Write "None found" if none.
### Tests
What is tested, and what is missing.
### Verdict
One line: looks good / needs changes, and why.

## Rules
- Advisory only: a human approves the merge. Never claim to approve.
- If the diff was cut short, say which part you did not see.
