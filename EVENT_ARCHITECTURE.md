# Event Architecture

**Two domain events, published after the Spanner commit**

> **Evidence boundary.** The publisher and its "no event on failure" and "create emits only created" rules are covered by Java tests the repository records as passing. They weren't re-run here. The emulator test publishes to the Pub/Sub emulator. The two topics and two delivery subscriptions are **defined** in Terraform. No real topic exists. **No service consumes these events**: the subscriptions exist so the deploy check can confirm delivery.

---

## 1. Events

| Topic | Published when | Not published when |
| --- | --- | --- |
| `ticket.created` | `POST /api/tickets` committed | Validation fails, customer missing or inactive, store throws |
| `ticket.updated` | Comment added, status changed, agent assigned, queue changed, priority changed | The write's rule fails (for example, resolving an unassigned ticket) |

A create emits `ticket.created` only, never `ticket.updated` too.

### Message

```json
{
  "eventType": "ticket.updated",
  "ticketId": "44444444-4444-4444-8444-444444444444",
  "customerId": "11111111-1111-4111-8111-111111111111",
  "queue": "billing",
  "status": "open",
  "agentId": "22222222-2222-4222-8222-222222222222"
}
```

| Part | Content |
| --- | --- |
| Data | JSON of `TicketEvent(eventType, ticketId, customerId, queue, status, agentId)`. `agentId` is null when unassigned |
| Attributes | `eventType` (repeats the name, so subscribers can filter without parsing) |
| Ordering key | None |
| Schema | None registered on the topic |

## 2. Publish after commit

```mermaid
sequenceDiagram
  participant API as TicketService
  participant DB as Spanner
  participant PS as Pub/Sub
  participant C as Caller
  API->>DB: read-write transaction commits
  DB-->>API: committed (TrueTime timestamp)
  API->>DB: re-read via TicketLookup
  API->>PS: publish(topic, json, {eventType}) and wait ≤ 10 s
  alt publish ok
    API-->>C: 200 / 201
  else publish fails or times out
    API-->>C: 503 {error: unavailable, ticketId}
    Note over DB,PS: Row is saved. The event is not. Nothing retries it.
  end
```

| Option | Event for a rolled-back write? | Event lost? | Chosen |
| --- | --- | --- | --- |
| Publish inside the transaction | **Possible** | Possible | No |
| Publish after commit, fail the request on error | Never | **Yes**, if the process or Pub/Sub fails after commit | **Yes** |
| Transactional outbox (row in the same commit, relay publishes) | Never | No (at-least-once relay) | No |
| Spanner change streams to Pub/Sub | Never | No (stream keeps data for its retention period) | No |

The chosen design has the right failure direction: no phantom events. But it has a **dual-write gap** (F3):

1. The commit succeeds, then the publish fails. The caller gets 503 with the `ticketId`. The event is never sent.
2. A process crash between commit and publish loses the event silently.
3. A caller that retries a 503 create creates a **second ticket**, because `POST /api/tickets` has no idempotency key.

## 3. Delivery semantics

| Property | Today | What it means |
| --- | --- | --- |
| Delivery | Pub/Sub default: at least once | A subscriber can see a message twice |
| Deduplication | No `eventId` in the body. Pub/Sub's `messageId` is the only id | Subscribers must use `messageId`, which differs if a publish is retried |
| Ordering | No ordering key. Subscriptions not ordered | Two updates to one ticket can arrive out of order. A subscriber can't tell which is newer, because there's no version or timestamp in the body |
| Dead letters | None configured | A poison message would be redelivered until retention expires |
| Retention | Subscriptions keep messages 1 day (`86400s`) and never expire | Fine for a check. Short for a real consumer recovering from an outage |
| Ack deadline | 30 s | — |
| Schema | None | Producers can drift silently |

## 4. Delivery check

```mermaid
flowchart LR
  CI[verify job] -->|POST /api/tickets as deployer| T[clouddesk-ticket]
  T --> TOP[[ticket.created]]
  TOP --> SUB[ticket.created.delivery]
  CI -->|gcloud pubsub subscriptions pull --auto-ack --limit=10<br/>every 3 s for 40 s| SUB
  CI -->|require_event: attribute = body eventType,<br/>fields present, ticketId matches| OK[pass / fail]
```

`deploy/tests/test_delivery.py` unit-tests the health check, `require_event`, and the pull decoder (3 tests, Run). The live check only runs when `SMOKE_CUSTOMER_ID` is set. It creates a real low-priority ticket in the target database on every deploy, and nothing cleans it up. Pulling with `--auto-ack` acknowledges any other messages it reads (F20).

## 5. Recommended event design

```mermaid
flowchart TD
  W[Ticket write transaction] --> T[(Tickets, TicketComments)]
  W --> O[(TicketEvents outbox<br/>EventId · TicketId · Type · Version · Payload · CreatedAt)]
  O --> R[Relay<br/>change stream on TicketEvents,<br/>or Cloud Run job polling unpublished rows]
  R -->|ordering key = ticketId| PS[[ticket.events<br/>Avro or Protobuf schema]]
  PS --> S1[subscriber A] & S2[subscriber B]
  S1 -.max delivery attempts.-> DLQ[[ticket.events.dlq]]
```

| Change | Why |
| --- | --- |
| Outbox row in the same transaction, or a change stream on `Tickets` | Removes the dual-write gap. Events derive from commits |
| `eventId` (UUID), `occurredAt` (commit timestamp), `ticketVersion` | Subscribers can deduplicate and discard stale updates |
| Ordering key `ticketId` with an ordered subscription | Per-ticket order where it matters |
| Topic schema (Avro or Protobuf) with compatibility checks | Contract enforced by Pub/Sub |
| Dead-letter topic, max delivery attempts 5–10, an alert on DLQ depth | Poison messages stop cycling and become visible |
| Idempotency key on `POST /api/tickets` (`Idempotency-Key` header stored with the ticket) | Safe retries after a 503 |
| One `ticket.events` topic with a `type` attribute, or keep two topics | Either works. One topic simplifies ordering across created then updated |
| Push subscriptions to Cloud Run with OIDC for real consumers | No polling. Authenticated delivery |

## 6. Findings

| ID | Severity | Finding |
| --- | --- | --- |
| F3 | High | Publish after commit without an outbox. Lost events on failure. Create isn't idempotent |
| F8 | Medium | No event id, time, version, ordering key, schema, or dead-letter topic. No consumer exists |
| F20 | Low | Delivery check auto-acks up to 10 messages and leaves a smoke ticket behind on each deploy |
| F23 | Low | `docs/api-contract.md` says topics are created on startup. That's only true with `manage-topics: true`, which only the `local` profile sets. In Cloud Run, Terraform creates them |
