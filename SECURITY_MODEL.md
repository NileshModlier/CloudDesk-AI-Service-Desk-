# Security Model

**Identities, trust boundaries, and the one gap that undoes them**

> **Evidence boundary.** IAM and federation are **defined** in Terraform and checked by 7 static tests (Run). Nothing has been applied to a project. Finding F1 was **demonstrated locally** for this documentation: the production build of the portal forwarded three unauthenticated requests (a priority change, a proposal approval, and a ticket create) to a stand-in upstream. The client bundle was inspected and contains the sign-in password. No penetration test of a deployed stack was done, because none exists.

---

## 1. What's done well

| Control | Implementation |
| --- | --- |
| No long-lived cloud keys | GitHub Actions uses Workload Identity Federation (`google-github-actions/auth@v2`, `id-token: write`). There's no `credentials_json`, and a test asserts that |
| Federation scoped to one repo and branch | Provider condition `assertion.repository == "<repo>" && assertion.ref == "refs/heads/main"`. Pull requests get no cloud credentials |
| One identity per service | `clouddesk-ticket`, `clouddesk-assistant`, `clouddesk-portal`, `clouddesk-deployer` |
| Narrow runtime grants | Ticket: Spanner `databaseUser` on one database, publisher on two topics, accessor on one secret, `cloudtrace.agent`. Portal: invoker on two services and `cloudtrace.agent`, with no data access |
| Deployer can't change who may invoke | `roles/run.developer` (deploy revisions, not change IAM policy), `actAs` on three runtime accounts, AR writer on one repo, token creator on itself only (for smoke-test ID tokens) |
| Private by IAM | Ticket API and assistant have no `allUsers` binding. Callers present Google-signed ID tokens with the service URL as audience |
| Telemetry credential isolation | Apps export to `127.0.0.1:4318`. Only the collector uses the service account against Cloud Trace |
| Containers | Non-root UID 10001 in all three images. Multi-stage builds. Tests and dev files excluded through `.dockerignore` |
| Error hygiene | Spring `include-message`, `include-stacktrace`, and `include-binding-errors` set to `never`. Generic 500. Health returns `status` and `service` only |
| Assistant can't write by itself | No write tool. Apply only after `interrupt()` and a decision. Untrusted description and comments never reach the drafter |

## 2. Trust boundaries as built

```mermaid
flowchart LR
  X[Internet] -->|anyone| P[Portal · allUsers]
  P -->|any /ticket-api/* path<br/>with portal ID token| T[Ticket API]
  P -->|any /assistant-api/* path<br/>with portal ID token| A[Assistant]
  A -->|assistant ID token| T
  style P fill:#fdd,stroke:#c00
```

### F1 (critical): the portal is an unauthenticated, open proxy

| Fact | Evidence |
| --- | --- |
| Sign-in happens in the browser. `LoginForm` compares the typed password with `PORTAL_PASSWORD = "desk"`, then stores the session in `sessionStorage` | `portal/src/components/LoginForm.tsx`, `lib/types.ts`, `lib/session.tsx`. The built chunk `app/login/page-*.js` contains `"desk"` and the comparison |
| The server never checks a session. `/ticket-api/[...path]` and `/assistant-api/[...path]` forward any method and path to `/api/<path>` upstream | `portal/src/app/*-api/[...path]/route.ts` |
| With `CLOUD_RUN_AUTH=true`, the portal attaches **its own** ID token, so Cloud Run IAM on the private services accepts the call | `server/cloudRunAuth.ts`, `run.tf` |
| The ticket API and assistant trust the `agentId` or `authorId` in the body | `TicketRules.validateComment`, `service.decide` |
| Agent ids and roles are listed by `GET /api/agents` | `TicketController.agents` |

**Local demonstration (production build, stand-in upstream):**

```text
PATCH /ticket-api/tickets/4444…/priority      {"priority":"low"}                          → forwarded
POST  /assistant-api/proposals/abc/decision    {"agentId":"5555…","decision":"approve"}    → forwarded
POST  /ticket-api/tickets                      {"customerId":"x"}                          → forwarded
```

**Impact on a deployed stack:** anyone who knows the portal URL could read every ticket, comment, and agent record; create, reassign, re-queue, and re-prioritise tickets; post comments as any assigned agent; and approve or reject proposals as the supervisor, which makes human review meaningless. The human-in-the-loop guarantee holds inside the assistant but not at the system edge.

**Fix:**

```mermaid
flowchart LR
  U[Agent] -->|Google sign-in| IAP[Identity-Aware Proxy<br/>on the portal]
  IAP -->|signed JWT<br/>x-goog-iap-jwt-assertion| P[Portal server<br/>verify JWT · map email → agent<br/>server-side session · route allowlist]
  P -->|ID token +<br/>signed agent assertion| T[Ticket API]
  P -->|ID token +<br/>signed agent assertion| A[Assistant]
  T --> AUTHZ[Role and team checks<br/>caller must be the portal SA<br/>agent from the assertion, never the body]
  A --> AUTHZ
```

1. Put IAP (or OIDC with Google Identity Platform or Firebase Auth) in front of the portal. Remove `allUsers`.
2. Verify the identity server-side on every `/ticket-api` and `/assistant-api` call. Derive `agentId` from it, and overwrite or reject any `agentId` or `authorId` in the body.
3. Replace the catch-all proxy with an allowlist of method and path pairs the UI uses.
4. Pass the end-user identity to backends as a signed, short-lived assertion. Backends enforce role rules (F4) and record the verified actor.
5. Delete `PORTAL_PASSWORD`.

## 3. Authorisation model

| Action | Intended rule | Enforced in portal UI | Enforced in assistant | Enforced in ticket API |
| --- | --- | :---: | :---: | :---: |
| Take an unassigned ticket | Own team's queue. Supervisor any | ✓ | — | ✗ |
| Assign to another agent | Lead on that queue, or supervisor | ✓ | — | ✗ (also ignores team and `MaxConcurrent`) |
| Change status | Assignee or lead | Partly | — | Data invariants only |
| Comment as agent | Assignee only | ✓ | — | ✓ (but `authorId` is caller-asserted) |
| Request or decide a proposal | `can_review` | ✓ | ✓ (caller-asserted `agentId`) | — |
| Read a proposal by id | Reviewer | — | ✗ (`GET /api/proposals/{id}` has no agent check) | — |

**F4 (high):** apart from the assistant's `can_review`, the rules are UI-only, and every identity the services see is asserted by the caller.

## 4. Threat model (STRIDE)

| Threat | Example | Today | Mitigation |
| --- | --- | --- | --- |
| **S**poofing | Send another agent's id | Possible (F1, F4) | Verified identity at the edge. Backends derive the actor |
| **T**ampering | Change a ticket without review | Possible through the proxy | As above, plus allowlisted routes |
| **R**epudiation | "I didn't approve that" | Audit names the editor, but the editor is caller-asserted. Decided time isn't persisted (F12) | Verified actor and decided-at columns in `AssistantActions` |
| **I**nformation disclosure | Read all tickets and agent emails | Possible through the proxy | Auth plus per-queue read rules |
| **D**enial of service | Flood proposals | One global lock per assistant instance (F11). Max 4 instances | Rate limits at the edge (Cloud Armor). Per-thread locks |
| **E**levation of privilege | Act as supervisor | Possible (F1) | As above |
| Prompt injection | Hostile text in a ticket | Description and comments ignored. **Subject echoed** into the reply (F7) | Don't quote free text. Keep the reviewer in the loop |
| Supply chain | Compromised action or base image | Actions pinned to major tags. Base images by tag. Python deps unpinned (`langgraph>=1.0`) | Pin actions by SHA, images by digest, Python by lock file. Dependabot |
| CI federation abuse | Renamed or recreated repository with the same name | Condition uses `assertion.repository` (name) | Also match `repository_id` and `repository_owner_id` (F16) |

## 5. Data protection

| Data | Classification | Handling |
| --- | --- | --- |
| Customer names, emails, phones | Personal (fictional in the seed) | Spanner at rest (Google-managed encryption). Not in events or traces |
| Ticket descriptions and comments | Free text, likely personal in real use | Not stored in indexes. Not sent to the drafter. Shown to agents |
| Agent directory | Internal | Exposed by `GET /api/agents` (through the open proxy today) |
| Events | `ticketId`, `customerId`, queue, status, `agentId` | No free text |
| Traces | Span names and HTTP attributes | No bodies. Keep it that way when a model is added |
| Spanner database id | Not secret | Stored in Secret Manager anyway, which is harmless but unnecessary (F17) |

## 6. Network

| Setting | Today | Hardening |
| --- | --- | --- |
| Ingress | `INGRESS_TRAFFIC_ALL` on all three. Private services rely on IAM | `internal` ingress on the ticket API and assistant, with the portal using Direct VPC egress. Keep IAM as well |
| Edge protection | None | External HTTPS load balancer with Cloud Armor (rate limiting, OWASP rules) in front of the portal, or IAP |
| Egress | Default | Restrict once a model API is added |

## 7. Findings

| ID | Severity | Finding |
| --- | --- | --- |
| F1 | **Critical** | Public portal is an unauthenticated open proxy. Sign-in is client-side only |
| F4 | High | Role and team rules not enforced by the services. Actors are caller-asserted |
| F7 | Medium | Subject line echoed into drafted replies |
| F16 | Low | Deployer has `run.developer` project-wide. WIF condition matches the repository name, not its immutable id |
| F17 | Low | Private services accept all-ingress. Assistant holds `databaseUser` where Spanner fine-grained access control could limit it to `AssistantActions`. Database id kept as a secret |
| F24 | Low | Untyped request bodies in the assistant. Proposal read has no reviewer check |
