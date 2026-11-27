# CloudDesk

CloudDesk is a service desk for support agents. A Next.js portal sits on a Java ticket API and a human-approved assistant. Tickets live in Cloud Spanner. Changes are published to Pub/Sub after the database commit. Agents review every proposed reply, queue move, and priority change before it is applied.

The cloud shape is three Cloud Run services, Workload Identity Federation for GitHub Actions, and an OpenTelemetry Collector beside each service that writes one distributed trace to Cloud Trace.

## What is in the box

| Piece | Where | Role |
| --- | --- | --- |
| Spanner schema and seed | `spanner/` | 50 customers, 8 agents, 300 tickets |
| Ticket API | `ticket-service/` | Java 21, Spring Boot, Spanner, Pub/Sub |
| Agent portal | `portal/` | Next.js queue, ticket, comments, approvals |
| Assistant | `assistant/` | LangGraph tools, interrupt, human review, audit |
| Deployment | `deploy/terraform/`, `.github/workflows/clouddesk.yml` | Cloud Run, Artifact Registry, Secret Manager, WIF |
| Traces | `deploy/otel/` | Collector config for Cloud Trace and for a local debug collector |
| Evaluation | `assistant/clouddesk_assistant/evaluation.py` | Routing, reply, tool, approval, and safety gates |
| Case study | `case-study/` | Recruiter site. On Vercel, set the project root to `case-study`. |

## Read next

- [Case study site](case-study/) — run it with `npm install` and `npm run dev` inside that directory
- [Portfolio summary](docs/project_completion.md)
- [Architecture](docs/architecture.md)
- [Five-minute demo](docs/demo_script.md)
- [Interview guide](docs/interview_guide.md)
- [Resume metrics](docs/resume_metrics.md)
- [API contract](docs/api-contract.md)
- [Deployment](docs/deployment.md)
- [Schema](docs/schema.md)

## Run it locally

Java 21, Python 3.13, Node 22, and Docker are enough for the emulators.

```text
docker compose up -d
.\.venv\Scripts\python.exe -m spanner.run_local
```

From `ticket-service`:

```text
mvn spring-boot:run
```

That uses the `local` profile and the emulators on ports 9010 and 8085. The API listens on 8080.

From `assistant`, with its virtualenv:

```text
$env:TICKET_API_URL = "http://127.0.0.1:8080/api"
python -m clouddesk_assistant
```

The assistant listens on 8090. From `portal`:

```text
$env:TICKET_API_URL = "http://127.0.0.1:8080/api"
$env:ASSISTANT_API_URL = "http://127.0.0.1:8090"
npm run dev
```

Open `http://127.0.0.1:3000`. Sign in with an agent email from the seed and the local password `desk`. Leave `CLOUD_RUN_AUTH` unset on a laptop. The [demo script](docs/demo_script.md) is the path to walk, including how to print a distributed trace from the local collector.

## Tests

```text
mvn test
python -m pytest
npm test
```

Run those from `ticket-service`, then `assistant` and `deploy`, then `portal`. `portal` also has `npm run test:e2e` for the Playwright path. The repository holds 56 tests: 27 ticket-service, 11 assistant, 10 portal, 7 deployment, and 1 Playwright path. GitHub Actions runs the first 55. The two ticket-service emulator tests start Testcontainers and need Docker.
