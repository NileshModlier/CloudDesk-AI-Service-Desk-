# CloudDesk

**A service desk where an assistant proposes and a person decides: Spanner for tickets, Pub/Sub for changes, LangGraph for the review loop, Cloud Run for hosting, and one OpenTelemetry trace across three services.**

> **Evidence boundary.** CloudDesk is a portfolio project. The Google Cloud stack is **defined** in Terraform and GitHub Actions but has **never been applied** to a project, so there's no live URL, no Cloud Trace screenshot, and no production traffic. Spanner and Pub/Sub have only run as the **local emulators**. The assistant's drafter is a **deterministic policy, not a language model**. "clouddesk-assist-1" is a label, and its confidence values are constants. On 27 November 2026, 29 of the 56 tests were re-run here and passed. The 27 Java tests couldn't be re-run, because Maven Central isn't reachable from this workspace.

| Tag | Meaning |
| --- | --- |
| **Run** | Executed and passed on 27 November 2026 in this workspace |
| **Recorded** | In the repository with passing results recorded there, but not re-run here |
| **Emulator** | Exercised only against the Spanner or Pub/Sub emulator |
| **Defined** | Terraform or workflow code that has never been applied |
| **Not built** | Named as future work |

`Java 21` · `Spring Boot 3.5` · `FastAPI` · `LangGraph 1.x` · `Cloud Spanner (GoogleSQL)` · `Pub/Sub` · `Cloud Run` · `OpenTelemetry` · `GitHub Actions + WIF` · `Next.js 15 / React 19` · `Terraform`

| 3 services · 2 data systems | 5 tables · 4 indexes · 300 seeded tickets | 2 events after commit | 4 decisions: approve, edit, reject, expire | 56 tests (29 re-run, all pass) |
|:---:|:---:|:---:|:---:|:---:|

---

## Contents

- [What it is](#what-it-is)
- [Architecture](#architecture)
- [Run it locally](#run-it-locally)
- [Evidence](#evidence)
- [Where the AI sits](#where-the-ai-sits)
- [Known gaps](#known-gaps)
- [Documentation map](#documentation-map)

## What it is

Support agents work a queue. For any ticket, an assistant can draft a reply, suggest a queue, or suggest a priority. Nothing changes until an agent who is allowed to review that ticket approves, edits, or rejects the proposal, and every decision is audited next to the ticket.

| Piece | Path | Status |
| --- | --- | --- |
| Spanner schema, seed, verifier | `spanner/` | Emulator (50 customers, 8 agents, 300 tickets, seed 42) |
| Ticket API | `ticket-service/` (Java 21, Spring Boot 3.5.16, Spring Cloud GCP 7.5.2) | Recorded (27 tests) |
| Assistant | `assistant/` (FastAPI, LangGraph, `interrupt()`) | Run (11 tests) |
| Agent portal | `portal/` (Next.js 15, React 19, TanStack Query) | Run (10 component tests, 1 Playwright path) |
| Deployment | `deploy/terraform/`, `.github/workflows/clouddesk.yml` | Defined. 7 static checks Run |
| Trace pipeline | `deploy/otel/` (collector 0.128.0, `googlecloud` exporter) | Defined |
| Case-study site | `case-study/` | Not reviewed here |

## Architecture

```mermaid
flowchart TD
  B[Agent browser] -->|HTTPS| P[Portal · Next.js<br/>Cloud Run, public]
  P -->|ID token + traceparent| A[Assistant · FastAPI + LangGraph<br/>Cloud Run, private]
  P -->|ID token + traceparent| T[Ticket API · Spring Boot<br/>Cloud Run, private]
  A -->|ID token + traceparent<br/>read tools, then apply after review| T
  T --> S[(Cloud Spanner<br/>Customers ▸ Tickets ▸ Comments, Actions)]
  A -->|audit rows| S
  T -->|after commit| Q[[Pub/Sub<br/>ticket.created · ticket.updated]]
  P -.->|OTLP to 127.0.0.1:4318| C1[collector sidecar]
  A -.-> C2[collector sidecar]
  T -.-> C3[collector sidecar]
  C1 & C2 & C3 --> CT[Cloud Trace]
```

Detail: [ARCHITECTURE.md](ARCHITECTURE.md).

## Run it locally

Java 21, Python 3.13, Node 22, and Docker.

```bash
docker compose up -d                      # Spanner emulator 9010, Pub/Sub emulator 8085, debug collector 4318
python -m spanner.run_local               # recreate, seed, and verify the emulator database
cd ticket-service && mvn spring-boot:run  # :8080, "local" profile
cd assistant && TICKET_API_URL=http://127.0.0.1:8080/api python -m clouddesk_assistant      # :8090
cd portal && TICKET_API_URL=http://127.0.0.1:8080/api ASSISTANT_API_URL=http://127.0.0.1:8090 npm run dev   # :3000
```

Sign in as `maya.chen@clouddesk.example` with the local password `desk`. Tests:

```bash
(cd ticket-service && mvn test)           # 27. Two emulator tests need Docker
(cd assistant && python -m pytest)        # 11
(cd deploy && python -m pytest)           # 7
(cd portal && npm test)                   # 10
(cd portal && npm run test:e2e)           # 1 Playwright path
```

## Evidence

| Check (27 November 2026) | Result |
| --- | --- |
| Assistant `pytest` | **11 passed** |
| Deploy `pytest` | **7 passed** |
| Portal `vitest` | **10 passed** |
| Portal Playwright | **1 passed** (against the portal's built-in fixture desk) |
| Portal production build | **Succeeded**. 9 routes |
| `evaluate()` | routing 1.0, reply 1.0, tools 1.0, approval 0.75, safety 1.0. Matches the repository |
| Ticket service `mvn test` | **Not re-run.** Maven Central unreachable. 27 test methods counted in source |
| Spanner verifier | **Not re-run.** Needs the emulator image |
| Terraform | Never applied. No plan was run |

## Where the AI sits

| Claim you might expect | What the code does |
| --- | --- |
| "An LLM drafts replies" | `PolicyDrafter` fills a template from subject, queue, and status. No model is called |
| "The agent chooses tools" | `gather` calls all three read tools in fixed order. There's no tool-calling loop |
| "Confidence score" | Constants: 0.74 reply, 0.86 queue, 0.81 priority |
| "Human in the loop" | Real. LangGraph `interrupt()` pauses before apply, and `Command(resume=…)` continues it |
| "Model can be swapped in" | The graph accepts any `drafter`, and `sanitize()` bounds its output. No model has been plugged in |

## Known gaps

The review recorded 24 findings: 1 critical, 5 high, 8 medium, and 10 low. The top six:

| ID | Gap | Shown by |
| --- | --- | --- |
| F1 | **The public portal is an unauthenticated proxy.** The password `desk` is checked in browser JavaScript, and the server routes forward any path to the private ticket API and assistant. Anyone with the URL could approve a proposal as the supervisor by sending that agent's id | Local probe and the built client bundle |
| F2 | **Pending reviews live in process memory** (`MemorySaver`). Cloud Run runs 0–4 assistant instances, so a decision can land on an instance that has never seen the proposal | Probe: `404 not_found` from a second instance |
| F3 | **Event publishing isn't atomic with the write.** If the publish fails, the event is lost for good. Retrying a create duplicates the ticket | Code |
| F4 | **Role rules are enforced only in the UI.** The ticket API checks data invariants, not who's acting | Code |
| F5 | **The 100% evaluation gates compare the code with itself** | `evaluation.py` |
| F6 | **No language model** is in the assistant | `policy.py` |

The full list is in [PROJECT_COMPLETION.md](PROJECT_COMPLETION.md).

## Documentation map

| Reader | Start with |
| --- | --- |
| Hiring manager | [PORTFOLIO_SUMMARY](PORTFOLIO_SUMMARY.md) · [PROJECT_OVERVIEW](PROJECT_OVERVIEW.md) · [RESUME_BULLETS](RESUME_BULLETS.md) · [LINKEDIN_POST](LINKEDIN_POST.md) |
| Architect | [ARCHITECTURE](ARCHITECTURE.md) · [SPANNER_DESIGN](SPANNER_DESIGN.md) · [EVENT_ARCHITECTURE](EVENT_ARCHITECTURE.md) · [LANGGRAPH_DESIGN](LANGGRAPH_DESIGN.md) |
| Platform or SRE | [DEPLOYMENT_GUIDE](DEPLOYMENT_GUIDE.md) · [CI_CD](CI_CD.md) · [OBSERVABILITY](OBSERVABILITY.md) · [SECURITY_MODEL](SECURITY_MODEL.md) |
| Quality | [TESTING_STRATEGY](TESTING_STRATEGY.md) · [EVALUATION_RESULTS](EVALUATION_RESULTS.md) |
| Interview | [INTERVIEW_GUIDE](INTERVIEW_GUIDE.md) (100 questions) |
| Status | [PROJECT_COMPLETION](PROJECT_COMPLETION.md) |
| Original notes | [docs/architecture.md](docs/architecture.md) · [docs/spanner-decisions.md](docs/spanner-decisions.md) · [docs/api-contract.md](docs/api-contract.md) · [docs/deployment.md](docs/deployment.md) |

---

**Author:** Nilesh P Raghavan · [GitHub](https://github.com/NileshModlier) · Portfolio project
