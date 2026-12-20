# One environment's runtime: data bucket, pipeline job shell, readiness gate, event wiring, deadline alert.
# Called once per environment from ../../envs.tf. Shared things (identities, secrets, registry) stay in the root.

locals {
  bucket       = "${var.project_id}-scorecard-${var.env}"
  gate_service = "scorecard-gate-${var.env}"
  pipeline_job = "scorecard-pipeline-${var.env}"
}

# The cloud "file system": raw/, staging/, presentation/ are just key prefixes.
resource "google_storage_bucket" "data" {
  name                        = local.bucket
  location                    = var.region
  uniform_bucket_level_access = true
  force_destroy               = false
  lifecycle_rule { # keep staging lean: intermediate JSON expires after 30 days
    condition {
      age            = 30
      matches_prefix = ["staging/"]
    }
    action { type = "Delete" }
  }
}

# Bucket access: pipeline and deployer write (deployer only seeds demo data), web reads.
resource "google_storage_bucket_iam_member" "rw" {
  for_each = toset([var.pipeline_sa, var.deployer_sa])
  bucket   = google_storage_bucket.data.name
  role     = "roles/storage.objectAdmin"
  member   = "serviceAccount:${each.value}"
}
resource "google_storage_bucket_iam_member" "web_read" {
  bucket = google_storage_bucket.data.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${var.web_sa}"
}

# Pipeline job shell, so its IAM can exist before the first deploy.
# Terraform creates it once; CD owns everything inside (gcloud run jobs replace).
resource "google_cloud_run_v2_job" "pipeline" {
  name                = local.pipeline_job
  location            = var.region
  deletion_protection = false
  template {
    template {
      service_account = var.pipeline_sa
      containers {
        image = "us-docker.pkg.dev/cloudrun/container/job"
      }
    }
  }
  lifecycle {
    ignore_changes = [template, labels, annotations, client, client_version, launch_stage]
  }
}

resource "google_storage_bucket_iam_member" "gate_rw" {
  bucket = google_storage_bucket.data.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${var.gate_sa}"
}

resource "google_cloud_run_v2_job_iam_member" "gate_runs_job" {
  name     = google_cloud_run_v2_job.pipeline.name
  location = var.region
  role     = "roles/run.jobsExecutorWithOverrides" # run.jobs.run + runWithOverrides: gate names the set
  member   = "serviceAccount:${var.gate_sa}"
}

resource "google_cloud_run_v2_service" "gate" {
  name                = local.gate_service
  location            = var.region
  deletion_protection = false
  template {
    service_account = var.gate_sa
    scaling {
      max_instance_count = 1
    }
    containers {
      # Placeholder that starts on its own; CD sets the real image and command.
      image = "us-docker.pkg.dev/cloudrun/container/hello"
      env {
        name  = "DATA_ROOT"
        value = "gs://${google_storage_bucket.data.name}"
      }
      env {
        name  = "PROJECT_ID"
        value = var.project_id
      }
      env {
        name  = "REGION"
        value = var.region
      }
      env {
        name  = "PIPELINE_JOB"
        value = local.pipeline_job
      }
    }
  }
  lifecycle {
    ignore_changes = [
      template[0].containers[0].image,
      template[0].containers[0].command,
      template[0].containers[0].args,
      client, client_version,
    ]
  }
}

resource "google_cloud_run_v2_service_iam_member" "events_invoke_gate" {
  name     = google_cloud_run_v2_service.gate.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "serviceAccount:${var.events_sa}"
}

resource "google_eventarc_trigger" "marker_landed" {
  name            = "scorecard-marker-${var.env}"
  location        = var.region
  service_account = var.events_sa
  matching_criteria {
    attribute = "type"
    value     = "google.cloud.storage.object.v1.finalized"
  }
  matching_criteria {
    attribute = "bucket"
    value     = google_storage_bucket.data.name
  }
  destination {
    cloud_run_service {
      service = google_cloud_run_v2_service.gate.name
      region  = var.region
      path    = "/"
    }
  }
}

resource "google_cloud_scheduler_job" "deadline" {
  name      = "scorecard-deadline-${var.env}"
  region    = var.region
  schedule  = var.deadline_cron
  time_zone = var.time_zone
  http_target {
    http_method = "POST"
    uri         = "${google_cloud_run_v2_service.gate.uri}/deadline"
    oidc_token {
      service_account_email = var.events_sa
    }
  }
}

resource "google_monitoring_alert_policy" "late_delivery" {
  display_name = "Scorecard: delivery set incomplete at deadline (${var.env})"
  combiner     = "OR"
  conditions {
    display_name = "gate logged a late set"
    condition_matched_log {
      filter = <<-EOT
        resource.type="cloud_run_revision"
        resource.labels.service_name="${local.gate_service}"
        severity="ERROR"
        jsonPayload.message:"incomplete at deadline"
      EOT
    }
  }
  alert_strategy {
    notification_rate_limit {
      period = "3600s"
    }
  }
  notification_channels = [var.alert_channel]
  documentation {
    content = "A delivery set has not received all source markers. The log entry lists the missing systems."
  }
}
