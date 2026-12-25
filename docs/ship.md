# Ship

Push → tested. Merge to `main` → two containers live on Google Cloud. No stored keys.

## The flow

```mermaid
flowchart LR
  dev["git push / PR"] --> CI
  subgraph CI["CI — GitHub runner, no cloud"]
    t1["pipeline: tests + e2e run"]
    t2["web: typecheck + build"]
    t3["images: docker build ×2"]
    t1 & t2 --> t3
  end
  CI -- green on main --> CD
  subgraph CD["CD — GitHub → GCP"]
    a["login (keyless)"] --> b["build + push images"] --> c["deploy job + service"] --> d["run pipeline once"] --> e["check ready"]
  end
  CD --> GCP[("Cloud Run<br/>pipeline job · web service")]
```

## CI — `.github/workflows/ci.yml`

| Job | Proves |
|---|---|
| pipeline | tests pass; a full synthetic run produces `report.html` |
| web | TypeScript compiles; Next.js builds |
| images | both Dockerfiles build |

- Runs on every PR and push. Fresh VM each time, destroyed after.
- Needs nothing but GitHub. **CI never touches the cloud.**
- Output = green/red. Keep a file → upload it as an artifact.

## CD — `.github/workflows/cd.yml` → `deploy.yml`

```
CI green ──► dev: build · deploy · smoke ──► qa: release UAT ──► ⏸ sign-off ──► prod: the SAME images
```

| Rule | Why |
|---|---|
| Build once, promote | prod runs the exact bytes dev tested (same SHA tag); no rebuild |
| Machines prove, a human decides | dev is automatic; prod waits in the GitHub Environment `prod` (required reviewer) |
| Audit trail | GitHub records who approved which release, and when |
| Same shape, different names | `scorecard-*-dev` / `scorecard-*-prod` side by side in one project; a real company uses one project per environment |

`deploy.yml` is one reusable workflow, called twice (`env: dev, build: true`, then `env: prod, build: false`).

| Step | Does |
|---|---|
| trigger | CI green on `main` → **dev**, then **prod** after approval |
| login | Workload Identity Federation (below) |
| build + push | dev only: images tagged by commit SHA → Artifact Registry (prod checks they exist) |
| deploy | `deploy/backend.yaml` → Cloud Run **Job**; `deploy/frontend.yaml` → Cloud Run **Service** |
| seed | synthetic `demo` set (8 weeks), safe to repeat |
| run | execute the job, wait, confirm `report.json` exists |
| check | service revision is Ready (passed `/api/health`) |

- Commit SHA tag = every deploy traceable; rollback = redeploy an older tag.
- Skipped automatically until GCP variables exist.

Every dev deploy ends with a live smoke test — see [testing.md](testing.md).

## AI review (optional) — `.github/workflows/ai-review.yml`

| | |
|---|---|
| Turn on | add the label **`claude-review`** to a PR; remove + re-add to run again |
| Does | sends the diff to Claude Haiku, posts one comment: Summary · Risks · Tests · Verdict |
| Never | blocks a merge (advisory, not a required check) · runs on fork PRs (key can't be spent by strangers) |
| Key | `ANTHROPIC_API_KEY` in repo **Secrets** (encrypted, masked in logs) — never in Variables |
| Cost | off by default; a few cents per run |

Convention: an issue that says *"run AI review"* → the developer adds the label when opening the PR.

## Infra — `.github/workflows/infra.yml` (GitOps)

| Event | Does |
|---|---|
| PR touching `infra/` | `fmt` → `init` → `validate` → **plan**, shown in the check summary |
| merge to `main` | **re-plan and apply** |

- Identity: `scorecard-terraform` via the same keyless login; state in a versioned GCS bucket.
- `CODEOWNERS` routes `infra/`, `deploy/`, `.github/` to the platform owner.
- Platform and app change in one repo, one review, one history.
- **Known limitation:** apply runs a fresh plan, not the exact plan reviewed on the PR. They match unless `main` or the cloud changed in between. The strict fix is to save the reviewed plan as an artifact and apply only that file, failing if it is stale. With a single maintainer and no console changes, the gap is accepted and documented.

## Keyless login

```mermaid
sequenceDiagram
  participant GH as GitHub Actions
  participant WIF as GCP Workload Identity
  participant SA as scorecard-deployer
  GH->>GH: mint OIDC token "I am repo X, run Y"
  GH->>WIF: present token
  WIF->>WIF: repo == fmlin…/supplemental-benefits-scorecard?
  WIF->>SA: allow impersonation
  SA-->>GH: short-lived GCP token (~1h)
```

No JSON key file. Nothing to leak, rotate, or revoke.

## The three repo variables

GitHub → Settings → Secrets and variables → Actions → **Variables**

| Variable | Meaning | Secret? |
|---|---|---|
| `GCP_PROJECT_ID` | which project | no — an ID |
| `GCP_WIF_PROVIDER` | where GitHub swaps its token | no — useless without GitHub's signature |
| `GCP_DEPLOY_SA` | who CD acts as | no — only usable via the provider |

Set by repo **admin** only. In a company: platform team creates the GCP side, hands over the values; app team pastes them.

## Deploy config — `deploy/`

| File | Declares |
|---|---|
| `backend.yaml` | Job: image, service account, env (`DATA_ROOT`, `DELIVERY_SET`), secret salt, CPU/memory, timeout |
| `frontend.yaml` | Service: image, service account, `DATA_ROOT`, health probe, scale 0–2 |
| `dev.env` / `prod.env` | per-environment values: region, bucket, service accounts |

`envsubst` fills YAML from `.env` → `gcloud run … replace`. Same YAML, any environment.

## Branch rules (next)

- Protect `main`: PR required, CI must pass, no bypass — not even admin.
- Optional AI review job on PRs, only when labelled `review` (keeps cost near zero).

**Docs-only merges don't ship.** If a merge changes only `*.md` files or `docs/`, CD skips dev, QA and prod: nothing on the site changed. CI still runs on every PR.
