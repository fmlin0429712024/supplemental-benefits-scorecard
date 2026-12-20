# The cloud "file system": an object-storage bucket. raw/, staging/, presentation/ are just key prefixes.

resource "google_artifact_registry_repository" "images" {
  repository_id = "scorecard"
  location      = var.region
  format        = "DOCKER"
  cleanup_policies { # keep the 10 newest images, so storage cost stays flat
    id     = "keep-recent"
    action = "KEEP"
    most_recent_versions { keep_count = 10 }
  }
}

import {
  to = google_artifact_registry_repository.images
  id = "projects/linkhealth-care-2024/locations/us-central1/repositories/scorecard"
}
