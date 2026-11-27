# Resume Bullets

**Accurate lines for CloudDesk, grouped by the role you're applying for**

> **Evidence boundary.** Every line below is supported by the repository. None says "deployed", "production", "LLM", or "accuracy", because none of those is true. The stack is **defined** in Terraform, Spanner and Pub/Sub ran on **emulators**, and the drafter is a **deterministic policy**. If an interviewer asks, the [INTERVIEW_GUIDE](INTERVIEW_GUIDE.md) has the honest answer for each line.

---

## Project heading

**CloudDesk** | Java 21 · Spring Boot · FastAPI · LangGraph · Cloud Spanner · Pub/Sub · Cloud Run · OpenTelemetry · Terraform · GitHub Actions · React

*Human-approved assistant workflow for a service desk on Google Cloud (portfolio project)*

## Senior Cloud Engineer

- Designed a **Cloud Spanner** schema for a service desk (5 tables, 4 secondary indexes), interleaving tickets, comments, and audit rows under customers. UUIDv4 keys and a covering queue index avoid write hotspots. Index use verified against base-table scans on the emulator.
- Built a **Java 21 / Spring Boot 3.5** ticket API (11 endpoints) on the Spanner client with read-write transactions and commit timestamps. Events go to **Pub/Sub only after commit**, and a failed publish returns 503 with the saved ticket id.
- Defined three **Cloud Run** services in **Terraform** with OpenTelemetry collector sidecars, startup probes, one service account per service, and ID-token service-to-service calls.
- Wrote a **production-readiness review** of my own system: 24 findings, including a critical edge-authentication gap I demonstrated locally, each with a recommended fix and an estimated first sprint.

## Platform Engineer

- Set up **keyless CI/CD** with GitHub Actions and **Workload Identity Federation**, restricted to one repository's `main` branch. SHA-tagged images, per-container image updates, and post-deploy smoke and event-delivery checks.
- Split ownership so **Terraform owns runtime configuration and IAM** and CI changes only the application image. The deployer identity can't change who may invoke a service.
- Instrumented Node, Python, and Java services with **OpenTelemetry** so one W3C trace crosses all three, exported through a localhost collector sidecar to Cloud Trace (defined).
- Wrote **56 tests** across JUnit, Testcontainers emulators, pytest, Vitest, and Playwright, plus static checks of the Terraform and workflow.

## Backend and distributed systems

- Built publish-after-commit eventing for ticket changes and designed the follow-up: a **transactional outbox**, idempotency keys, ordering keys, and a dead-letter topic.
- Diagnosed and documented **in-memory workflow state on an autoscaled platform**, reproduced the cross-instance 404, and specified a durable checkpointer and idempotent apply.

## AI engineering (human in the loop)

- Built a **LangGraph** review workflow (gather → draft → review → finish) that pauses on `interrupt()`, so **no change is written until an authorised reviewer approves or edits**. Supports approve, edit, reject, and a 30-minute expiry.
- Limited the assistant to **three read-only tools**, kept free-text ticket fields away from the drafter, and constrained outputs to the requested type with a sanitiser and fallback.
- Built **regression gates** for routing, reply format, tool use, approval flow, and safety (5 gates passing). Wrote an evaluation plan for a real model: labelled set, macro F1, weighted κ, and a red-team set.
- Recorded every proposal and decision in a Spanner **audit table** interleaved under the ticket.

## Short versions (one line each)

- Built a human-approved assistant workflow on Google Cloud: LangGraph `interrupt()` review loop, Spring Boot on Spanner, Pub/Sub events after commit, three Cloud Run services in Terraform.
- Designed hotspot-free Spanner interleaving and covering indexes for a 5-table service-desk schema, verified on the emulator.
- Set up keyless GitHub Actions deploys with Workload Identity Federation and one trace across Java, Python, and Node services.

## Skills line

Java 21, Spring Boot, Python, FastAPI, LangGraph, TypeScript, Next.js, React, Cloud Spanner, Pub/Sub, Cloud Run, Terraform, GitHub Actions, Workload Identity Federation, OpenTelemetry, Testcontainers, pytest, Playwright

## Accuracy checklist

| Avoid | Because | Use |
| --- | --- | --- |
| "Deployed on Google Cloud" | Terraform was never applied | "Defined in Terraform" or "designed for Cloud Run" |
| "Production" or "used by agents" | No users, no traffic | "Portfolio project" |
| "LLM-powered", "GenAI agent" | The drafter is deterministic | "LangGraph human-in-the-loop workflow", "built for a model to be plugged in" |
| "100% accuracy" | The gates compare the code with itself | "Regression gates" with the denominator |
| "Exactly-once" | Pub/Sub is at-least-once and there's no outbox | "Publish after commit" |
| "Scales to millions" | Emulator, 300 tickets | "Hotspot-free keys and covering indexes" |
| "Secure by design" | F1 is critical | "Per-service identities, keyless CI", and own the gap |
| Specific latency or cost numbers | None were measured | Leave them out |
