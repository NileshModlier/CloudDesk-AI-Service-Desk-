# Architecture

**Three Cloud Run services, two Google data services, and a collector beside each service**

> **Evidence boundary.** This describes the system as written in source. The Cloud Run, Pub/Sub, IAM, and Cloud Trace parts are **defined** in Terraform and have never been applied. Request flows were exercised locally: the assistant and portal tests ran here, and the ticket API and emulator flows are recorded by the repository. Where the code and the original notes disagree, the code wins and the gap is named.

---

## 1. Context

```mermaid
flowchart TD
  subgraph people [People]
    AG[Agent · Senior · Supervisor]
  end
  subgraph run [Cloud Run · region var.region, default us-central1]
    P[clouddesk-portal<br/>Next.js · public · allUsers invoker]
    A[clouddesk-assistant<br/>FastAPI + LangGraph · private]
    T[clouddesk-ticket<br/>Spring Boot · private]
  end
  subgraph data [Managed services]
    S[(Cloud Spanner<br/>instance clouddesk · db servicedesk<br/>pre-existing, not created by Terraform)]
    Q[[Pub/Sub<br/>ticket.created · ticket.updated]]
    CT[Cloud Trace]
    SM[Secret Manager<br/>clouddesk-spanner-database]
    AR[Artifact Registry<br/>clouddesk]
  end
  GH[GitHub Actions] -->|WIF, main only| AR
  GH -->|run.developer| run
  AG --> P
  P --> A
  P --> T
  A --> T
  T --> S
  A --> S
  T --> Q
  SM --> T
  run -. collector sidecars .-> CT
```

| Component | Runtime | Identity | Reaches |
| --- | --- | --- | --- |
| Portal | Node 22, Next.js 15 standalone, UID 10001 | `clouddesk-portal` | Ticket API, assistant (ID tokens) |
| Assistant | Python 3.13, FastAPI, Uvicorn, LangGraph | `clouddesk-assistant` | Ticket API (ID token), Spanner (`AssistantActions`) |
| Ticket API | Java 21, Spring Boot 3.5.16, Spring Cloud GCP 7.5.2 | `clouddesk-ticket` | Spanner, Pub/Sub, Secret Manager |
| Collector | `otel/opentelemetry-collector-contrib:0.128.0` | The service's runtime account | Cloud Trace |

## 2. Request paths

### 2.1 Open a ticket

```mermaid
sequenceDiagram
  participant B as Browser
  participant P as Portal /ticket-api/[...path]
  participant T as Ticket API
  participant S as Spanner
  B->>P: GET /ticket-api/tickets/{id}
  P->>T: GET /api/tickets/{id} (ID token, traceparent)
  T->>S: read-only txn: Tickets@{FORCE_INDEX=TicketLookup}
  T->>S: same txn: TicketComments by (CustomerId, TicketId)
  T-->>P: 200 ticket + comments
  P-->>B: 200 (cache-control no-store)
```

### 2.2 Propose, review, apply

```mermaid
sequenceDiagram
  participant B as Browser
  participant P as Portal
  participant A as Assistant
  participant G as LangGraph (MemorySaver)
  participant T as Ticket API
  participant S as Spanner
  participant Q as Pub/Sub
  B->>P: POST /assistant-api/proposals {ticketId, proposalType, agentId}
  P->>A: POST /api/proposals
  A->>T: GET ticket, GET agents (authorise requester)
  A->>G: invoke(thread_id = proposalId)
  G->>T: gather: get_ticket, get_agent_load, list_customer_tickets
  G->>G: draft (PolicyDrafter → sanitize)
  G->>S: audit insert AssistantActions (proposed)
  G-->>A: interrupt() · proposal waits
  A-->>B: 200 {status: proposed, expiresAt}
  B->>P: POST /assistant-api/proposals/{id}/decision {agentId, decision}
  P->>A: forward
  A->>T: GET ticket, GET agents (re-authorise against current assignment)
  A->>G: invoke(Command(resume = decision))
  G->>T: apply: POST comment, or PATCH queue / priority
  T->>S: read-write txn commit
  T->>Q: publish ticket.updated (after commit, wait ≤ 10 s)
  G->>S: audit update Status, Summary
  A-->>B: 200 {status: applied | rejected}
```

| Step | Rule | Where |
| --- | --- | --- |
| Request a proposal | Requester must be allowed to review the ticket | `auth.can_review`, `service.propose` |
| Draft | Reads only subject, queue, status, category, priority. Description and comments are dropped before the checkpoint | `vocab.header`, `graph.gather` |
| Wait | `interrupt()` in its own node. Default expiry 30 minutes | `graph.review`, `service.ttl` |
| Decide | Re-checks authority on the current ticket. 403 leaves the proposal open, 409 if already decided, 410 if expired | `service.decide` |
| Apply | A graph node calls the ticket API. It isn't a tool | `graph.finish`, `ticket_http.apply` |

## 3. Write path in the ticket API

```mermaid
flowchart TD
  R[Controller · @Valid DTO] --> V[TicketRules<br/>UUIDv4, vocabularies, lengths, status plan]
  V --> TX[Spanner read-write transaction<br/>readRow → apply rule → buffer mutations<br/>CreatedAt / UpdatedAt = COMMIT_TIMESTAMP]
  TX -->|commit ok| RR[Re-read through TicketLookup]
  RR --> PUB[Publish ticket.created or ticket.updated<br/>wait up to 10 s]
  PUB -->|ok| OK[200 / 201]
  PUB -->|fail| E503[503 unavailable + ticketId<br/>row already saved]
  TX -->|rule fails| E400[400 validation_error]
```

Mutations rather than DML let a commit-timestamp column be written and the ticket re-read afterwards in a new transaction. Spanner doesn't allow a table to be read in the same transaction after a statement wrote `PENDING_COMMIT_TIMESTAMP()`.

## 4. Data and events (summary)

| Store | Content | Detail |
| --- | --- | --- |
| Spanner | Customers ▸ Tickets ▸ {TicketComments, AssistantActions}, Agents. 4 secondary indexes | [SPANNER_DESIGN.md](SPANNER_DESIGN.md) |
| Pub/Sub | `ticket.created` on create, `ticket.updated` on comment, status, assignment, queue, and priority. JSON body plus `eventType` attribute | [EVENT_ARCHITECTURE.md](EVENT_ARCHITECTURE.md) |
| LangGraph checkpoint | `MemorySaver`, one thread per proposal, in process memory | [LANGGRAPH_DESIGN.md](LANGGRAPH_DESIGN.md) |
| Cloud Trace | Spans from all three services through per-instance collectors | [OBSERVABILITY.md](OBSERVABILITY.md) |

## 5. Trust boundaries

```mermaid
flowchart LR
  subgraph internet [Internet · untrusted]
    U[Any browser]
  end
  subgraph edge [Public edge]
    P[Portal<br/>allUsers invoker<br/>client-side sign-in only]
  end
  subgraph private [IAM-protected services]
    A[Assistant]
    T[Ticket API]
  end
  U -->|no authentication| P
  P -->|portal service-account ID token<br/>forwards any path| A
  P -->|forwards any path| T
```

The design intends the portal to be the only public door, with private services behind Cloud Run IAM. As built, the portal authenticates no one server-side and forwards every `/ticket-api/*` and `/assistant-api/*` path with its own identity token. That makes the portal a confused deputy for the private services (F1). [SECURITY_MODEL.md](SECURITY_MODEL.md) covers the threat model and the fix.

## 6. Quality attributes

| Attribute | Design | Gap |
| --- | --- | --- |
| Correctness of writes | Read-write transactions with locked reads. Rules in one class | Role rules not enforced server-side (F4) |
| Event integrity | Publish only after commit | Lost events on publish failure. No outbox (F3) |
| Human control | `interrupt()` before apply. Re-authorise at decision time | State lost across instances (F2) |
| Availability | Cloud Run 0–4 instances per service. Startup probes on `/health` | Cold starts at min 0 (F21). Collector has no probe (F9) |
| Observability | W3C context across three processes. Collector sidecar to Cloud Trace | Traces only. No SLOs or alerts (F10) |
| Security | Keyless CI (WIF). Per-service runtime identities | Public unauthenticated proxy (F1) |
| Scalability | Spanner splits. UUIDv4 keys. Covering indexes | Workload full scan (F13). Global assistant lock (F11) |

## 7. Key decisions

| ID | Decision | Alternatives | Why |
| --- | --- | --- | --- |
| AD-1 | Cloud Spanner with interleaving | Cloud SQL, Firestore | Relational integrity plus horizontal scale. A ticket thread is one local read. Portfolio intent to show Spanner design |
| AD-2 | Publish after commit, fail with 503 | Publish in the transaction. Outbox. Change streams | An event must never describe a write that rolled back. Simplest correct-direction choice. Loses events on failure (F3) |
| AD-3 | Deterministic drafter behind a pluggable interface | Call an LLM now | Exact, testable safety outputs. A model can be swapped in behind `sanitize` and `interrupt` |
| AD-4 | Apply as a graph node, not a tool | A write tool the model may call | No code path lets a drafter write without a decision |
| AD-5 | Collector sidecar per service | Direct export from SDKs, central collector | Apps export to localhost. Only the collector holds Cloud Trace permission |
| AD-6 | WIF for GitHub with `main`-only condition | JSON key in secrets | No long-lived key exists |
| AD-7 | Terraform creates the first revision. CI changes only the app image | CI owns the whole service spec | Infra and env stay reviewed in Terraform. CI can't change invoker policy |
