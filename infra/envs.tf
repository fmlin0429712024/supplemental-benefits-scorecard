# One runtime per environment, same shape: dev deploys on every merge, prod after approval.
module "env" {
  source   = "./modules/env"
  for_each = var.envs

  env           = each.value
  project_id    = var.project_id
  region        = var.region
  pipeline_sa   = local.pipeline
  web_sa        = local.web
  deployer_sa   = local.deployer
  gate_sa       = google_service_account.gate.email
  events_sa     = google_service_account.events.email
  alert_channel = google_monitoring_notification_channel.email.id
  deadline_cron = var.deadline_cron
  time_zone     = var.time_zone

  depends_on = [google_project_iam_member.gcs_publishes, google_project_iam_member.events_receiver]
}

# v0.5 refactor: dev's existing resources moved into the module, nothing recreated.
moved {
  from = google_storage_bucket.data
  to   = module.env["dev"].google_storage_bucket.data
}
moved {
  from = google_storage_bucket_iam_member.rw
  to   = module.env["dev"].google_storage_bucket_iam_member.rw
}
moved {
  from = google_storage_bucket_iam_member.web_read
  to   = module.env["dev"].google_storage_bucket_iam_member.web_read
}
moved {
  from = google_storage_bucket_iam_member.gate_rw
  to   = module.env["dev"].google_storage_bucket_iam_member.gate_rw
}
moved {
  from = google_cloud_run_v2_job_iam_member.gate_runs_job
  to   = module.env["dev"].google_cloud_run_v2_job_iam_member.gate_runs_job
}
moved {
  from = google_cloud_run_v2_service.gate
  to   = module.env["dev"].google_cloud_run_v2_service.gate
}
moved {
  from = google_cloud_run_v2_service_iam_member.events_invoke_gate
  to   = module.env["dev"].google_cloud_run_v2_service_iam_member.events_invoke_gate
}
moved {
  from = google_eventarc_trigger.marker_landed
  to   = module.env["dev"].google_eventarc_trigger.marker_landed
}
moved {
  from = google_cloud_scheduler_job.deadline
  to   = module.env["dev"].google_cloud_scheduler_job.deadline
}
moved {
  from = google_monitoring_alert_policy.late_delivery
  to   = module.env["dev"].google_monitoring_alert_policy.late_delivery
}

# dev's pipeline job was created by CD; adopt it (Terraform keeps only the shell).
import {
  to = module.env["dev"].google_cloud_run_v2_job.pipeline
  id = "projects/linkhealth-care-2024/locations/us-central1/jobs/scorecard-pipeline-dev"
}
