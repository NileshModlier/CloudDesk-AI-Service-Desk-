output "workload_identity_provider" {
  description = "Value for the GitHub variable WIF_PROVIDER."
  value       = google_iam_workload_identity_pool_provider.github.name
}

output "deployer_service_account" {
  description = "Value for the GitHub variable DEPLOYER_SERVICE_ACCOUNT."
  value       = google_service_account.deployer.email
}

output "ticket_url" {
  value = google_cloud_run_v2_service.ticket.uri
}

output "assistant_url" {
  value = google_cloud_run_v2_service.assistant.uri
}

output "portal_url" {
  value = google_cloud_run_v2_service.portal.uri
}

output "spanner_database" {
  value = local.spanner_db
}
