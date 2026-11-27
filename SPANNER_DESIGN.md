# Spanner Design

**Schema, interleaving, keys, indexes, and transactions for the ticket store**

> **Evidence boundary.** The schema (`spanner/schema.sql`, GoogleSQL dialect) has run only on the **Cloud Spanner emulator** (`gcr.io/cloud-spanner-emulator/emulator:1.5.59`). `spanner/verify.py` checks it there. Neither was re-run for this documentation. No Spanner instance was provisioned, no production query plan was read, and no capacity was measured. The emulator can't show optimizer plans, so the repository verifies index use by forcing each index and comparing rows with a base-table scan.

---

## 1. Data model

```mermaid
erDiagram
  Customers ||--o{ Tickets : "INTERLEAVE IN PARENT · ON DELETE CASCADE"
  Tickets ||--o{ TicketComments : "INTERLEAVE IN PARENT · ON DELETE CASCADE"
  Tickets ||--o{ AssistantActions : "INTERLEAVE IN PARENT · ON DELETE CASCADE"
  Agents |o--o{ Tickets : "FK_Tickets_Agent · ON DELETE NO ACTION"
  Customers {
    STRING_36 CustomerId PK
    STRING_200 DisplayName
    STRING_320 Email
    STRING_32 Tier
    STRING_32 Status
    TIMESTAMP CreatedAt "commit ts"
    TIMESTAMP UpdatedAt "commit ts"
  }
  Tickets {
    STRING_36 CustomerId PK
    STRING_36 TicketId PK
    STRING_36 AgentId "nullable FK"
    STRING_500 Subject
    STRING_MAX Description
    STRING_32 Status
    STRING_16 Priority
    INT64 PriorityRank "1 urgent … 4 low"
    STRING_64 Queue
    STRING_64 Category
    TIMESTAMP CreatedAt "commit ts"
    TIMESTAMP UpdatedAt "commit ts"
    TIMESTAMP ResolvedAt
    TIMESTAMP ClosedAt
  }
  TicketComments {
    STRING_36 CustomerId PK
    STRING_36 TicketId PK
    STRING_36 CommentId PK
    STRING_16 AuthorType
    STRING_36 AuthorId "polymorphic, not a key"
    STRING_MAX Body
    BOOL IsInternal
  }
  AssistantActions {
    STRING_36 CustomerId PK
    STRING_36 TicketId PK
    STRING_36 ActionId PK "= proposalId"
    STRING_64 ActionType
    STRING_64 Model
    STRING_32 Status
    FLOAT64 Confidence
    STRING_MAX Summary
  }
  Agents {
    STRING_36 AgentId PK
    STRING_32 Role
    STRING_64 Team
    INT64 MaxConcurrent
  }
```

## 2. Why this shape

| Decision | Reason | Cost accepted |
| --- | --- | --- |
| Tickets interleaved in Customers | Opening a customer and their tickets is one local range read | Queue and workload reads cut across customers and need global indexes. A very busy customer concentrates writes on one split |
| Comments and AssistantActions interleaved in Tickets | A thread and its audit are always read with the ticket. Cascade matches lifetime | Depth 2, well under Spanner's limit of 7 |
| Agents as a root, linked by FK | Assignment changes. Interleaving under an agent would move rows on reassignment | FK doesn't cascade. Deactivate an agent (`Status = offline`), don't delete |
| UUIDv4 keys (`STRING(36)`) | Random first key column spreads inserts across splits. Monotonic ids would hotspot one split | Not human-typeable. `TicketLookup` resolves a bare ticket id |
| Parent key first in child keys | `(CustomerId, TicketId, CommentId)` keeps a thread contiguous | Child lookups need the parent key. `TicketLookup` supplies it |
| Commit timestamps on `CreatedAt` and `UpdatedAt` | Server-assigned, monotonic per row, matches commit order | A table can't be read again in the same transaction after a DML write of `PENDING_COMMIT_TIMESTAMP()`. The service uses mutations and re-reads afterwards |
| `ResolvedAt` and `ClosedAt` as plain timestamps | Lifecycle moments, often null. The seed writes history | Writers must set them correctly. `TicketRules.planStatus` does |
| `PriorityRank` integer beside `Priority` label | Strings don't sort by urgency (`high` < `low` < `medium` < `urgent`) | Two columns can drift. Writers set both in one mutation |
| GoogleSQL dialect | `INTERLEAVE`, `STORING`, and `NULL_FILTERED` expressed natively | Not portable to the PostgreSQL dialect without edits |

## 3. Access paths

| Screen or call | Query shape | Served by | Covering? |
| --- | --- | --- | --- |
| Open ticket by id | `WHERE TicketId = @id` | `TicketLookup` (unique, global), forced | Header yes. `Description` needs one base-row read |
| Ticket thread | `WHERE CustomerId = @c AND TicketId = @t ORDER BY CreatedAt, CommentId` | `TicketComments` primary key (interleaved) | Yes |
| Queue board, with status | `WHERE Queue = @q AND Status = @s ORDER BY PriorityRank, CreatedAt, CustomerId, TicketId LIMIT @n` | `QueueStatus (Queue, Status, PriorityRank, CreatedAt)`, forced | Yes, through `STORING (Subject, AgentId, Channel, Category, Priority)` |
| Queue board, all statuses | Same, ordered by `Status` first | `QueueStatus`, forced | Yes |
| Customer history | `WHERE CustomerId = @c ORDER BY CreatedAt DESC, TicketId` | Base table prefix. `CustomerTickets` exists but isn't forced | Base read is local (interleaved) |
| Agent workload | `WHERE AgentId IS NOT NULL AND Status IN (…)` | **Full scan** of assigned tickets, counted in Java (F13) | — |
| Agents directory | `SELECT … FROM Agents ORDER BY DisplayName` | Base table (8 rows) | — |

### Index catalogue

| Index | Key | STORING | Locality | Notes |
| --- | --- | --- | --- | --- |
| `QueueStatus` | `Queue, Status, PriorityRank, CreatedAt` (+ PK suffix) | Subject, AgentId, Channel, Category, Priority | Global | `CreatedAt` comes after an equality prefix, so it doesn't hotspot |
| `TicketLookup` | `TicketId` | Status, Priority, Subject, Queue, AgentId, Channel, CreatedAt, UpdatedAt | Global, `UNIQUE` | Enforces ticket-id uniqueness across customers |
| `AgentWorkload` | `AgentId, Status, PriorityRank` | Subject, Queue, Priority, Channel, UpdatedAt | Global, `NULL_FILTERED` | Unassigned tickets aren't indexed. `AgentId IS NULL` must use another path |
| `CustomerTickets` | `CustomerId, Status, CreatedAt DESC` | Subject, Priority, PriorityRank, Queue, AgentId | `INTERLEAVE IN Customers` | Local to the customer's split |

Each index costs a write on every ticket change. `QueueStatus` and `TicketLookup` are updated on every status, priority, queue, or assignment change. `STORING` lists are limited to the columns each screen shows.

## 4. Transactions in the ticket service

| Operation | Pattern | Consistency |
| --- | --- | --- |
| `find` | `readOnlyTransaction()`: index read, then comments read in the same snapshot | Strong, lock-free, one consistent snapshot |
| `listQueue`, `listAgents`, `listCustomerTickets`, `countWorkload` | `singleUse()` query | Strong single read |
| `insert` | `singleUse().readRow(Customers)`, then a separate `write(insert mutation)` | The customer check isn't in the write transaction (F18). Interleaving still guarantees the parent exists at commit |
| `addComment`, `updateStatus`, `assign`, `updateQueue`, `updatePriority` | `readWriteTransaction().run`: `readRow` the ticket (locks it), apply the rule to the locked state, buffer mutations | Serialisable. Retried by the client library on abort |
| After every write | New read-only transaction through `TicketLookup` | Returns committed values, including the commit timestamp |

```mermaid
sequenceDiagram
  participant S as TicketService
  participant R as SpannerTicketStore
  participant DB as Spanner
  S->>R: updateStatus(id, plan)
  R->>DB: find(id) via TicketLookup (gets CustomerId)
  R->>DB: BEGIN read-write
  R->>DB: readRow Tickets(CustomerId, TicketId) · shared lock
  R->>R: plan = TicketRules.planStatus(locked, status)
  R->>DB: buffer update(Status, UpdatedAt=COMMIT_TIMESTAMP, ResolvedAt, ClosedAt)
  R->>DB: COMMIT (exclusive lock, TrueTime commit ts)
  R->>DB: find(id) again
  R-->>S: Ticket
```

The `TransactionRunner` can re-run the lambda after an `ABORTED` error, so the lambdas only buffer mutations and throw domain exceptions. `unwrap` restores `FieldValidationException` and `ResourceNotFoundException` from the library's wrapper.

## 5. Seed and verifier

| Seed rule | Check |
| --- | --- |
| Exact quotas: 50 customers, 8 agents, 300 tickets, status, priority, queue, channel, and tier margins | `constants.py` asserts the sums at import. `verify.check_counts` reads the emulator |
| `new` tickets unassigned. Later states assigned. Resolved and closed have the matching timestamps | `check_realism` |
| Agents take their own team's queue. The supervisor takes any | `check_realism` |
| `open + in_progress` ≤ `MaxConcurrent` per agent | `check_realism` |
| Inactive customers own only closed tickets | `check_realism` |
| Every ticket has classify, route, and sentiment actions | `check_realism` |
| Seed timestamps are 2 minutes behind the clock (commit-timestamp columns reject future values) | `seed.py` |

Catalogue checks read `INFORMATION_SCHEMA` for parents, cascade, uniqueness, `NULL_FILTERED`, the interleaved index parent, key order (including `CreatedAt DESC`), and `STORING` sets. Each index access path is compared three ways: unhinted, `FORCE_INDEX=<index>`, and `FORCE_INDEX=_BASE_TABLE`. A final probe writes one commit timestamp through customer, ticket, comment, and action, deletes the customer, and requires the cascade. Agents must survive.

## 6. Emulator limits that matter

| Limit | Consequence |
| --- | --- |
| No real query plans (`PROFILE` and `PLAN` return no nodes) | Index use is inferred by forcing. Production plans and statistics are unknown |
| Analytic functions such as `ROW_NUMBER` rejected | The verifier uses joins and key reads |
| Null-filtered index needs an emulator-only hint to be forced | Not in application queries |
| In memory, single node | No capacity, latency, split, or hotspot evidence |
| No IAM, backups, PITR, change streams | None of these is exercised |

## 7. Findings

| ID | Severity | Finding | Recommendation |
| --- | --- | --- | --- |
| F13 | Medium | `countWorkload` reads every assigned ticket in an open state and counts in Java. It runs on every proposal through `get_agent_load` | `SELECT AgentId, COUNT(*) … GROUP BY AgentId` through `AgentWorkload`, or keep per-agent counters updated in the same transaction as assignment and status |
| F18 | Low | Create checks the customer outside the write | Read and insert in one read-write transaction |
| F19 | Low | Emulator-only. No backups or PITR (`version_retention_period`), no change streams, no plans, no instance sizing. Hot-customer risk accepted | Provision with Terraform. Set PITR. Enable Query Insights and request tags. Load-test a hot customer |
| — | Low | No unique index on `Customers.Email` or `Agents.Email`, no `CHECK` constraints, no generated `PriorityRank` | Add before accepting customer and agent writes. A stored generated column removes drift |
| — | Info | `CustomerTickets` isn't forced in `listCustomerTickets` | Either force it or drop it. An unused index still costs writes |

## 8. If this went to production

1. **Instance.** Regional configuration near Cloud Run. Start with a small compute allocation (processing units) and autoscaling. Set PITR to 7 days.
2. **Events.** Add a change stream on `Tickets` and `TicketComments` (or an outbox table) so events are derived from commits. See [EVENT_ARCHITECTURE.md](EVENT_ARCHITECTURE.md).
3. **Reads.** Use bounded-staleness reads (for example 10–15 s) for the queue board, which doesn't need strong reads, to reduce leader load. Keep strong reads for the ticket page and every write.
4. **Workload counters.** Replace the scan (F13).
5. **Tags and priorities.** Request tags per endpoint, and low priority for batch jobs such as the seed.
6. **Least privilege.** The repository notes say Spanner can't scope access to a table, so the assistant holds `roles/spanner.databaseUser`. IAM alone can't, but Spanner **fine-grained access control** can:

   ```sql
   CREATE ROLE assistant_audit;
   GRANT SELECT, INSERT, UPDATE ON TABLE AssistantActions TO ROLE assistant_audit;
   ```

   Grant the assistant's service account `roles/spanner.fineGrainedAccessUser`, plus `roles/spanner.databaseRoleUser` with an IAM condition naming `assistant_audit`. Then drop `databaseUser`. The client must name the database role when it connects.
