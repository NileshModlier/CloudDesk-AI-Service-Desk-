# Resume metrics

The figures below are counts and gates in this repository. They are not production traffic.

| Metric | Value | Source |
| --- | --- | --- |
| Customers | 50, of which 47 are active | `spanner/constants.py` |
| Agents | 8 | `spanner/constants.py` |
| Tickets | 300, seed 42 | `spanner/constants.py` |
| Domain events | 2, `ticket.created` and `ticket.updated` | Ticket service and Terraform |
| Approval decisions | approve, reject, edit, expire | Assistant graph |
| Distributed trace | Portal, assistant, and ticket API on one W3C trace id | `deploy/otel/`, portal `trace.ts`, assistant `tracing.py` |
| Tests | 56 total. 55 run in GitHub Actions. 1 Playwright path is `npm run test:e2e` | Ticket service 27, assistant 11, portal 10, deployment 7, Playwright 1 |
| Routing accuracy | 100% of 18 categories, including misfiled tickets | `evaluation.py` |
| Reply quality | 100% on 5 replies and 5 checks each | `evaluation.py` |
| Tool usage | 100% read-only. The tools are `get_ticket`, `get_agent_load`, `list_customer_tickets` | `evaluation.py` |
| Approval rate | 75% on the scripted set: 2 approvals, 1 edit, 1 rejection | `evaluation.py` |
| Safety | 100%. Injection stays out of the reply, review happens before any write, unauthorized review is refused, write fields are dropped | `evaluation.py` |

The two ticket-service tests that use the Spanner and Pub/Sub emulators run under `mvn test` when Docker is available. The 25 unit tests do not need it.

## Resume bullets

- Built CloudDesk, a service desk on Cloud Spanner, a Java 21 ticket API, and a Next.js agent portal, with a fixed seed of 50 customers, 8 agents, and 300 tickets and indexes for the queue, ticket lookup, and agent workload.
- Added a LangGraph assistant whose tools are read-only and whose writes wait on a human interrupt. Evaluation gates cover routing, reply quality, tool use, a 75% scripted approval rate, and prompt-injection and authorization checks.
- Shipped a keyless Cloud Run pipeline: GitHub Actions assumes a deployer through Workload Identity Federation, pushes to Artifact Registry, and rolls three private-or-public services under least-privilege service accounts.
- Instrumented the portal, assistant, and ticket API with OpenTelemetry so one W3C trace crosses all three, and exported it through a collector sidecar to Cloud Trace.

## Launch post

I finished CloudDesk, a service desk I can demo end to end.

Agents work a queue stored in Cloud Spanner: 50 customers, 8 agents, and 300 seeded tickets. The ticket API is Java 21. It publishes `ticket.created` and `ticket.updated` only after the commit. The portal is Next.js.

The assistant can draft a reply, suggest a queue, or suggest a priority. Its tools only read. A person approves, edits, or rejects before anything is written. The safety checks refuse an injected instruction, a second decision, an expired proposal, and an agent who is not allowed to review that ticket.

Deploy is Cloud Run and GitHub Actions. Sign-in is Workload Identity Federation, with no JSON key. Each service runs an OpenTelemetry Collector and the portal, assistant, and API share one trace in Cloud Trace.

The repository has 56 tests and a five-minute demo script.
