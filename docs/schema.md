# CloudDesk Spanner schema

GoogleSQL schema for the CloudDesk service desk. The only database is the local Cloud Spanner emulator. `spanner/schema.sql` is the source of truth applied to that emulator.

| Setting | Value |
| --- | --- |
| Project | `clouddesk-local` |
| Instance | `clouddesk` |
| Instance config | `emulator-config` |
| Database | `servicedesk` |
| Dialect | GoogleSQL (`GOOGLE_STANDARD_SQL`) |
| Emulator | `localhost:9010` (gRPC), `localhost:9020` (REST) |
| Emulator image | `gcr.io/cloud-spanner-emulator/emulator:1.5.59` |

The emulator keeps the database in memory. Stopping the container drops the instance, the schema, and the rows.

## Interleave tree

```
Customers
  └── Tickets
        ├── TicketComments
        └── AssistantActions

Agents
```

`Tickets` is interleaved in `Customers`. `TicketComments` and `AssistantActions` are interleaved in `Tickets`. Deleting a parent cascades through those children. `Agents` is a root table. A ticket points at an agent with `FK_Tickets_Agent`, and deleting an agent does not delete or reassign tickets (`ON DELETE NO ACTION`).

Keys are canonical UUIDv4 strings (`STRING(36)`). `CreatedAt` and `UpdatedAt` are commit-timestamp columns. Seed history is written as explicit past timestamps. A normal insert uses `PENDING_COMMIT_TIMESTAMP()` (DML) or the client `COMMIT_TIMESTAMP` placeholder (mutations).

## Tables

### Customers

Primary key: `CustomerId`.

| Column | Type | Required | Notes |
| --- | --- | --- | --- |
| CustomerId | STRING(36) | yes | UUIDv4 |
| DisplayName | STRING(200) | yes | Primary contact |
| Email | STRING(320) | yes | Contact email |
| Company | STRING(200) | yes | Account name |
| Phone | STRING(32) | no | |
| Tier | STRING(32) | yes | `standard`, `business`, `enterprise` |
| Status | STRING(32) | yes | `active`, `inactive` |
| CreatedAt | TIMESTAMP | yes | Commit timestamp |
| UpdatedAt | TIMESTAMP | yes | Commit timestamp |

### Agents

Primary key: `AgentId`.

| Column | Type | Required | Notes |
| --- | --- | --- | --- |
| AgentId | STRING(36) | yes | UUIDv4 |
| DisplayName | STRING(200) | yes | |
| Email | STRING(320) | yes | |
| Role | STRING(32) | yes | `agent`, `senior`, `supervisor` |
| Team | STRING(64) | yes | `billing`, `technical`, `account`, `access`, `general`, `supervision` |
| Status | STRING(32) | yes | `available`, `busy`, `away`, `offline` |
| MaxConcurrent | INT64 | yes | Cap on `open` + `in_progress` tickets |
| CreatedAt | TIMESTAMP | yes | Commit timestamp |
| UpdatedAt | TIMESTAMP | yes | Commit timestamp |

`offline` is reserved for a deactivated agent. The seed does not use it. Deactivate an agent instead of deleting one while tickets still reference `AgentId`.

### Tickets

Primary key: `(CustomerId, TicketId)`. Interleaved in `Customers` with `ON DELETE CASCADE`.

| Column | Type | Required | Notes |
| --- | --- | --- | --- |
| CustomerId | STRING(36) | yes | Parent key |
| TicketId | STRING(36) | yes | UUIDv4. Unique across all customers via `TicketLookup` |
| AgentId | STRING(36) | no | Null while the ticket is on a queue |
| Subject | STRING(500) | yes | |
| Description | STRING(MAX) | yes | Opening request. Not copied into secondary indexes |
| Status | STRING(32) | yes | See statuses below |
| Priority | STRING(16) | yes | `urgent`, `high`, `medium`, `low` |
| PriorityRank | INT64 | yes | `1` urgent, `2` high, `3` medium, `4` low |
| Channel | STRING(32) | yes | `email`, `portal`, `chat`, `phone` |
| Category | STRING(64) | yes | Must belong to `Queue` |
| Queue | STRING(64) | yes | `general`, `technical`, `billing`, `account`, `access` |
| CreatedAt | TIMESTAMP | yes | Commit timestamp |
| UpdatedAt | TIMESTAMP | yes | Commit timestamp |
| ResolvedAt | TIMESTAMP | no | Plain timestamp. Set only for `resolved` and `closed` |
| ClosedAt | TIMESTAMP | no | Plain timestamp. Set only for `closed` |

`PriorityRank` is the sort key. Lower is more urgent, so an ascending index lists urgent work first. `Priority` is the label shown to people.

Categories by queue:

| Queue | Categories |
| --- | --- |
| billing | `invoice`, `payment`, `subscription`, `refund` |
| technical | `outage`, `api`, `performance`, `bug` |
| account | `user_admin`, `profile`, `company_settings` |
| access | `sso`, `password`, `mfa`, `permissions` |
| general | `question`, `feedback`, `other` |

Status lifecycle:

| Status | Agent | ResolvedAt | ClosedAt |
| --- | --- | --- | --- |
| `new` | empty | empty | empty |
| `open` | empty or set | empty | empty |
| `pending` | set | empty | empty |
| `in_progress` | set | empty | empty |
| `waiting_on_customer` | set | empty | empty |
| `resolved` | set | equal to `UpdatedAt` | empty |
| `closed` | set | set, and not after `ClosedAt` | equal to `UpdatedAt` |

`MaxConcurrent` counts only `open` and `in_progress`. `pending` and `waiting_on_customer` still belong to the agent, and an agent is `busy` at 8 or more of those four statuses, `away` at zero, and `available` otherwise.

### TicketComments

Primary key: `(CustomerId, TicketId, CommentId)`. Interleaved in `Tickets` with `ON DELETE CASCADE`.

| Column | Type | Required | Notes |
| --- | --- | --- | --- |
| CustomerId | STRING(36) | yes | Parent prefix |
| TicketId | STRING(36) | yes | Parent prefix |
| CommentId | STRING(36) | yes | UUIDv4 |
| AuthorType | STRING(16) | yes | `customer`, `agent`, `assistant`, `system` |
| AuthorId | STRING(36) | no | Customer or agent id. Empty for `system` and `assistant` |
| Body | STRING(MAX) | yes | |
| IsInternal | BOOL | yes | Customer and system comments are public |
| CreatedAt | TIMESTAMP | yes | Commit timestamp |

`AuthorId` is polymorphic, so it is not a foreign key. The seed uses `customer`, `agent`, and `system`. `assistant` is reserved for a later writer.

### AssistantActions

Primary key: `(CustomerId, TicketId, ActionId)`. Interleaved in `Tickets` with `ON DELETE CASCADE`.

| Column | Type | Required | Notes |
| --- | --- | --- | --- |
| CustomerId | STRING(36) | yes | Parent prefix |
| TicketId | STRING(36) | yes | Parent prefix |
| ActionId | STRING(36) | yes | UUIDv4 |
| ActionType | STRING(64) | yes | `classify`, `route`, `sentiment`, `suggest_reply`, `summarize` |
| Model | STRING(64) | yes | Seed model is `clouddesk-assist-1` |
| Status | STRING(32) | yes | `proposed`, `applied`, `rejected`, `failed` |
| Confidence | FLOAT64 | no | 0 through 1 |
| Summary | STRING(MAX) | yes | Short audit line, not the full prompt |
| CreatedAt | TIMESTAMP | yes | Commit timestamp |

Suggested replies stay `proposed` or `rejected` in the seed. The schema allows `applied` when a later workflow sends one.

## Indexes

Spanner appends the base primary key to every secondary index. Declared keys below are the columns written in DDL. Stored columns are the `STORING` list. Primary-key columns are already in the index and are not stored again.

### QueueStatus

```sql
CREATE INDEX QueueStatus
ON Tickets (Queue, Status, PriorityRank, CreatedAt)
STORING (Subject, AgentId, Channel, Category, Priority);
```

Global index. Queue board for one queue and status, urgent and then oldest first. The stored columns cover that board. `Description` is not stored.

```sql
SELECT CustomerId, TicketId, Subject, Priority, AgentId, Channel, Category,
       CreatedAt, PriorityRank
FROM Tickets
WHERE Queue = @queue AND Status = @status
ORDER BY PriorityRank, CreatedAt, CustomerId, TicketId;
```

`CustomerId, TicketId` is the primary-key suffix Spanner appends. It makes equal timestamps stable.

### TicketLookup

```sql
CREATE UNIQUE INDEX TicketLookup
ON Tickets (TicketId)
STORING (Status, Priority, Subject, Queue, AgentId, Channel, CreatedAt, UpdatedAt);
```

Global unique index. Ticket pages and APIs address a ticket by `TicketId` alone. The interleaved primary key cannot serve that lookup because it starts with `CustomerId`. The stored columns cover the ticket header. Reading `Description` still joins back to `Tickets`.

```sql
SELECT CustomerId, TicketId, Subject, Status, Priority, Queue, AgentId,
       Channel, CreatedAt, UpdatedAt
FROM Tickets
WHERE TicketId = @ticket_id;
```

### AgentWorkload

```sql
CREATE NULL_FILTERED INDEX AgentWorkload
ON Tickets (AgentId, Status, PriorityRank)
STORING (Subject, Queue, Priority, Channel, UpdatedAt);
```

Global null-filtered index. `NULL_FILTERED` omits tickets with a null `AgentId`, so unassigned queue work is not indexed here. Those rows are read through `QueueStatus`.

```sql
SELECT CustomerId, TicketId, Subject, Queue, Priority, Channel, UpdatedAt,
       PriorityRank, Status
FROM Tickets
WHERE AgentId = @agent_id AND Status = @status
ORDER BY PriorityRank, CustomerId, TicketId;
```

### CustomerTickets

```sql
CREATE INDEX CustomerTickets
ON Tickets (CustomerId, Status, CreatedAt DESC)
STORING (Subject, Priority, PriorityRank, Queue, AgentId),
INTERLEAVE IN Customers;
```

Interleaved in `Customers`, so a customer's ticket list sits with the customer row. Newest first within one status.

```sql
SELECT CustomerId, TicketId, Subject, Priority, PriorityRank, Queue, AgentId,
       Status, CreatedAt
FROM Tickets
WHERE CustomerId = @customer_id AND Status = @status
ORDER BY CreatedAt DESC, TicketId;
```

## Interleaved reads

A customer thread is a primary-key prefix. It does not use the queue, lookup, or workload indexes.

```sql
SELECT c.DisplayName, t.TicketId, t.Subject
FROM Customers AS c
JOIN Tickets AS t ON t.CustomerId = c.CustomerId
WHERE c.CustomerId = @customer_id;

SELECT TicketId, CommentId, AuthorType
FROM TicketComments
WHERE CustomerId = @customer_id;

SELECT TicketId, ActionId, ActionType
FROM AssistantActions
WHERE CustomerId = @customer_id;
```

One ticket's comments use the full parent prefix:

```sql
SELECT CommentId, AuthorType, Body, IsInternal, CreatedAt
FROM TicketComments
WHERE CustomerId = @customer_id AND TicketId = @ticket_id
ORDER BY CreatedAt, CommentId;
```

## Seed

`python -m spanner.run_local` rebuilds the database and loads a deterministic seed (`SEED = 42`). Counts are fixed. Timestamps move with the clock and stay at least two minutes in the past so commit-timestamp columns accept them.

| Table | Rows |
| --- | --- |
| Customers | 50 (10 enterprise, 15 business, 25 standard; 47 active, 3 inactive) |
| Agents | 8 |
| Tickets | 300 |
| TicketComments | 978, at least one on every ticket |
| AssistantActions | 1,421. Every ticket has classify, route, and sentiment |

Ticket margins:

| Status | Tickets | Priority | Tickets | Queue | Tickets | Channel | Tickets |
| --- | --- | --- | --- | --- | --- | --- | --- |
| closed | 105 | medium | 135 | general | 75 | email | 150 |
| resolved | 60 | low | 75 | technical | 75 | portal | 75 |
| open | 42 | high | 66 | billing | 60 | chat | 45 |
| in_progress | 33 | urgent | 24 | account | 50 | phone | 30 |
| waiting_on_customer | 24 | | | access | 40 | | |
| pending | 21 | | | | | | |
| new | 15 | | | | | | |

Every `new` ticket is unassigned. About half of `open` tickets are unassigned. Every other status has an agent. Inactive customers have only `closed` tickets. An agent takes work from their own team, except the supervisor, who can take any queue. Live tickets (`open` and `in_progress`) stay within `MaxConcurrent`.

Agents:

| Agent | Role | Team | MaxConcurrent |
| --- | --- | --- | --- |
| Maya Chen | senior | billing | 16 |
| Luis Ortega | agent | billing | 12 |
| Priya Shah | senior | technical | 16 |
| Owen Blake | agent | technical | 12 |
| Hannah Brooks | agent | account | 12 |
| Samir Rahman | agent | access | 12 |
| Elena Voss | senior | general | 16 |
| Jordan Hale | supervisor | supervision | 10 |

Every non-new ticket has a `suggest_reply` action in `proposed` or `rejected`. Threads with at least three comments also get `summarize`. The seed includes `applied`, `failed`, `proposed`, and `rejected`.

## Apply and verify

From the repository root, with Docker Desktop running:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m spanner.run_local
```

`scripts/run-local.ps1` does the same thing. The script starts `docker compose` when the emulator container is not already up, recreates `servicedesk`, applies `spanner/schema.sql`, seeds, and checks:

- row counts and the quotas above
- a full-row read of one row from each table
- status, assignment, category, and agent-capacity rules
- `INFORMATION_SCHEMA` parents, cascade behavior, index keys, and `STORING` columns
- `QueueStatus`, `TicketLookup`, `AgentWorkload`, and `CustomerTickets` return the same ordered rows as a base-table scan when each index is forced
- forcing `AgentWorkload` for `AgentId IS NULL` is rejected because the index is null-filtered
- a customer prefix read of tickets, comments, and assistant actions
- rejection of a duplicate `TicketId`, a child with no parent, and a ticket whose agent does not exist
- one commit timestamp written across a customer, ticket, comment, and action, then removed with `ON DELETE CASCADE`

`python -m spanner.seed` only builds and checks the seed in memory. It does not talk to the emulator.
