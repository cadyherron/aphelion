# Terraform owns each service's configuration; CI owns the image (gcloud run deploy --image).
# The first apply uses Google's hello container as a placeholder until CI pushes a real image.
locals {
  placeholder_image = "us-docker.pkg.dev/cloudrun/container/hello"
}

resource "google_cloud_run_v2_service" "agent_api" {
  name                = "agent-api"
  location            = var.region
  ingress             = "INGRESS_TRAFFIC_ALL"
  deletion_protection = false

  template {
    service_account                  = google_service_account.agent_api.email
    timeout                          = "120s"
    max_instance_request_concurrency = 10

    scaling {
      min_instance_count = 0 # scale to zero: ~$0 when idle
      # Exactly one instance max: keeps the in-memory rate limits global (see agent/aphelion/ratelimit.py).
      max_instance_count = 1
    }

    containers {
      image = local.placeholder_image

      resources {
        limits            = { cpu = "1", memory = "512Mi" }
        cpu_idle          = true # only billed while handling requests
        startup_cpu_boost = true
      }

      env {
        name  = "MODEL_BASE_URL"
        value = var.model_base_url
      }
      env {
        name  = "MODEL_NAME"
        value = var.model_name
      }
      env {
        name  = "MODEL_MAX_TOKENS"
        value = tostring(var.model_max_tokens)
      }
      env {
        name  = "CHATS_PER_IP_PER_MINUTE"
        value = tostring(var.chats_per_ip_per_minute)
      }
      env {
        name  = "DAILY_CHAT_LIMIT"
        value = tostring(var.daily_chat_limit)
      }
      env {
        name = "ALLOWED_ORIGINS"
        # Cloud Run serves each service at two URLs (hashed and project-number); allow both.
        value = join(",", distinct([google_cloud_run_v2_service.web.uri, local.run_url["web"]]))
      }
      # Generic name in the app; Terraform decides which provider's key it is.
      dynamic "env" {
        for_each = local.active_key_secret == null ? [] : [local.active_key_secret]
        content {
          name = "MODEL_API_KEY"
          value_source {
            secret_key_ref {
              secret  = env.value.secret_id
              version = "latest"
            }
          }
        }
      }

      startup_probe {
        http_get {
          path = "/healthz"
        }
      }
    }
  }

  lifecycle {
    ignore_changes = [template[0].containers[0].image, client, client_version]
  }

  depends_on = [google_secret_manager_secret_iam_member.agent_api_reads_key]
}

resource "google_cloud_run_v2_service" "web" {
  name                = "web"
  location            = var.region
  ingress             = "INGRESS_TRAFFIC_ALL"
  deletion_protection = false

  template {
    service_account                  = google_service_account.web.email
    max_instance_request_concurrency = 80

    scaling {
      min_instance_count = 0
      max_instance_count = var.max_instances
    }

    containers {
      image = local.placeholder_image
      resources {
        limits   = { cpu = "1", memory = "256Mi" }
        cpu_idle = true
      }
    }
  }

  lifecycle {
    ignore_changes = [template[0].containers[0].image, client, client_version]
  }

  depends_on = [google_project_service.apis]
}

# Both services are public websites/APIs.
resource "google_cloud_run_v2_service_iam_member" "public" {
  for_each = {
    web       = google_cloud_run_v2_service.web.name
    agent_api = google_cloud_run_v2_service.agent_api.name
  }
  name     = each.value
  location = var.region
  role     = "roles/run.invoker"
  member   = "allUsers"
}
