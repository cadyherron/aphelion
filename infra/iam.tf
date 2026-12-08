# ---------- Runtime identities (least privilege) ----------

resource "google_service_account" "agent_api" {
  account_id   = "agent-api-runtime"
  display_name = "Aphelion agent-api runtime"
}

resource "google_service_account" "web" {
  account_id   = "web-runtime"
  display_name = "Aphelion web runtime (no permissions)"
}

# agent-api can read only the key of the provider it currently uses.
resource "google_secret_manager_secret_iam_member" "agent_api_reads_key" {
  count     = local.active_key_secret == null ? 0 : 1
  secret_id = local.active_key_secret.id
  role      = "roles/secretmanager.secretAccessor"
  member    = google_service_account.agent_api.member
}

resource "google_project_iam_member" "agent_api_telemetry" {
  for_each = toset(["roles/cloudtrace.agent", "roles/monitoring.metricWriter", "roles/logging.logWriter"])
  project  = var.project_id
  role     = each.value
  member   = google_service_account.agent_api.member
}

# ---------- CI deployer (GitHub Actions via Workload Identity Federation, no keys) ----------
# CI can push images and roll out new revisions. It cannot change infrastructure or IAM;
# Terraform changes are applied by a human (see docs/adr).

resource "google_service_account" "deployer" {
  account_id   = "github-deployer"
  display_name = "GitHub Actions deployer"
}

resource "google_artifact_registry_repository_iam_member" "deployer_push" {
  repository = google_artifact_registry_repository.images.name
  location   = var.region
  role       = "roles/artifactregistry.writer"
  member     = google_service_account.deployer.member
}

resource "google_cloud_run_v2_service_iam_member" "deployer_deploy" {
  for_each = {
    web       = google_cloud_run_v2_service.web.name
    agent_api = google_cloud_run_v2_service.agent_api.name
  }
  name     = each.value
  location = var.region
  role     = "roles/run.developer"
  member   = google_service_account.deployer.member
}

# Deploying a revision requires acting as the service's runtime identity.
resource "google_service_account_iam_member" "deployer_acts_as" {
  for_each = {
    web       = google_service_account.web.name
    agent_api = google_service_account.agent_api.name
  }
  service_account_id = each.value
  role               = "roles/iam.serviceAccountUser"
  member             = google_service_account.deployer.member
}

resource "google_iam_workload_identity_pool" "github" {
  workload_identity_pool_id = "github"
  display_name              = "GitHub Actions"
  depends_on                = [google_project_service.apis]
}

resource "google_iam_workload_identity_pool_provider" "github" {
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = "github-oidc"
  display_name                       = "GitHub OIDC"

  attribute_mapping = {
    "google.subject"       = "assertion.sub"
    "attribute.repository" = "assertion.repository"
    "attribute.ref"        = "assertion.ref"
  }
  # Only this repo's main branch can get credentials.
  attribute_condition = "assertion.repository == '${var.github_repo}' && assertion.ref == 'refs/heads/main'"

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

resource "google_service_account_iam_member" "github_impersonates_deployer" {
  service_account_id = google_service_account.deployer.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.github.name}/attribute.repository/${var.github_repo}"
}
