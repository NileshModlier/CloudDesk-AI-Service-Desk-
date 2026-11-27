resource "google_artifact_registry_repository" "clouddesk" {
  location      = var.region
  repository_id = "clouddesk"
  format        = "DOCKER"
  description   = "CloudDesk service images"
  depends_on    = [google_project_service.required]
}

resource "google_secret_manager_secret" "spanner_database" {
  secret_id = "clouddesk-spanner-database"
  replication {
    auto {}
  }
  depends_on = [google_project_service.required]
}

resource "google_secret_manager_secret_version" "spanner_database" {
  secret      = google_secret_manager_secret.spanner_database.id
  secret_data = var.spanner_database
}

resource "google_pubsub_topic" "ticket_created" {
  name       = "ticket.created"
  depends_on = [google_project_service.required]
}

resource "google_pubsub_topic" "ticket_updated" {
  name       = "ticket.updated"
  depends_on = [google_project_service.required]
}

resource "google_pubsub_subscription" "ticket_created_delivery" {
  name  = "ticket.created.delivery"
  topic = google_pubsub_topic.ticket_created.id

  ack_deadline_seconds       = 30
  message_retention_duration = "86400s"
  expiration_policy {
    ttl = ""
  }
}

resource "google_pubsub_subscription" "ticket_updated_delivery" {
  name  = "ticket.updated.delivery"
  topic = google_pubsub_topic.ticket_updated.id

  ack_deadline_seconds       = 30
  message_retention_duration = "86400s"
  expiration_policy {
    ttl = ""
  }
}
