#!/usr/bin/env bash
# One-time GCP setup for CI/CD. Run by a human with Owner on the project.
# Usage: PROJECT_ID=my-proj GITHUB_REPO=owner/repo ./scripts/gcp-bootstrap.sh [dev|prod]
set -euo pipefail
ENV=${1:-dev}
: "${PROJECT_ID:?}" "${GITHUB_REPO:?}"
set -a; source "deploy/${ENV}.env"; set +a
PN=$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')
gcloud config set project "$PROJECT_ID"

gcloud services enable run.googleapis.com artifactregistry.googleapis.com \
  secretmanager.googleapis.com iamcredentials.googleapis.com storage.googleapis.com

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
