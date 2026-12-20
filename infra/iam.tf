# Three identities, each with only what it needs.
resource "google_service_account" "sa" {
  for_each   = toset(["scorecard-pipeline", "scorecard-web", "scorecard-deployer"])
  account_id = each.value
}

locals {
  pipeline = google_service_account.sa["scorecard-pipeline"].email
  web      = google_service_account.sa["scorecard-web"].email
  deployer = google_service_account.sa["scorecard-deployer"].email
}

# Bucket access: pipeline and deployer write (deployer only seeds demo data), web reads.
resource "google_storage_bucket_iam_member" "rw" {
  for_each = toset([local.pipeline, local.deployer])
  bucket   = google_storage_bucket.data.name
  role     = "roles/storage.objectAdmin"
  member   = "serviceAccount:${each.value}"
}
resource "google_storage_bucket_iam_member" "web_read" {
  bucket = google_storage_bucket.data.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${local.web}"
}

# What CD may do in the project.
resource "google_project_iam_member" "deployer" {
  for_each = toset(["roles/run.admin", "roles/artifactregistry.writer", "roles/iam.serviceAccountUser", "roles/storage.objectViewer"])
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${local.deployer}"
}

# Token salt: the secret exists here; its value is added outside Terraform.
resource "google_secret_manager_secret" "salt" {
  secret_id = "scorecard-token-salt"
  replication {
    auto {}
  }
}
resource "google_secret_manager_secret_iam_member" "pipeline_salt" {
  secret_id = google_secret_manager_secret.salt.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${local.pipeline}"
}

import {
  for_each = toset(["scorecard-pipeline", "scorecard-web", "scorecard-deployer"])
  to       = google_service_account.sa[each.value]
  id       = "projects/linkhealth-care-2024/serviceAccounts/${each.value}@linkhealth-care-2024.iam.gserviceaccount.com"
}
import {
  to = google_secret_manager_secret.salt
  id = "projects/linkhealth-care-2024/secrets/scorecard-token-salt"
}

# Web session-signing key (v0.4 sign-in). Same pattern as the salt: the secret is declared here,
# its value never enters Terraform state. CD adds the first version (random) if none exists.
resource "google_secret_manager_secret" "session" {
  secret_id = "scorecard-session-key"
  replication {
    auto {}
  }
}
resource "google_secret_manager_secret_iam_member" "web_session" {
  secret_id = google_secret_manager_secret.session.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${local.web}"
}
resource "google_secret_manager_secret_iam_member" "deployer_session" {
  for_each  = toset(["roles/secretmanager.viewer", "roles/secretmanager.secretVersionAdder"])
  secret_id = google_secret_manager_secret.session.id
  role      = each.value
  member    = "serviceAccount:${local.deployer}"
}
