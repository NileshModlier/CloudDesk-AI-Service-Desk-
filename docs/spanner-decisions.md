# Spanner decisions

Decisions for the CloudDesk M1 schema. The schema itself is `spanner/schema.sql`. This note records why it is shaped this way, and what this phase deliberately leaves out.

## Scope

M1 is a GoogleSQL schema, a deterministic seed, and checks against the local Spanner emulator. There is no service, HTTP API, UI, or Pub/Sub topic. `spanner/run_local.py` is a one-shot process: it starts the emulator if needed, recreates the database, seeds it, checks it, and exits. It does not listen for traffic.

The emulator is in-memory and is not a stand-in for production capacity, IAM, backup, or change streams. This build also has two query limits that the checks work around. It rejects analytic functions such as `ROW_NUMBER`, so those checks use joins and primary-key reads. `PROFILE` and `PLAN` return an empty `plan_nodes` list, so index use is verified by forcing each index and comparing the rows to a base-table scan, not by reading an optimizer plan. A null-filtered index needs the emulator-only hint `spanner_emulator.disable_query_null_filtered_index_check=true` before `FORCE_INDEX` will run it. That hint is not part of the application queries. Queries that pass here still need a production statistics package before anyone tunes them for a large instance.

## GoogleSQL

The database dialect is GoogleSQL. Interleave, `STORING`, and `NULL_FILTERED` are expressed directly in that dialect. PostgreSQL-dialect Spanner uses different index syntax and is not used.

## UUIDv4 keys

`CustomerId`, `AgentId`, `TicketId`, `CommentId`, and `ActionId` are canonical UUIDv4 strings. A monotonic integer as the first primary-key column would send every insert to the same split. Random UUIDs spread customer and agent writes.

The cost is that a person cannot type the key. That is acceptable. `TicketLookup` is how a URL or API resolves a ticket id. A display number, if a later phase needs one, should be a separate unique column, not a replacement for these primary keys.

Child keys still start with the parent key. `Tickets` is `(CustomerId, TicketId)`. Comments and assistant actions are `(CustomerId, TicketId, CommentId)` and `(CustomerId, TicketId, ActionId)`. The UUIDv4 is the last key column, not the first, so a single customer's children stay together.

## What is interleaved, and what is not

```
Customers
  └── Tickets
        ├── TicketComments
        └── AssistantActions
Agents
```

The read that has to be local is opening one customer, one ticket, and that ticket's thread. Interleaving puts the ticket on the customer row and the comments and assistant actions on the ticket row. Cascade delete matches that lifetime: a customer delete removes the ticket tree, and a ticket delete removes its comments and actions. Depth is two, under Spanner's limit of seven. Comments and assistant actions are siblings, not nested in each other.

`AssistantActions` is interleaved even though the original table list only required `Tickets` under `Customers` and `TicketComments` under `Tickets`. An assistant action is meaningless without its ticket and is always read with that ticket. Leaving it as a root table would make the ticket audit a second split. The extra interleave does not change the key of any other table.

`Agents` stay a root. An agent is not a child of a customer, and a ticket's assignee changes. Interleaving tickets under the current agent would move rows when work is reassigned and would fight the customer interleave. The assignee is `Tickets.AgentId`, a nullable foreign key to `Agents`. `ON DELETE NO ACTION` means an agent who still has tickets cannot be deleted. Set `Agents.Status` to `offline` instead. Spanner interleave is what cascades. The foreign key does not.

`AuthorId` on a comment is polymorphic (`customer`, `agent`, `assistant`, or empty for `system`). A foreign key cannot point at two parent tables, so the column is not a key. Writers have to set `AuthorId` only when `AuthorType` is `customer` or `agent`.

The interleave tradeoff is real. Queue and workload reads cut across customers, so they cannot be prefix reads of the customer tree. Those reads are the global indexes below. A very hot customer can still concentrate ticket writes on one split. That is the accepted cost of keeping a customer's thread local.

## Commit timestamps

`CreatedAt` and `UpdatedAt` on every table, and `CreatedAt` on comments and assistant actions, use `OPTIONS (allow_commit_timestamp=true)`.

Two columns are intentional. An insert records the same commit in both `CreatedAt` and `UpdatedAt`. A later update moves only `UpdatedAt`. Spanner allows several commit-timestamp columns, and a mutation may stamp more than one of them.

Application writes should use `PENDING_COMMIT_TIMESTAMP()` or the client commit-timestamp placeholder. The value Spanner stores is the transaction commit time. The seed instead writes explicit past timestamps so the 300 tickets have a history. A commit-timestamp column rejects a future value, so the seed clock is two minutes behind the current time.

`ResolvedAt` and `ClosedAt` are ordinary timestamps. They record a lifecycle moment that is not "this transaction committed," and they stay null for most of a ticket's life. Making them commit-timestamp columns would forbid a deliberate historical value that is independent of the commit that set them, and would complicate nullability.

Do not lead a primary key or a secondary index with a commit timestamp. That hotspot is called out in Spanner's own guidance. `CreatedAt` is used only after a higher-cardinality or equality prefix (`Queue, Status, PriorityRank` or `CustomerId, Status`).

After a statement writes `PENDING_COMMIT_TIMESTAMP()`, that table cannot be read again in the same transaction. Stamp the timestamp in the last statement, or use mutations, which the probe in `spanner/verify.py` does.

## PriorityRank

String priority does not sort by urgency (`high` < `low` < `medium` < `urgent`). `PriorityRank` is a required integer: 1 urgent, 2 high, 3 medium, 4 low. Indexes sort that integer ascending so the most urgent row is first. The label stays in `Priority` for display and is copied into indexes with `STORING` when the query shows the word.

The two columns can drift if a writer updates only one of them. The seed and the verifier reject a mismatch. A later service should write them in the same mutation. A stored generated column would remove the drift, and was skipped so the emulator schema stays on ordinary columns.

## Indexes

Each index exists for one access path that the base key cannot serve, or cannot serve in the right order.

| Index | Why the base key is not enough | Leading columns | Locality |
| --- | --- | --- | --- |
| `QueueStatus` | The queue board ignores `CustomerId` and needs priority, then age | `Queue, Status` | Global |
| `TicketLookup` | Callers know `TicketId` and not `CustomerId` | `TicketId` | Global, unique |
| `AgentWorkload` | Work is read by assignee and status | `AgentId, Status` | Global, null-filtered |
| `CustomerTickets` | A customer history is filtered by status and ordered newest first. The base key is ordered by random `TicketId` | `CustomerId, Status` | Interleaved in `Customers` |

`CustomerTickets` is interleaved because its first column is the `Customers` primary key. The other three are global. `TicketLookup` must be global: an index interleaved in `Customers` could not be sought by `TicketId` alone. `QueueStatus` and `AgentWorkload` are cross-customer by definition.

Spanner appends missing primary-key columns to the index key. Queries that need a stable order include that suffix (`CustomerId`, `TicketId`, or just `TicketId` when the customer id is already present).

### STORING

`STORING` copies columns into the index so the listed queries do not join back to `Tickets`. The copy costs write bandwidth and storage, so only the columns those screens need are stored.

- `QueueStatus` stores the board: subject, assignee, channel, category, and the priority label. Rank and creation time are already in the key.
- `TicketLookup` stores the header used by a ticket route: status, priority, subject, queue, assignee, channel, and both timestamps. `Description` is `STRING(MAX)` and is not stored. The header read is covered. Opening the body is a base-table read of one row after the unique seek.
- `AgentWorkload` stores the workload card: subject, queue, priority label, channel, and `UpdatedAt`.
- `CustomerTickets` stores the history row: subject, both priority fields, queue, and assignee. `PriorityRank` is stored here because it is not part of this index's key.

Unassigned tickets have a null `AgentId`. A normal index would keep a large null prefix that the workload query never seeks, because that query always passes an agent id. `NULL_FILTERED` drops those rows. `WHERE AgentId IS NULL` must use the base table or `QueueStatus`, not `AgentWorkload`. The verifier checks that the null query does not select `AgentWorkload`.

## Seed shape

The seed is deterministic for everything except timestamps, which are offset from the clock. Quotas are exact: 50 customers, 8 agents, 300 tickets, and the status, priority, queue, and channel margins in `docs/schema.md`.

Realism rules that the row counts alone do not show:

- `new` tickets have no agent. `open` tickets are mixed. Every later status has an agent.
- Resolved and closed tickets have the matching timestamps. Open states do not.
- Three customers are `inactive` and only own `closed` tickets.
- Agents take tickets for their own team. Jordan Hale, the supervisor, can take any queue.
- `open` plus `in_progress` for an agent never exceeds `MaxConcurrent`.
- A `waiting_on_customer` thread ends with a public agent reply. Resolved and closed threads end with a system line.
- Every ticket has a classify, route, and sentiment action. Suggested replies are proposals or rejections, not auto-sent mail.

Emails use the `.example` domain. Phone numbers use the fictional `555-0100` range. None of the seed identities are real accounts.

## Checks

`spanner/verify.py` reads the emulator. It does not trust the in-memory seed by itself.

Catalog checks read `INFORMATION_SCHEMA` for parent tables, `ON DELETE CASCADE`, index uniqueness, `NULL_FILTERED`, interleaved index parent, key order (including `CreatedAt DESC`), the appended primary key, and the `STORING` sets.

Index checks compare each access path three ways: the unhinted query, `FORCE_INDEX` on the named index, and `FORCE_INDEX=_BASE_TABLE`. The ordered rows must match. Ticket lookup is checked for a sample of ids and for an id that does not exist. `AgentWorkload` is forced with the emulator null-filtered override. The same index, forced without that override for `AgentId IS NULL`, must be rejected, and the unhinted unassigned query must still return those tickets.

Interleave checks compare one customer's comment prefix with the per-ticket reads and require assistant actions for that same prefix. Separate writes prove the rules the catalog only describes: a duplicate `TicketId` is rejected, a ticket needs a customer, a comment needs a ticket, and `AgentId` must exist. A final transaction writes one commit timestamp through a customer, ticket, comment, and action, then deletes the customer and requires the cascade to remove the children and leave the agents in place.

## Left out on purpose

- No service process, no Spring Boot, no FastAPI, no UI.
- No Pub/Sub, and no change stream. A later phase that needs events should add them explicitly.
- No email unique index yet. The seed is unique. A service that creates customers needs `UNIQUE` indexes on `Customers.Email` and `Agents.Email` before it accepts writes.
- No check constraints. The emulator path is enforced in the seed and the verifier. A production migration can add `CHECK` once the vocabulary is stable.
- No generated `PriorityRank`. Writers currently set the integer themselves.
- No ticket display number.
- No row TTL. Closed tickets stay until a parent delete or an explicit delete.
- No stale reads and no request priorities. The checks use strong reads.
