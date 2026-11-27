"use client";

import { useState } from "react";

type Span = { name: string; depth: number; start: number; width: number; detail: string; color: string };

const propose: Span[] = [
  { name: "portal.assistant", depth: 0, start: 0, width: 100, color: "#8eb6ff", detail: "The portal opens the proposal call and injects traceparent." },
  { name: "assistant server", depth: 1, start: 8, width: 88, color: "#cbbdff", detail: "FastAPI continues the same trace id." },
  { name: "assistant.gather", depth: 2, start: 14, width: 42, color: "#6ff0e2", detail: "Reads the ticket, then drops description and comments before the checkpoint." },
  { name: "tool.get_ticket", depth: 3, start: 18, width: 12, color: "#6ff0e2", detail: "Read-only tool. The HTTP call carries the parent traceparent." },
  { name: "tool.get_agent_load", depth: 3, start: 32, width: 10, color: "#6ff0e2", detail: "Open workload for each agent. No assignment is changed." },
  { name: "tool.list_customer_tickets", depth: 3, start: 44, width: 12, color: "#6ff0e2", detail: "Other ticket headers for this customer. Used for the open-count rule." },
  { name: "assistant.draft", depth: 2, start: 58, width: 16, color: "#cbbdff", detail: "Policy draft from structured fields. sanitize drops anything outside the requested kind." },
  { name: "assistant.review", depth: 2, start: 76, width: 18, color: "#ffb15e", detail: "interrupt() waits. Nothing has been written." },
];

const approve: Span[] = [
  { name: "portal.assistant", depth: 0, start: 0, width: 100, color: "#8eb6ff", detail: "A second request carries a new root unless the caller forwards traceparent." },
  { name: "assistant server", depth: 1, start: 8, width: 86, color: "#cbbdff", detail: "The decision is checked for role, expiry, and a previous resume." },
  { name: "assistant.finish", depth: 2, start: 20, width: 62, color: "#ffb15e", detail: "Apply is a graph node, not a tool." },
  { name: "ticket HTTP", depth: 3, start: 34, width: 28, color: "#6ff0e2", detail: "Comment, queue patch, or priority patch. The traceparent is injected on the client." },
  { name: "ticket-service", depth: 4, start: 40, width: 20, color: "#8eb6ff", detail: "Spring MVC continues the trace. Publish happens after the Spanner commit and is not drawn as its own span." },
];

export function TraceView() {
  const [mode, setMode] = useState<"propose" | "approve">("propose");
  const [picked, setPicked] = useState(0);
  const spans = mode === "propose" ? propose : approve;
  const current = spans[Math.min(picked, spans.length - 1)];

  return (
    <div>
      <div className="modes" role="tablist" aria-label="Trace shape">
        <button type="button" aria-pressed={mode === "propose"} onClick={() => { setMode("propose"); setPicked(0); }}>
          Propose
        </button>
        <button type="button" aria-pressed={mode === "approve"} onClick={() => { setMode("approve"); setPicked(0); }}>
          Approve
        </button>
      </div>
      <p className="note">Trace 4bf1c2e0a91d4c0e8f6a11b2c3d4e5f6. Bar length shows nesting order, not a measured latency.</p>
      <div className="trace" style={{ marginTop: 12 }}>
        {spans.map((span, index) => (
          <button
            key={span.name}
            className={index === picked ? "span on" : "span"}
            type="button"
            onClick={() => setPicked(index)}
          >
            <b style={{ paddingLeft: span.depth * 14 }}>{span.name}</b>
            <span className="waterfall">
              <span className="bar" aria-hidden="true" style={{ marginLeft: `${span.start}%`, width: `${span.width}%`, background: span.color }} />
            </span>
          </button>
        ))}
      </div>
      <article className="panel" style={{ marginTop: 14 }}>
        <p className="tag cyan">{current.name}</p>
        <p>{current.detail}</p>
      </article>
    </div>
  );
}
