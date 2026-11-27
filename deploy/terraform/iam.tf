resource "google_service_account" "deployer" {
  account_id   = "clouddesk-deployer"
  display_name = "CloudDesk GitHub deployer"
  depends_on   = [google_project_service.required]
}

resource "google_service_account" "ticket" {
  account_id   = "clouddesk-ticket"
  display_name = "CloudDesk ticket service"
  depends_on   = [google_project_service.required]
}

resource "google_service_account" "assistant" {
  account_id   = "clouddesk-assistant"
  display_name = "CloudDesk assistant"
  depends_on   = [google_project_service.required]
}

resource "google_service_account" "portal" {
  account_id   = "clouddesk-portal"
  display_name = "CloudDesk portal"
  depends_on   = [google_project_service.required]
}

resource "google_iam_workload_identity_pool" "github" {
  workload_identity_pool_id = "clouddesk-github"
  display_name              = "CloudDesk GitHub"
  description               = "GitHub Actions for CloudDesk. Tokens are issued for main only."
  depends_on                = [google_project_service.required]
}

resource "google_iam_workload_identity_pool_provider" "github" {
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = "github"
  display_name                       = "GitHub"
  attribute_condition                = "assertion.repository == \"${var.github_repository}\" && assertion.ref == \"refs/heads/main\""
  attribute_mapping = {
    "google.subject"       = "assertion.sub"
    "attribute.repository" = "assertion.repository"
    "attribute.ref"        = "assertion.ref"
  }
  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

resource "google_service_account_iam_member" "deployer_wif" {
  service_account_id = google_service_account.deployer.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.github.name}/attribute.repository/${var.github_repository}"
}

resource "google_service_account_iam_member" "deployer_self_token" {
  service_account_id = google_service_account.deployer.name
  role               = "roles/iam.serviceAccountTokenCreator"
  member             = "serviceAccount:${google_service_account.deployer.email}"
}

resource "google_artifact_registry_repository_iam_member" "deployer_push" {
  location   = google_artifact_registry_repository.clouddesk.location
  repository = google_artifact_registry_repository.clouddesk.repository_id
  role       = "roles/artifactregistry.writer"
  member     = "serviceAccount:${google_service_account.deployer.email}"
}

resource "google_project_iam_member" "deployer_run" {
  project = var.project_id
  role    = "roles/run.developer"
  member  = "serviceAccount:${google_service_account.deployer.email}"
}

resource "google_project_iam_member" "ticket_trace" {
  project = var.project_id
  role    = "roles/cloudtrace.agent"
  member  = "serviceAccount:${google_service_account.ticket.email}"
}

resource "google_project_iam_member" "assistant_trace" {
  project = var.project_id
  role    = "roles/cloudtrace.agent"
  member  = "serviceAccount:${google_service_account.assistant.email}"
}

resource "google_project_iam_member" "portal_trace" {
  project = var.project_id
  role    = "roles/cloudtrace.agent"
  member  = "serviceAccount:${google_service_account.portal.email}"
}

resource "google_service_account_iam_member" "deployer_act_as_ticket" {
  service_account_id = google_service_account.ticket.name
  role               = "roles/iam.serviceAccountUser"
  member             = "serviceAccount:${google_service_account.deployer.email}"
}

resource "google_service_account_iam_member" "deployer_act_as_assistant" {
  service_account_id = google_service_account.assistant.name
  role               = "roles/iam.serviceAccountUser"
  member             = "serviceAccount:${google_service_account.deployer.email}"
}

resource "google_service_account_iam_member" "deployer_act_as_portal" {
  service_account_id = google_service_account.portal.name
  role               = "roles/iam.serviceAccountUser"
  member             = "serviceAccount:${google_service_account.deployer.email}"
}

resource "google_spanner_database_iam_member" "ticket_user" {
  instance = var.spanner_instance
  database = var.spanner_database
  role     = "roles/spanner.databaseUser"
  member   = "serviceAccount:${google_service_account.ticket.email}"
}

resource "google_spanner_database_iam_member" "assistant_user" {
  instance = var.spanner_instance
  database = var.spanner_database
  role     = "roles/spanner.databaseUser"
  member   = "serviceAccount:${google_service_account.assistant.email}"
}

resource "google_pubsub_topic_iam_member" "ticket_publish_created" {
  topic  = google_pubsub_topic.ticket_created.name
  role   = "roles/pubsub.publisher"
  member = "serviceAccount:${google_service_account.ticket.email}"
}

resource "google_pubsub_topic_iam_member" "ticket_publish_updated" {
  topic  = google_pubsub_topic.ticket_updated.name
  role   = "roles/pubsub.publisher"
  member = "serviceAccount:${google_service_account.ticket.email}"
}

resource "google_secret_manager_secret_iam_member" "ticket_read_database" {
  secret_id = google_secret_manager_secret.spanner_database.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.ticket.email}"
}

resource "google_pubsub_subscription_iam_member" "deployer_pull_created" {
  subscription = google_pubsub_subscription.ticket_created_delivery.name
  role         = "roles/pubsub.subscriber"
  member       = "serviceAccount:${google_service_account.deployer.email}"
}

resource "google_pubsub_subscription_iam_member" "deployer_pull_updated" {
  subscription = google_pubsub_subscription.ticket_updated_delivery.name
  role         = "roles/pubsub.subscriber"
  member       = "serviceAccount:${google_service_account.deployer.email}"
}
