"use client";

import { useState } from "react";

const tables = {
  Customers: {
    key: "CustomerId",
    parent: "Root table",
    note: "50 seeded customers. 47 are active. A ticket cannot be opened for an inactive customer.",
    index: "CustomerTickets lists that customer's tickets and stores the queue header.",
  },
  Tickets: {
    key: "CustomerId, TicketId",
    parent: "Interleaved in Customers, ON DELETE CASCADE",
    note: "300 tickets. Status, queue, and priority are checked in one rules module. Priority rank is urgent 1 through low 4.",
    index: "QueueStatus orders the desk. TicketLookup finds a ticket by id alone and does not store the description.",
  },
  TicketComments: {
    key: "CustomerId, TicketId, CommentId",
    parent: "Interleaved in Tickets, ON DELETE CASCADE",
    note: "A customer comment must belong to the ticket's customer. An agent comment is allowed only for the assignee.",
    index: "Read with the parent ticket. The lookup index does not duplicate comment bodies.",
  },
  AssistantActions: {
    key: "CustomerId, TicketId, ActionId",
    parent: "Interleaved in Tickets, ON DELETE CASCADE",
    note: "The audit uses the existing action types suggest_reply, route, and classify. The summary names the editor. The model is clouddesk-assist-1.",
    index: "No extra index. The action is read with the ticket it explains.",
  },
  Agents: {
    key: "AgentId",
    parent: "Root table. Tickets reference an agent with ON DELETE NO ACTION",
    note: "Eight agents. Portal role Agent is schema role agent. Senior and supervisor sign in as Lead.",
    index: "AgentWorkload is NULL_FILTERED so unassigned tickets stay out of the workload count.",
  },
} as const;

type Name = keyof typeof tables;

const boxes: { name: Name; x: number; y: number; fill: string }[] = [
  { name: "Customers", x: 40, y: 30, fill: "#8eb6ff" },
  { name: "Tickets", x: 300, y: 30, fill: "#6ff0e2" },
  { name: "TicketComments", x: 180, y: 170, fill: "#ffb15e" },
  { name: "AssistantActions", x: 430, y: 170, fill: "#cbbdff" },
  { name: "Agents", x: 620, y: 30, fill: "#ffb15e" },
];

export function SpannerDiagram() {
  const [name, setName] = useState<Name>("Tickets");
  const table = tables[name];

  return (
    <div className="er">
      <div className="stage" style={{ marginTop: 0 }}>
        <svg viewBox="0 0 860 300" role="img" aria-label="Spanner tables and interleave">
          <line x1="190" y1="70" x2="300" y2="70" stroke="#6ff0e2" strokeWidth="2" />
          <line x1="370" y1="94" x2="280" y2="170" stroke="#ffb15e" strokeWidth="2" />
          <line x1="400" y1="94" x2="500" y2="170" stroke="#cbbdff" strokeWidth="2" />
          <line x1="560" y1="62" x2="620" y2="62" stroke="#ffb15e" strokeDasharray="4 4" />
          {boxes.map((box) => (
            <g key={box.name} onClick={() => setName(box.name)}>
              <rect
                x={box.x}
                y={box.y}
                width="180"
                height="64"
                rx="14"
                fill={name === box.name ? "rgba(237,243,255,0.12)" : "rgba(8,12,22,0.92)"}
                stroke={box.fill}
                strokeWidth={name === box.name ? 2.5 : 1}
              />
              <text x={box.x + 16} y={box.y + 38} fill="#f3f6ff" fontSize="15" fontFamily="Manrope, sans-serif">
                {box.name}
              </text>
            </g>
          ))}
        </svg>
      </div>
      <article className="panel table-card">
        <p className="tag">Selected table</p>
        <h3>{name}</h3>
        <dl className="kv">
          <dt>Primary key</dt>
          <dd>{table.key}</dd>
          <dt>Placement</dt>
          <dd>{table.parent}</dd>
          <dt>Index</dt>
          <dd>{table.index}</dd>
        </dl>
        <p>{table.note}</p>
        <div className="tables" style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
          {(Object.keys(tables) as Name[]).map((item) => (
            <button key={item} type="button" aria-pressed={item === name} onClick={() => setName(item)}>
              {item}
            </button>
          ))}
        </div>
      </article>
    </div>
  );
}
