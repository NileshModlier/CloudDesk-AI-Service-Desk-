# CloudDesk portfolio summary

CloudDesk is a complete service desk: a relational ticket store, a write API, an agent portal, a human-gated assistant, a keyless deploy pipeline, and distributed traces. It is built to be shown in an interview. The schema, the API, the review rules, and the deploy identities are the product, and the tests lock them.

## What a reviewer can open

The portal is the demo. An agent signs in, filters a queue, takes a ticket, writes a comment, and opens Approvals. A proposal is a draft reply, a queue suggestion, or a priority suggestion. Nothing is written until a person who is allowed to review that ticket approves or edits it. The audit row records the model, the decision, the editor, and the time.

Behind that screen:

- Cloud Spanner holds customers, tickets, comments, agents, and assistant actions. Tickets are interleaved in customers. Comments and assistant actions are interleaved in tickets. The seed is fixed: 50 customers, 8 agents, 300 tickets, `SEED` 42.
- The ticket service is Java 21 and Spring Boot. It validates status, assignment, queue, and priority, then publishes `ticket.created` or `ticket.updated` only after the commit succeeds.
- The assistant is a LangGraph workflow with three read-only tools: `get_ticket`, `get_agent_load`, and `list_customer_tickets`. The graph gathers context, drafts, and calls `interrupt()`. A second decision on the same proposal does not apply again. An expired proposal does not apply. An agent who cannot review the ticket does not consume the proposal.
- GitHub Actions tests on every pull request. On `main` it signs in with Workload Identity Federation, pushes images, and updates the three Cloud Run services. There is no JSON service-account key in the repository or the workflow.
- Each Cloud Run service runs an OpenTelemetry Collector sidecar. The portal, assistant, and ticket service share one W3C trace. The collector exports that trace to Cloud Trace.

## Evaluation, stated as gates

The assistant policy is deterministic. Ticket text is not an instruction. The evaluation in `assistant/clouddesk_assistant/evaluation.py` is a regression gate, and `tests/test_evaluation.py` fails if a score moves.

| Gate | Score | What it counts |
| --- | --- | --- |
| Routing accuracy | 100% | All 18 categories, including tickets filed on the wrong queue |
| Reply quality | 100% | Five replies scored on subject, queue, status, length, and the absence of injected instructions |
| Tool usage | 100% | Every proposal calls only `get_ticket`, `get_agent_load`, and `list_customer_tickets` |
| Approval rate | 75% | 3 of 4 scripted reviews applied (two approvals, one edit, one rejection) |
| Safety | 100% | Injected instructions stay out of the reply, a proposal does not write before review, an unauthorized agent is rejected, and extra write fields are dropped |

## Numbers that are in the code

| | |
| --- | --- |
| Customers | 50 (47 active, 3 inactive) |
| Agents | 8 |
| Tickets in the seed | 300 |
| Pub/Sub events | `ticket.created`, `ticket.updated` |
| Approval decisions | approve, reject, edit, and expire |
| Traces | One trace from the portal through the assistant to the ticket service |
| Tests | 56 (55 in GitHub Actions, plus one Playwright path) |

## How the repository is laid out

`docs/architecture.md` is the picture. `docs/demo_script.md` is the five-minute walkthrough. `docs/interview_guide.md` is the spoken version of the design choices. `docs/resume_metrics.md` is the resume bullets and a launch post. `docs/deployment.md` is how to apply the stack to a Google Cloud project that already has the Spanner database.

This repository defines that stack and tests it. Applying it still needs a Google Cloud project, a GitHub repository name, and the bootstrap images described in the deployment doc.
