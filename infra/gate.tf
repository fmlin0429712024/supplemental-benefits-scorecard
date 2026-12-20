# Event-driven run: "all dishes served, start eating".
#
#   source lands files + raw/<set>/<system>/_SUCCESS
#     -> bucket "object finalized" event -> Eventarc -> gate service
#     -> gate: all five markers? claim the set once -> start the pipeline job
#   Monday 09:00 -> Scheduler -> gate /deadline -> ERROR log per late set -> email alert
#
# Terraform owns the gate service's shell (identity, env, scaling) with a placeholder image;
# CD owns what runs in it (image + command), as for every other service.

locals {
  gate_service = "scorecard-gate-${var.env}"
  pipeline_job = "scorecard-pipeline-${var.env}"
}

resource "google_service_account" "gate" {
  account_id   = "scorecard-gate"
  display_name = "Readiness gate: reads markers, writes manifest/claim, starts the job"
}

resource "google_service_account" "events" {
  account_id   = "scorecard-events"
  display_name = "Delivers bucket events and deadline checks to the gate"
}

# Gate may read markers and write manifest.yaml / _CLAIMED.
resource "google_storage_bucket_iam_member" "gate_rw" {
  bucket = google_storage_bucket.data.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.gate.email}"
}

# Gate may start the pipeline job, and nothing else in Cloud Run.
resource "google_cloud_run_v2_job_iam_member" "gate_runs_job" {
  name     = local.pipeline_job
  location = var.region
  role     = "roles/run.jobsExecutorWithOverrides" # run.jobs.run + runWithOverrides: gate names the set
  member   = "serviceAccount:${google_service_account.gate.email}"
}

resource "google_cloud_run_v2_service" "gate" {
  name                = local.gate_service
  location            = var.region
  deletion_protection = false
  template {
    service_account = google_service_account.gate.email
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

# Only the events identity may call the gate (service stays private).
resource "google_cloud_run_v2_service_iam_member" "events_invoke_gate" {
  name     = google_cloud_run_v2_service.gate.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.events.email}"
}

resource "google_project_iam_member" "events_receiver" {
  project = var.project_id
  role    = "roles/eventarc.eventReceiver"
  member  = "serviceAccount:${google_service_account.events.email}"
}

# Cloud Storage publishes its events through Pub/Sub under its own service agent.
data "google_storage_project_service_account" "gcs" {}

resource "google_project_iam_member" "gcs_publishes" {
  project = var.project_id
  role    = "roles/pubsub.publisher"
  member  = "serviceAccount:${data.google_storage_project_service_account.gcs.email_address}"
}

resource "google_eventarc_trigger" "marker_landed" {
  name            = "scorecard-marker-${var.env}"
  location        = var.region
  service_account = google_service_account.events.email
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
  depends_on = [google_project_iam_member.gcs_publishes, google_project_iam_member.events_receiver]
}

# Deadline: weekly check, ERROR log per incomplete set, email alert on that log.
resource "google_cloud_scheduler_job" "deadline" {
  name      = "scorecard-deadline-${var.env}"
  region    = var.region
  schedule  = var.deadline_cron
  time_zone = var.time_zone
  http_target {
    http_method = "POST"
    uri         = "${google_cloud_run_v2_service.gate.uri}/deadline"
    oidc_token {
      service_account_email = google_service_account.events.email
    }
  }
}

resource "google_monitoring_notification_channel" "email" {
  display_name = "Scorecard owner"
  type         = "email"
  labels = {
    email_address = var.alert_email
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
  notification_channels = [google_monitoring_notification_channel.email.id]
  documentation {
    content = "A delivery set has not received all source markers. The log entry lists the missing systems."
  }
}
