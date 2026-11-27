resource "google_cloud_run_v2_service" "ticket" {
  name     = "clouddesk-ticket"
  location = var.region
  ingress  = "INGRESS_TRAFFIC_ALL"

  template {
    service_account = google_service_account.ticket.email
    scaling {
      min_instance_count = 0
      max_instance_count = 4
    }
    containers {
      name       = "ticket"
      depends_on = ["collector"]
      image      = local.ticket_image
      ports {
        container_port = 8080
      }
      resources {
        limits = {
          cpu    = "1"
          memory = "1Gi"
        }
      }
      env {
        name  = "SPRING_CLOUD_GCP_PROJECT_ID"
        value = var.project_id
      }
      env {
        name  = "SPRING_CLOUD_GCP_SPANNER_INSTANCE_ID"
        value = var.spanner_instance
      }
      env {
        name = "SPRING_CLOUD_GCP_SPANNER_DATABASE"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.spanner_database.secret_id
            version = "latest"
          }
        }
      }
      env {
        name  = "MANAGEMENT_OTLP_TRACING_EXPORT_ENABLED"
        value = "true"
      }
      env {
        name  = "MANAGEMENT_OTLP_TRACING_ENDPOINT"
        value = "http://127.0.0.1:4318/v1/traces"
      }
      startup_probe {
        http_get {
          path = "/health"
          port = 8080
        }
        period_seconds    = 10
        timeout_seconds   = 5
        failure_threshold = 6
      }
    }
    containers {
      name  = "collector"
      image = local.collector_image
      resources {
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
      }
      env {
        name  = "GOOGLE_CLOUD_PROJECT"
        value = var.project_id
      }
    }
  }

  depends_on = [
    google_project_service.required,
    google_secret_manager_secret_iam_member.ticket_read_database,
    google_pubsub_topic_iam_member.ticket_publish_created,
    google_pubsub_topic_iam_member.ticket_publish_updated,
    google_spanner_database_iam_member.ticket_user,
  ]
  lifecycle {
    ignore_changes = [
      template[0].containers[0].image,
      client,
      client_version,
    ]
  }
}

resource "google_cloud_run_v2_service" "assistant" {
  name     = "clouddesk-assistant"
  location = var.region
  ingress  = "INGRESS_TRAFFIC_ALL"

  template {
    service_account = google_service_account.assistant.email
    scaling {
      min_instance_count = 0
      max_instance_count = 4
    }
    containers {
      name       = "assistant"
      depends_on = ["collector"]
      image      = local.assist_image
      ports {
        container_port = 8080
      }
      resources {
        limits = {
          cpu    = "1"
          memory = "1Gi"
        }
      }
      env {
        name  = "TICKET_API_URL"
        value = "${google_cloud_run_v2_service.ticket.uri}/api"
      }
      env {
        name  = "CLOUD_RUN_AUTH"
        value = "true"
      }
      env {
        name  = "ASSISTANT_AUDIT"
        value = "spanner"
      }
      env {
        name  = "SPANNER_PROJECT"
        value = var.project_id
      }
      env {
        name  = "SPANNER_INSTANCE"
        value = var.spanner_instance
      }
      env {
        name  = "SPANNER_DATABASE"
        value = var.spanner_database
      }
      env {
        name  = "OTEL_EXPORT_ENABLED"
        value = "true"
      }
      env {
        name  = "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT"
        value = "http://127.0.0.1:4318/v1/traces"
      }
      env {
        name  = "OTEL_SERVICE_NAME"
        value = "clouddesk-assistant"
      }
      startup_probe {
        http_get {
          path = "/health"
          port = 8080
        }
        period_seconds    = 10
        timeout_seconds   = 5
        failure_threshold = 6
      }
    }
    containers {
      name  = "collector"
      image = local.collector_image
      resources {
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
      }
      env {
        name  = "GOOGLE_CLOUD_PROJECT"
        value = var.project_id
      }
    }
  }

  depends_on = [google_project_service.required]
  lifecycle {
    ignore_changes = [
      template[0].containers[0].image,
      client,
      client_version,
    ]
  }
}

resource "google_cloud_run_v2_service" "portal" {
  name     = "clouddesk-portal"
  location = var.region
  ingress  = "INGRESS_TRAFFIC_ALL"

  template {
    service_account = google_service_account.portal.email
    scaling {
      min_instance_count = 0
      max_instance_count = 4
    }
    containers {
      name       = "portal"
      depends_on = ["collector"]
      image      = local.portal_image
      ports {
        container_port = 8080
      }
      resources {
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
      }
      env {
        name  = "TICKET_API_URL"
        value = "${google_cloud_run_v2_service.ticket.uri}/api"
      }
      env {
        name  = "ASSISTANT_API_URL"
        value = google_cloud_run_v2_service.assistant.uri
      }
      env {
        name  = "CLOUD_RUN_AUTH"
        value = "true"
      }
      env {
        name  = "OTEL_EXPORT_ENABLED"
        value = "true"
      }
      env {
        name  = "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT"
        value = "http://127.0.0.1:4318/v1/traces"
      }
      env {
        name  = "OTEL_SERVICE_NAME"
        value = "clouddesk-portal"
      }
      startup_probe {
        http_get {
          path = "/health"
          port = 8080
        }
        period_seconds    = 10
        timeout_seconds   = 5
        failure_threshold = 6
      }
    }
    containers {
      name  = "collector"
      image = local.collector_image
      resources {
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
      }
      env {
        name  = "GOOGLE_CLOUD_PROJECT"
        value = var.project_id
      }
    }
  }

  depends_on = [google_project_service.required]
  lifecycle {
    ignore_changes = [
      template[0].containers[0].image,
      client,
      client_version,
    ]
  }
}

resource "google_cloud_run_v2_service_iam_member" "portal_invokes_ticket" {
  name     = google_cloud_run_v2_service.ticket.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.portal.email}"
}

resource "google_cloud_run_v2_service_iam_member" "assistant_invokes_ticket" {
  name     = google_cloud_run_v2_service.ticket.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.assistant.email}"
}

resource "google_cloud_run_v2_service_iam_member" "portal_invokes_assistant" {
  name     = google_cloud_run_v2_service.assistant.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.portal.email}"
}

resource "google_cloud_run_v2_service_iam_member" "deployer_invokes_ticket" {
  name     = google_cloud_run_v2_service.ticket.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.deployer.email}"
}

resource "google_cloud_run_v2_service_iam_member" "deployer_invokes_assistant" {
  name     = google_cloud_run_v2_service.assistant.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.deployer.email}"
}

resource "google_cloud_run_v2_service_iam_member" "deployer_invokes_portal" {
  name     = google_cloud_run_v2_service.portal.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.deployer.email}"
}

resource "google_cloud_run_v2_service_iam_member" "portal_public" {
  name     = google_cloud_run_v2_service.portal.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "allUsers"
}
