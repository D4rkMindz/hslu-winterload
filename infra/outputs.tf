output "service_account_email" {
  description = "Pass to `gcloud iam service-accounts keys create --iam-account=...`."
  value       = google_service_account.pipeline.email
}

output "dataset" {
  description = "Fully qualified dataset id, i.e. GCP_PROJECT_ID.BIGQUERY_DATASET."
  value       = "${google_bigquery_dataset.offline_store.project}.${google_bigquery_dataset.offline_store.dataset_id}"
}

output "dev_dataset" {
  description = "Fully qualified dev dataset id for local runs, filled by `make dev-data`."
  value       = "${google_bigquery_dataset.dev.project}.${google_bigquery_dataset.dev.dataset_id}"
}

output "ui_service_account_key" {
  description = "Base64 JSON key of winterload-ui, read by `make ui-key`."
  value       = google_service_account_key.ui.private_key
  sensitive   = true
}
