# Interview Guide

**100 questions on Cloud Run, Spanner, Pub/Sub, Spring Boot, FastAPI, LangGraph, OpenTelemetry, distributed systems, event-driven architecture, and human-in-the-loop AI, answered from CloudDesk**

> **Evidence boundary.** Answers point at code in the repository. The Google Cloud stack is **defined but never deployed**. Spanner and Pub/Sub ran only as emulators. The assistant is a **deterministic policy, not a language model**. Say this first in an interview: it makes every later answer more credible. Product facts were checked against Google documentation where they drive a design point. Defaults and limits change, so confirm them before quoting numbers.

---

## How to use this guide

Each answer has a **Principle** (what a strong candidate says anywhere) and **In CloudDesk** (the evidence, the trade-off, and what you'd change). Google-style follow-ups usually go "what breaks at 10× or 100×?", "what if that call fails?", and "how do you know?". Each section's last questions cover those.

| # | Topic | Questions |
| ---: | --- | --- |
| 1 | [Cloud Run](#1-cloud-run-q1q10) | Q1–Q10 |
| 2 | [Cloud Spanner](#2-cloud-spanner-q11q20) | Q11–Q20 |
| 3 | [Pub/Sub](#3-pubsub-q21q30) | Q21–Q30 |
| 4 | [Spring Boot](#4-spring-boot-q31q40) | Q31–Q40 |
| 5 | [FastAPI](#5-fastapi-q41q50) | Q41–Q50 |
| 6 | [LangGraph](#6-langgraph-q51q60) | Q51–Q60 |
| 7 | [OpenTelemetry](#7-opentelemetry-q61q70) | Q61–Q70 |
| 8 | [Distributed Systems](#8-distributed-systems-q71q80) | Q71–Q80 |
| 9 | [Event-Driven Architecture](#9-event-driven-architecture-q81q90) | Q81–Q90 |
| 10 | [Human-in-the-Loop AI](#10-human-in-the-loop-ai-q91q100) | Q91–Q100 |

### 60-second pitch

> "CloudDesk is a service desk where an assistant can propose a reply, a queue, or a priority, but nothing is written until a permitted person approves it. Tickets live in Cloud Spanner, interleaved under customers. A Spring Boot API publishes events to Pub/Sub only after the commit. The review loop is a LangGraph graph that pauses on `interrupt()`. Three Cloud Run services share one OpenTelemetry trace through collector sidecars, and CI deploys with Workload Identity Federation, so there are no keys. It's defined in Terraform but not deployed, and the drafter is deterministic. In my own review, the most important finding was that the public portal checks the password in the browser and proxies everything to the private services. That's the first thing I'd fix."

---

## 1. Cloud Run (Q1–Q10)

### Q1. Why Cloud Run for these three services?

**Principle.** Cloud Run runs stateless containers on request-driven autoscaling, including scale to zero, with per-revision rollouts, IAM-based invocation, and no cluster to manage. It suits HTTP services with bursty traffic.

**In CloudDesk.** Portal, assistant, and ticket API are each a Cloud Run v2 service with 0–4 instances, a startup probe on `/health`, and a collector sidecar. The catch: the assistant isn't stateless. Its LangGraph checkpoints are in memory (F2), which conflicts with Cloud Run's model.

### Q2. How would you set concurrency per service?

**Principle.** Concurrency is requests per instance (default 80). Raise it for I/O-bound services with thread or async capacity. Lower it for CPU-bound or single-threaded work, so the autoscaler adds instances instead of queueing.

**In CloudDesk.** The ticket API (servlet threads, mostly waiting on Spanner) suits the default. The assistant holds one process-wide lock around every graph run, so its useful concurrency is 1 (F11). Either set `max_instance_request_concurrency` low so Cloud Run scales out, or remove the global lock.

### Q3. How do you reduce cold starts?

**Principle.** Use min instances for latency-sensitive paths, startup CPU boost, smaller images, and lazy initialisation. For the JVM, consider class-data sharing or native images.

**In CloudDesk.** All services are min 0. A Spring Boot JVM and a Next.js server would pay a cold start on the first request after idle. I'd set `min_instance_count = 1` on the ticket API and portal and enable startup CPU boost. The startup probe (10 s period, 6 failures) already tolerates a slow start.

### Q4. How does one Cloud Run service call a private one?

**Principle.** The caller fetches a Google-signed ID token from the metadata server, with the callee's URL as audience, and sends it as `Authorization: Bearer`. Cloud Run checks the token and `roles/run.invoker` before the request reaches the container.

**In CloudDesk.** `gcp_auth.py` and `cloudRunAuth.ts` fetch tokens for the target origin and cache them for 20 minutes (tokens last an hour). IAM grants invoker to the portal (both services), the assistant (ticket only), and the deployer (smoke test).

### Q5. How do sidecars work, and what did you get wrong?

**Principle.** A Cloud Run service can run several containers in one instance. One receives ingress, and the others share `localhost`. Startup order uses container dependencies, which only work reliably when each dependency has a startup probe.

**In CloudDesk.** The collector listens on `127.0.0.1:4318`, and the app declares `depends_on = ["collector"]`. But the collector has no `health_check` extension or startup probe. Google's collector guide says that extension is required on Cloud Run, so the order isn't enforced (F9).

### Q6. Public versus private: how is ingress set, and what would you change?

**Principle.** Ingress controls where requests may come from (all, internal, or internal plus load balancer). IAM controls who. Defence in depth uses both. Public apps usually sit behind a load balancer with Cloud Armor and IAP.

**In CloudDesk.** All three have ingress "all". Only the portal grants `allUsers`. That would be fine if the portal authenticated users, but it doesn't: it forwards any path with its own token (F1). Fix: IAP on the portal, `internal` ingress on the private services, and server-side authorisation.

### Q7. How would you roll out and roll back safely?

**Principle.** Deploy a new revision with no traffic and a tag, test it, shift a small percentage, watch SLOs, then promote or revert with `update-traffic`.

**In CloudDesk.** CI runs `gcloud run services update --container X --image …:sha`, which sends 100% of traffic immediately, then smoke-tests. I'd use `--no-traffic --tag canary`, then 10%, a metric check, and promote or revert (F14).

### Q8. Why does an in-memory checkpointer break on Cloud Run?

**Principle.** Instances are disposable and requests aren't pinned to them. Session affinity is best-effort. Anything that must outlive a request belongs in external storage.

**In CloudDesk.** A proposal created on instance A lives in A's `MemorySaver`. A decision routed to instance B returns 404 (shown by probe), and scale-to-zero erases every pending proposal (F2). Use a durable checkpointer, or pin `max_instance_count = 1` and `min_instance_count = 1` as a temporary measure.

### Q9. Startup probes versus liveness probes?

**Principle.** A startup probe gates traffic until the container is ready. A liveness probe restarts a container that has stopped responding. Keep health endpoints cheap and free of dependencies, unless you deliberately want readiness to reflect them.

**In CloudDesk.** Each app has an HTTP startup probe on `/health`, which returns `{status, service}` and checks no dependencies. There's no liveness probe. I'd add one, and give the collector a startup probe on its health-check port.

### Q10. What happens to background work, such as span export, between requests?

**Principle.** If CPU is allocated only while requests are being served (request-based billing), background threads can be throttled when the instance is idle. Exporters with batch processors may then flush late. Instance-based billing keeps CPU on.

**In CloudDesk.** All three services batch spans in the SDK and again in the collector. I'd verify spans arrive under low traffic after deployment. If they don't, switch these services to always-on CPU, or flush on shutdown.

---

## 2. Cloud Spanner (Q11–Q20)

### Q11. Why Spanner rather than Cloud SQL?

**Principle.** Spanner offers relational schema, SQL, and strongly consistent transactions with horizontal scale and high availability. Cloud SQL is simpler and cheaper for a single-region workload that fits on one primary.

**In CloudDesk.** At 300 tickets, Cloud SQL would do. Spanner was chosen to show the design choices that matter at scale: interleaving, hotspot-free keys, and covering global indexes. I'd say that openly. The schema is built to scale, while the workload is a demo.

### Q12. What does interleaving buy you?

**Principle.** Interleaved child rows are stored with their parent row, by parent-key prefix. Reading a parent and its children is a local range read, and cascade delete follows the hierarchy.

**In CloudDesk.** `Customers ▸ Tickets ▸ {TicketComments, AssistantActions}`. Opening a ticket thread reads one contiguous range. The cost is that cross-customer reads (the queue board, workload) need global indexes, and a very busy customer concentrates writes on one split.

### Q13. How do you avoid hotspots?

**Principle.** Don't lead a key or index with a monotonically increasing value (timestamp, sequence). Use UUIDv4, a hash prefix, or Spanner's bit-reversed sequences.

**In CloudDesk.** All ids are lowercase UUIDv4 strings. `CreatedAt` only appears after equality columns (`Queue, Status, PriorityRank, CreatedAt`), so the queue index doesn't hotspot on time.

### Q14. Global, interleaved, `STORING`, and `NULL_FILTERED` indexes: when do you use each?

**Principle.** Global indexes serve queries across parents. Interleaved indexes serve queries within one parent. `STORING` copies columns so the query avoids a join back to the base table. `NULL_FILTERED` leaves out rows with null key columns.

**In CloudDesk.** `TicketLookup` is global and unique (only the id is known). `CustomerTickets` is interleaved in `Customers`. `QueueStatus` stores exactly the board's columns. `AgentWorkload` is null-filtered, because unassigned tickets are never looked up by agent. The workload query doesn't actually use it (F13).

### Q15. What's tricky about commit timestamps?

**Principle.** `allow_commit_timestamp` columns take the TrueTime commit time, which is consistent with commit order. After a DML statement writes `PENDING_COMMIT_TIMESTAMP()`, that table can't be read again in the same transaction. Commit-timestamp columns also reject future values.

**In CloudDesk.** The service writes with mutations (`Value.COMMIT_TIMESTAMP`) and re-reads in a new transaction. The seed writes history two minutes behind the clock so it's never in the future.

### Q16. Which transaction types do you use, and why?

**Principle.** Read-write transactions take locks and can abort (the client retries the work function). Read-only transactions read a lock-free snapshot. Single-use reads are the simplest strong reads. Partitioned DML is for bulk changes.

**In CloudDesk.** Ticket and comment reads share one read-only transaction, so they're consistent. Every update reads the row inside a read-write transaction, applies the rule to that locked state, and buffers mutations. The lambda is retry-safe, because it only buffers and throws domain errors.

### Q17. Explain TrueTime and external consistency.

**Principle.** TrueTime gives each node a time interval with bounded uncertainty. Spanner waits out that uncertainty before acknowledging a commit, so commit order matches real time across the whole system.

**In CloudDesk.** `UpdatedAt` reflects a global order. Two agents' changes to one ticket have commit timestamps that respect which committed first, which matters for audit and for "latest wins" event consumers.

### Q18. Where would you use stale reads?

**Principle.** Bounded- or exact-staleness reads can be served by the nearest replica without the leader, which lowers latency and load. Use them where slightly old data is acceptable.

**In CloudDesk.** The queue board and the workload card tolerate 10–15 seconds of staleness. The ticket page, every write, and the assistant's authorisation check need strong reads.

### Q19. How do you change the schema in production?

**Principle.** Spanner schema changes are online and can be long-running (index backfills). Use expand-then-contract: add nullable columns or new indexes, deploy code that writes both, backfill, switch reads, then drop the old ones.

**In CloudDesk.** The schema is applied once from `schema.sql`, with no migration tool. I'd add versioned DDL (Liquibase supports Spanner) and run it before app rollout. Adding the email unique indexes would need a uniqueness check first.

### Q20. How would you give the assistant least privilege?

**Principle.** IAM on Spanner is per database. Fine-grained access control adds database roles with table-level privileges.

**In CloudDesk.** The repository notes call `databaseUser` the narrowest predefined role that can insert audit rows. With fine-grained access control: `CREATE ROLE assistant_audit` with `SELECT, INSERT, UPDATE ON TABLE AssistantActions`, plus `roles/spanner.fineGrainedAccessUser` and a conditioned `roles/spanner.databaseRoleUser` (F17).

---

## 3. Pub/Sub (Q21–Q30)

### Q21. What delivery guarantee do you get?

**Principle.** At-least-once by default. Duplicates happen, so consumers must be idempotent. Exactly-once delivery is available for pull subscriptions under conditions, and it still needs idempotent side effects outside Pub/Sub.

**In CloudDesk.** Messages carry no event id, so a consumer can only deduplicate on Pub/Sub's `messageId`, which changes if the publisher retries (F8). I'd add `eventId` and `ticketVersion`.

### Q22. How do you guarantee per-ticket ordering?

**Principle.** Publish with an ordering key and enable message ordering on the subscription. Ordering is per key and costs some throughput and failure handling.

**In CloudDesk.** There's no ordering key today, so two updates to one ticket can arrive reversed. Use `ticketId` as the ordering key and include a version so consumers can drop stale events either way.

### Q23. How do ack deadlines and redelivery work?

**Principle.** A message unacknowledged within the ack deadline (10–600 s) is redelivered. Long handlers extend the deadline (client libraries do this automatically). Nack triggers an immediate redelivery, subject to the retry policy.

**In CloudDesk.** The delivery subscriptions use 30 s. The check pulls with `--auto-ack`, which acknowledges everything it reads, including messages it doesn't care about (F20).

### Q24. What would you add for poison messages?

**Principle.** A dead-letter topic with a maximum number of delivery attempts (5–100), an alert on its backlog, and a replay tool.

**In CloudDesk.** There's none. With real consumers I'd add `ticket.events.dlq`, max attempts 5–10, and an alert on undelivered messages.

### Q25. Push or pull?

**Principle.** Push suits Cloud Run consumers: Pub/Sub calls an HTTPS endpoint with an OIDC token and scales with load. Pull suits high-throughput workers that need flow control, or exactly-once delivery.

**In CloudDesk.** Only pull subscriptions exist, used by the CI check. A real consumer, for example a notifier, would be a Cloud Run service with an authenticated push subscription.

### Q26. How do you replay events?

**Principle.** Subscriptions keep messages for their retention period. Seek to a timestamp or a snapshot to replay. Topic retention lets new subscriptions read history.

**In CloudDesk.** Retention is 1 day, which is too short for a consumer recovering from a weekend outage. I'd raise subscription retention and take snapshots before risky consumer deploys.

### Q27. Do you need a schema?

**Principle.** Topic schemas (Avro or Protobuf) make the broker reject bad messages and govern evolution with revisions.

**In CloudDesk.** Messages are plain JSON with no schema. A `TicketEvent` Protobuf or Avro schema on the topic would turn the Java record into an enforced contract (F8).

### Q28. How does the publisher behave under failure?

**Principle.** Client libraries batch and retry with backoff. A synchronous publish blocks the request on the broker. Async publishing with a durable outbox decouples them.

**In CloudDesk.** `PubSubTemplate.publish(...).get(10, SECONDS)` makes each write wait up to 10 seconds for the broker, then return 503 with the saved `ticketId` (F3). An outbox relay would make writes independent of Pub/Sub latency.

### Q29. How do you fan out to different consumers?

**Principle.** One topic, many subscriptions, each receiving every message. Subscription filters on attributes deliver only matching messages.

**In CloudDesk.** The `eventType` attribute exists for that. With a single `ticket.events` topic, a subscription can filter on `attributes.eventType = "ticket.created"`.

### Q30. What does the emulator not prove?

**Principle.** The emulator covers API semantics locally, but not IAM, quotas, exactly-once, schemas, DLQ behaviour at scale, or latency.

**In CloudDesk.** `TicketApiTest` publishes to the emulator and awaits delivery. That proves the after-commit rule and payload, not production delivery. The live CI check would cover that if the stack were deployed.

---

## 4. Spring Boot (Q31–Q40)

### Q31. How is the ticket service layered?

**Principle.** Keep HTTP, domain rules, persistence, and messaging behind separate seams. Pure rules are then unit-testable, and infrastructure can be swapped for fakes.

**In CloudDesk.** `TicketController` (HTTP and validation) calls `TicketService` (orchestration), which calls `TicketRules` (pure domain rules), `TicketStore` (Spanner), and `TicketEvents` (Pub/Sub). The two interfaces are what make the 7 Mockito service tests possible, for example "store failure doesn't publish".

### Q32. Why the raw Spanner `DatabaseClient` instead of Spring Data repositories?

**Principle.** Repository abstractions hide transaction shape, mutation versus DML, and commit-timestamp handling. On Spanner those choices are visible in latency and correctness.

**In CloudDesk.** `SpannerTicketStore` uses `DatabaseClient` from the Spring Cloud GCP starter: `singleUse()` for single reads, `readOnlyTransaction()` for the ticket-plus-comments view, and `readWriteTransaction().run(...)` for updates. Each query names its index, so access paths stay explicit.

### Q33. How do you make the service's transactional boundary clear?

**Principle.** Make side effects outside the database happen only after commit, and make it obvious in code. `@Transactional` around a method that also publishes is a classic dual-write bug.

**In CloudDesk.** There's no `@Transactional`. `TicketService.create` calls `store.insert(...)`, which commits its own transaction, then `events.created(saved)`. The order is structural, so an event can never describe a rolled-back write. The opposite failure (committed, not published) is F3.

### Q34. How do validation and error responses work?

**Principle.** Validate at the edge with Bean Validation, map domain exceptions to status codes in one place, and never leak stack traces.

**In CloudDesk.** `@Valid` on request records. One `@RestControllerAdvice` maps field errors to 400 `validation_error` with a field map, not-found to 404, `EventPublishException` to 503 with `ticketId`, `SpannerException` and anything else to a generic 500. `server.error.include-*` is set to `never`.

### Q35. How is configuration handled across environments?

**Principle.** Use typed `@ConfigurationProperties`, environment-variable overrides, and a profile for local-only behaviour. No environment branches in code.

**In CloudDesk.** `TicketProperties` (topics, limits, `manage-topics`). `application.yml` reads project, instance, and database from environment variables. The `local` profile turns on the emulators and topic creation. In Cloud Run, Terraform sets the environment and `manage-topics` stays false, so the service never creates infrastructure.

### Q36. How does tracing work in the Java service?

**Principle.** Spring Boot 3 uses Micrometer Observation. The OpenTelemetry bridge turns observations into OTel spans, and the OTLP exporter ships them.

**In CloudDesk.** `micrometer-tracing-bridge-otel` with `opentelemetry-exporter-otlp`. Sampling probability is 1.0, and export is off unless `MANAGEMENT_OTLP_TRACING_EXPORT_ENABLED=true`, which Terraform sets. Spans go to the sidecar on `127.0.0.1:4318`.

### Q37. Would you use virtual threads here?

**Principle.** Java 21 virtual threads (`spring.threads.virtual.enabled=true`) suit blocking I/O. A thread per request becomes cheap, so concurrency is no longer capped by the Tomcat pool. Watch for pinning (`synchronized` around I/O) and for downstream limits such as the Spanner session pool.

**In CloudDesk.** They aren't enabled. The service is blocking I/O (Spanner reads and a synchronous 10 s publish), so it's a good candidate. I'd enable them together with an outbox, because blocking threads for 10 seconds on publish is the real problem.

### Q38. How would you speed up the JVM container start?

**Principle.** Use layered jars for cache-friendly images, Class Data Sharing or Spring AOT, GraalVM native images where libraries allow, and Cloud Run startup CPU boost.

**In CloudDesk.** The Dockerfile is a two-stage Maven build into `eclipse-temurin:21-jre`, running `java -jar` as UID 10001. There's no AOT or CDS. I'd add CDS (`-XX:SharedArchiveFile`) and startup CPU boost first, because both are cheap. A native image would need checks on the Spanner and Pub/Sub client libraries.

### Q39. How do you test a Spring service against real cloud dependencies?

**Principle.** Use slices (MockMvc for controllers), mocks for orchestration, and Testcontainers with emulators for the integration path.

**In CloudDesk.** 8 rule tests, 7 service tests, 10 MockMvc tests, and 2 `TicketApiTest` cases using the Testcontainers `gcloud` module (Spanner and Pub/Sub emulators). Awaitility waits for event delivery. These 27 are **recorded as passing in the repository, not re-run here**, because Maven Central wasn't reachable.

### Q40. What would you change before production traffic?

**Principle.** Authenticate the caller, then enforce authorisation server-side, then fix the dual write, then measure.

**In CloudDesk.** (1) Derive the acting agent from a verified identity, not the request body. (2) Enforce team, role, and `MaxConcurrent` in `TicketRules` (F4). (3) Write events to an outbox in the same transaction (F3). (4) Add an idempotency key on create. (5) Point the workload query at `AgentWorkload` (F13). (6) Add metrics and SLOs (F10).

---

## 5. FastAPI (Q41–Q50)

### Q41. Why is the assistant a separate Python service?

**Principle.** Split where the runtime, ecosystem, or failure mode differs. AI orchestration libraries live in Python, and the assistant's state and latency profile differ from CRUD.

**In CloudDesk.** LangGraph, the OTel Python SDK, and the Spanner client sit in one FastAPI app with four API routes plus `/health`. The assistant reaches tickets only through the ticket API, never Spanner directly, apart from audit rows.

### Q42. Sync or async endpoints?

**Principle.** `def` endpoints run in a thread pool, so blocking calls are fine. `async def` endpoints run on the event loop and must not block. Mixing blocking calls into `async def` stalls every request.

**In CloudDesk.** All endpoints are `def`, and the code is blocking (`httpx.Client`, a `threading.Lock`). That's correct for this code. But the global lock means thread-pool concurrency doesn't help, because graph runs are serialised (F11).

### Q43. What's wrong with `body: dict`?

**Principle.** Pydantic models give validation, 422 errors, OpenAPI schemas, and generated clients. A raw `dict` gives none of these.

**In CloudDesk.** `propose` and `decision` take `body: dict` and cast fields with `str(... or "")`. The service validates the proposal type and decision itself, but the OpenAPI document is useless and type errors become logic errors (F24). Fix: `ProposeRequest` and `DecisionRequest` models with `Literal` enums.

### Q44. How are errors shaped?

**Principle.** One exception type with a status, a stable machine code, and a human message, mapped by one handler.

**In CloudDesk.** `AssistantError(status, code, message)` plus `@app.exception_handler` produce `{"error": "...", "message": "..."}`, matching the ticket API's shape. Codes in use: `validation_error` 400, `unauthorized` 403, `not_found` 404, `double_resume` 409, `expired` 410, and `unavailable` 503 when the ticket API can't be reached.

### Q45. How does the assistant authenticate to the ticket API?

**Principle.** On Cloud Run, fetch an ID token from the metadata server for the target audience and cache it below its expiry.

**In CloudDesk.** `gcp_auth.authorization_header` fetches and caches the token when `CLOUD_RUN_AUTH` is set. `HttpTicketDesk` adds it, plus `traceparent`, to every call. Timeout is 15 s with no retry. I'd add bounded retries for idempotent GETs only.

### Q46. How do you inject dependencies into graph nodes?

**Principle.** LangGraph nodes are plain functions. Pass dependencies through config, closures, or context variables, not module globals.

**In CloudDesk.** `bindings` is a `ContextVar`. `AssistantService._invoke` sets reader, writer, audit, clock, and drafter before `graph.invoke` and resets them after. Tests swap in fakes without touching the graph.

### Q47. How do you test FastAPI and the graph?

**Principle.** Test the service object directly for logic, and use `TestClient` for wiring. Control time and I/O with fakes.

**In CloudDesk.** 11 pytest tests (**re-run here: 11 passed**). They use a `MemoryDesk`, a manual clock (for expiry), a fake Spanner database for audit, and a hostile drafter for `sanitize`. The OTel test uses an in-memory exporter to assert one trace id across nodes and tools.

### Q48. How would you make the assistant horizontally scalable?

**Principle.** Make the process stateless: externalise checkpoints, indexes, and idempotency markers.

**In CloudDesk.** Three pieces of in-process state: `MemorySaver`, the `_known` set, and `HttpTicketDesk._applied`. Replace them with a Postgres or Spanner-backed checkpointer, list proposals from `AssistantActions`, and store an apply marker in the ticket API (idempotency key = `proposalId`) (F2).

### Q49. What's the cost of `list_for`?

**Principle.** Watch for N+1 calls hidden behind clean service methods.

**In CloudDesk.** For each known proposal it reads graph state and calls `GET /tickets/{id}` to check `can_review`. With *n* pending proposals, that's *n* HTTP calls per page load, and `_agent` fetches the full agent list on every request. Fix: query `AssistantActions` by queue or agent and cache the agent directory briefly.

### Q50. How is `/health` used, and what would you add?

**Principle.** Startup and liveness should be cheap. A separate readiness or deep check can test dependencies for dashboards, not for restarts.

**In CloudDesk.** `/health` returns `{"status": "ok", "service": "assistant"}` and is the Cloud Run startup probe. `deploy/smoke.py` checks that body after each deploy. I'd keep it cheap and add metrics instead of making it depend on the ticket API.

---

## 6. LangGraph (Q51–Q60)

### Q51. Why LangGraph for what is a deterministic policy?

**Principle.** Use a graph framework when you need durable pause and resume, explicit state, and checkpointing. Don't use it for model calls alone.

**In CloudDesk.** The value is `interrupt()` plus a checkpointer: the graph stops after drafting and resumes only with a reviewer's decision. The drafter is deterministic today, and `clouddesk-assist-1` is a label (F6). The graph is the harness a model would plug into. Say this plainly.

### Q52. Walk through the graph.

**Principle.** Keep nodes small and single-purpose, with state as a typed dictionary.

**In CloudDesk.** `START → gather → draft → review → finish → END`.
- `gather` calls three read-only tools.
- `draft` runs the drafter, then `sanitize`, then writes the audit row as `proposed`.
- `review` calls `interrupt({...})`.
- `finish` applies on approve or edit, or records reject or expiry.

State is a `TypedDict` with fields such as `proposal`, `expires_at`, `decision`, and `outcome`.

### Q53. How does `interrupt()` work under the hood?

**Principle.** `interrupt(value)` raises inside the node. The runtime saves the checkpoint and returns the value to the caller. Resuming with `Command(resume=...)` re-runs the interrupted node from the start, and `interrupt()` returns the resume value.

**In CloudDesk.** The probes show `assistant.review` twice: once on propose, once on decide. Code before `interrupt()` in a node must therefore be idempotent. Here the review node does nothing else, which is why it's safe.

### Q54. What does the checkpointer give you, and what's the gap?

**Principle.** A checkpointer saves state per `thread_id` after each step. That enables resume, history, and time travel. `MemorySaver` is for tests. Production uses a persistent saver.

**In CloudDesk.** One thread per proposal (`thread_id = proposalId`), saved in `MemorySaver`. It's lost on restart, scale-in, or a request routed to another instance (F2). Fix: a Postgres checkpointer (Cloud SQL), or a custom Spanner saver.

### Q55. How do you stop the model from writing?

**Principle.** Separate read tools from write paths. Give the model only read tools, validate its output against a schema, and apply writes in code after approval.

**In CloudDesk.** `TOOLS` contains only `get_ticket`, `get_agent_load`, and `list_customer_tickets`. Writes go through `writer.apply`, which isn't a tool and runs only in `finish`. `sanitize` keeps the output to the requested type and drops extra keys, so an `auto_apply` field disappears.

### Q56. How do you defend against prompt injection?

**Principle.** Treat user text as data. Minimise what reaches the model, never let model output trigger actions without a check, and test with red-team inputs in every free-text field.

**In CloudDesk.** `header()` passes only structured fields to the drafter. Description and comments never reach it. But the subject is a free-text field and is quoted into replies, and the probe showed injection text echoed (F7). Fix: don't quote free text, and extend the safety test to subject, description, and comments.

### Q57. Why a global lock, and what would you do instead?

**Principle.** Concurrent resumes on the same thread can race. Serialise per thread, not per process.

**In CloudDesk.** One `threading.Lock` wraps every `graph.invoke`. It prevents corruption in `MemorySaver`, but it serialises all proposals, and the `snapshot.next` check happens before the lock. Two concurrent approvals therefore both pass the check and both return 200, although apply runs once thanks to `_applied` (F11). Fix: a per-proposal lock plus a re-check under it, or a compare-and-set on a version in durable storage.

### Q58. How do you represent the result of a human decision?

**Principle.** The resume payload is the contract between the human and the graph. Version it and validate it.

**In CloudDesk.** `{"decision": "approve" | "edit" | "reject" | "expire", "editorId", "editorName", "proposal"?}`. On edit, `validate_edit` checks the edited fields for the proposal type, and a bad edit returns 400 with the proposal still pending.

### Q59. How do you trace a graph run?

**Principle.** One span per node and per tool, as children of the request span, with propagation into downstream HTTP calls.

**In CloudDesk.** Spans `assistant.gather`, `tool.*`, `assistant.draft`, `assistant.review`, and `assistant.finish`. HTTPX instrumentation and `inject` carry `traceparent` to the ticket API. A test asserts one trace id. Gap: propose and decide are separate traces with no span link (F10).

### Q60. How would you plug in a real model?

**Principle.** Behind the same interface: structured output, schema validation, fallback, timeout, cost limit, and evaluation before release.

**In CloudDesk.** Implement `drafter.draft(context)` with a model call (Vertex AI, say), using JSON-schema output for each proposal type. `sanitize` and the `PolicyDrafter` fallback stay. Record the real model id and the real or omitted confidence. Then build the offline evaluation set in [EVALUATION_RESULTS.md](EVALUATION_RESULTS.md) §5 before switching it on.

---

## 7. OpenTelemetry (Q61–Q70)

### Q61. Why a collector sidecar instead of exporting directly?

**Principle.** A collector decouples apps from the backend. Apps speak OTLP to localhost, and the collector handles batching, retries, credentials, enrichment, and routing.

**In CloudDesk.** Each service exports OTLP over HTTP to `127.0.0.1:4318`. The collector (contrib 0.128.0) batches (2 s, 32 spans) and exports with the `googlecloud` exporter using the instance's service account. The apps never hold Cloud Trace credentials.

### Q62. What's missing from the collector config?

**Principle.** Google's Cloud Run collector guide calls the `health_check` extension required, and recommends `memory_limiter` and `resourcedetection` (gcp).

**In CloudDesk.** None of the three is present. Without a health check and startup probe, `depends_on` can't enforce start order. Without `memory_limiter`, a burst can push the sidecar out of memory. Without `resourcedetection`, spans lack Cloud Run resource attributes (F9).

### Q63. How does context propagate across the three runtimes?

**Principle.** W3C Trace Context (`traceparent`, `tracestate`) is injected by the caller and extracted by the callee. Each language SDK implements the same propagator.

**In CloudDesk.**
- Portal: `withTrace` extracts the incoming context, starts a span, and `mergeTrace` adds only the two trace headers beside `Authorization`.
- Assistant: FastAPI instrumentation extracts, and `inject` plus HTTPX instrumentation forward.
- Java: Micrometer's bridge extracts.

Tests cover the portal and assistant sides.

### Q64. What sampling would you use?

**Principle.** Head sampling at a fixed ratio is cheap but drops rare errors. Tail sampling in a collector keeps errors and slow traces. Use parent-based sampling so services agree.

**In CloudDesk.** Java samples 1.0, and the Python and Node SDKs default to always-on. That's fine for a demo but costly at volume. I'd use parent-based ratio sampling (10%, say) at the edge, with tail sampling for errors and p99 latency if a gateway collector is added.

### Q65. Should the edge trust an incoming `traceparent`?

**Principle.** A public edge should usually start a new trace, or link to the incoming one, rather than accept it as parent. Otherwise clients can inject trace ids and force sampling decisions.

**In CloudDesk.** The portal is public and continues any incoming `traceparent`. I'd start a new root at the portal and add the client's context as a span link (F10).

### Q66. Traces only: what about metrics and logs?

**Principle.** The three signals answer different questions. Metrics drive alerts and SLOs. Logs carry detail, joined to traces through trace id and span id.

**In CloudDesk.** Only traces are configured. Cloud Run's built-in request metrics would exist once deployed, but there are no custom metrics (proposals created, approval and edit rates, publish failures), no structured logs with `logging.googleapis.com/trace`, and no alerts (F10).

### Q67. Which SLOs would you define?

**Principle.** User-facing, few, with error budgets and burn-rate alerts.

**In CloudDesk.** Proposed, not built:

| SLO | Target |
| --- | --- |
| Ticket API availability (non-5xx) | 99.9% |
| Queue and ticket read latency | p95 < 300 ms |
| Proposal creation latency | p95 < 2 s |
| `ticket.created` publish success | 99.9% |
| Proposal decisions that hit 404 or 410 | < 1% (an F2 detector) |

Burn-rate alerts at 1 hour and 6 hours.

### Q68. What do you put on spans, and what never?

**Principle.** Put identifiers and low-cardinality attributes on spans. Never put bodies, secrets, or personal data. Telemetry is often retained and accessed more widely than primary data.

**In CloudDesk.** Spans carry names and HTTP attributes, with no request bodies. Ticket descriptions and customer emails never appear. When a model is added, prompts and outputs belong in a controlled store keyed by `proposalId`, not in span attributes.

### Q69. How do you connect the propose trace to the decide trace?

**Principle.** Long-running workflows span many requests. Use span links, or a shared attribute that a query can join on.

**In CloudDesk.** Today they're unrelated traces. I'd store the propose span context in graph state, add it as a link on the decide request's span, and set `clouddesk.proposal_id` on both.

### Q70. How do you know telemetry works before production?

**Principle.** Test the instrumentation with in-memory exporters, and run a local collector with a debug exporter.

**In CloudDesk.** The assistant test uses an in-memory exporter. `deploy/otel` has a local collector config with the `debug` exporter. Spans were checked locally for this documentation. Export to Cloud Trace is **untested**, because nothing is deployed.

---

## 8. Distributed Systems (Q71–Q80)

### Q71. What's the dual-write problem, and where is it in CloudDesk?

**Principle.** Writing to two systems (a database and a broker) without a shared transaction means one can succeed while the other fails. Fixes: a transactional outbox, change data capture, or making one system the source of the other.

**In CloudDesk.** The ticket commits to Spanner, then publishes to Pub/Sub. If the publish fails or times out, the client gets 503 with the `ticketId`, and the ticket exists but no event was sent (F3). Spanner change streams, or an `Outbox` table written in the same transaction with a relay, close the gap.

### Q72. How do you make "create ticket" safe to retry?

**Principle.** Use an idempotency key from the client, stored with a unique constraint, that returns the original result on replay.

**In CloudDesk.** Create isn't idempotent. A client that retries after a 503 or a timeout creates a second ticket. Add `Idempotency-Key`, store it on the ticket (or in a key table interleaved under the customer) with a unique index, and return the existing ticket on conflict.

### Q73. Where's the consistency boundary?

**Principle.** Each service owns its data. Strong consistency inside a service's database, eventual consistency across services through events or calls.

**In CloudDesk.** Spanner gives strong, externally consistent reads and writes for tickets. The assistant reads ticket state over HTTP, so a proposal can be based on state that changes before the review. On approve, apply goes through the ticket API, whose rules re-validate the change (a category must still belong to its queue). Nothing checks that the ticket is unchanged since the draft, so a ticket version on the proposal, checked at apply time, would reject stale proposals.

### Q74. How do you handle concurrent edits to one ticket?

**Principle.** Pessimistic locking inside a transaction, or optimistic concurrency with a version and `If-Match`.

**In CloudDesk.** Inside Spanner, read-write transactions lock the row, so two updates serialise correctly. Across the UI there's no version, so the last writer wins without knowing it overwrote someone. Add a `Version` column, return an `ETag`, and require `If-Match` on PATCH.

### Q75. How do timeouts and retries compose across hops?

**Principle.** Each hop's timeout must be shorter than its caller's, retries must be bounded with jitter, and only idempotent operations are retried. Otherwise retries multiply under load.

**In CloudDesk.** Portal to ticket API: `fetch` with no timeout set. Assistant to ticket API: 15 s with no retry. Ticket API to Pub/Sub: 10 s. A propose makes several sequential GETs, so its worst case is tens of seconds. I'd set an explicit budget (portal 10 s, assistant 3 s per call with one retry on GET), and pass deadlines down.

### Q76. Where is state that should be durable?

**Principle.** On a platform with disposable instances, anything not in a database or cache service is a hint, not state.

**In CloudDesk.** Three items: the LangGraph `MemorySaver`, the assistant's `_known` set, and the `_applied` set that makes apply idempotent. All three vanish on restart and differ between instances. The probe showed a decision on a second instance returns 404 (F2).

### Q77. How do you make apply exactly-once?

**Principle.** Exactly-once effect = at-least-once attempt + idempotent receiver. The receiver stores the key with the effect, atomically.

**In CloudDesk.** `_applied` gives at-most-once per process only. Send `proposalId` as an idempotency key to the ticket API, store it in the same Spanner transaction as the change, and treat a repeat as success. A retry after a failed apply then becomes safe, which also fixes the 409 dead end (F12).

### Q78. What happens when a dependency is down?

**Principle.** Fail fast with a clear error, degrade where you can, and don't let threads pile up.

**In CloudDesk.**
- Spanner down: the ticket API returns a generic 500.
- Pub/Sub down: writes still commit, then each request waits 10 s and returns 503.
- Ticket API down: the assistant returns 503 `unavailable`, and the portal's review list shows its empty line (tested).

I'd add circuit breaking on publish (via the outbox) and a visible degraded state in the UI.

### Q79. How do you think about clocks?

**Principle.** Wall clocks drift. Use the database's commit timestamp for ordering, and monotonic clocks for durations.

**In CloudDesk.** `CreatedAt` and `UpdatedAt` are Spanner commit timestamps. The assistant's expiry uses `SystemClock.now()` on whichever instance handles the decision. That's fine for a 30-minute TTL, but the expiry check itself is in memory, like the rest of the state.

### Q80. What breaks first at 100× load?

**Principle.** Find the serial point, then the hot key, then the fan-out.

**In CloudDesk.**
1. The assistant's global lock (F11), and at most 4 instances.
2. The workload query, which scans all open tickets on every proposal (F13).
3. Synchronous 10 s publishes holding servlet threads.
4. A very large customer concentrating writes in one interleaved split.

Spanner itself scales by adding nodes or processing units.

---

## 9. Event-Driven Architecture (Q81–Q90)

### Q81. Events or commands?

**Principle.** An event states a fact in the past tense ("ticket created") and has any number of consumers. A command asks one receiver to do something. Mixing them couples services.

**In CloudDesk.** `ticket.created` and `ticket.updated` are facts. The assistant's apply is a synchronous command over HTTP, which is right, because the reviewer needs to see the result.

### Q82. What should an event envelope contain?

**Principle.** Event id, type, source, time, schema version, subject, and data. CloudEvents standardises this.

**In CloudDesk.** Today: `eventType, ticketId, customerId, queue, status, agentId`. It's missing `eventId`, `occurredAt`, a version, and the ticket's version number (F8). I'd adopt CloudEvents attributes (`id`, `source`, `type`, `time`, `specversion`, `subject=ticketId`) and keep the data fields.

### Q83. Thin or fat events?

**Principle.** Thin events (ids only) force consumers to call back, which couples them at read time. Fat events carry state, which risks leaking data and growing the contract. A common middle ground is the fields consumers route on, plus a version.

**In CloudDesk.** The payload is routing state without free text. Queue, status, and agent are enough for a notifier or an analytics sink, and no description or email leaks into the broker. I'd keep that.

### Q84. One topic or two?

**Principle.** Topic per event type gives simple subscriptions and per-type IAM. One topic per aggregate with a type attribute keeps per-aggregate ordering possible and reduces topic count.

**In CloudDesk.** Two topics today, so ordering across created and updated for one ticket is impossible. I'd move to `ticket.events` with an ordering key of `ticketId` and a filter on `eventType` for subscribers that want one type.

### Q85. How does a consumer handle duplicates and out-of-order delivery?

**Principle.** Deduplicate on event id. Apply only if the event version is newer than the stored one. Make side effects idempotent.

**In CloudDesk.** No consumer exists. With `eventId` and `ticketVersion` added, a consumer keeps `lastVersion` per ticket and ignores anything older or equal.

### Q86. Outbox or change streams?

**Principle.** An outbox writes the event row in the same transaction and a relay publishes it. CDC derives events from the commit log. An outbox gives explicit event design. CDC needs no application change but exposes table shape.

**In CloudDesk.** Either works on Spanner. Outbox: insert into `TicketOutbox` (interleaved in `Tickets`, or keyed by a UUID) in the same read-write transaction, with a relay on Cloud Run or a Dataflow job. Change streams: watch `Tickets` and map rows to events. I'd pick the outbox for contract control. See [EVENT_ARCHITECTURE.md](EVENT_ARCHITECTURE.md).

### Q87. How do you test an event-driven flow end to end?

**Principle.** Contract tests for payloads, emulator tests for publish and subscribe, and a live check in each environment.

**In CloudDesk.** `TicketApiTest` waits for `ticket.created` from the emulator. `test_delivery.py` covers the payload decoder and `require_event`. `event_delivery.py` in CI would create a ticket and wait up to 40 s for its event in the real project. Gaps: no schema, and the live check auto-acks and leaves a ticket behind (F20).

### Q88. How do you evolve an event schema?

**Principle.** Additive changes only within a version. Consumers ignore unknown fields. Breaking changes get a new type or version and a migration window with dual publishing.

**In CloudDesk.** Adding `eventId` and `occurredAt` is additive. Renaming `status` values would be breaking. With a Pub/Sub schema and revisions, the broker enforces compatibility.

### Q89. What would a first real consumer look like?

**Principle.** Start with one consumer that has a clear owner and an idempotent effect.

**In CloudDesk.** A notifier on Cloud Run, fed by an authenticated push subscription. It emails the customer on `ticket.created` and when status moves to `resolved`. Deduplicate by `eventId` in a small table, with a dead-letter topic after 5 attempts and an alert on DLQ backlog.

### Q90. Why not make the whole system event-driven, including the assistant?

**Principle.** Asynchrony helps when the caller doesn't need the answer now. When a human waits for the result, synchronous is clearer.

**In CloudDesk.** A reviewer clicks approve and expects to see the change, so apply is synchronous. Proposal creation could be asynchronous, though: on `ticket.created`, pre-compute a `suggest_queue` proposal so it's waiting when an agent opens the ticket.

---

## 10. Human-in-the-Loop AI (Q91–Q100)

### Q91. What does "human in the loop" guarantee here, exactly?

**Principle.** State the guarantee precisely: what can't happen without a person, who that person can be, and how you'd know.

**In CloudDesk.** Inside the assistant, nothing is written until an authorised reviewer (by `can_review`) approves or edits, and every proposal and decision is audited. At the system edge that guarantee **fails today**: the portal proxies unauthenticated requests and the assistant trusts the `agentId` in the body (F1, F4). Lead with that.

### Q92. Who may approve, and why?

**Principle.** Approval rights follow accountability for the outcome.

**In CloudDesk.** Supervisors may approve anything. Seniors may approve on their own team's queue. Agents may approve only on tickets assigned to them. An unauthorised attempt returns 403 and leaves the proposal open for someone who may decide (tested).

### Q93. Why can a reviewer edit instead of only approve or reject?

**Principle.** Edit captures the most useful signal: what the right answer was. It also reduces rubber-stamping, because approving a nearly-right draft is the path of least effort.

**In CloudDesk.** `decision = "edit"` with new fields. `validate_edit` checks them, the edited version is what's applied (tested), and a bad edit returns 400 with the proposal still pending.

### Q94. Why do proposals expire?

**Principle.** A proposal is based on a snapshot. Approving it much later applies stale reasoning.

**In CloudDesk.** TTL is 30 minutes. A decision after expiry returns 410 and records the decision as `expired`, but the status as `failed`, which conflates expiry with a failed write (F12). I'd add a distinct `expired` status and re-check the ticket version at apply time.

### Q95. How do you audit AI-assisted actions?

**Principle.** Record what was proposed, by which model and version, with what inputs, who decided, when, and what was applied. Make the record tamper-evident and queryable.

**In CloudDesk.** `AssistantActions` is interleaved under the ticket and stores type, `clouddesk-assist-1`, status, a summary line, and constant confidence values. Gaps: the editor appears only inside the summary text, there's no decided-at column, and the actor is caller-asserted (F12, F4).

### Q96. What does a confidence score mean, and how do you use one?

**Principle.** A confidence score is only useful if calibrated, so that "0.8" is right about 80% of the time. Use it to sort review queues or route by risk, never to skip review until it's calibrated on labelled data.

**In CloudDesk.** The values (0.74, 0.86, 0.81) are constants per proposal type, not model outputs (F6). They shouldn't be shown to reviewers as if they meant something. I'd omit them until a real model and a calibration set exist.

### Q97. How do you evaluate the assistant?

**Principle.** Offline evaluation on a labelled set with baselines and intervals, a red-team safety set with a 100% gate, then online signals (edit rate, rejection reasons, time to decision).

**In CloudDesk.** The repository's five gates are regression checks of a deterministic policy (F5). Routing compares a map with itself, and tool usage compares a constant with itself. [EVALUATION_RESULTS.md](EVALUATION_RESULTS.md) sets out a real plan: 500 labelled tickets, macro F1, weighted κ for priority, a human-rated reply rubric, and a red-team set.

### Q98. How do you prevent rubber-stamping?

**Principle.** Make reviewing cheap and meaningful: show the evidence, sample approved items for re-review, and track approve-without-change rates per reviewer.

**In CloudDesk.** The review screen shows the proposal and a reason line. I'd add the fields and tools used, a weekly audit sample of approved replies, and a per-reviewer approval-rate trend. Never set an approval-rate target.

### Q99. When would you allow auto-apply?

**Principle.** Only for low-risk, reversible actions, with a calibrated model, a measured error rate below an agreed threshold, a kill switch, and continued sampling for human review.

**In CloudDesk.** Never for replies to customers. Possibly for `suggest_queue` on new tickets, which is reversible and internal, after offline evaluation beats the category-map baseline on mis-filed tickets and a shadow period shows reviewers would have agreed at a high rate.

### Q100. What did you learn, and what would you do differently?

**Principle.** Show judgement: what the design got right, what you'd fix first, and why.

**In CloudDesk.** The core pattern holds up: read-only tools, a pause before any write, a typed output gate, and an audit row. What I underestimated was the edge: a review gate means nothing if anyone can claim to be the reviewer. Next time I'd start from identity (IAP, a verified actor on every call), make the workflow durable from day one, and write the evaluation plan before calling anything "accurate".

---

## Quick reference

| Fact | Value |
| --- | --- |
| Cloud Run services | 3 (portal public, ticket API and assistant private), 0–4 instances each, collector sidecar on each |
| Endpoints | Ticket API 11 plus `/health`. Assistant 4 plus `/health` |
| Spanner | 5 tables, 4 secondary indexes, UUIDv4 keys, `Customers ▸ Tickets ▸ {TicketComments, AssistantActions}` |
| Seed (42) | 50 customers, 8 agents, 300 tickets, 5 queues, 18 categories, 7 statuses |
| Pub/Sub | 2 topics, 2 pull subscriptions, 30 s ack deadline, 1-day retention, 10 s synchronous publish wait |
| Assistant | 3 read-only tools, 3 proposal types, 30-minute TTL, 4 decision outcomes |
| Status codes | 403 unauthorised (proposal stays open), 409 already decided, 410 expired, 503 event not published |
| Tests | 56 total. 29 re-run on 27 Nov 2026 (11 + 7 + 10 + 1). 27 Java recorded, not re-run |
| Evaluation gates | Routing 18/18, reply 25/25 checks, tools 3/3, approval 3/4 (scripted), safety 4/4 |
| Telemetry | OTLP/HTTP to `127.0.0.1:4318`, collector contrib 0.128.0, batch 2 s / 32, `googlecloud` exporter |
| Findings | 24: 1 critical, 5 high, 8 medium, 10 low |

## Answers to avoid

| Don't say | Say instead |
| --- | --- |
| "I deployed it to Google Cloud" | "It's defined in Terraform and GitHub Actions. I haven't applied it" |
| "It uses an LLM" | "It's a LangGraph workflow with a deterministic drafter, built so a model can be plugged in behind a schema check" |
| "100% routing accuracy" | "Regression gates pass, 18 of 18, but they compare a map with itself, so they aren't accuracy" |
| "Spanner scales to millions of tickets" | "The schema avoids hotspots and uses covering indexes. It's only run on the emulator with 300 tickets" |
| "Exactly-once events" | "At-least-once, published after commit. No outbox yet, so a failed publish is a gap" |
| "Human review makes it safe" | "Review is enforced inside the assistant. The public portal has no server-side sign-in, which I'd fix first" |
| "Full observability" | "Distributed traces across three runtimes. No metrics, SLOs, alerts, or log correlation yet" |
| "Confidence scores" | "Placeholder constants per proposal type. I'd remove them until a model is calibrated" |
