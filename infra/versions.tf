terraform {
  required_version = ">= 1.6"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = ">= 6.0, < 8.0"
    }
  }

  # State lives in a versioned GCS bucket created once by bootstrap.sh.
  # Bucket name is passed at init time: terraform init -backend-config="bucket=<project>-tfstate"
  backend "gcs" {
    prefix = "aphelion"
  }
}

provider "google" {
  project = var.project_id
  region  = var.region

  # Needed so billing-budget API calls made with user credentials bill quota to this project.
  user_project_override = true
  billing_project       = var.project_id
}

data "google_project" "this" {}
