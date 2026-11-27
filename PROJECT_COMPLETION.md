# Project Completion

**What was built, what was verified, what the review found, and what has to happen before CloudDesk could take real traffic**

> **Evidence boundary.** This report covers the repository as of 27 November 2026. "Complete" means **built and tested locally**, not deployed. The Google Cloud stack is **defined** in Terraform and GitHub Actions and has never been applied. Spanner and Pub/Sub ran only as emulators. The assistant is a deterministic policy, not a language model. 29 of 56 tests were re-run here and passed. The 27 Java tests are recorded in the repository but couldn't be re-run, because Maven Central isn't reachable from this workspace.

---

## 1. Summary

| Area | Status |
| --- | --- |
| Local build | **Complete.** All three services and the Spanner schema run against the emulators |
| Tests | **Passing.** 29 re-run (assistant 11, deploy 7, portal 10, Playwright 1). 27 Java recorded |
| Infrastructure as code | **Defined.** Cloud Run, IAM, WIF, Pub/Sub, Secret Manager, Artifact Registry. Not applied |
| Release pipeline | **Defined.** Test, containerise, deploy, verify. Never run against a project |
| Production readiness | **Not ready.** One critical and five high findings. F1 alone blocks any public deployment |

**Verdict:** a well-structured portfolio build with clear seams and honest tests. It's ready for review and for interviews. It isn't ready for real users until identity is enforced at the edge (F1, F4) and the assistant's state is durable (F2).

## 2. Brief versus repository

| Brief item | In the repository | Evidence |
| --- | --- | --- |
| Java 21 | Ticket service, `java.version` 21, Temurin 21 images | Recorded |
| Spring Boot | 3.5.16 with Spring Cloud GCP 7.5.2 (Spanner, Pub/Sub), validation, Actuator | Recorded |
| FastAPI | Assistant HTTP API, 4 routes plus `/health` | Run |
| LangGraph | `StateGraph` with `interrupt()` and a checkpointer. **No language model**: the drafter is a deterministic policy | Run |
| Cloud Spanner | GoogleSQL schema, interleaving, 4 indexes, seed and verifier. **Emulator only** | Emulator |
| Cloud Run | 3 services with sidecars, probes, and scaling, in Terraform | Defined |
| Pub/Sub | 2 topics, publish after commit, delivery check. **Emulator** locally, topics defined in Terraform | Emulator · Defined |
| OpenTelemetry | SDKs in all three services, W3C propagation, collector sidecar. Spans checked locally | Run (local) · Defined (Cloud Trace) |
| GitHub Actions | One workflow, WIF, SHA-tagged images, smoke and event checks | Defined (static tests Run) |
| React | Next.js 15, React 19 portal | Run |

## 3. Verification performed on 27 November 2026

| Check | Result |
| --- | --- |
| Assistant `pytest` | 11 passed |
| Deploy `pytest` | 7 passed |
| Portal Vitest | 10 passed (5 files) |
| Portal Playwright | 1 passed, against the built-in fixture desk |
| Portal `next build` | Succeeded, 9 routes |
| `evaluate()` | Routing 1.0, reply 1.0, tools 1.0, approval 0.75, safety 1.0. Matches the repository |
| Ticket service `mvn test` | **Not run.** Maven Central unreachable. 27 tests recorded as passing |
| Assistant probes | Subject injection echoed. 404 on a second instance. Concurrent approvals both return 200 (one write). Failed apply then 409. Expiry audited as `failed` |
| Portal proxy probe | Three unauthenticated writes forwarded by the production build. Password found in the client bundle |
| Span check | Propose: `tool.*` ×3, `assistant.gather`, `assistant.draft`, `assistant.review`. Decide: `assistant.review`, `assistant.finish` |

## 4. Deliverables by phase

| Phase | Delivered | Evidence |
| --- | --- | --- |
| M1 Data | Schema (5 tables, 4 indexes), deterministic seed (seed 42: 50 customers, 8 agents, 300 tickets), catalogue and index verifier | Emulator |
| M2 Ticket API | 11 endpoints plus health. Rules, Spanner store, events after commit, error mapping | Recorded |
| M3 Portal | Sign-in, queue board, ticket desk, approvals, server proxies with ID tokens and trace headers | Run |
| M4 Assistant | Graph, 3 read-only tools, `sanitize`, `can_review`, expiry, Spanner audit | Run |
| M5 Platform | Terraform, WIF, workflow, smoke and delivery scripts | Defined, static tests Run |
| M6 Telemetry | SDK setup in three runtimes, collector configs (Cloud Trace and local debug) | Run (local) · Defined |
| Documentation | 17 documents in this set | This set |

## 5. Findings

| ID | Severity | Finding | Where it's covered |
| --- | --- | --- | --- |
| F1 | **Critical** | Public portal is an unauthenticated open proxy. Sign-in is checked in the browser only | [SECURITY_MODEL](SECURITY_MODEL.md) |
| F2 | High | Assistant state (`MemorySaver`, `_known`, `_applied`) is in process memory on 0–4 instances | [LANGGRAPH_DESIGN](LANGGRAPH_DESIGN.md) |
| F3 | High | Publish after commit with no outbox. A failed publish loses the event. Create isn't idempotent | [EVENT_ARCHITECTURE](EVENT_ARCHITECTURE.md) |
| F4 | High | Role and team rules enforced only in the UI. Actors are caller-asserted. Assignment ignores team and `MaxConcurrent` | [SECURITY_MODEL](SECURITY_MODEL.md) |
| F5 | High | Evaluation gates compare the implementation with itself | [EVALUATION_RESULTS](EVALUATION_RESULTS.md) |
| F6 | High | No language model. Confidence values are constants | [LANGGRAPH_DESIGN](LANGGRAPH_DESIGN.md) |
| F7 | Medium | Subject-line injection echoed into drafted replies | [EVALUATION_RESULTS](EVALUATION_RESULTS.md) |
| F8 | Medium | Event contract lacks id, time, version, schema, ordering key, and DLQ. No consumer | [EVENT_ARCHITECTURE](EVENT_ARCHITECTURE.md) |
| F9 | Medium | Collector lacks `health_check` and a startup probe, `memory_limiter`, and `resourcedetection` | [OBSERVABILITY](OBSERVABILITY.md) |
| F10 | Medium | Traces only. No SLOs, alerts, metrics, or log correlation. 100% sampling. Edge trusts inbound `traceparent`. Propose and decide traces unlinked | [OBSERVABILITY](OBSERVABILITY.md) |
| F11 | Medium | Global lock serialises graph runs. Concurrent decisions both return 200 | [LANGGRAPH_DESIGN](LANGGRAPH_DESIGN.md) |
| F12 | Medium | Audit gaps: editor only in the summary, no decided time, expiry recorded as `failed`, failed proposals not retryable | [EVALUATION_RESULTS](EVALUATION_RESULTS.md) |
| F13 | Medium | Workload endpoint scans all tickets on every proposal | [SPANNER_DESIGN](SPANNER_DESIGN.md) |
| F14 | Medium | No canary or rollback. Unpinned actions, images, and Python deps. No Docker build, Terraform plan, or Playwright on PRs. No concurrency group | [CI_CD](CI_CD.md) |
| F15 | Low | Java tests not re-run in this review | [TESTING_STRATEGY](TESTING_STRATEGY.md) |
| F16 | Low | `run.developer` granted project-wide. WIF matches the repository name, not immutable ids | [CI_CD](CI_CD.md) |
| F17 | Low | Ingress `all` on private services. Assistant holds `databaseUser` where fine-grained access control could narrow it. Database id kept as a secret | [SECURITY_MODEL](SECURITY_MODEL.md) |
| F18 | Low | Create checks the customer outside the write transaction | [SPANNER_DESIGN](SPANNER_DESIGN.md) |
| F19 | Low | Emulator-only Spanner. No backups or PITR, no seeding path for a real database, hot-customer risk | [SPANNER_DESIGN](SPANNER_DESIGN.md) |
| F20 | Low | Live event check auto-acks and leaves a smoke ticket on each deploy | [CI_CD](CI_CD.md) |
| F21 | Low | Cold starts at min 0 with no CPU boost. Sidecar doubles the resource request | [OBSERVABILITY](OBSERVABILITY.md) |
| F22 | Low | Portal silently falls back to the fixture desk when `TICKET_API_URL` is unset | [DEPLOYMENT_GUIDE](DEPLOYMENT_GUIDE.md) |
| F23 | Low | Repository notes disagree about who creates topics | [EVENT_ARCHITECTURE](EVENT_ARCHITECTURE.md) |
| F24 | Low | Untyped FastAPI bodies. Proposal read has no reviewer check | [SECURITY_MODEL](SECURITY_MODEL.md) |

**Totals:** 1 critical, 5 high, 8 medium, 10 low.

## 6. Readiness gates

| Gate | Needed before | Status | Closes |
| --- | --- | :---: | --- |
| Verified identity at the portal (IAP or OIDC), server-side session, route allowlist | Any public URL | ✗ | F1 |
| Backends derive the actor from a signed assertion and enforce role, team, and capacity | Any real agent uses it | ✗ | F4 |
| Durable checkpointer and proposal index. Idempotent apply keyed by `proposalId` | More than one assistant instance | ✗ | F2, F11, F12 |
| Outbox or change stream. Idempotent create | Any event consumer | ✗ | F3, F8 |
| Real model behind the drafter, with offline evaluation beating the baseline | Calling it AI-assisted | ✗ | F5, F6, F7 |
| Collector health check and probe. Metrics, SLOs, alerts | On-call | ✗ | F9, F10 |
| Canary, digest pinning, PR-time builds and plans | Frequent releases | ✗ | F14 |
| Java suite green in CI on the target branch | Merge | Recorded | F15 |
| Static deploy checks | Merge | ✓ Run | — |
| Local end-to-end path on emulators | Demo | ✓ | — |

## 7. Next sprint

| # | Work | Estimate | Closes |
| ---: | --- | --- | --- |
| 1 | IAP on the portal. Verify the IAP JWT server-side. Map email to agent. Allowlist proxy routes. Remove `PORTAL_PASSWORD` | 3 days | F1 |
| 2 | Signed actor assertion from portal to backends. Role and team checks in `TicketRules`. Ignore body `agentId` | 3 days | F4 |
| 3 | Postgres or Spanner checkpointer. List proposals from `AssistantActions`. Idempotency key on apply. Per-proposal lock with re-check | 4 days | F2, F11, F12 |
| 4 | `TicketOutbox` in the same transaction plus a relay. `Idempotency-Key` on create. `eventId`, `occurredAt`, version, ordering key | 4 days | F3, F8 |
| 5 | Collector `health_check`, `memory_limiter`, `resourcedetection`, and a startup probe. Three custom metrics and two SLOs | 2 days | F9, F10 |
| 6 | Pin actions by SHA and images by digest. Docker build, `terraform plan`, and Playwright on PRs. `concurrency` group | 2 days | F14 |

Estimates are for one engineer and are judgement, not measurement.

## 8. Documentation set

| Document | Purpose |
| --- | --- |
| [README](README.md) | Entry point, evidence, local run, known gaps |
| [PROJECT_OVERVIEW](PROJECT_OVERVIEW.md) | Problem, goals, roles, scope, phases |
| [ARCHITECTURE](ARCHITECTURE.md) | Components, sequences, trust boundaries, decisions |
| [SPANNER_DESIGN](SPANNER_DESIGN.md) | Schema, keys, indexes, transactions |
| [EVENT_ARCHITECTURE](EVENT_ARCHITECTURE.md) | Events, delivery semantics, outbox design |
| [LANGGRAPH_DESIGN](LANGGRAPH_DESIGN.md) | Graph, interrupt, state, tools, probes |
| [OBSERVABILITY](OBSERVABILITY.md) | Traces, collector, gaps, SLOs |
| [DEPLOYMENT_GUIDE](DEPLOYMENT_GUIDE.md) | First deployment, configuration, rollback |
| [SECURITY_MODEL](SECURITY_MODEL.md) | IAM, F1, STRIDE, data protection |
| [TESTING_STRATEGY](TESTING_STRATEGY.md) | Suites, what they prove, gaps |
| [CI_CD](CI_CD.md) | Pipeline, WIF, release safety |
| [EVALUATION_RESULTS](EVALUATION_RESULTS.md) | Gates, probes, real evaluation plan |
| [INTERVIEW_GUIDE](INTERVIEW_GUIDE.md) | 100 questions in 10 topics |
| [PORTFOLIO_SUMMARY](PORTFOLIO_SUMMARY.md) | One-page summary |
| [RESUME_BULLETS](RESUME_BULLETS.md) | Accurate resume lines |
| [LINKEDIN_POST](LINKEDIN_POST.md) | Post drafts |

## 9. Sign-off

| Role | Name | Decision | Date |
| --- | --- | --- | --- |
| Author | Nilesh P Raghavan | Built and documented | |
| Reviewer | | Approve for portfolio use. **Not** approved for deployment until gates 1–4 are closed | |
