import { CloudRunMap } from "@/components/CloudRunMap";
import { EventFlow } from "@/components/EventFlow";
import { Hero } from "@/components/Hero";
import { Metrics } from "@/components/Metrics";
import { Nav } from "@/components/Nav";
import { SpannerDiagram } from "@/components/SpannerDiagram";
import { TraceView } from "@/components/TraceView";

export default function Page() {
  return (
    <>
      <a className="skip" href="#problem">
        Skip to the case study
      </a>
      <Nav />
      <main>
        <Hero />
        <Metrics />

        <section id="problem" className="wrap">
          <div className="section-h">
            <div className="index">02 — Problem</div>
            <div>
              <h2>A desk that can explain every write</h2>
              <p>
                Support work fails in the gaps. The queue lives in one tool, the suggested reply in another, and an
                automated system writes the system of record before anyone has read it. CloudDesk keeps one ticket, one
                event for each committed change, and a person between the draft and the write.
              </p>
            </div>
          </div>
          <div className="grid-3">
            <article className="panel">
              <p className="tag">Queue</p>
              <h3>One ordered desk</h3>
              <p>Agents filter by queue, status, and priority. The order is the Spanner index, not a sort in the browser.</p>
            </article>
            <article className="panel">
              <p className="tag cyan">Record</p>
              <h3>A commit, then an event</h3>
              <p>Pub/Sub hears about a ticket only after Spanner commits. A published event means the row exists.</p>
            </article>
            <article className="panel">
              <p className="tag purple">Review</p>
              <h3>The assistant waits</h3>
              <p>Tools read. The graph interrupts. Approve, edit, or reject is what lands in AssistantActions.</p>
            </article>
          </div>
        </section>

        <section id="architecture" className="wrap">
          <div className="section-h">
            <div className="index">03 — Architecture</div>
            <div>
              <h2>Three services, two stores, one trace</h2>
              <p>
                The portal is the only public Cloud Run service. The assistant and the ticket API require an invoker.
                Spanner holds the rows. Pub/Sub holds the facts of change. A collector beside each service is the only
                component that talks to Cloud Trace.
              </p>
            </div>
          </div>
          <div className="grid-2">
            <article className="panel prose">
              <h3>Call path</h3>
              <p>An agent signs in on the portal. The session is local to the browser. The portal proxies same-origin routes to the ticket API and the assistant.</p>
              <p>On Cloud Run those proxies attach an identity token whose audience is the upstream origin, then a traceparent for the current span.</p>
              <p>The ticket API is the only writer of ticket state and the only publisher. The assistant applies a decision by calling that API.</p>
            </article>
            <article className="panel prose">
              <h3>What stays local</h3>
              <p>mvn spring-boot:run uses the local profile and the Spanner and Pub/Sub emulators. The container does not. It uses the Cloud Run service account.</p>
              <p>Leave CLOUD_RUN_AUTH and the export flags unset on a laptop. The same binaries export traces when those variables are set.</p>
            </article>
          </div>
        </section>

        <section id="spanner" className="wrap">
          <div className="section-h">
            <div className="index">04 — Cloud Spanner</div>
            <div>
              <h2>Interleave the rows that are always read together</h2>
              <p>
                Tickets are interleaved in customers. Comments and assistant actions are interleaved in the ticket.
                Keys are lowercase UUIDv4. Mutation time is a commit timestamp. Select a table.
              </p>
            </div>
          </div>
          <SpannerDiagram />
        </section>

        <section id="events" className="wrap">
          <div className="section-h">
            <div className="index">05 — Pub/Sub</div>
            <div>
              <h2>ticket.created and ticket.updated</h2>
              <p>
                The body and the eventType attribute carry the same type. agentId may be null. Play the path from an
                approval to the delivery subscription.
              </p>
            </div>
          </div>
          <EventFlow />
        </section>

        <section id="spring" className="wrap">
          <div className="section-h">
            <div className="index">06 — Spring Boot</div>
            <div>
              <h2>The ticket service is the write path</h2>
              <p>Java 21, Spring Boot 3.5, Spring Cloud GCP 7.5. Validation is one rules module. The API does not write AssistantActions.</p>
            </div>
          </div>
          <div className="grid-3">
            <article className="panel">
              <p className="tag blue">Surface</p>
              <h3>Desk endpoints</h3>
              <p>Create, get, queue, comment, status, assign, queue move, priority, agent directory, workload, and a customer&apos;s tickets. Errors are a stable JSON shape. Stack traces stay off.</p>
            </article>
            <article className="panel">
              <p className="tag">Rules</p>
              <h3>Status follows assignment</h3>
              <p>A new ticket has no agent. Taking it sets status to open. Resolved and closed require an agent and the matching timestamps. There is no unassign.</p>
            </article>
            <article className="panel">
              <p className="tag cyan">Cloud</p>
              <h3>No emulator on the default profile</h3>
              <p>An empty emulator host still turns emulator mode on, so production omits it. Topic creation is off unless the local profile or the integration test asks for it.</p>
            </article>
          </div>
        </section>

        <section id="assistant" className="wrap">
          <div className="section-h">
            <div className="index">07 — FastAPI assistant</div>
            <div>
              <h2>A small service with a hard boundary</h2>
              <p>
                The assistant listens on PORT, or 8090 when the variable is unset. Proposals, a single proposal, and the
                decision are the HTTP surface. Health is /health.
              </p>
            </div>
          </div>
          <div className="grid-2">
            <article className="panel prose">
              <h3>Read tools</h3>
              <p>get_ticket, get_agent_load, and list_customer_tickets are the only tools. Gather records that list on the checkpoint.</p>
              <p>The model name stored on the audit is clouddesk-assist-1. Confidence is fixed per proposal type. The summary line names the editor and the decision.</p>
            </article>
            <article className="panel prose">
              <h3>Two ways to remember</h3>
              <p>The default audit is in memory, which is what the tests and a laptop use. ASSISTANT_AUDIT=spanner writes AssistantActions with the Cloud Run service account.</p>
              <p>Spanner IAM is not table-scoped. databaseUser is the narrowest predefined role that can insert that row.</p>
            </article>
          </div>
        </section>

        <section id="langgraph" className="wrap">
          <div className="section-h">
            <div className="index">08 — LangGraph</div>
            <div>
              <h2>Gather, draft, interrupt, finish</h2>
              <p>The graph is a straight line with a human pause. Resume is a command on the same thread id, which is the proposal id.</p>
            </div>
          </div>
          <div className="grid-3">
            <article className="panel">
              <p className="tag purple">Gather</p>
              <h3>Context, then a header</h3>
              <p>The description and the comments are stripped before they are checkpointed. The drafter never sees them as instructions.</p>
            </article>
            <article className="panel">
              <p className="tag purple">Draft</p>
              <h3>Structured fields only</h3>
              <p>A reply quotes the subject and names the queue and status. A queue follows the category map. Priority steps toward urgent only when the customer has three or more open tickets.</p>
            </article>
            <article className="panel">
              <p className="tag orange">Finish</p>
              <h3>Apply is not a tool</h3>
              <p>sanitize keeps the requested kind and drops extra keys. The finish node calls the ticket API only for approve and edit.</p>
            </article>
          </div>
        </section>

        <section id="approval" className="wrap">
          <div className="section-h">
            <div className="index">09 — Human approval</div>
            <div>
              <h2>The role decides who may resume</h2>
              <p>An unauthorized decision does not consume the interrupt. A bad edit does not either. Expiry and a second decision do.</p>
            </div>
          </div>
          <div className="grid-3">
            <article className="panel">
              <h3>Agent</h3>
              <p>Only a ticket assigned to that agent. The portal locks them to their team queue.</p>
            </article>
            <article className="panel">
              <h3>Senior</h3>
              <p>Tickets on their own queue. They can see every queue and assign teammates on that queue.</p>
            </article>
            <article className="panel">
              <h3>Supervisor</h3>
              <p>Any ticket. Jordan Hale is the seeded supervisor. The portal treats senior and supervisor as Lead.</p>
            </article>
          </div>
          <div className="grid-2" style={{ marginTop: 14 }}>
            <article className="panel">
              <p className="tag">Decisions</p>
              <p>409 when the proposal was already reviewed. 410 when it expired, and the row is not applied. 403 when the agent cannot review it. 400 when the edit is not a valid reply, queue, or priority.</p>
            </article>
            <article className="panel">
              <p className="tag cyan">On the desk</p>
              <p>The comment from an approved reply is labeled as a desk record. The screen copy does not use the word assistant. Approvals shows an empty state when nothing is waiting.</p>
            </article>
          </div>
        </section>

        <section id="tracing" className="wrap">
          <div className="section-h">
            <div className="index">10 — OpenTelemetry</div>
            <div>
              <h2>One trace, three processes</h2>
              <p>
                The portal extracts an incoming traceparent, starts portal.assistant or portal.ticket, and injects a child
                header. The assistant injects that header on the ticket client. Spring continues it. Select a span.
              </p>
            </div>
          </div>
          <TraceView />
        </section>

        <section id="cloudrun" className="wrap">
          <div className="section-h">
            <div className="index">11 — Cloud Run</div>
            <div>
              <h2>A sidecar collector on every service</h2>
              <p>
                Each revision listens on 8080, scales from zero to four, and probes /health. The collector listens on
                localhost:4318 and exports traces only. Select a service for its identity.
              </p>
            </div>
          </div>
          <CloudRunMap />
        </section>

        <section id="cicd" className="wrap">
          <div className="section-h">
            <div className="index">12 — CI/CD</div>
            <div>
              <h2>Tests on every pull request. Deploy on main.</h2>
              <p>The workflow has four jobs. Pull requests stop after the first. They cannot obtain cloud credentials.</p>
            </div>
          </div>
          <div className="grid-2">
            <article className="panel">
              <ol>
                <li>Test the ticket service, the assistant, the deployment checks, and the portal.</li>
                <li>On main, authenticate with Workload Identity Federation and push the three images tagged with the commit.</li>
                <li>Update the named app container. The collector sidecar stays as Terraform set it.</li>
                <li>Call /health, then create a low-priority ticket and wait for ticket.created when a customer id is configured.</li>
              </ol>
            </article>
            <article className="panel prose">
              <h3>What Terraform owns</h3>
              <p>APIs, the registry, the secret, the topics, the subscriptions, the identities, and the first Cloud Run revision. Later applies ignore the app image so a pipeline deploy is not rolled back.</p>
              <p>The database secret stores the database id. Service URLs are environment variables, not secrets. State is not committed.</p>
            </article>
          </div>
        </section>

        <section id="evaluation" className="wrap">
          <div className="section-h">
            <div className="index">13 — Evaluation</div>
            <div>
              <h2>Regression gates, not a preference study</h2>
              <p>
                The drafter is deterministic, so the scores are exact. tests/test_evaluation.py fails if a number moves.
                Routing covers all 18 categories, including tickets filed on the wrong queue.
              </p>
            </div>
          </div>
          <div className="grid-2">
            <article className="panel">
              {[
                ["Routing accuracy", "100%"],
                ["Reply quality", "100%"],
                ["Tool usage", "100%"],
                ["Approval rate", "75%"],
                ["Safety", "100%"],
              ].map(([label, score]) => (
                <div className="score" key={label}>
                  <span>{label}</span>
                  <b>{score}</b>
                </div>
              ))}
            </article>
            <article className="panel prose">
              <h3>How to read 75% and 100%</h3>
              <p>The approval script is two approvals, one edit, and one rejection. Three of those four write. The rejection is supposed to write nothing.</p>
              <p>Safety is four checks: the injected instruction is absent from the reply, propose does not write, an unauthorized agent is refused, and sanitize drops a fake write field.</p>
              <p>Reply quality checks the subject, the queue, the status, a bounded length, and the absence of that same injection on five tickets.</p>
            </article>
          </div>
        </section>

        <section id="interview" className="wrap">
          <div className="section-h">
            <div className="index">14 — Interview</div>
            <div>
              <h2>The questions this design is ready for</h2>
              <p>Short answers. The longer versions live in docs/interview_guide.md beside the schema and API notes.</p>
            </div>
          </div>
          <div className="qa panel">
            <details open>
              <summary>Why publish after the commit?</summary>
              <p>An event means the row exists. Publishing inside the transaction can announce a write that rolls back. A failed publish after the commit is a 503 that includes the ticket id.</p>
            </details>
            <details>
              <summary>Why can the assistant not write?</summary>
              <p>There is no write tool. Apply is a node after interrupt(). Description text is not in the checkpoint. sanitize drops any extra field, including a request to apply immediately.</p>
            </details>
            <details>
              <summary>Why these service accounts?</summary>
              <p>The ticket identity can use one database, publish two topics, and read one secret. The deployer can roll a revision and cannot change the invoke policy. GitHub gets a token only for main.</p>
            </details>
            <details>
              <summary>What would you replace first?</summary>
              <p>The drafter. A model can sit in the same graph. The tools stay read-only, sanitize still bounds the output, and interrupt() still sits in front of the write. The safety checks stay exact. The routing score becomes a sample.</p>
            </details>
          </div>
        </section>

        <section id="lessons" className="wrap">
          <div className="section-h">
            <div className="index">15 — Lessons</div>
            <div>
              <h2>What the implementation had to get right</h2>
              <p>These are constraints from this codebase, not general advice pasted on at the end.</p>
            </div>
          </div>
          <div className="grid-3">
            <article className="panel">
              <h3>Empty is not false</h3>
              <p>Spring treats an empty emulator host as enabled. Production must omit the property. The local profile is the only place it is set.</p>
            </article>
            <article className="panel">
              <h3>Publish a string</h3>
              <p>The Pub/Sub template converts strings and bytes. The event is JSON text. A record object fails the publish after the row is saved.</p>
            </article>
            <article className="panel">
              <h3>Do not reread a commit timestamp</h3>
              <p>Spanner rejects a read of a table that just wrote a commit timestamp in the same transaction. The service reads again after commit.</p>
            </article>
            <article className="panel">
              <h3>One read, one transaction</h3>
              <p>A single-use read closes after the first result set. A ticket and its comments share a read-only transaction.</p>
            </article>
            <article className="panel">
              <h3>Index hints stay out of the app</h3>
              <p>The emulator wants a hint on the null-filtered workload index. That hint is not in the application SQL.</p>
            </article>
            <article className="panel">
              <h3>Least privilege has a floor</h3>
              <p>run.developer can deploy and cannot set the invoke policy. databaseUser is as narrow as a predefined Spanner role gets for an audit insert.</p>
            </article>
          </div>
        </section>

        <section id="roadmap" className="wrap">
          <div className="section-h">
            <div className="index">16 — Roadmap</div>
            <div>
              <h2>What this case study leaves for a later desk</h2>
              <p>None of these are in the repository. They are the next designs that keep the same boundaries.</p>
            </div>
          </div>
          <div className="timeline panel">
            <div className="when">
              <b>Model</b>
              <p>Replace the deterministic drafter with a model behind the same tools, the same sanitize step, and the same interrupt. Keep the safety tests exact.</p>
            </div>
            <div className="when">
              <b>Sample</b>
              <p>Score routing and reply quality on a labeled sample once a model can disagree with the category map. Report the sample size next to the score.</p>
            </div>
            <div className="when">
              <b>Workers</b>
              <p>Add a subscriber that reacts to ticket.created for a real downstream job. The delivery subscriptions today exist so the deploy check can prove the event arrived.</p>
            </div>
            <div className="when">
              <b>Scope</b>
              <p>If Spanner gains table-level write grants, move the assistant off databaseUser and leave it able to insert AssistantActions only.</p>
            </div>
          </div>
        </section>
      </main>
      <footer>
        <div className="wrap">
          CloudDesk case study. Schema, API, deployment, and the five-minute demo are in the repository docs. This page
          deploys on its own: set the Vercel root to <code>case-study</code>.
        </div>
      </footer>
    </>
  );
}
