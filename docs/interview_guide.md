# Interview guide

These are the questions a hiring loop actually asks about this repository, and the answers that match the code.

## Why Spanner, and why interleave?

Tickets are always read with their customer, and comments are always read with their ticket. Interleaving puts the child rows with the parent so that read is local. The customer id is part of the ticket primary key for that reason. Opening a ticket from a notification only has the ticket id, so `TicketLookup` is a unique index on ticket id and the service forces that index. The queue screen uses `QueueStatus`, ordered by priority rank and created time.

Commit timestamps are the mutation time. After a statement writes a commit timestamp, that transaction does not read the same table again. The service re-reads after the commit when the response needs the stored value.

## Why publish after the commit?

The event means the row exists. Publishing inside the transaction can emit an event for a write that then rolls back. Publishing after the commit can fail once the row is saved, and that failure is a 503 that includes the ticket id so a caller can reconcile. Create emits `ticket.created` only. Later changes emit `ticket.updated`.

## Why is the assistant not allowed to write?

The tools return data. Apply is a node that runs after `interrupt()`. A model, or a hostile description, cannot call a write tool because no write tool is registered. The drafter sees subject, queue, status, category, and priority. Description and comments are stripped before they are checkpointed. `sanitize` drops any extra field, including a request to apply immediately.

The evaluation locks that behavior: injected text is absent from the reply, a proposal creates no write, an agent outside the ticket cannot start a review, and the tool list stays the three readers.

## Who can approve?

An agent can review only a ticket assigned to them. A senior can review tickets on their own queue. The supervisor can review any ticket. An unauthorized resume returns 403 and does not consume the interrupt, so the person who is allowed to review can still decide. A second decision returns 409. An expired proposal returns 410 and is not applied.

## Why these service accounts?

The ticket runtime identity can use one database, publish two topics, and read one secret. The assistant can use the same database, because that is the predefined role that can insert an audit row, and it can invoke the ticket service. The portal can invoke the ticket service and the assistant. The deployer can push images and roll a revision, and it cannot change the invoke policy. GitHub receives a token only for `main` on the named repository. The workflow has `id-token: write` and no `credentials_json`.

## How does one trace cross three services?

The portal extracts an incoming `traceparent`, starts `portal.ticket` or `portal.assistant`, and injects a new `traceparent` with the same trace id. The assistant injects that header on the ticket client. Spring Boot's OpenTelemetry bridge continues it on the ticket service. Each process exports OTLP to a collector on localhost. The collector's only pipeline is traces, and the exporter is Cloud Trace. On a laptop the same collector image is started with a debug exporter so the demo can show the spans without a Google Cloud project.

## What would you change next?

The policy is deterministic on purpose, so the safety tests have an exact expected output. Replacing the drafter with a model keeps the same graph: the tools stay read-only, `sanitize` still bounds the output, and `interrupt()` still sits in front of apply. The evaluation becomes a scored sample instead of a 100 percent gate, and the gate stays on the safety checks.

Table-level database permissions would let the assistant insert `AssistantActions` without a general `databaseUser` grant. Spanner does not offer that, so the role is documented as the narrowest predefined role that can write the audit.

## What is deliberately small?

The seed is 300 tickets so the queue and the indexes can be shown, not so the system can claim production traffic. There is no dashboard and no alert policy. The observability in this project is the trace of one agent action. Health checks are `/health` and the Cloud Run startup probe.
