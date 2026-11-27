# CloudDesk deployment

CloudDesk runs as three Cloud Run services. GitHub Actions builds and tests them, pushes images to Artifact Registry, and deploys a new revision. Sign-in uses Workload Identity Federation. There is no JSON service-account key.

| Service | Cloud Run name | Image | Calls |
| --- | --- | --- | --- |
| Ticket API | `clouddesk-ticket` | `ticket-service` | Cloud Spanner and Pub/Sub |
| Assistant | `clouddesk-assistant` | `assistant` | Ticket API, and Spanner for `AssistantActions` |
| Portal | `clouddesk-portal` | `portal` | Ticket API and assistant |

The portal is the only service agents can open without an identity token. The ticket API and the assistant accept calls from the portal service account, the assistant service account (ticket API only), and the deployer service account used by the smoke test.

Pub/Sub topics are `ticket.created` and `ticket.updated`. Pull subscriptions `ticket.created.delivery` and `ticket.updated.delivery` are for the event check. The ticket service publishes. It does not create topics in Cloud Run.

Spanner is not created by this stack. The instance and database already exist and already have the M1 schema. The database id is stored in Secret Manager as `clouddesk-spanner-database` and mounted into the ticket service. The assistant reads the same database id from an environment variable.

## One-time setup

Install the Google Cloud SDK and Terraform 1.6 or newer. Authenticate as a person who can administer the project. The GitHub deployer does not have that access.

```text
gcloud auth login
gcloud config set project PROJECT_ID
```

Build the first images. Cloud Run needs an image before Terraform can create the services. From the repository root, with Artifact Registry already available, or after the first `terraform apply -target=google_artifact_registry_repository.clouddesk`:

```text
gcloud auth configure-docker REGION-docker.pkg.dev
docker build -t REGION-docker.pkg.dev/PROJECT_ID/clouddesk/ticket-service:bootstrap ticket-service
docker build -t REGION-docker.pkg.dev/PROJECT_ID/clouddesk/assistant:bootstrap assistant
docker build -t REGION-docker.pkg.dev/PROJECT_ID/clouddesk/portal:bootstrap portal
docker build -t REGION-docker.pkg.dev/PROJECT_ID/clouddesk/otel-collector:bootstrap deploy/otel
docker push REGION-docker.pkg.dev/PROJECT_ID/clouddesk/ticket-service:bootstrap
docker push REGION-docker.pkg.dev/PROJECT_ID/clouddesk/assistant:bootstrap
docker push REGION-docker.pkg.dev/PROJECT_ID/clouddesk/portal:bootstrap
docker push REGION-docker.pkg.dev/PROJECT_ID/clouddesk/otel-collector:bootstrap
```

If the repository does not exist yet, create it first:

```text
cd deploy/terraform
terraform init
terraform apply -target=google_project_service.required -target=google_artifact_registry_repository.clouddesk
```

Then push the bootstrap images and apply the rest:

```text
terraform apply -var="project_id=PROJECT_ID" -var="region=REGION" -var="github_repository=OWNER/NAME"
```

`github_repository` is the GitHub repository that is allowed to deploy, such as `acme/clouddesk`. Federation accepts tokens only when `assertion.ref` is `refs/heads/main` and the repository matches.

Terraform writes state that includes the database id. Do not commit `terraform.tfstate`.

Copy the outputs into GitHub Actions variables on that repository. These are variables, not secrets, and they are not keys:

| Variable | Output |
| --- | --- |
| `WIF_PROVIDER` | `workload_identity_provider` |
| `DEPLOYER_SERVICE_ACCOUNT` | `deployer_service_account` |
| `GCP_PROJECT` | the project id |
| `GCP_REGION` | the region |
| `SMOKE_CUSTOMER_ID` | an active customer id in the Spanner database, used by the live event check |

Seed that customer, and the agents the desk needs, with the M1 loader pointed at the real database before expecting the smoke ticket to succeed.

## What each identity can do

`clouddesk-deployer` is the GitHub service account.

- Push images to the `clouddesk` Artifact Registry repository.
- Deploy Cloud Run revisions (`roles/run.developer`). This role cannot change who may invoke a service.
- Act as the three runtime service accounts.
- Mint an identity token for itself, so the smoke test can call private services.
- Pull the two delivery subscriptions.

`clouddesk-ticket` can use the Spanner database, publish the two topics, read the database secret, and write traces.

`clouddesk-assistant` can use the Spanner database, invoke the ticket service, and write traces.

`clouddesk-portal` can invoke the ticket service and the assistant, and write traces. It has no Spanner or Pub/Sub access.

No identity in this stack is granted `roles/owner`, `roles/editor`, or a project-wide token creator role.

## Pipeline

`.github/workflows/clouddesk.yml` runs on pull requests and on `main`.

1. **Test.** Ticket service (`mvn test`), assistant, deployment checks, and portal component tests.
2. **Containerize.** On `main`, authenticate with Workload Identity Federation, build the three images, and push them tagged with the commit SHA.
3. **Deploy.** Update the app container on each Cloud Run service to that image. The collector sidecar and the environment variables stay as Terraform set them.
4. **Verify.** Call `/health` on each service, then create a low-priority general ticket and wait for `ticket.created` on `ticket.created.delivery`.

Pull requests stop after the tests. They cannot obtain cloud credentials.

Local deployment checks, from `deploy`:

```text
python -m pytest
```

After a main deployment, the same checks the pipeline runs are:

```text
python smoke.py --ticket TICKET_URL --assistant ASSISTANT_URL --portal PORTAL_URL
python event_delivery.py --ticket TICKET_URL --customer CUSTOMER_ID
```

Set `SMOKE_USE_GCLOUD=true` so the smoke script asks `gcloud` for an identity token. If `SMOKE_CUSTOMER_ID` is empty, the event script reports that the live delivery check was not run. The unit check that a `ticket.created` message must carry the `eventType` attribute and the ticket fields still runs in the test job.

## Local services and Cloud Run

`mvn spring-boot:run` in `ticket-service` uses the `local` profile and the emulators. The container does not. It listens on `PORT` and uses Application Default Credentials from the Cloud Run service account.

The assistant listens on `PORT` (8090 when the variable is unset). On Cloud Run, `CLOUD_RUN_AUTH=true` makes it send an identity token to the ticket service. The portal does the same for both upstreams. Leave that variable unset locally.

Health routes are `/health` on each service. They report `status` and `service` only.

## Traces

Each Cloud Run service runs an OpenTelemetry Collector beside the app. The app exports OTLP to `http://127.0.0.1:4318/v1/traces`. The collector writes that trace to Cloud Trace with `roles/cloudtrace.agent` on the runtime service account. The portal sends W3C `traceparent` to the assistant and the ticket service, and the assistant sends it on to the ticket service, so one Cloud Trace trace covers the desk call.

Export is off unless the process is told to export. Locally, leave the variables unset. To watch spans on your machine, start the collector in `docker-compose.yml` and set:

```text
OTEL_EXPORT_ENABLED=true
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://127.0.0.1:4318/v1/traces
MANAGEMENT_OTLP_TRACING_EXPORT_ENABLED=true
MANAGEMENT_OTLP_TRACING_ENDPOINT=http://127.0.0.1:4318/v1/traces
```

The ticket service reads the `MANAGEMENT_` variables. The portal and the assistant read the `OTEL_` variables. The local collector prints spans. It does not send them to Google Cloud.
