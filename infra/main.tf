terraform {
  required_version = ">= 1.5"
  backend "gcs" {} # bucket passed at init: -backend-config="bucket=<project>-tfstate"
  required_providers {
    google = { source = "hashicorp/google", version = "~> 6.0" }
  }
}

provider "google" {
  project               = var.project_id
  region                = var.region
  billing_project       = var.project_id
  user_project_override = true
}

locals {
  apis = [
    "run.googleapis.com", "artifactregistry.googleapis.com", "secretmanager.googleapis.com",
    "iamcredentials.googleapis.com", "storage.googleapis.com", "sts.googleapis.com",
    "billingbudgets.googleapis.com", "eventarc.googleapis.com", "pubsub.googleapis.com",
    "cloudscheduler.googleapis.com", "monitoring.googleapis.com", "logging.googleapis.com",
  ]
  bucket = "${var.project_id}-scorecard-${var.env}"
}

resource "google_project_service" "apis" {
  for_each           = toset(local.apis)
  service            = each.value
  disable_on_destroy = false
}
