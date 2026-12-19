# Keyless CI/CD: GitHub Actions exchanges its OIDC token for a short-lived GCP token.
# Only workflows from var.github_repo can use it, and only as the deployer account.
resource "google_iam_workload_identity_pool" "github" {
  workload_identity_pool_id = "github"
}

resource "google_iam_workload_identity_pool_provider" "github" {
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = "github"
  attribute_mapping = {
    "google.subject"       = "assertion.sub"
    "attribute.repository" = "assertion.repository"
  }
  attribute_condition = "assertion.repository == '${var.github_repo}'"
  oidc { issuer_uri = "https://token.actions.githubusercontent.com" }
}

resource "google_service_account_iam_member" "deployer_wif" {
  service_account_id = google_service_account.sa["scorecard-deployer"].name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/projects/${var.project_number}/locations/global/workloadIdentityPools/github/attribute.repository/${var.github_repo}"
}

output "github_variables" {
  description = "Set these as GitHub repository variables"
  value = {
    GCP_PROJECT_ID   = var.project_id
    GCP_WIF_PROVIDER = google_iam_workload_identity_pool_provider.github.name
    GCP_DEPLOY_SA    = local.deployer
  }
}

import {
  to = google_iam_workload_identity_pool.github
  id = "projects/linkhealth-care-2024/locations/global/workloadIdentityPools/github"
}
import {
  to = google_iam_workload_identity_pool_provider.github
  id = "projects/linkhealth-care-2024/locations/global/workloadIdentityPools/github/providers/github"
}
