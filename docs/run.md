# Run

What lives in the cloud, who may touch it, how to see it.

**Live demo (dev, synthetic data):** https://scorecard-web-dev-51058313466.us-central1.run.app

## Cloud layout

```mermaid
flowchart LR
  subgraph GCP["GCP project"]
    AR[("Artifact Registry<br/>scorecard/pipeline · scorecard/web")]
    subgraph Bucket["Cloud Storage bucket"]
      raw["raw/"] --> stg["staging/"] --> pre["presentation/"]
    end
    JOB["Cloud Run Job<br/>scorecard-pipeline-dev"]
    SVC["Cloud Run Service<br/>scorecard-web-dev"]
    SM["Secret Manager<br/>token salt"]
    EV["Eventarc<br/>object finalized"]
    GATE["Cloud Run Service<br/>scorecard-gate-dev"]
    SCH["Cloud Scheduler<br/>Mon 09:00"]
    AL["Alert policy → email"]
    Bucket -- new _SUCCESS --> EV --> GATE
    GATE -- all 5? start --> JOB
    SCH -- /deadline --> GATE -- ERROR log --> AL
    AR -. image .-> JOB & SVC
    JOB -- read raw / write staging+presentation --> Bucket
    SM -. salt .-> JOB
    SVC -- read presentation/latest --> Bucket
  end
  User((Viewer)) --> SVC
```

Cloud Storage ≠ file system. It's object storage; `raw/` etc. are key prefixes. Same paths, no setup.

## Platform as code — `infra/`

| File | Creates |
|---|---|
| `main.tf` | provider, APIs |
| `storage.tf` | bucket (+ staging expires 30d), registry (keep newest 10 images) |
| `iam.tf` | 3 service accounts + roles, salt secret (value kept out of state) |
| `github_oidc.tf` | Workload Identity pool + provider for this repo only |
| `gate.tf` | gate service, Eventarc trigger, deadline scheduler, late-delivery email alert, 2 identities |
| `envs.tf` + `modules/env/` | one runtime per environment (dev, prod): bucket, job shell, gate, trigger, scheduler, alert |
| `budget.tf` | monthly alert on gross usage (optional) |

```bash
cd infra && terraform init
terraform plan  -var-file=dev.tfvars
terraform apply -var-file=dev.tfvars
```

- Apply once per environment; again only when infrastructure changes. Releases go through CD.
- `import` blocks adopt what `scripts/gcp-bootstrap.sh` already created — no duplicates.
- Company equivalent: platform team owns this folder; app teams consume its outputs.

## Identities — least privilege

| Who | Can | Can't |
|---|---|---|
| `scorecard-deployer` (CD) | deploy Cloud Run, push images, seed dev bucket | read secrets, change IAM |
| `scorecard-pipeline` (job) | read/write bucket, read salt | deploy anything |
| `scorecard-web` (service) | read bucket | write anything |
| `scorecard-gate` (gate) | read markers, write manifest/claim, start the job | deploy, read secrets |
| `scorecard-events` (Eventarc, Scheduler) | call the gate | anything else |
| `scorecard-terraform` (Infra workflow) | manage the platform | — used only by reviewed merges |
| You (owner/admin) | everything, incl. repo variables | — |

One identity per job. A leak in one doesn't open the others.

## Access to the scorecard

| Mode | Who sees it | How |
|---|---|---|
| Private (prod) | IAM principals only | `gcloud run services proxy scorecard-web-dev --region us-central1` → Cloud Shell Web Preview |
| Public (dev, now) | anyone with the URL | `PUBLIC=true` in `deploy/dev.env` → CD grants `allUsers` `roles/run.invoker` |
| Sign-in required | named Google accounts | Identity-Aware Proxy (IAP) in front of the service |

Access is code: flip `PUBLIC` in `deploy/<env>.env`, merge, CD applies it.
Next: sign-in (authentication) + roles (RBAC) in front of the same service.

Org policy = rules at the organization level that override project settings. Public access is an explicit, reviewed exception.

## Diagnosing "403 Forbidden"

`Your client does not have permission to get URL / from this server`

| Status | Meaning | Look at |
|---|---|---|
| 401 | who are you? (no/invalid identity) | token, sign-in |
| **403** | I know you; you're not allowed — stopped *before* the app | service IAM: who has `run.invoker` |
| 404 | wrong service, region or path | URL |
| 500 / 503 | got in; app or container failed | Logs Explorer for the service |
| page loads, no data | app fine; report missing | `presentation/latest/report.json` in bucket |

A browser sends no Google identity token, so a private service answers 403 even to the project owner.

## Watching a run

| Question | Where |
|---|---|
| Did all sources arrive? | gate logs: `present` / `missing` per marker; Monday email if late |
| Did this week's run pass? | Cloud Run → Jobs → executions (exit code) |
| Why did it fail? | Logs Explorer, `resource.type="cloud_run_job"` — audit failure names the check |
| Which data did it use? | `staging/<set>/audits.json`, `report.json → run` |
| Is the site up? | Cloud Run → Services → revision Ready |
| What's deployed? | image tag = commit SHA |

## Re-run without a deploy

```bash
gcloud run jobs execute scorecard-pipeline-dev --region us-central1 --wait
```
