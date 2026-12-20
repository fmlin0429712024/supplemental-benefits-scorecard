# Event-driven run: "all dishes served, start eating".
#
#   source lands files + raw/<set>/<system>/_SUCCESS
#     -> bucket "object finalized" event -> Eventarc -> gate service
#     -> gate: every source's marker? claim the set once -> start the pipeline job
#   Monday 09:00 -> Scheduler -> gate /deadline -> ERROR log per late set -> email alert
#
# Shared here: the gate and events identities, their project roles, the alert channel.
# Per environment (modules/env): bucket, gate service, trigger, scheduler, alert policy.
#
# Terraform owns the gate service's shell (identity, env, scaling) with a placeholder image;
# CD owns what runs in it (image + command), as for every other service.

resource "google_service_account" "gate" {
  account_id   = "scorecard-gate"
  display_name = "Readiness gate: reads markers, writes manifest/claim, starts the job"
}

resource "google_service_account" "events" {
  account_id   = "scorecard-events"
  display_name = "Delivers bucket events and deadline checks to the gate"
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

resource "google_monitoring_notification_channel" "email" {
  display_name = "Scorecard owner"
  type         = "email"
  labels = {
    email_address = var.alert_email
  }
}

