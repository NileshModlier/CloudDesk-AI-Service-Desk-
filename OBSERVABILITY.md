# Observability

**One W3C trace across portal, assistant, and ticket API, exported by a collector sidecar**

> **Evidence boundary.** Span creation and `traceparent` propagation are covered by tests that ran here: 2 assistant tracing tests and 2 portal trace tests. The Cloud Run collector path to Cloud Trace is **defined** in Terraform and `deploy/otel/collector-config.yaml`, but has **never run**: there's no Cloud Trace screenshot or trace id. The local path (collector with a `debug` exporter) is documented in the demo script. Scope is **traces only**. There are no metrics, dashboards, alerts, or SLOs, and the repository says that's deliberate.

---

## 1. Pipeline

```mermaid
flowchart LR
  subgraph portal [clouddesk-portal instance]
    PN[Next.js server<br/>NodeTracerProvider · BatchSpanProcessor<br/>OTLP/HTTP] --> PC[collector :4318]
  end
  subgraph assistant [clouddesk-assistant instance]
    AN[FastAPI + httpx instrumentation<br/>custom spans] --> AC[collector :4318]
  end
  subgraph ticket [clouddesk-ticket instance]
    TN[Spring Boot · Micrometer Tracing<br/>OTel bridge · OTLP exporter] --> TC[collector :4318]
  end
  PC & AC & TC -->|googlecloud exporter<br/>runtime SA with cloudtrace.agent| CT[Cloud Trace]
```

| Service | Instrumentation | Switch | Endpoint |
| --- | --- | --- | --- |
| Portal | `instrumentation.ts` registers a `NodeTracerProvider`. `withTrace()` wraps each proxy call | `OTEL_EXPORT_ENABLED=true` | `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` (default `http://127.0.0.1:4318/v1/traces`) |
| Assistant | `FastAPIInstrumentor`, `HTTPXClientInstrumentor`, and explicit spans through `tracing.span()` | `OTEL_EXPORT_ENABLED=true` | same |
| Ticket API | `micrometer-tracing-bridge-otel`, `opentelemetry-exporter-otlp`. Sampling probability 1.0 | `MANAGEMENT_OTLP_TRACING_EXPORT_ENABLED=true` | `MANAGEMENT_OTLP_TRACING_ENDPOINT` |

Export is off by default, so local runs stay quiet. Terraform turns it on in all three services.

## 2. Trace shape for "request a reply"

```mermaid
flowchart LR
  P["portal.assistant<br/>(portal)"] --> F["POST /api/proposals<br/>(assistant, FastAPI server span)"]
  F --> C1["GET /api/tickets/{id}<br/>authorisation check"]
  F --> C2["GET /api/agents<br/>authorisation check"]
  F --> G[assistant.gather]
  G --> T1[tool.get_ticket] --> H1["GET /api/tickets/{id}"]
  G --> T2[tool.get_agent_load] --> H2["GET /api/agents/workload"]
  G --> T3[tool.list_customer_tickets] --> H3["GET /api/customers/{id}/tickets"]
  F --> D["assistant.draft<br/>(audit insert when ASSISTANT_AUDIT=spanner)"]
  F --> R["assistant.review<br/>(interrupt)"]
  classDef tk fill:#fff7d6,stroke:#b8a040
  class C1,C2,H1,H2,H3 tk
```

*Parent-child shape only, from the code and the local span check. No durations were measured. Each yellow box is an HTTPX client span in the assistant with a Spring server span under it in the ticket API.*

| Span | Emitted by | When |
| --- | --- | --- |
| `portal.ticket`, `portal.assistant` | Portal proxy routes | Each forwarded call |
| `assistant.gather`, `tool.get_ticket`, `tool.get_agent_load`, `tool.list_customer_tickets` | `graph.gather` | Propose |
| `assistant.draft` | `graph.draft` | Propose |
| `assistant.review` | `graph.review` | At pause, and again on resume (LangGraph re-runs the node) |
| `assistant.finish` | `graph.finish` | Decide |
| HTTP server and client spans | FastAPI, httpx, and Spring instrumentation | Every request |

A proposal and its decision are **two traces**, one per HTTP request, with nothing linking them. Store the proposal's trace id in the checkpoint and add a span link on decide, so one review can be followed end to end.

## 3. Context propagation

| Hop | Mechanism | Test |
| --- | --- | --- |
| Browser → portal | `propagation.extract` from incoming headers | `trace.test.ts`: an incoming `traceparent` continues onto the upstream call |
| Portal → assistant or ticket | `propagation.inject`, then `mergeTrace` copies `traceparent` and `tracestate` beside the ID-token `authorization` header | `trace.test.ts`: only trace headers are added |
| Assistant → ticket | `opentelemetry.propagate.inject(headers)` in `HttpTicketDesk._headers` | `test_ticket_calls_forward_the_traceparent` |
| Within the assistant | `start_as_current_span` nesting | `test_a_proposal_records_one_trace_across_gather_and_tools` |
| Ticket API | Micrometer extracts W3C context | Recorded (not re-run) |

**Edge trust.** The public portal accepts a `traceparent` from any browser, so a caller can choose the trace id and sampling flag of server spans. Start a new root at the public edge, or keep the incoming context only as a span link (F10).

## 4. Collector

```yaml
receivers:  { otlp: { protocols: { http: { endpoint: 127.0.0.1:4318 } } } }
processors: { batch: { timeout: 2s, send_batch_size: 32 } }
exporters:  { googlecloud: { project: ${env:GOOGLE_CLOUD_PROJECT} } }
service:    { pipelines: { traces: { receivers: [otlp], processors: [batch], exporters: [googlecloud] } } }
```

| Setting | Assessment |
| --- | --- |
| Receiver bound to `127.0.0.1` | Good. Only the app container in the instance can send |
| Only the collector holds `cloudtrace.agent` | Good. Applications never call Google APIs for telemetry |
| **No `health_check` extension, no startup probe on the collector** | Google's guide for the collector on Cloud Run says the extension is "required and not optional", and Cloud Run's container dependencies need startup probes to enforce order. Today `depends_on = ["collector"]` can't confirm the collector is ready (F9) |
| **No `memory_limiter`** | A burst can push the collector past 512 MiB and restart it (F9) |
| **No `resourcedetection` (gcp)** | Spans lack Cloud Run resource labels such as service, revision, and region (F9) |
| Traces pipeline only | No metrics or logs pipeline |
| Image `otel/opentelemetry-collector-contrib:0.128.0`, built once as `otel-collector:bootstrap` | The bootstrap tag is mutable, and CI never rebuilds it |
| 1 vCPU and 512 MiB per collector | The same CPU as the app container. Doubles the CPU limit per instance |

**Open question to verify on deployment:** none of the services sets CPU to be always allocated. If an instance gets CPU only while serving requests, batch processors in the SDKs and the collector may flush late or lose spans when the instance is reclaimed. Check that spans arrive under low traffic, and consider instance-based billing for the collector-bearing services.

## 5. What's missing for operations

| Signal | Recommendation |
| --- | --- |
| **SLIs and SLOs** | Ticket API availability (non-5xx share) and p95 latency on `GET /api/tickets/{id}` and the queue. Proposal-to-decision time. Event publish success rate. Pick SLOs such as 99.5% availability over 28 days |
| **Metrics** | Spring Boot actuator metrics over OTLP or Prometheus. Pub/Sub publish errors (the 503 path). Pending proposals. Decisions by outcome. Spanner latency and aborts. Cloud Run request count, latency, and instance count come free from Cloud Monitoring |
| **Logs** | Structured JSON logs with `trace_id` and `span_id` so Cloud Logging links each log line to its trace (`logging.googleapis.com/trace`) |
| **Alerts** | Error-budget burn rate. Any 503 `unavailable` from publish. Dead-letter depth (once added). Audit rows stuck in `proposed` longer than the expiry time |
| **Sampling** | 100% today. Use parent-based ratio sampling at the edge, with tail sampling in a central collector to keep errors and slow traces |
| **Business events** | Span attributes `proposal.type`, `proposal.decision`, `ticket.queue`, with no personal data |
| **Dashboards** | Desk health (latency, errors, pending reviews) and assistant outcomes (approval, edit, rejection, expiry rates) |

## 6. Findings

| ID | Severity | Finding |
| --- | --- | --- |
| F9 | Medium | Collector lacks `health_check` and a startup probe, `memory_limiter`, and `resourcedetection` |
| F10 | Medium | Traces only. No SLOs, alerts, metrics, or log correlation. 100% sampling. Edge trusts inbound `traceparent`. Propose and decide aren't linked |
| F21 | Low | The sidecar doubles CPU and memory limits per instance. Bootstrap collector image tag is mutable |
