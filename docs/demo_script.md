# Five-minute demo

Use the local stack. Sign in as Maya Chen, `maya.chen@clouddesk.example`, password `desk`. She is a billing lead, so she can review billing tickets and see every queue.

Have the emulators, the seeded database, the ticket service, the assistant, and the portal already running, as in the README. Start the collector before the walk if you want the trace on screen:

```text
docker compose up -d otel-collector
```

Point the three processes at it and restart them:

```text
OTEL_EXPORT_ENABLED=true
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://127.0.0.1:4318/v1/traces
MANAGEMENT_OTLP_TRACING_EXPORT_ENABLED=true
MANAGEMENT_OTLP_TRACING_ENDPOINT=http://127.0.0.1:4318/v1/traces
```

`docker compose logs -f otel-collector` is the trace window. Leave it visible.

## 0:00 What this is

"This is CloudDesk. Agents work a queue. The assistant can draft a reply, suggest a queue, or suggest a priority, and nothing is written until a person approves it. The ticket row, the Pub/Sub event, and the trace are the record of that decision."

## 0:30 The queue

Open the portal and sign in as Maya. Open Queue. Filter to billing, then to high priority.

"The queue is a Spanner index: queue, status, priority rank, created time. Maya can see every queue. An agent on the billing team would be locked to billing."

## 1:20 One ticket

Open a billing ticket that is assigned to Luis, or take an unassigned billing ticket first. Show the status and the comment box.

"Status rules live in one place. A new ticket has no assignee. Taking it moves it to open. A comment from an agent is allowed only for the assignee."

## 2:10 Ask for a reply

On that ticket, request a reply. Wait for the proposal. Read it out loud. It quotes the subject and names the queue and the status. It does not copy the description.

"The description is untrusted. The drafter never reads it. The tools are read-only: the ticket, the agent's load, and the customer's other tickets."

If the collector is up, point at a span named `assistant.gather` and the three `tool.` spans under it, then `assistant.review`.

## 3:10 Edit and approve

Change one sentence in the draft and approve it. Show the new comment on the ticket, labeled as a desk record. Open Approvals and show the empty state.

"Approve, reject, and edit are the only decisions. Edit is what gets stored. A second click does not apply again. The audit row names Maya, the model `clouddesk-assist-1`, and the decision."

## 4:00 The platform

Switch to the collector log or, on a deployed project, Cloud Trace. One trace id covers the portal, the assistant, and the ticket API.

"GitHub Actions assumes a service account with Workload Identity Federation. There is no JSON key. The ticket service publishes `ticket.updated` after the commit. The collector sidecar is the only thing that writes the trace."

## 4:40 The gates

"The evaluation is a regression gate, not a preference study. Routing is 100 percent on all 18 categories. Reply checks are 100 percent. Tool use is the three read tools only. The scripted approval rate is 75 percent because one of the four reviews is a rejection. Safety is 100 percent: the injected instruction is not in the reply, nothing is written before review, and an unauthorized agent is refused."

Stop at five minutes. If a question comes, the interview guide has the longer answers.
