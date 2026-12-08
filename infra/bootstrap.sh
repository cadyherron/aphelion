#!/usr/bin/env bash
# One-time setup: create the versioned GCS bucket that holds Terraform state.
# (Terraform can't create the bucket that stores its own state.)
set -euo pipefail

PROJECT="${1:?usage: ./bootstrap.sh <project-id> [region]}"
REGION="${2:-us-central1}"
BUCKET="${PROJECT}-tfstate"

# Storage for the state bucket; Resource Manager + Service Usage so Terraform can read the
# project and enable every other API itself.
gcloud services enable storage.googleapis.com cloudresourcemanager.googleapis.com serviceusage.googleapis.com \
  --project "$PROJECT"

if gcloud storage buckets describe "gs://${BUCKET}" --project "$PROJECT" >/dev/null 2>&1; then
  echo "gs://${BUCKET} already exists"
else
  gcloud storage buckets create "gs://${BUCKET}" \
    --project "$PROJECT" --location "$REGION" \
    --uniform-bucket-level-access --public-access-prevention
  gcloud storage buckets update "gs://${BUCKET}" --versioning
fi

echo "Next: cd infra && terraform init -backend-config=\"bucket=${BUCKET}\""
