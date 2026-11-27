/** W3C trace context for server-side calls. The SDK starts only when export is enabled. */

import { context, propagation, trace, type TracerProvider } from "@opentelemetry/api";
import { AsyncLocalStorageContextManager } from "@opentelemetry/context-async-hooks";
import { W3CTraceContextPropagator } from "@opentelemetry/core";

const TRACE_HEADERS = ["traceparent", "tracestate"];
let ready = false;

export function enableTracing(provider: TracerProvider): void {
  if (!ready) {
    context.setGlobalContextManager(new AsyncLocalStorageContextManager().enable());
    propagation.setGlobalPropagator(new W3CTraceContextPropagator());
    ready = true;
  }
  trace.setGlobalTracerProvider(provider);
}

export async function withTrace<T>(
  name: string,
  incoming: Headers,
  run: (traceHeaders: Headers) => Promise<T>,
): Promise<T> {
  const parent = propagation.extract(context.active(), incoming, headerGetter);
  const span = trace.getTracer("clouddesk-portal").startSpan(name, undefined, parent);
  const active = trace.setSpan(parent, span);
  return context.with(active, async () => {
    try {
      const headers = new Headers();
      propagation.inject(context.active(), headers, {
        set(carrier, key, value) {
          carrier.set(key, value);
        },
      });
      return await run(headers);
    } finally {
      span.end();
    }
  });
}

const headerGetter = {
  get(headers: Headers, key: string) {
    return headers.get(key) ?? undefined;
  },
  keys(headers: Headers) {
    return [...headers.keys()];
  },
};

export function mergeTrace(base: Record<string, string>, traceHeaders: Headers): Record<string, string> {
  const headers = { ...base };
  for (const name of TRACE_HEADERS) {
    const value = traceHeaders.get(name);
    if (value) {
      headers[name] = value;
    }
  }
  return headers;
}
