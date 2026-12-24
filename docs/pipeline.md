# Delivery pipeline

**Every change reaches production through automated gates and one human approval. Nothing is deployed by hand; the platform itself is code.**

```mermaid
flowchart LR
  PR["Pull request"] --> CI{"CI<br/>pipeline · web · images<br/>+ Terraform plan"}
  CI -- "optional" --> AI["AI review<br/>(label)"]
  CI --> M["Squash-merge<br/>protected main"]
  M --> INF["Infra apply<br/>Terraform"]
  M --> DEV["dev<br/>build · deploy"]
  DEV --> SM{"Smoke test<br/>live gate, end to end"}
  SM --> QA{"QA<br/>release UAT on live dev"}
  QA --> AP{{"Sign-off"}}
  AP --> PRD["prod<br/>same images"]
```

## Gates — what each one stops

| Stage | Gate | Stops |
|---|---|---|
| PR | **Unit + integration tests** (19) | wrong business logic, broken pipeline stages |
| PR | **End-to-end run** on synthetic data | stages that pass alone but fail together |
| PR | **Security test** against the built app | sign-in bypass, forged sessions, data leaking across roles |
| PR | **Image build** | a container that won't build |
| PR | **Terraform fmt · validate · plan** | unreviewed or destructive infrastructure change |
| PR | **AI review** (optional, advisory) | issues a human reviewer might miss |
| Merge | **Protected `main`**: PR only, checks green, up to date, conversations resolved, squash | unreviewed code, broken main, messy history |
| Deploy | **Smoke test** on live dev | cloud wiring faults: events, identities, the gate |
| QA | **Release UAT**: business scenarios on live dev, all must pass | releasing something the business would reject |
| Release | **Human approval** (GitHub Environment `prod`, audited) | shipping something nobody chose to ship |

## Infrastructure — Terraform, GitOps

| Scope | Provisioned |
|---|---|
| Once | identities (one per job, least privilege) · keyless CI login (OIDC) · image registry · secrets |
| Per environment (dev, prod) | data bucket · pipeline job · readiness gate · event trigger · deadline alert |

Planned on the PR, applied on merge. No console changes.

## CI — every pull request
Tests, end-to-end run, security test, image build, infrastructure plan. All must pass to merge.

## CD — every merge
**Build once, promote.** dev deploys automatically and is smoke-tested; prod receives the *same* images after approval.

## The loop, and where people stand

```
business notes · finding (QA · Ops) ─► drafted issue ─► 👤 label `ready` ─► Claude opens PR ─► CI ─► 👤 merge ─► dev ─► QA ─► 👤 prod sign-off
```

| Gate | Human action | Machine does the rest |
|---|---|---|
| `ready` label | "this finding is real, fix it" | `ready-to-pr.yml`: Claude implements it, opens a PR, starts CI |
| Merge | review the PR | CD deploys dev and runs QA |
| Prod sign-off | read the QA table, approve | the same images go to prod |

**Small PRs, batched releases.** One issue = one PR, so each change is easy to review and easy to revert. Releases are batched: a newer run waiting for prod sign-off replaces an older one, so several merges ship with one approval.

Only people who can label issues (collaborators) can trigger `ready`; strangers can't make the agent run.

## Principles
- **Shift left** — every check is code and runs as early as it can.
- **Everything as code** — application, infrastructure, access rules, delivery.
- **Least privilege** — each identity can do one job; no long-lived keys.
- **Humans decide, machines prove.**

Details: [requirements](requirements.md) · [switches](switches.md) · [AI in the loop](ai-in-the-loop.md) · [testing](testing.md) · [ship](ship.md) · [run](run.md) · [security](security.md)
