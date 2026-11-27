# LinkedIn Post

**Three drafts for sharing CloudDesk, with posting notes**

> **Evidence boundary.** Each draft describes a portfolio project that is **built and tested locally**, with a Google Cloud stack **defined but not deployed**, emulator-only Spanner and Pub/Sub, and a **deterministic** drafter in place of a language model. Keep those words if you edit. Readers who check the repository will trust the post more for it.

---

## Draft 1: the main post (about 250 words)

> I built a service desk where the assistant isn't allowed to change anything.
>
> CloudDesk is a portfolio project on Google Cloud. An assistant can read a ticket, draft a reply, or suggest a queue or priority. Then it stops. Nothing is written until a person with the right role approves, edits, or rejects it.
>
> How it fits together:
> 🔹 LangGraph runs the review loop and pauses on `interrupt()` until someone decides. The write path isn't a tool, so the assistant can't call it
> 🔹 Spring Boot (Java 21) on Cloud Spanner, with tickets, comments, and audit rows interleaved under each customer
> 🔹 Pub/Sub events are published only after the database commit
> 🔹 Three Cloud Run services, defined in Terraform, with one OpenTelemetry trace across Java, Python, and Node
> 🔹 GitHub Actions deploys with Workload Identity Federation, so there are no stored keys
>
> To be clear: the infrastructure is defined, not deployed. Spanner and Pub/Sub ran on emulators. The drafter is a deterministic policy, built so a model can be plugged in later.
>
> The most useful part was reviewing it as if it were going to production. I logged 24 findings. The worst: the portal checked the password in the browser and passed every request through to the private services. So the human review step could be bypassed by anyone with the URL. A review gate is only as strong as the identity behind it.
>
> Next: identity at the edge, durable workflow state, and a transactional outbox.
>
> Repository and docs in the comments.
>
> #GoogleCloud #CloudSpanner #LangGraph #SpringBoot #PlatformEngineering

## Draft 2: short (about 80 words)

> New portfolio project: CloudDesk, a service desk where the assistant proposes and a person decides.
>
> LangGraph pauses on `interrupt()` before any write. Spring Boot on Cloud Spanner, Pub/Sub after commit, three Cloud Run services in Terraform, one OpenTelemetry trace across three languages.
>
> Built and tested locally. The cloud stack is defined, not deployed.
>
> My own review found a critical gap: sign-in was checked only in the browser. Lesson: human-in-the-loop needs real identity at the edge.
>
> #GoogleCloud #LangGraph #DistributedSystems

## Draft 3: technical (for an engineering audience, about 200 words)

> Three design decisions from CloudDesk, and one mistake.
>
> 1️⃣ **Spanner keys follow the reads.** Tickets interleave under customers, so a customer's thread is one range read. The queue board uses a covering index on (Queue, Status, PriorityRank, CreatedAt). Time never leads a key, so there's no write hotspot.
>
> 2️⃣ **Events after commit, by construction.** The service commits, then publishes. An event can never describe a rolled-back write. The cost: if the publish fails, the event is lost. The next step is an outbox.
>
> 3️⃣ **The assistant can't write.** Three read-only tools. Output limited to the requested type. Apply runs in code after a reviewer's decision, never as a tool.
>
> ❌ **The mistake:** LangGraph's checkpoints lived in memory, on a platform that runs up to four instances and scales to zero. A decision sent to a different instance returned 404. Durable state isn't optional on Cloud Run.
>
> Portfolio project: built and tested locally, infrastructure defined in Terraform, not deployed.
>
> #CloudRun #CloudSpanner #EventDrivenArchitecture #LangGraph

## Posting notes

| Do | Don't |
| --- | --- |
| Put the repository link in the first comment (LinkedIn tends to show posts with external links to fewer people) | Say "deployed", "in production", or "LLM-powered" |
| Add one diagram: the architecture from [README](README.md), exported as an image | Post a Cloud Trace screenshot. None exists |
| Reply to technical comments with the matching answer from [INTERVIEW_GUIDE](INTERVIEW_GUIDE.md) | Quote "100%" from the evaluation gates |
| Tag skills, not companies | Imply any employer used this |

**Suggested first comment:** "Repository: github.com/NileshModlier/<repository>. Start with the README. SECURITY_MODEL.md covers the critical finding and its fix."
