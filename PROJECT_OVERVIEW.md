# Project Overview

**CloudDesk: a human-approved service desk on Google Cloud, built as a portfolio project**

> **Evidence boundary.** Business outcomes below are design goals. There are no users, no production traffic, and no deployment. The assistant uses a deterministic policy, not a language model. Seed data is fictional (`.example` emails, 555-0100 phone numbers).

---

## 1. Problem

Support work fails in the gaps between tools. The queue lives in one place, a suggested reply in another, and the record of who changed what is somewhere else. Assistants that write directly to tickets make it worse: a prompt-injected ticket or a wrong guess becomes a customer-facing change with no named reviewer.

## 2. Goals

| Goal | How CloudDesk meets it |
| --- | --- |
| One place to work the queue | Portal queue, ticket, comments, and approvals over one ticket API |
| An assistant that can't act alone | Read-only tools. Apply only after `interrupt()` and a permitted reviewer's decision |
| Every change is evidenced | Spanner row (commit timestamp), Pub/Sub event after commit, audit row, trace |
| Keyless, reviewable delivery | GitHub Actions with Workload Identity Federation. Terraform-owned services |
| One trace per user action | W3C trace context from portal to assistant to ticket API |

## 3. Users and permissions

| Role | Seeded people | Portal label | May review |
| --- | --- | --- | --- |
| `agent` | Luis Ortega (billing), Owen Blake (technical), Hannah Brooks (account), Samir Rahman (access) | Agent | Tickets assigned to them |
| `senior` | Maya Chen (billing), Priya Shah (technical), Elena Voss (general) | Lead | Tickets on their team's queue |
| `supervisor` | Jordan Hale (supervision) | Lead | Any ticket |

## 4. Scope

| In scope | Out of scope |
| --- | --- |
| Tickets, comments, status, assignment, queue, priority | Customer-facing portal, email ingestion, SLAs |
| Three proposal types: draft reply, suggest queue, suggest priority | Autonomous actions, model fine-tuning |
| Spanner schema, seed, and verifier on the emulator | Spanner instance provisioning, backups, capacity planning |
| Two domain events | Event consumers beyond a delivery check |
| Traces | Metrics, dashboards, alerting, SLOs |
| Keyless CI/CD definition | Running it against a real project |

## 5. Delivery phases

| Phase | Deliverable | Status |
| --- | --- | --- |
| M1 Data | GoogleSQL schema, interleaving, 4 indexes, deterministic seed, catalogue and index verifier | Emulator |
| M2 Ticket API | Create, read, queue, comment, status, assign, queue and priority patches. Events after commit | Recorded (27 tests) |
| M3 Portal | Sign-in, queue board, ticket desk, approvals | Run (10 component tests, 1 Playwright path) |
| M4 Assistant | LangGraph gather → draft → review → finish, authorisation, expiry, audit | Run (11 tests) |
| M5 Platform | Terraform (Cloud Run, IAM, WIF, Pub/Sub, Secret Manager, Artifact Registry), workflow, smoke and delivery checks | Defined. 7 static tests Run |
| M6 Telemetry | OTel in all three services, collector sidecar to Cloud Trace | Defined. Local collector path documented |

## 6. Numbers

| Measure | Value | Source |
| --- | --- | --- |
| Customers | 50 (47 active, 3 inactive. Tiers: 10 enterprise, 15 business, 25 standard) | `spanner/constants.py` |
| Agents | 8 (4 agent, 3 senior, 1 supervisor) | `spanner/seed.py` |
| Tickets | 300. Status: 105 closed, 60 resolved, 42 open, 33 in progress, 24 waiting, 21 pending, 15 new | `spanner/constants.py` |
| Queues | general 75, technical 75, billing 60, account 50, access 40 | same |
| Categories | 18 across 5 queues | `vocab.py`, `TicketVocabulary.java` |
| Endpoints | Ticket API 11 plus `/health`. Assistant 4 plus `/health` | Controllers, `http_api.py` |
| Tests | 56: 27 Java, 11 assistant, 10 portal, 7 deploy, 1 Playwright | Counted in source |
| Source size | About 2,600 lines of Java (main and test), 1,160 of assistant Python plus 360 of tests, 2,360 of Spanner seed, verifier, and schema, 2,390 of portal TypeScript, 620 of Terraform | Line counts |

## 7. Principles

1. **Propose, then decide.** A proposal is data. Only a decision causes a write.
2. **The event means the row exists.** Publish after commit, never before.
3. **Read locally, list globally.** Interleave what's read together. Index what's listed across parents.
4. **No keys in CI.** Federation, conditioned on repository and branch.
5. **Say what isn't there.** No model, no deployment, no alerting, and the documents say so.

## 8. What a production version needs first

Fix the public proxy (F1), make review state durable (F2), make events atomic with writes (F3), and enforce authorisation in the services (F4). Then plug in a real model behind the existing `sanitize` and `interrupt`, and measure it on a labelled set (F5, F6). [PROJECT_COMPLETION.md](PROJECT_COMPLETION.md) orders the work.
