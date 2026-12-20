# infra/ — infrastructure as code (Terraform)

The platform team's job, done here: everything CI/CD needs in GCP, declared once.
`scripts/gcp-bootstrap.sh` built the same things imperatively; this folder is the declarative version.
The `import` blocks adopt those already-created resources, so the first `apply` changes nothing that exists.

```
cd infra
terraform init -backend-config="bucket=<project>-tfstate"
terraform plan  -var-file=dev.tfvars    # shows what would change
terraform apply -var-file=dev.tfvars
terraform destroy -var-file=dev.tfvars  # removes all of it (bucket must be empty)
```
Normally run by `.github/workflows/infra.yml`: plan on the PR, apply on merge. By hand: Cloud Shell.

| File | Declares |
|---|---|
| `main.tf` | provider, APIs |
| `storage.tf` | data bucket (raw/, staging/, presentation/), image registry |
| `iam.tf` | three service accounts and their least-privilege roles, token-salt secret |
| `github_oidc.tf` | Workload Identity Federation for this GitHub repo only |
| `gate.tf` | event-driven run: gate service, Eventarc trigger, deadline schedule, alert |
| `envs.tf` + `modules/env/` | one runtime per environment (dev, prod): bucket, job shell, gate, trigger, scheduler, alert |
| `budget.tf` | $20/month alert on gross usage (before credits) |

One-time: yes, mostly. You apply it once per environment; afterwards you only re-apply when the infrastructure itself changes (a new bucket, a new role). Day-to-day deploys go through CD, not Terraform.
The secret's *value* (the salt) is deliberately not in Terraform, so it never lands in Terraform state.
