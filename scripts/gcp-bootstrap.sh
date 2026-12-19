#!/usr/bin/env bash
# One-time GCP setup for CI/CD. Run by a human with Owner on the project.
# Usage: bash scripts/gcp-bootstrap.sh ENV PROJECT_ID OWNER/REPO [BILLING_ACCOUNT_ID]
#   e.g. bash scripts/gcp-bootstrap.sh dev my-project me/supplemental-benefits-scorecard 0123-ABCD-4567
# Safe to re-run: every step tolerates "already exists".
set -uo pipefail
ENV=${1:-dev}; PROJECT_ID=${2:?project id}; GITHUB_REPO=${3:?owner/repo}; BILLING=${4:-}; BILLING=${BILLING^^}  # accepts lower case
set -a; source "deploy/${ENV}.env"; set +a
PN=$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')
gcloud config set project "$PROJECT_ID"

gcloud services enable run.googleapis.com artifactregistry.googleapis.com \
  secretmanager.googleapis.com iamcredentials.googleapis.com storage.googleapis.com \
  sts.googleapis.com billingbudgets.googleapis.com

# Cost guardrail first: email when gross usage (before credits) passes $10 and $20 a month.
# exclude-all-credits matters: with credits included the net cost stays $0 and never alerts.
if [[ -n $BILLING ]]; then
  gcloud billing budgets create --billing-account="$BILLING" --display-name="scorecard-${PROJECT_ID}" \
    --budget-amount=20USD --filter-projects="projects/${PROJECT_ID}" \
    --credit-types-treatment=exclude-all-credits \
    --threshold-rule=percent=0.5 --threshold-rule=percent=1.0 || true
fi

# Storage: the cloud "file system" (raw/, staging/, presentation/)
gcloud storage buckets create "gs://$BUCKET" --location="$REGION" --uniform-bucket-level-access || true
gcloud artifacts repositories create "$REPO" --repository-format=docker --location="$REGION" || true

# Runtime identities: least privilege
for sa in scorecard-pipeline scorecard-web scorecard-deployer; do
  gcloud iam service-accounts create "$sa" || true
done
gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" \
  --member="serviceAccount:$PIPELINE_SA" --role=roles/storage.objectAdmin
gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" \
  --member="serviceAccount:$WEB_SA" --role=roles/storage.objectViewer

# Secret: salt for member tokens
printf '%s' "$(openssl rand -hex 32)" | gcloud secrets create scorecard-token-salt --data-file=- || true
gcloud secrets add-iam-policy-binding scorecard-token-salt \
  --member="serviceAccount:$PIPELINE_SA" --role=roles/secretmanager.secretAccessor

# Deployer: what CD may do
DEPLOYER=scorecard-deployer@${PROJECT_ID}.iam.gserviceaccount.com
for role in roles/run.admin roles/artifactregistry.writer roles/iam.serviceAccountUser roles/storage.objectViewer; do
  gcloud projects add-iam-policy-binding "$PROJECT_ID" --member="serviceAccount:$DEPLOYER" --role="$role" --condition=None
done

# CD seeds demo data into an empty dev bucket
gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" \
  --member="serviceAccount:$DEPLOYER" --role=roles/storage.objectAdmin >/dev/null

# Workload Identity Federation: GitHub Actions from this repo only, no keys
gcloud iam workload-identity-pools create github --location=global || true
gcloud iam workload-identity-pools providers create-oidc github --location=global --workload-identity-pool=github \
  --issuer-uri=https://token.actions.githubusercontent.com \
  --attribute-mapping=google.subject=assertion.sub,attribute.repository=assertion.repository \
  --attribute-condition="assertion.repository=='${GITHUB_REPO}'" || true
gcloud iam service-accounts add-iam-policy-binding "$DEPLOYER" --role=roles/iam.workloadIdentityUser \
  --member="principalSet://iam.googleapis.com/projects/${PN}/locations/global/workloadIdentityPools/github/attribute.repository/${GITHUB_REPO}"

cat <<OUT
Set these as GitHub repository variables (Settings > Variables):
  GCP_PROJECT_ID   = $PROJECT_ID
  GCP_WIF_PROVIDER = projects/${PN}/locations/global/workloadIdentityPools/github/providers/github
  GCP_DEPLOY_SA    = $DEPLOYER
Then load synthetic data:  DATA_ROOT=gs://$BUCKET PYTHONPATH=pipeline/src python -m scorecard.synth
OUT
