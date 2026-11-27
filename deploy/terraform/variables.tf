variable "project_id" {
  type        = string
  description = "GCP project that hosts CloudDesk. No JSON key is used."
}

variable "region" {
  type        = string
  description = "Region for Artifact Registry and Cloud Run."
  default     = "us-central1"
}

variable "github_repository" {
  type        = string
  description = "GitHub repository allowed to deploy, as owner/name."
}

variable "spanner_instance" {
  type        = string
  description = "Existing Cloud Spanner instance. This stack does not create the instance."
  default     = "clouddesk"
}

variable "spanner_database" {
  type        = string
  description = "Existing Cloud Spanner database that already has the M1 schema."
  default     = "servicedesk"
}

variable "image_tag" {
  type        = string
  description = "Image tag used on the first apply. Later revisions are updated by GitHub Actions."
  default     = "bootstrap"
}
