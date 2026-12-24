# AI in the loop — two roles

AI works in this repository in two roles. The difference is what it is allowed to touch.

| | **AI as reviewer** | **AI as developer** |
|---|---|---|
| Workflow | `ai-review.yml` | `ready-to-pr.yml` |
| Triggered by | label `claude-review` on a PR | label `ready` on an issue |
| Does | reads the diff, posts one comment: Summary · Risks · Tests · Verdict | reads the issue, edits code, adds a test, runs the tests; the workflow opens a PR (`Closes #n`) |
| Writes code | no | yes, on its own branch only |
| Model | Haiku (cheap, enough to read) | Sonnet (writes code reliably) |
| Can merge or deploy | no | no |
| Human gate | the reviewer decides what to act on | merge the PR; sign off prod |

The rule both follow: **AI does the work, a human approves.** Neither role can merge, deploy or skip a check.

## Role 1 — AI as reviewer

A second pair of eyes on demand, so normal PRs cost nothing. Its advice is advisory and never blocks a merge.

**Lesson from its first run:** it flagged a model name as invalid. That was a false alarm: its knowledge was older than the model. An AI reviewer can be confidently wrong, and the human still judges.

## Role 2 — AI as developer: from finding to fix

```
QA / Ops finding ─► drafted issue ─► 👤 label `ready` ─► Claude writes the fix ─► PR + CI ─► 👤 merge ─► dev ─► QA ─► 👤 prod sign-off
```

The issue is the business layer: what is wrong, and why it matters. The PR is the technical layer: how it is fixed. The `ready` label is the hand-over between them.

### Worked example (Dec 24, 2026)

| Step | What happened |
|---|---|
| QA finds | Shift-left UAT with planted faults: **Q5** (latest week half-loaded) and **Q6** (Texas rewards tripled) fail. Two issues are drafted: #51, #52. |
| Human confirms | The lead reads both and adds `ready`. |
| AI implements | Claude writes both fixes on `auto/issue-51` and `auto/issue-52`, with tests. |
| Gotcha | Opening the PR was refused: by default GitHub does not let Actions create PRs. Fixed once in Settings → Actions → *Allow GitHub Actions to create and approve pull requests*. |
| Human reviews | **#53 (Q5)** adds a contract promise, "purchases run to the end of the latest week", and is accepted. **#54 (Q6)**: Claude had silently de-duplicated the rewards. It worked, but it broke our rule that data problems belong to the source. The lead changed it to a contract promise, "each reward is sent once", so a re-sent file is blocked and reported to the source. Review also removed build files the AI had committed by mistake. |
| Batched release | Both merged. Each passed dev and QA, the newer CD run replaced the older one waiting at prod, and **one sign-off shipped both**. |

What the example shows:
- **AI writes code that runs. Whether it is the right fix is the human's call.** The Q6 correction is the review gate doing its job.
- **Small PRs, batched releases:** one issue = one PR; prod sign-off covers everything merged since the last release.
- **AI may change code, not the rules it runs under.** The developer role never edits `.github/` (workflows); if a fix needs a workflow change, a human makes it. GitHub enforces this too: the workflow token can't push workflow files.
- **Only collaborators can add labels**, so strangers can't make the agent run. The issue title reaches the shell as data, never as code.

## Cost
Reviews and fixes use the repository secret `ANTHROPIC_API_KEY` (never a variable). Review costs cents; a fix costs more, since it uses a stronger model and reads and writes files. Both run only when a human adds the label.
