# Contributing

How this repository changes. Read before opening an issue or a PR.

GitHub-native, GitOps. Every change — code, config, or cloud — goes through the same path.

## The objects

| Object | Is | Owned by |
|---|---|---|
| **Issue** | one unit of work: what + why + done-when | anyone opens; lead prioritizes |
| **Milestone** | a release: the issues that ship together (`v0.2`) | lead |
| **Project** | the board: Todo → In progress → Done | lead |
| **Branch** | where one issue is built | developer |
| **PR** | the proposed change, linked to its issue | developer opens; reviewer approves |
| **Release / tag** | a shipped milestone (`v0.2`), auto-listed PRs | lead |

Enterprise equivalents: Issue/Project/Milestone ≈ Jira · docs ≈ Confluence · repo ≈ Bitbucket.

## Roles

| Role | Does | Needs |
|---|---|---|
| Admin | branch rules, repo variables, access | admin |
| Lead | milestones, board, priorities, releases | write / maintain |
| Developer | branch → code → PR | write |
| Reviewer | review, request changes, approve, merge | write |
| Platform owner | reviews `infra/`, `deploy/`, workflows | via CODEOWNERS |

## The path of one change

```mermaid
flowchart LR
  I["Issue #n"] --> B["branch<br/>feat/n-short-name"] --> P["PR<br/>Closes #n"]
  P --> CI{"CI green?"}
  CI -- no --> B
  CI -- yes --> R{"Review"}
  R -- changes --> B
  R -- approve --> M["Squash merge"]
  M --> X["issue closed · branch deleted"] --> CD["CD → dev"]
  CD --> T["tag release when milestone is done"]
```

## Rules on `main`

- No direct push. PR only — admins included.
- CI must pass. Branch must be up to date.
- ≥ 1 approval in a team; new commits dismiss stale approvals.
  *This repo has one human owner, and GitHub forbids approving your own PR, so required approvals = 0.
  The gates that bind are CI (`pipeline`, `web`, `images`) and resolved conversations.*
- Changes under `infra/`, `deploy/`, `.github/` need the platform owner (CODEOWNERS).
- All review conversations resolved.
- Squash merge only: one commit per PR on `main`.

## Conventions

| Thing | Convention | Example |
|---|---|---|
| Branch | `type/issue-short-name` | `feat/12-ready-gate` |
| Types | `feat` `fix` `docs` `infra` `chore` | |
| PR title | `type: what changed (#issue)` | `feat: run pipeline when all sources arrive (#12)` |
| PR body | why · what · how tested · `Closes #n` | |
| PR size | one issue, reviewable in ~15 min | |
| Version | `vMAJOR.MINOR.PATCH` per milestone | `v0.2.0` |

## Reviewer checklist

- Does it do what the issue says — and nothing else?
- Is it tested? Does CI prove it?
- Contract, schema or policy changed? Is that intended and versioned?
- Infra changed? Read the **Infra** check's plan in the PR: every add/change/destroy expected?
- Secrets, member data, or broader access introduced?
- Docs updated where behaviour changed?

## After merge — automatic

| Changed | Runs | Result |
|---|---|---|
| any | CI on `main` | green build of record |
| app code | CD | new images live on dev |
| `infra/` | Infra | `terraform apply` of the plan you reviewed |

PR closes → issue closes (`Closes #n`) → branch deleted → board card moves to Done.
