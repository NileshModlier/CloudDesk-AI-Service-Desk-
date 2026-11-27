# CloudDesk: Portfolio Summary

**A service desk on Google Cloud where an assistant can propose a change but only a permitted person can make it**

> **Evidence boundary.** Built and tested locally. The Google Cloud stack is **defined** in Terraform and GitHub Actions, never deployed. Spanner and Pub/Sub ran as **emulators**. The assistant is a **deterministic policy** inside a LangGraph review loop, not a language model. 29 of 56 tests were re-run on 27 November 2026 and passed. The 27 Java tests are recorded in the repository, not re-run here.

---

## The problem

Support teams want help drafting replies and triaging tickets, but an assistant that writes straight to the system of record is a liability. CloudDesk explores the opposite design: the assistant reads, drafts, and stops. A person with the right role approves, edits, or rejects. Every step is audited and traced.

## What I built

| Part | Technology | What it does |
| --- | --- | --- |
| Ticket API | Java 21, Spring Boot 3.5, Spring Cloud GCP | 11 endpoints. Rules in a pure domain class. Spanner transactions. Events published only after commit |
| Data model | Cloud Spanner (GoogleSQL) | `Customers ▸ Tickets ▸ {Comments, AssistantActions}` interleaving, UUIDv4 keys, 4 purpose-built indexes, seeded with 300 tickets |
| Events | Pub/Sub | `ticket.created` and `ticket.updated`, with a delivery check in CI |
| Assistant | FastAPI, LangGraph | `gather → draft → review (interrupt) → finish`. 3 read-only tools. Output limited to the requested type. Role-based reviewer check. 30-minute expiry |
| Portal | Next.js 15, React 19 | Queue board, ticket desk, approvals, server-side proxies that add ID tokens and trace headers |
| Platform | Cloud Run, Terraform, GitHub Actions | Three services with collector sidecars, one identity per service, keyless deploys through Workload Identity Federation |
| Telemetry | OpenTelemetry | One W3C trace across Node, Python, and Java, exported through a localhost collector |

```mermaid
flowchart LR
  A[Agent] --> P[Portal<br/>Next.js]
  P --> T[Ticket API<br/>Spring Boot]
  P --> AS[Assistant<br/>FastAPI + LangGraph]
  AS -->|read tools; apply after approval| T
  T --> S[(Cloud Spanner)]
  AS -->|audit| S
  T -->|after commit| PS[[Pub/Sub]]
```

## Design choices worth discussing

1. **Writes only after a human decision.** The graph pauses on `interrupt()`. The write path isn't a tool, and it runs only in the final node.
2. **Untrusted text never reaches the drafter.** Only structured fields are passed. Descriptions and comments are excluded.
3. **Spanner keys and indexes chosen for the access paths.** Interleaving for the ticket thread, a covering index for the queue board, a null-filtered index for workload, no time-leading keys.
4. **Publish after commit, by construction.** An event can't describe a rolled-back write. The opposite gap is documented.
5. **No stored cloud keys.** CI federates from GitHub on `main` only. Terraform owns IAM. CI can change only the image.

## Evidence

| Claim | Evidence |
| --- | --- |
| Assistant review loop, authorisation, expiry, audit | 11 pytest tests, **Run** |
| Portal components and trace propagation | 10 Vitest tests and 1 Playwright path, **Run** |
| Ticket API rules, HTTP, and emulator integration | 27 JUnit tests, **Recorded** |
| Terraform and workflow shape | 7 static tests, **Run**. Never applied |
| Evaluation gates | 5 gates pass. They're regression checks of a deterministic policy, not accuracy |

## What my own review found

I reviewed the project as if it were going to production and recorded 24 findings: 1 critical, 5 high, 8 medium, 10 low. The ones that matter most:

| Finding | Why it matters |
| --- | --- |
| **F1 Critical.** The public portal checks the password in the browser and proxies any request to the private services | Anyone with the URL could approve a proposal as the supervisor. I demonstrated this locally |
| **F2 High.** Pending reviews live in process memory | On Cloud Run, a decision can reach an instance that never saw the proposal. I demonstrated the 404 |
| **F3 High.** No outbox | A failed publish loses the event, and retrying a create duplicates the ticket |
| **F5 High.** The evaluation gates compare the code with itself | 100% means "unchanged", not "accurate" |

Each finding has a recommended fix in its design document. [PROJECT_COMPLETION](PROJECT_COMPLETION.md) lists the readiness gates and estimates the first sprint of fixes.

## Skills shown

| Area | Shown by |
| --- | --- |
| Distributed data | Spanner schema design, transaction choice, hotspot avoidance, index verification on the emulator |
| Event-driven design | After-commit publishing, delivery checks, and an outbox and ordering design for the next step |
| Agent workflows | LangGraph interrupt and resume, typed output gate, read-only tools, human approval with roles |
| Platform engineering | Cloud Run sidecars, per-service identities, WIF, infrastructure and release separation |
| Observability | Cross-runtime trace propagation, collector design, SLO proposals |
| Engineering judgement | Finding and documenting my own critical gap instead of hiding it |

## Links

[README](README.md) · [Architecture](ARCHITECTURE.md) · [Security model](SECURITY_MODEL.md) · [Interview guide](INTERVIEW_GUIDE.md) · [GitHub](https://github.com/NileshModlier)
