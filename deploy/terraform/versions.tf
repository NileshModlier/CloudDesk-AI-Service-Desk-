terraform {
  required_version = ">= 1.6.0"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

locals {
  services = [
    "artifactregistry.googleapis.com",
    "run.googleapis.com",
    "secretmanager.googleapis.com",
    "pubsub.googleapis.com",
    "iam.googleapis.com",
    "iamcredentials.googleapis.com",
    "spanner.googleapis.com",
    "cloudtrace.googleapis.com",
  ]
  registry        = "${var.region}-docker.pkg.dev/${var.project_id}/clouddesk"
  ticket_image    = "${local.registry}/ticket-service:${var.image_tag}"
  assist_image    = "${local.registry}/assistant:${var.image_tag}"
  portal_image    = "${local.registry}/portal:${var.image_tag}"
  collector_image = "${local.registry}/otel-collector:bootstrap"
  spanner_db    = "projects/${var.project_id}/instances/${var.spanner_instance}/databases/${var.spanner_database}"
}

resource "google_project_service" "required" {
  for_each           = toset(local.services)
  service            = each.value
  disable_on_destroy = false
}
