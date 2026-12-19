# CI/CD

Three pieces, each with one job:

| Piece | File | Job |
|---|---|---|
| CI workflow | `.github/workflows/ci.yml` | On every PR/push: pipeline tests, an end-to-end run on synthetic data, web typecheck and build, both Docker images build |
| CD workflow | `.github/workflows/cd.yml` | After CI passes on main: build images, push to Artifact Registry, deploy the Cloud Run Job and Service, run the job once, smoke-test the site |
| Deploy config | `deploy/backend.yaml`, `deploy/frontend.yaml`, `deploy/<env>.env` | What runs where: image, service account, env vars, resources. The `.env` holds per-environment values; `envsubst` fills the YAML |
| Worker | `pipeline/src/scorecard/worker/` | Container entrypoint: reads env, picks local or GCS storage, runs the pipeline, exits non-zero on failure |

## Flow
```
PR ──► CI (test · e2e · build) ──► merge to main ──► CI ──► CD: dev (automatic)
                                                       └──► CD: prod (manual run + approval)
```

## Security choices
- **No keys anywhere.** GitHub gets a short-lived token through Workload Identity Federation, limited to this repository.
- **Three service accounts.** Deployer (deploys only), pipeline (reads/writes the bucket, reads the token salt), web (reads the bucket).
- **Secrets in Secret Manager**, injected at runtime; `deploy/*.env` holds only non-secret settings.
- **Images tagged by commit**, so every deploy is traceable and rollback is redeploying an earlier tag.
- The web service is private by default; access by IAM invoker or IAP.

## Same code, two places
| Setting | Local | Cloud |
|---|---|---|
| `DATA_ROOT` | `./data` | `gs://<bucket>` |
| `SCORECARD_ENV` | local | dev / prod |
| `TOKEN_SALT` | dev default | Secret Manager |

## First-time setup
1. Push the repo to GitHub.
2. In Cloud Shell: `git clone` this repo, then `bash scripts/gcp-bootstrap.sh dev PROJECT_ID OWNER/REPO BILLING_ACCOUNT_ID` (also creates a $20/month budget alert)
3. Add the three repository variables it prints.
4. Create a `prod` environment in GitHub with a required reviewer.
5. Merge to main and watch CD deploy.

## The three repository variables, and why they are variables
| Variable | What it is | Why not a secret |
|---|---|---|
| `GCP_PROJECT_ID` | Which GCP project to deploy into | An identifier, not a credential |
| `GCP_WIF_PROVIDER` | Where GitHub exchanges its OIDC token for a GCP token | Useless without a token GitHub signs for this repo |
| `GCP_DEPLOY_SA` | Which service account CD acts as | Can only be used through the provider above |

None of them grants access by itself, which is the point of keyless (Workload Identity Federation) deploys.
Only a repository admin can set them; the deploy identity itself never can.
