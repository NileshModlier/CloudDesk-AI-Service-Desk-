# Deployment Guide

**From an empty Google Cloud project to three Cloud Run services**

> **Evidence boundary.** Nothing in this guide has been run against a real project. The Terraform (`deploy/terraform`, Google provider `~> 6.0`, Terraform ≥ 1.6) and workflow are **defined, not applied**. No `terraform plan` was run for this documentation. The steps are derived from the code and `docs/deployment.md`. **Don't expose this stack to the internet until F1 is fixed:** the public portal currently forwards unauthenticated requests to the private services ([SECURITY_MODEL.md](SECURITY_MODEL.md)).

---

## 1. What gets created

```mermaid
flowchart TD
  subgraph tf [Terraform creates]
    APIs[8 APIs enabled]
    AR[Artifact Registry repo clouddesk]
    SA[4 service accounts<br/>deployer · ticket · assistant · portal]
    WIF[WIF pool clouddesk-github + provider github<br/>condition: repo match AND ref = refs/heads/main]
    SEC[Secret clouddesk-spanner-database]
    PS[Topics ticket.created, ticket.updated<br/>subs *.delivery]
    RUN[3 Cloud Run v2 services + collector sidecars]
    IAM[IAM bindings · portal allUsers invoker]
  end
  subgraph pre [Must already exist]
    SP[(Spanner instance clouddesk<br/>database servicedesk with schema)]
    IMG[Bootstrap images in Artifact Registry]
  end
  pre --> RUN
```

| Not created by Terraform | Why it matters |
| --- | --- |
| Spanner instance and database | You create them, and you pay for them while they exist |
| Schema and seed data | `spanner/schema.sql` must be applied. The repository's seed runner targets the emulator only |
| Bootstrap images | Cloud Run needs an image before a service can be created |
| Terraform state backend | State is local by default and contains the database id. Use a GCS backend |

## 2. Prerequisites

| Tool | Version |
| --- | --- |
| Google Cloud SDK | Current |
| Terraform | ≥ 1.6 |
| Docker | With buildx for `linux/amd64` images |
| A GitHub repository | `OWNER/NAME`, default branch `main` |
| A person with project Owner (or equivalent) | Only for the one-time setup. The CI deployer never gets these rights |

## 3. One-time setup

### Step 1. Project and Spanner

```bash
gcloud auth login
gcloud config set project PROJECT_ID
gcloud services enable spanner.googleapis.com

gcloud spanner instances create clouddesk \
  --config=regional-REGION --description="CloudDesk" --processing-units=100
gcloud spanner databases create servicedesk \
  --instance=clouddesk --ddl-file=spanner/schema.sql
```

100 processing units is the smallest regional size and fine for a demo. Turn on point-in-time recovery if the data matters (`ALTER DATABASE servicedesk SET OPTIONS (version_retention_period = '7d')`).

**Seed data.** `python -m spanner.run_local` recreates and seeds the **emulator** only. To seed a real database, call `spanner.seed.build_world()` and `insert_world(database, world)` from a short script with a real `Database` handle. Don't point the emulator runner at a real database: it drops and recreates the database.

### Step 2. Registry and bootstrap images

```bash
cd deploy/terraform
terraform init
terraform apply -var project_id=PROJECT_ID -var region=REGION -var github_repository=OWNER/NAME \
  -target=google_project_service.required -target=google_artifact_registry_repository.clouddesk

cd ../..
gcloud auth configure-docker REGION-docker.pkg.dev
R=REGION-docker.pkg.dev/PROJECT_ID/clouddesk
docker build -t $R/ticket-service:bootstrap ticket-service
docker build -t $R/assistant:bootstrap      assistant
docker build -t $R/portal:bootstrap         portal
docker build -t $R/otel-collector:bootstrap deploy/otel
for i in ticket-service assistant portal otel-collector; do docker push $R/$i:bootstrap; done
```

Build for `linux/amd64` if you're on Apple silicon (`docker buildx build --platform linux/amd64 …`).

### Step 3. Everything else

```bash
cd deploy/terraform
terraform apply -var project_id=PROJECT_ID -var region=REGION -var github_repository=OWNER/NAME
terraform output
```

### Step 4. GitHub Actions variables

These are **variables**, not secrets. None is a credential.

| Variable | Value |
| --- | --- |
| `WIF_PROVIDER` | `terraform output -raw workload_identity_provider` |
| `DEPLOYER_SERVICE_ACCOUNT` | `terraform output -raw deployer_service_account` |
| `GCP_PROJECT` | Project id |
| `GCP_REGION` | Region |
| `SMOKE_CUSTOMER_ID` | An active customer id in the real database. Leave empty to skip the live event check |

### Step 5. First pipeline run

Push to `main`. The workflow tests, builds three images tagged with the commit SHA, updates each service's app container, then runs the smoke and delivery checks ([CI_CD.md](CI_CD.md)).

## 4. Runtime configuration

| Service | Variable | Value in Terraform |
| --- | --- | --- |
| Ticket | `SPRING_CLOUD_GCP_PROJECT_ID`, `SPRING_CLOUD_GCP_SPANNER_INSTANCE_ID` | Project, `clouddesk` |
| Ticket | `SPRING_CLOUD_GCP_SPANNER_DATABASE` | From Secret Manager `clouddesk-spanner-database:latest` |
| Ticket | `MANAGEMENT_OTLP_TRACING_EXPORT_ENABLED`, `MANAGEMENT_OTLP_TRACING_ENDPOINT` | `true`, `http://127.0.0.1:4318/v1/traces` |
| Assistant | `TICKET_API_URL` | `<ticket uri>/api` |
| Assistant | `CLOUD_RUN_AUTH` | `true` (send ID tokens) |
| Assistant | `ASSISTANT_AUDIT`, `SPANNER_PROJECT`, `SPANNER_INSTANCE`, `SPANNER_DATABASE` | `spanner`, project, instance, database |
| Assistant, Portal | `OTEL_EXPORT_ENABLED`, `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`, `OTEL_SERVICE_NAME` | `true`, localhost collector, service name |
| Portal | `TICKET_API_URL`, `ASSISTANT_API_URL`, `CLOUD_RUN_AUTH` | Upstream URLs, `true` |
| All | `PORT` | Set by Cloud Run (8080) |

| Service | CPU and memory (app + collector) | Instances | Probe |
| --- | --- | --- | --- |
| Ticket | 1 vCPU, 1 GiB + 1 vCPU, 512 MiB | 0–4 | Startup `GET /health`, every 10 s, 6 failures |
| Assistant | 1 vCPU, 1 GiB + 1 vCPU, 512 MiB | 0–4 | Same |
| Portal | 1 vCPU, 512 MiB + 1 vCPU, 512 MiB | 0–4 | Same |

Three configuration traps:

- **Leave `CLOUD_RUN_AUTH` unset locally.** With it unset, local calls stay anonymous. On Cloud Run it must be `true`, or the private services reject the portal and assistant.
- **Never set an emulator host in production.** The repository's case-study page notes that Spring treats an *empty* emulator host as enabled, so the production config omits the property entirely. Only the `local` profile sets it.
- **Always set the portal's `TICKET_API_URL`.** If it's missing, the portal doesn't fail. It silently serves its in-memory fixture desk, which looks like a working app with fake data (F22). A startup check that refuses to run without it in production would catch this.

## 5. Verify

```bash
cd deploy
SMOKE_USE_GCLOUD=true python smoke.py --ticket TICKET_URL --assistant ASSISTANT_URL --portal PORTAL_URL
python event_delivery.py --ticket TICKET_URL --customer CUSTOMER_ID
gcloud run services describe clouddesk-ticket --region REGION --format='value(status.latestReadyRevisionName)'
```

Then open the portal, sign in, request a reply, and approve it. In Cloud Trace, search for the `clouddesk-portal` service and confirm the trace contains assistant and ticket spans.

## 6. Roll back

```bash
gcloud run revisions list --service clouddesk-ticket --region REGION
gcloud run services update-traffic clouddesk-ticket --region REGION --to-revisions PREVIOUS_REVISION=100
```

Repeat for the assistant and portal if needed. Database changes aren't versioned by this stack: schema changes must be backwards-compatible with the previous revision (expand, then contract).

**Assistant caveat (F2).** Rolling back or redeploying the assistant discards every pending proposal, because the review state is in memory. Announce a deploy window, or make the checkpointer durable first.

## 7. Tear down

```bash
cd deploy/terraform && terraform destroy -var project_id=PROJECT_ID -var region=REGION -var github_repository=OWNER/NAME
gcloud spanner databases delete servicedesk --instance=clouddesk
gcloud spanner instances delete clouddesk
```

Enabled APIs stay enabled (`disable_on_destroy = false`).

## 8. Before calling it production

| # | Item | Finding |
| ---: | --- | --- |
| 1 | Put real authentication in front of the portal (IAP or OIDC), with server-side sessions and an allowlisted proxy | F1 |
| 2 | Enforce role and team rules in the ticket API and assistant from a verified identity | F4 |
| 3 | Durable LangGraph checkpointer. List proposals from storage | F2 |
| 4 | Transactional outbox or change stream. Idempotency key on create | F3 |
| 5 | Collector health check, startup probe, `memory_limiter`, `resourcedetection` | F9 |
| 6 | SLOs, alerting, structured logs with trace ids | F10 |
| 7 | Canary rollout with automatic rollback | F14 |
| 8 | Remote Terraform state, `terraform plan` in CI | F14 |
| 9 | Spanner PITR, backups, fine-grained access for the assistant | F17, F19 |
| 10 | `min_instance_count = 1` on the ticket API, and startup CPU boost for the JVM | F21 |
