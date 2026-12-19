# Deployment (GCP via CI/CD)

## Target
| Piece | GCP service |
|---|---|
| Data file system | Cloud Storage bucket (`raw/`, `presentation/`) |
| Backend (pipeline + worker) | Cloud Run **Job**, run on demand or by Cloud Scheduler |
| Frontend (Next.js) | Cloud Run **service** |
| Images | Artifact Registry |
| Secrets | Secret Manager |
| Access | IAP (Google sign-in), service accounts per container |

## The three deployment pieces
1. **Workflow** `.github/workflows/deploy.yml`
   - On pull request: lint + tests.
   - On merge to main: build both images, push to Artifact Registry, deploy the job and service to `dev`.
   - Manual approval step promotes to `prod`.
   - Auth via Workload Identity Federation: GitHub gets short-lived GCP tokens, no stored keys.
2. **Deploy config** `deploy/<env>.yaml`: project, region, bucket, image names, service accounts, env vars, resources.
3. **Worker** `worker/main.py`: reads env vars + deploy config, builds the storage adapter (local or GCS), runs the pipeline, writes the report and exits non-zero on failure.

## Environment variables (worker)
| Variable | Local | Cloud |
|---|---|---|
| `SCORECARD_ENV` | local | dev / prod |
| `DATA_ROOT` | ./data | gs://<bucket> |
| `DELIVERY_SET` | latest | latest or a named set |
| `LOG_LEVEL` | INFO | INFO |

## Free-tier notes
Cloud Run, Cloud Storage and Artifact Registry all fit inside the free tier for a demo. Set a budget alert first.
