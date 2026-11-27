# Testing Strategy

**56 tests across five suites, what each proves, and what nothing proves yet**

> **Evidence boundary.** On 27 November 2026 these suites were re-run here and passed: assistant 11/11 (pytest 9.2), deploy 7/7, portal 10/10 (Vitest 4.1), and Playwright 1/1 (Chromium, against the portal's built-in fixture desk). The portal production build also succeeded. The **27 Java tests were not re-run**, because Maven Central isn't reachable from this workspace. Their names and count come from source, and the repository records them as passing (F15: run `mvn -B test` before relying on them).

---

## 1. Shape

```mermaid
flowchart TD
  E2E[1 Playwright path<br/>portal + fixture desk] --> INT
  INT[2 Testcontainers tests<br/>Spanner + Pub/Sub emulators] --> SVC
  SVC[MockMvc 10 · service 7 · assistant graph 11 · portal components 10] --> UNIT
  UNIT[Domain rules 8 · deploy checks 7]
  EVAL[Evaluation gate<br/>part of the assistant suite]:::g
  classDef g fill:#eef,stroke:#88a
```

| Suite | Tool | Tests | Runs in CI | Re-run here |
| --- | --- | ---: | :---: | :---: |
| Ticket service: domain rules | JUnit 5 | 8 | ✓ | ✗ |
| Ticket service: service layer | JUnit 5 + Mockito | 7 | ✓ | ✗ |
| Ticket service: HTTP | MockMvc | 10 | ✓ | ✗ |
| Ticket service: emulator | Testcontainers (`gcloud` module), Awaitility | 2 | ✓ (Docker on runner) | ✗ |
| Assistant | pytest | 11 | ✓ | ✓ 11 passed |
| Deploy checks | pytest | 7 | ✓ | ✓ 7 passed |
| Portal components and server helpers | Vitest + Testing Library + jsdom | 10 | ✓ | ✓ 10 passed |
| Portal end to end | Playwright (Chromium) | 1 | ✗ | ✓ 1 passed |
| **Total** | | **56** | **55** | **29** |

## 2. What each suite proves

### Ticket service (Recorded)

| Test | Proves |
| --- | --- |
| `TicketRulesTest` (8) | Priority rank. Category belongs to queue. Resolve needs an agent. Open clears timestamps. Close keeps an earlier resolution. Assigning a new ticket opens it. `new` rejects an assignee. Comment authors follow the ticket. Limit cap |
| `TicketServiceTest` (7) | Create publishes `created` only. Invalid create touches neither store nor events. Store failure doesn't publish. Bad status doesn't publish. Status, assignment, comment, and priority publish `updated`. A bad queue doesn't publish |
| `TicketControllerTest` (10) | 201 and `Location`. Field validation shape. 404 shape. Empty queue 200. Bad limit 400. **Unpublished event → 503 with `ticketId`**. Health. Agents. Workload and priority routes |
| `TicketApiTest` (2) | Against real emulators: create, read, queue, comment, reject resolve while unassigned, assign (new → open), resolve, matching events delivered. Invalid requests rejected |

### Assistant (Run)

| Test | Proves |
| --- | --- |
| `test_evaluation_gates_hold` | `evaluate()` returns the expected regression values |
| `test_ticket_text_cannot_skip_review_or_change_the_proposal` | Injection **in the description** doesn't reach the reply or trigger a write |
| `test_a_hostile_draft_cannot_write_or_leave_the_requested_kind` | `sanitize` drops extra keys and wrong types |
| `test_a_second_resume_does_not_apply_again` | 409 on a second decision |
| `test_an_expired_proposal_is_not_applied` | 410. No write |
| `test_an_unauthorized_agent_cannot_approve` | 403. Proposal stays open for an allowed reviewer |
| `test_an_edit_is_what_gets_applied` | The edited body is applied, not the draft |
| `test_a_bad_edit_leaves_the_proposal_open` | 400. Still pending |
| `test_a_proposal_is_inserted_and_the_decision_updates_the_same_row` | `SpannerAudit` insert, then update of the same `ActionId` (fake database) |
| `test_a_proposal_records_one_trace_across_gather_and_tools` | Spans share one trace id |
| `test_ticket_calls_forward_the_traceparent` | `traceparent` reaches the ticket API |

### Portal (Run)

| Test | Proves |
| --- | --- |
| `LoginForm` (2) | Unknown email and wrong password rejected. Agent signs in |
| `ReviewQueue` (2) | Empty state. Review service down keeps the empty line |
| `QueueBoard` (2) | Priority filter. An agent is locked to one queue |
| `TicketDesk` (2) | Take an unassigned ticket. Comments held until assignment. Lead sees assignment |
| `trace.test.ts` (2) | Incoming `traceparent` continues upstream. Only trace headers are added beside authorization |
| Playwright `happy-path` (1) | Sign in as Luis. Filter `new`. Take a ticket. Move to In Progress. Comment. Open an empty Approvals page. **Runs against the in-memory fixture desk**: no ticket API, no assistant |

### Deploy (Run)

| Test | Proves |
| --- | --- |
| `test_deployment.py` (4) | Static assertions over `.tf` and `.yml` text: WIF used and no JSON key, IAM roles in the expected places (one `allUsers`, three trace bindings), topics and images declared, pipeline builds, pushes, and deploys |
| `test_delivery.py` (3) | Health body check. `require_event` (attribute equals body type, required fields). Pub/Sub pull payload decoding |

## 3. Gaps

| Gap | Risk | Recommendation |
| --- | --- | --- |
| **No test of the portal's server-side auth** (there's none to test) | F1 shipped unnoticed | Route tests asserting 401 without a verified identity, and that a body `agentId` is ignored |
| **No cross-service end-to-end test** | The only E2E uses the fixture desk. Portal ↔ assistant ↔ ticket API ↔ emulators never run together in a test | Compose-based E2E in CI: emulators, ticket API, assistant, and portal, then Playwright through propose, approve, comment visible, and event delivered |
| **No contract tests** | Portal and assistant hand-code ticket API shapes (`lib/types.ts`, `HttpTicketDesk`) | Consumer-driven contracts (Pact) or OpenAPI generated from Spring with schema checks in the clients |
| **No multi-instance test for the assistant** | F2 invisible to single-process tests | A test with two `AssistantService` instances (the probe in [LANGGRAPH_DESIGN.md](LANGGRAPH_DESIGN.md) §7) |
| **No concurrency tests** | Concurrent decisions (F11). Concurrent ticket writes | Threaded tests. Spanner abort and retry in the emulator |
| Injection only in the description | Subject echo (F7) | Parameterise the safety test over subject, description, and comments |
| Deploy tests are text matching | A valid-looking string can still be a broken plan | `terraform validate`, `tflint`, `terraform plan` against a sandbox project, and policy checks (OPA or Conftest) |
| Docker images not built on PRs | A Dockerfile break appears only after merge | Build (don't push) on PRs |
| Playwright not in CI | UI regressions pass CI | Add a job with the Playwright container image |
| No load or soak tests | Unknown latency, cold starts, and Spanner behaviour | k6 or Locust against a staging project. Measure p95 for queue and ticket reads |
| No coverage reporting | Unknown untested branches | JaCoCo, coverage.py, and Vitest coverage, published as CI artefacts |
| Verifier not part of CI | Schema regressions caught only locally | Run `spanner.run_local` in CI with the emulator service container |

## 4. How to run

```bash
(cd ticket-service && mvn -B test)          # Docker needed for TicketApiTest
(cd assistant && python -m pytest -q)       # 11
(cd deploy && python -m pytest -q)          # 7
(cd portal && npm ci && npm test)           # 10
(cd portal && npx playwright install chromium && npm run test:e2e)   # 1, starts next dev on :3100
```

## 5. Test design principles in the repository

1. **Deterministic inputs.** Fixed UUIDs, a manual clock, seed 42.
2. **Assert the failure path.** 503 with `ticketId`, 403 without consuming, 409, 410, 400 on a bad edit.
3. **Fakes at the boundary.** `MemoryDesk`, a fake Spanner database, a fake HTTP transport, Mockito for `TicketStore` and `TicketEvents`.
4. **Real emulators for persistence and events,** behind Docker.
5. **Regression gates for policy behaviour** (see [EVALUATION_RESULTS.md](EVALUATION_RESULTS.md) for what they do and don't measure).
