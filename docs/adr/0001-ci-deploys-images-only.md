# 1. CI deploys images; humans apply infrastructure

_Status: accepted (2026-12-03)_

## Context
Pushing to `main` should ship code automatically. Running `terraform apply` in CI as well would require the CI identity to hold broad permissions (create service accounts, change IAM, manage budgets), which effectively makes the GitHub repo an admin of the GCP project.

## Decision
- **Terraform owns configuration**: services, scaling limits, env vars, secrets wiring, IAM, WIF, budget. Each Cloud Run service ignores `image` changes in Terraform.
- **CI owns the image**: on push to `main`, GitHub Actions runs the tests, builds both images, pushes them to Artifact Registry and runs `gcloud run deploy --image`.
- CI authenticates with **Workload Identity Federation** (no service-account keys). Only `main` of this repo can get credentials. The deployer can push images and roll out revisions on the two services, and nothing else.
- `terraform apply` is run by a human. CI does run `fmt -check` and `validate`.

## Consequences
- A compromised workflow can't change IAM or infrastructure, only deploy a revision (which can be rolled back).
- Infra changes are a manual step. Acceptable at this scale; the next step would be `terraform plan` on PRs with a separate, plan-only identity.
- Provider API keys live in Secret Manager, one per provider (`together-api-key`, …); values are added with `gcloud`, so they never appear in Terraform state. The app reads a generic `MODEL_API_KEY`; Terraform's `model_profile` (an entry in `agent/aphelion/model_profiles.json`, shared with the app) determines the provider and so which secret backs it, and agent-api can read only that one.
