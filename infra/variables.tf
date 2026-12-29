variable "project_id" {
  type = string
}

variable "region" {
  type    = string
  default = "us-central1"
}

variable "billing_account_id" {
  type        = string
  description = "Billing account for the budget alert, e.g. 01ABCD-234567-89EFGH"
}

variable "github_repo" {
  type        = string
  description = "owner/name of the GitHub repo allowed to deploy"
  default     = "cadyherron/aphelion"
}

variable "api_key_providers" {
  type        = set(string)
  description = "Hosted model providers we hold API keys for. Each gets a Secret Manager secret named <provider>-api-key (value added with gcloud, never in Terraform)."
  default     = ["together", "fireworks", "groq"]
}

variable "model_profile" {
  type        = string
  description = "Which entry of agent/aphelion/model_profiles.json agent-api uses. Its provider's key is wired to MODEL_API_KEY."
  default     = "together-minimax"
}

variable "chats_per_ip_per_minute" {
  type    = number
  default = 10
}

variable "daily_chat_limit" {
  type        = number
  description = "Global /chat cap per UTC day: circuit breaker on model spend"
  default     = 200
}

variable "max_instances" {
  type        = number
  description = "Upper bound on Cloud Run instances for web (agent-api is pinned to 1)"
  default     = 2

  validation {
    condition     = var.max_instances >= 1 && var.max_instances <= 5
    error_message = "max_instances must be between 1 and 5 for this project."
  }
}

variable "budget_usd" {
  type        = number
  description = "Monthly budget; alerts fire at 50% and 100% (actual) and 100% (forecast)"
  default     = 50
}
