locals {
  apis = [
    "run.googleapis.com",
    "artifactregistry.googleapis.com",
    "secretmanager.googleapis.com",
    "iam.googleapis.com",
    "iamcredentials.googleapis.com",
    "sts.googleapis.com",
    "cloudresourcemanager.googleapis.com",
    "billingbudgets.googleapis.com",
    "logging.googleapis.com",
    "monitoring.googleapis.com",
    "cloudtrace.googleapis.com",
  ]

  # Cloud Run URLs are deterministic, which lets each service know the other's URL
  # without a dependency cycle (web needs the API URL; the API needs web's URL for CORS).
  run_url = { for s in ["web", "agent-api"] : s => "https://${s}-${data.google_project.this.number}.${var.region}.run.app" }

  registry = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.images.repository_id}"
}

resource "google_project_service" "apis" {
  for_each           = toset(local.apis)
  service            = each.value
  disable_on_destroy = false
}

resource "google_artifact_registry_repository" "images" {
  repository_id = "aphelion"
  location      = var.region
  format        = "DOCKER"

  cleanup_policies {
    id     = "keep-recent"
    action = "KEEP"
    most_recent_versions {
      keep_count = 10
    }
  }
  cleanup_policies {
    id     = "delete-old"
    action = "DELETE"
    condition {
      older_than = "2592000s" # 30 days
    }
  }

  depends_on = [google_project_service.apis]
}

# One secret per provider (e.g. together-api-key). Secret *values* are added out-of-band
# (gcloud secrets versions add) so they never land in Terraform state.
resource "google_secret_manager_secret" "provider_api_key" {
  for_each  = var.api_key_providers
  secret_id = "${each.value}-api-key"
  labels    = { provider = each.value }
  replication {
    auto {}
  }
  depends_on = [google_project_service.apis]
}

locals {
  # Same file the app reads, so the provider is never written down twice.
  model_profiles = jsondecode(file("${path.module}/../agent/aphelion/model_profiles.json"))
  model_provider = local.model_profiles[var.model_profile].provider

  # The secret wired into agent-api, or null for a keyless endpoint (provider "none", e.g. self-hosted vLLM).
  active_key_secret = local.model_provider == "none" ? null : google_secret_manager_secret.provider_api_key[local.model_provider]
}

check "model_profile_is_usable" {
  assert {
    condition     = local.model_provider == "none" || contains(var.api_key_providers, local.model_provider)
    error_message = "model_profile's provider needs a key: add it to api_key_providers."
  }
}
