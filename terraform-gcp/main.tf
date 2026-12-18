terraform {
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
  }
}

locals {
  project_id = "project-b455d5ee-3419-4f87-9a0"
  region     = "europe-west4"
}

provider "google" {
  project = local.project_id
  region  = local.region
}

resource "google_project_service" "apis" {
  for_each = toset([
    "artifactregistry.googleapis.com",
    "cloudbuild.googleapis.com",
    "iam.googleapis.com",
    "run.googleapis.com",
    "secretmanager.googleapis.com",
  ])

  project            = local.project_id
  service            = each.value
  disable_on_destroy = false
}

resource "google_artifact_registry_repository" "kerstquiz" {
  project       = local.project_id
  location      = local.region
  repository_id = "kerstquiz-repo"
  description   = "Docker images voor de Kerstquiz"
  format        = "DOCKER"

  depends_on = [google_project_service.apis["artifactregistry.googleapis.com"]]
}

resource "google_secret_manager_secret" "settings" {
  project   = local.project_id
  secret_id = "kerstquiz-settings"

  replication {
    auto {}
  }

  depends_on = [google_project_service.apis["secretmanager.googleapis.com"]]
}

resource "google_secret_manager_secret" "secrets" {
  project   = local.project_id
  secret_id = "kerstquiz-secrets"

  replication {
    auto {}
  }

  depends_on = [google_project_service.apis["secretmanager.googleapis.com"]]
}

resource "google_service_account" "kerstquiz" {
  project      = local.project_id
  account_id   = "kerstquiz-run"
  display_name = "Kerstquiz Cloud Run"

  depends_on = [google_project_service.apis["iam.googleapis.com"]]
}

resource "google_secret_manager_secret_iam_member" "kerstquiz" {
  for_each = {
    settings = google_secret_manager_secret.settings.secret_id
    secrets  = google_secret_manager_secret.secrets.secret_id
  }

  project   = local.project_id
  secret_id = each.value
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.kerstquiz.email}"
}

resource "google_cloud_run_v2_service" "kerstquiz" {
  project  = local.project_id
  name     = "kerstquiz"
  location = local.region
  ingress  = "INGRESS_TRAFFIC_ALL"

  template {
    service_account = google_service_account.kerstquiz.email

    scaling {
      max_instance_count = 1
    }

    containers {
      image = "${google_artifact_registry_repository.kerstquiz.location}-docker.pkg.dev/${local.project_id}/${google_artifact_registry_repository.kerstquiz.repository_id}/kerstquiz:latest"

      ports {
        container_port = 8000
      }

      env {
        name  = "KERSTQUIZ_SETTINGS_FILE"
        value = "/var/config/settings.json"
      }

      env {
        name  = "KERSTQUIZ_SECRETS_FILE"
        value = "/var/secrets/secrets.json"
      }

      volume_mounts {
        name       = "quiz-settings"
        mount_path = "/var/config"
      }

      volume_mounts {
        name       = "quiz-secrets"
        mount_path = "/var/secrets"
      }
    }

    volumes {
      name = "quiz-settings"

      secret {
        secret = google_secret_manager_secret.settings.secret_id

        items {
          version = "latest"
          path    = "settings.json"
        }
      }
    }

    volumes {
      name = "quiz-secrets"

      secret {
        secret = google_secret_manager_secret.secrets.secret_id

        items {
          version = "latest"
          path    = "secrets.json"
        }
      }
    }
  }

  depends_on = [google_secret_manager_secret_iam_member.kerstquiz]
}

resource "google_cloud_run_v2_service_iam_member" "public" {
  project  = local.project_id
  location = google_cloud_run_v2_service.kerstquiz.location
  name     = google_cloud_run_v2_service.kerstquiz.name
  role     = "roles/run.invoker"
  member   = "allUsers"
}

output "service_url" {
  description = "Publieke HTTPS-URL van de Kerstquiz"
  value       = google_cloud_run_v2_service.kerstquiz.uri
}
