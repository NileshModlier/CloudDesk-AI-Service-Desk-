/**
 * @vitest-environment node
 */
import { BasicTracerProvider, InMemorySpanExporter, SimpleSpanProcessor } from "@opentelemetry/sdk-trace-base";
import { beforeEach, describe, expect, it } from "vitest";
import { enableTracing, mergeTrace, withTrace } from "./trace";

const exporter = new InMemorySpanExporter();
const provider = new BasicTracerProvider({
  spanProcessors: [new SimpleSpanProcessor(exporter)],
});
enableTracing(provider);

describe("portal trace context", () => {
  beforeEach(() => {
    exporter.reset();
  });

  it("continues an incoming traceparent onto the upstream call", async () => {
    const incoming = new Headers({
      traceparent: "00-11111111111111111111111111111111-2222222222222222-01",
    });
    let forwarded = "";
    await withTrace("portal.ticket", incoming, async (headers) => {
      forwarded = headers.get("traceparent") ?? "";
      return "ok";
    });
    expect(forwarded.slice(0, 36)).toBe("00-11111111111111111111111111111111-");
    expect(forwarded).not.toContain("2222222222222222");
    const span = exporter.getFinishedSpans()[0];
    expect(span.name).toBe("portal.ticket");
    expect(span.spanContext().traceId).toBe("11111111111111111111111111111111");
    expect(span.parentSpanId).toBe("2222222222222222");
  });

  it("adds only the trace headers beside the caller's authorization", () => {
    const headers = new Headers({ traceparent: "00-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-bbbbbbbbbbbbbbbb-01" });
    const merged = mergeTrace({ authorization: "Bearer token", "content-type": "application/json" }, headers);
    expect(merged.authorization).toBe("Bearer token");
    expect(merged.traceparent).toBe("00-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-bbbbbbbbbbbbbbbb-01");
  });
});
