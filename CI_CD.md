# CI/CD

**One GitHub Actions workflow: test on every PR, then build, deploy, and verify on `main` with no stored keys**

> **Evidence boundary.** `.github/workflows/clouddesk.yml` and the Terraform that backs it are **defined**. The workflow has never run against a Google Cloud project, so there are no deploy logs, run durations, or revision history. The test job's suites were re-run locally (see [TESTING_STRATEGY.md](TESTING_STRATEGY.md)). Static checks of the workflow text pass (7 deploy tests).

---

## 1. Pipeline

```mermaid
flowchart LR
  PR[pull_request] --> T[test]
  M[push to main] --> T
  WD[workflow_dispatch] --> T
  T -->|main only| C[containerize<br/>WIF → push 3 images :sha]
  C --> D[deploy<br/>gcloud run services update --container X --image :sha]
  D --> V[verify<br/>smoke.py + event_delivery.py]
```

| Job | Runs on | Permissions | Steps |
| --- | --- | --- | --- |
| `test` | Every trigger | `contents: read` | Java 21 (Temurin, Maven cache): `mvn -B test`. Python 3.13: assistant `pytest`, deploy `pytest`. Node 22 (npm cache): `npm ci && npm test` in `portal`. Timeout 45 min |
| `containerize` | `main` | `contents: read`, `id-token: write` | `google-github-actions/auth@v2` (WIF) → `setup-gcloud@v2` → `docker build` and `push` ticket-service, assistant, portal tagged `${{ github.sha }}` |
| `deploy` | `main` | same | `gcloud run services update clouddesk-{ticket,assistant,portal} --container {ticket,assistant,portal} --image …:sha` |
| `verify` | `main` | same | Resolve service URLs. `smoke.py` (health on all three, ID tokens for private ones). `event_delivery.py` (create a ticket and wait ≤ 40 s for `ticket.created`) |

## 2. Keyless authentication

```mermaid
sequenceDiagram
  participant GH as GitHub runner (main)
  participant OIDC as token.actions.githubusercontent.com
  participant STS as Google STS
  participant IAM as IAM Credentials
  GH->>OIDC: request OIDC token (id-token: write)
  OIDC-->>GH: JWT {repository, ref, sub, …}
  GH->>STS: exchange JWT at pool clouddesk-github / provider github
  STS->>STS: check attribute_condition: repository == OWNER/NAME && ref == refs/heads/main
  STS-->>GH: federated token
  GH->>IAM: impersonate clouddesk-deployer (workloadIdentityUser on principalSet …/attribute.repository/OWNER/NAME)
  IAM-->>GH: short-lived access token
```

| Control | Effect |
| --- | --- |
| `ref == refs/heads/main` in the provider condition | Branches, tags, and PRs can't federate, even with a modified workflow |
| Repository match | Forks and other repos can't federate |
| Variables, not secrets | `WIF_PROVIDER`, `DEPLOYER_SERVICE_ACCOUNT`, `GCP_PROJECT`, `GCP_REGION`, `SMOKE_CUSTOMER_ID` |
| Deployer powers | Push to one AR repo. `run.developer`. Act as 3 runtime SAs. Token creator on itself. Pull 2 subscriptions. **Can't** change invoker IAM |

## 3. Separation of infrastructure and release

| Owned by Terraform | Owned by CI |
| --- | --- |
| Services, env vars, secrets, scaling, probes, sidecars, IAM, topics, WIF | The **app container image** only |
| `lifecycle.ignore_changes` on `containers[0].image` | `--container <name>` keeps the collector sidecar and env intact |

This stops a pipeline change from widening access or changing runtime configuration. Those need a reviewed Terraform change applied by a human.

## 4. Release safety today

| Property | Today | Risk |
| --- | --- | --- |
| Rollout | Each service gets 100% of traffic on its new revision as soon as it's ready | A bad revision serves all users until someone acts |
| Order | Ticket, then assistant, then portal, sequentially. No cross-service compatibility gate | The portal can briefly call an older API, or the reverse |
| Verification | Health and one event, **after** full rollout | Catches only gross failure. No automatic rollback |
| Assistant state | Any deploy discards pending proposals (F2) | Lost reviews on every release |
| Concurrency | No `concurrency:` group | Two quick merges can deploy out of order |
| Images | Tag = commit SHA in a mutable-tag repo. Deploy by tag | A re-pushed tag would change what's deployed. Pin by digest |
| Base images | `maven:3.9.9-eclipse-temurin-21`, `eclipse-temurin:21-jre`, `python:3.13-slim`, `node:22-alpine` by tag | Silent base changes between builds |
| Actions | `@v4`, `@v5`, `@v2` major tags | A compromised tag runs in a job that can mint cloud tokens |
| Python dependencies | Ranges (`langgraph>=1.0`, `fastapi>=0.115`, …) | Non-reproducible assistant images |
| Docker build on PRs | No | Broken Dockerfiles found only on `main` |
| Terraform in CI | No `fmt`, `validate`, or `plan` | Infra drift and errors found at manual apply |
| Playwright | Not in CI | — |
| Smoke artefact | Each deploy creates a real low-priority ticket. `--auto-ack` on the delivery subscription | Data pollution (F20) |

## 5. Target pipeline

```mermaid
flowchart TD
  PR[PR] --> Q1[unit + component tests]
  PR --> Q2[docker build, no push · Trivy or Artifact Analysis scan]
  PR --> Q3[terraform fmt · validate · plan to a PR comment]
  PR --> Q4[compose E2E: emulators + 3 services + Playwright]
  M[main] --> B[build once · push · record digests · SBOM]
  B --> S[deploy to staging by digest]
  S --> ST[E2E + smoke + event check on staging]
  ST --> P1[prod: deploy --no-traffic --tag canary]
  P1 --> P2[shift 10% · watch error rate and p95 for 10 min]
  P2 -->|healthy| P3[100%]
  P2 -->|unhealthy| RB[update-traffic to previous revision]
```

| Addition | How |
| --- | --- |
| Canary with automatic rollback | `gcloud run deploy … --no-traffic --tag canary`, then `update-traffic --to-tags canary=10`. Check Cloud Monitoring, then promote or revert. Cloud Deploy offers canary strategies for Cloud Run if a managed tool is preferred |
| Deploy by digest | `--image …@sha256:<digest>` from the build step's output |
| Pin actions by SHA | Dependabot keeps them current |
| `concurrency: { group: deploy-main, cancel-in-progress: false }` | Serialise production deploys |
| Environments with required reviewers | GitHub `environment: production` on the deploy job |
| Lock files | `pip-tools` or `uv` lock for the assistant. `npm ci` already uses the lockfile |
| Schema migrations | Versioned DDL (for example Liquibase or a migrations folder) applied before app rollout, expand then contract |
| Clean smoke data | Mark smoke tickets (`channel=portal`, subject prefix) and close them in the verify job, or use a dedicated smoke customer |

## 6. Findings

| ID | Severity | Finding |
| --- | --- | --- |
| F14 | Medium | No canary or automatic rollback. Sequential 100% rollouts. Unpinned actions, base images, and Python deps. No Docker build, Terraform plan, or Playwright on PRs. No concurrency group |
| F16 | Low | `run.developer` granted at project level. Could be granted on the three services only. WIF condition uses repository name instead of immutable ids |
| F20 | Low | Live event check leaves a ticket per deploy and auto-acks the delivery subscription |
