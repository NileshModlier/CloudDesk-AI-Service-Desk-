# Architecture

CloudDesk is three services and two data systems. The portal is the only public Cloud Run service. The assistant and the ticket API are private. A collector sidecar on each service is the only component that talks to Cloud Trace.

```mermaid
flowchart LR
  agent[Agent browser]
  portal[Portal]
  assistant[Assistant]
  ticket[Ticket API]
  spanner[(Cloud Spanner)]
  pubsub[Pub/Sub]
  trace[Cloud Trace]

  agent --> portal
  portal -->|traceparent| assistant
  portal -->|traceparent| ticket
  assistant -->|traceparent| ticket
  ticket --> spanner
  ticket --> pubsub
  portal --> trace
  assistant --> trace
  ticket --> trace
```

The arrow into Cloud Trace is the collector running in the same Cloud Run instance, on `127.0.0.1:4318`. The application does not call the Cloud Trace API itself.

## Request path

```mermaid
sequenceDiagram
  participant Browser
  participant Portal
  participant Assistant
  participant Ticket
  participant Spanner
  participant PubSub as Pub/Sub

  Browser->>Portal: Open ticket
  Portal->>Ticket: GET /api/tickets/{id}
  Ticket->>Spanner: TicketLookup read
  Ticket-->>Portal: Ticket
  Browser->>Portal: Request a reply
  Portal->>Assistant: POST /api/proposals
  Assistant->>Ticket: get ticket, workload, customer tickets
  Assistant-->>Portal: Proposal, waiting for review
  Browser->>Portal: Approve
  Portal->>Assistant: POST /decision
  Assistant->>Ticket: POST comment, or PATCH queue or priority
  Ticket->>Spanner: Commit
  Ticket->>PubSub: ticket.updated
```

The portal forwards `traceparent` on both upstream calls. The assistant injects the same header on every ticket call, so the gather tools and the later apply share the trace that started at the portal. Span names on the assistant are `assistant.gather`, `tool.get_ticket`, `tool.get_agent_load`, `tool.list_customer_tickets`, `assistant.draft`, `assistant.review`, and `assistant.finish`.

Export is off unless `OTEL_EXPORT_ENABLED=true` on the portal and the assistant, and `MANAGEMENT_OTLP_TRACING_EXPORT_ENABLED=true` on the ticket service. Local runs stay quiet. Cloud Run sets those variables and points them at the sidecar.

## Data

```mermaid
erDiagram
  Customers ||--o{ Tickets : interleaves
  Tickets ||--o{ TicketComments : interleaves
  Tickets ||--o{ AssistantActions : interleaves
  Agents ||--o{ Tickets : assigned
```

Tickets are interleaved in customers, so a customer and that customer's tickets are stored together. Comments and assistant actions are interleaved in the ticket. Keys are lowercase UUIDv4. Mutation timestamps are commit timestamps.

The queue index is `QueueStatus` on queue, status, priority rank, and created time. `TicketLookup` is a unique index on ticket id so a ticket can be opened without knowing the customer id first. `AgentWorkload` counts open work per agent. `CustomerTickets` lists one customer's tickets.

The ticket service publishes after the commit. A failed publish returns 503 and names the ticket that was already saved. The service does not create topics in Cloud Run. Terraform creates `ticket.created` and `ticket.updated`, plus the pull subscriptions used by the delivery check.

## Assistant

```mermaid
stateDiagram-v2
  [*] --> Gather
  Gather --> Draft
  Draft --> Review
  Review --> Applied: approve or edit
  Review --> Rejected: reject
  Review --> Expired: past the deadline
  Applied --> [*]
  Rejected --> [*]
  Expired --> [*]
```

Gather uses the three read tools and then drops the description and the comments before the checkpoint. Draft uses the structured fields only. Review is `interrupt()`. Apply is a graph node, not a tool, and it runs only after a decision. The audit maps the proposal onto the existing `AssistantActions` action types: `suggest_reply`, `route`, and `classify`.

Who may review:

| Role | Rule |
| --- | --- |
| Agent | Only a ticket assigned to them |
| Senior | A ticket on their team's queue |
| Supervisor | Any ticket |

## Deployment

```mermaid
flowchart TB
  subgraph github [GitHub Actions]
    test[Test]
    push[Build and push]
    deploy[Update Cloud Run image]
  end
  wif[Workload Identity Federation]
  registry[Artifact Registry]
  run[Cloud Run services]
  secret[Secret Manager]
  test --> push
  push --> wif
  wif --> registry
  wif --> deploy
  deploy --> run
  secret --> run
```

Pull requests stop after the tests. `main` can exchange a GitHub token for the deployer service account, and only when the token's repository matches and the ref is `refs/heads/main`. The deployer can push images, deploy revisions, act as the three runtime service accounts, mint a token for the smoke test, and pull the delivery subscriptions. It cannot change who may invoke a service.

Runtime identities:

| Service account | Access |
| --- | --- |
| `clouddesk-ticket` | Spanner `databaseUser`, publisher on the two topics, accessor on the database secret, `cloudtrace.agent` |
| `clouddesk-assistant` | Spanner `databaseUser`, invoker on the ticket service, `cloudtrace.agent` |
| `clouddesk-portal` | Invoker on the ticket service and the assistant, `cloudtrace.agent` |

`databaseUser` is the narrowest predefined role that can insert `AssistantActions`. Spanner IAM is not table-scoped. The collector uses the runtime service account, which is why that account holds `cloudtrace.agent`.

Terraform creates the first revision and ignores later image changes on the app container. GitHub Actions updates that container by name (`ticket`, `assistant`, or `portal`) and leaves the collector sidecar in place. The collector image is `otel-collector:bootstrap` and is built once, from `deploy/otel`.
