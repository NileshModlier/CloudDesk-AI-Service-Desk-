# Ticket API

The ticket service is the CloudDesk write path for tickets, comments, status, and assignment. It reads and writes the M1 Spanner schema and publishes `ticket.created` and `ticket.updated` after a successful commit. It does not create customers or agents, and it does not write `AssistantActions`.

Customers and agents must already exist. A local database comes from the M1 loader, which applies `spanner/schema.sql` and the seed:

```text
docker compose up -d
.\.venv\Scripts\python.exe -m spanner.run_local
```

Then, from `ticket-service`, with Java 21:

```text
mvn spring-boot:run
```

That command activates the `local` profile. The service listens on port 8080 and uses the compose emulators: Spanner `localhost:9010` with `spring.cloud.gcp.spanner.emulator.enabled=true`, Pub/Sub `localhost:8085`, project `clouddesk-local`, instance `clouddesk`, database `servicedesk`. Without the `local` profile the same jar uses Cloud Spanner and Pub/Sub in the configured project and does not create topics. `mvn test` starts its own emulators and does not use those ports. The Spanner emulator image is `gcr.io/cloud-spanner-emulator/emulator:1.5.59`. The Pub/Sub emulator image is `gcr.io/google.com/cloudsdktool/google-cloud-cli:emulators`.

Identifiers are lowercase UUIDv4. Uppercase letters are accepted and stored in lowercase. Timestamps are ISO-8601 in UTC.

## Create ticket

`POST /api/tickets`

Required body fields: `customerId`, `subject`, `description`, `queue`, `priority`, `channel`, `category`.

`subject` is at most 500 characters. `description` is at most 20,000 characters. The customer must exist and be `active`. An unknown customer is `404`. An inactive customer is `400` with `fields.customerId` of `customer must be active`.

The service sets `status` to `new`, leaves `agentId` empty, and sets `priorityRank` from the priority label. The response is `201` with `Location: /api/tickets/{ticketId}` and the ticket, including comments (empty on create).

```json
{
  "customerId": "11111111-1111-4111-8111-111111111111",
  "subject": "Invoice does not match the purchase order",
  "description": "The April invoice is missing the support line.",
  "queue": "billing",
  "priority": "high",
  "channel": "email",
  "category": "invoice"
}
```

## Get ticket

`GET /api/tickets/{ticketId}`

`200` returns the ticket and its comments, ordered by `createdAt` then `commentId`. `404` when the id is unknown. The read uses the `TicketLookup` index. `description` is loaded from the base row because that column is not stored in the index.

## List queue

`GET /api/queues/{queue}?status={status}&limit={limit}`

`queue` is required and must be an allowed queue. `status` is optional; when present it must be an allowed status. `limit` defaults to 50 and cannot exceed 100. A value outside `1..100` is `400`. An empty board is `200` with `tickets: []`.

The list uses the `QueueStatus` index and returns only board columns: `customerId`, `ticketId`, `subject`, `agentId`, `channel`, `category`, `priority`, `priorityRank`, `queue`, `status`, `createdAt`. It does not return `description` or `updatedAt`.

With a status filter the order is `priorityRank`, `createdAt`, `customerId`, `ticketId` (urgent and older first). Without a status filter the order follows the index: `status`, then the same urgency and age order.

## Add comment

`POST /api/tickets/{ticketId}/comments`

Required: `authorType`, `body`. `authorId` is required for `customer` and `agent`, and must be empty for `system` and `assistant`. `internal` defaults to false. Customer and system comments cannot be internal. A customer author must be the ticket's customer. An agent author must be the agent currently assigned to the ticket. `body` is at most 20,000 characters.

`201` returns the comment, not the whole ticket. `Location` is `/api/tickets/{ticketId}/comments/{commentId}`. The ticket `updatedAt` moves forward with the comment.

## Update status

`PATCH /api/tickets/{ticketId}/status`

Body: `{ "status": "open" }`. `200` returns the full ticket.

| Status | Agent | ResolvedAt | ClosedAt |
| --- | --- | --- | --- |
| `new` | empty | cleared | cleared |
| `open` | unchanged | cleared | cleared |
| `pending` | required | cleared | cleared |
| `in_progress` | required | cleared | cleared |
| `waiting_on_customer` | required | cleared | cleared |
| `resolved` | required | set to the request time | cleared |
| `closed` | required | kept when it is already set and not after the close time, otherwise set to the request time | set to the request time |

`updatedAt` is the Spanner commit timestamp and is not required to equal `resolvedAt` or `closedAt`. Moving an assigned ticket back to `new` is rejected. This endpoint does not change the assignee.

## List agents

`GET /api/agents`

`200` returns every agent, ordered by display name. The portal uses this directory for sign-in and assignment. The ticket service still does not create agents.

```json
[
  {
    "agentId": "22222222-2222-4222-8222-222222222222",
    "displayName": "Maya Chen",
    "email": "maya.chen@clouddesk.example",
    "role": "senior",
    "team": "billing",
    "status": "available",
    "maxConcurrent": 16
  }
]
```

Schema roles stay `agent`, `senior`, and `supervisor`. The portal treats `senior` and `supervisor` as Lead, and `agent` as Agent.

## Assign agent

`PATCH /api/tickets/{ticketId}/assignee`

Body: `{ "agentId": "22222222-2222-4222-8222-222222222222" }`. The agent must exist; otherwise `404`. There is no unassign. Assigning a `new` ticket changes it to `open`. Any other status stays as it is. `200` returns the full ticket.

## Customer tickets

`GET /api/customers/{customerId}/tickets`

`200` returns that customer's ticket headers, newest first. The list does not include descriptions or comments. An unknown customer is an empty list.

## Agent workload

`GET /api/agents/workload`

`200` returns every agent with `openCount`: tickets in `open`, `in_progress`, `pending`, or `waiting_on_customer`. Agents with no open work are included with `openCount` 0.

## Update queue

`PATCH /api/tickets/{ticketId}/queue`

Body: `{ "queue": "billing", "category": "invoice" }`. The category must belong to the queue. `200` returns the full ticket and publishes `ticket.updated`. This is the apply path for an approved queue proposal. The assistant's own tools do not call it.

## Update priority

`PATCH /api/tickets/{ticketId}/priority`

Body: `{ "priority": "high" }`. `priorityRank` is set from the label. `200` returns the full ticket and publishes `ticket.updated`. This is the apply path for an approved priority proposal.

## Assistant

The human-approved assistant lives in `assistant/` and listens on port 8090. It reads tickets through this API. `TICKET_API_URL` is the API root, for example `http://127.0.0.1:8080/api`.

`POST /api/proposals` with `ticketId`, `proposalType` (`draft_reply`, `suggest_queue`, `suggest_priority`), and `agentId` gathers context with read-only tools and pauses for review.

`POST /api/proposals/{proposalId}/decision` with `agentId` and `decision` (`approve`, `reject`, or `edit`) resumes that review. An edit also sends the replacement `body`, or `queue` and `category`, or `priority`. A second decision is `409` `double_resume`. An expired proposal is `410` `expired` and is not applied. An agent who cannot review that ticket is `403` `unauthorized`, and the proposal stays open.

An approved reply is posted as an `assistant` comment with an empty `authorId`. An approved queue or priority change uses the patch endpoints above. The ticket service still does not write `AssistantActions`. The assistant records that audit itself: model `clouddesk-assist-1`, the decision, the editor, and the proposal time. With `ASSISTANT_AUDIT=spanner` those rows are written to `AssistantActions`.

From `assistant`, with the virtualenv:

```text
python -m clouddesk_assistant
```

The portal proxies `/assistant-api` to `ASSISTANT_API_URL` (default unset, so the desk keeps working and proposal review reports that it is unavailable).

## Allowed values

Statuses: `new`, `open`, `pending`, `in_progress`, `waiting_on_customer`, `resolved`, `closed`.

Queues: `general`, `technical`, `billing`, `account`, `access`.

Priorities: `urgent` (rank 1), `high` (rank 2), `medium` (rank 3), `low` (rank 4). Lower rank is more urgent.

Channels: `email`, `portal`, `chat`, `phone`.

Categories belong to one queue:

| Queue | Categories |
| --- | --- |
| billing | `invoice`, `payment`, `subscription`, `refund` |
| technical | `outage`, `api`, `performance`, `bug` |
| account | `user_admin`, `profile`, `company_settings` |
| access | `sso`, `password`, `mfa`, `permissions` |
| general | `question`, `feedback`, `other` |

Author types: `customer`, `agent`, `assistant`, `system`.

Values are case-sensitive after surrounding spaces are removed.

## Events

Both topics are created on startup when they are missing.

`ticket.created` is published only for a successful create. `ticket.updated` is published after a comment, status change, or assignment. A create does not also publish `ticket.updated`.

The payload is JSON. `agentId` is null when the ticket is unassigned. The attribute `eventType` repeats the event name.

```json
{
  "eventType": "ticket.created",
  "ticketId": "44444444-4444-4444-8444-444444444444",
  "customerId": "11111111-1111-4111-8111-111111111111",
  "queue": "billing",
  "status": "new",
  "agentId": null
}
```

Publish runs after the Spanner commit. If the publish fails, the response is `503` and the row is already saved. The body includes `ticketId` so the caller can read the saved ticket.

```json
{
  "error": "unavailable",
  "message": "The ticket was saved but the event was not published",
  "ticketId": "44444444-4444-4444-8444-444444444444"
}
```

## Errors

Validation failures are `400`. Missing customers, tickets, and agents are `404`. Unexpected failures are `500` with a generic message and no stack trace.

```json
{
  "error": "validation_error",
  "message": "Request fields are invalid",
  "fields": {
    "queue": "queue must be one of general, technical, billing, account, access"
  }
}
```

```json
{
  "error": "not_found",
  "message": "Ticket was not found"
}
```

`error` is `validation_error`, `not_found`, `unavailable`, or `internal_error`. `fields` and `ticketId` are omitted when they do not apply.

## Tests

From `ticket-service`:

```text
mvn test
```

JUnit 5 covers the status and comment rules. Mockito covers the rule that a failed request does not publish, and that a successful create publishes `ticket.created` without `ticket.updated`. MockMvc covers the HTTP status and error shape. The emulator test uses Testcontainers with the Spanner emulator and the Pub/Sub emulator: create, read, queue, comment, reject resolve while unassigned, assign (`new` becomes `open`), resolve, and the matching events.
