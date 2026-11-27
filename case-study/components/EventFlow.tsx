"use client";

import { useEffect, useState } from "react";

const steps = [
  {
    title: "Review",
    where: "Portal",
    body: "Maya approves or edits a proposal. The portal calls the assistant with her agent id and the decision. The assistant checks that she may review this ticket before the graph resumes.",
    code: `POST /api/proposals/{id}/decision
{
  "agentId": "22222222-2222-4222-8222-222222222222",
  "decision": "edit",
  "body": "We are matching invoice 10421 to the purchase order."
}`,
  },
  {
    title: "Apply",
    where: "Assistant",
    body: "The finish node runs only after interrupt() returns. A draft reply becomes a comment. A queue or priority suggestion becomes a patch. The assistant has no write tool.",
    code: `POST /api/tickets/{id}/comments
{
  "authorType": "assistant",
  "body": "We are matching invoice 10421 to the purchase order.",
  "internal": false
}`,
  },
  {
    title: "Commit",
    where: "Spanner",
    body: "The ticket service validates the change and commits it. A commit timestamp is not read again in the same transaction. The response re-reads after the commit when it needs the stored time.",
    code: `Tickets.Status = open
TicketComments += assistant comment
AssistantActions decision = edited`,
  },
  {
    title: "Publish",
    where: "Pub/Sub",
    body: "ticket.updated is published after the commit. Create emits ticket.created and does not also emit updated. If publish fails, the row is already saved and the API returns 503 with the ticket id.",
    code: `{
  "eventType": "ticket.updated",
  "ticketId": "66666666-6666-4666-8666-666666666666",
  "customerId": "11111111-1111-4111-8111-111111111111",
  "queue": "billing",
  "status": "open",
  "agentId": "44444444-4444-4444-8444-444444444444"
}
attribute eventType=ticket.updated`,
  },
  {
    title: "Deliver",
    where: "Subscription",
    body: "ticket.updated.delivery keeps the message for a day and does not expire. The deploy check pulls it, matches the eventType attribute to the JSON body, and requires ticketId, customerId, queue, status, and agentId.",
    code: `gcloud pubsub subscriptions pull ticket.updated.delivery
ack deadline 30s
retention 86400s
expiration never`,
  },
];

export function EventFlow() {
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(true);
  const step = steps[index];

  useEffect(() => {
    if (!playing) return;
    const timer = window.setInterval(() => setIndex((value) => (value + 1) % steps.length), 3200);
    return () => window.clearInterval(timer);
  }, [playing]);

  return (
    <div
      onMouseEnter={() => setPlaying(false)}
      onMouseLeave={() => setPlaying(true)}
      onFocusCapture={() => setPlaying(false)}
      onBlurCapture={() => setPlaying(true)}
    >
      <div className="detail-head">
        <p className="tag">Interactive event flow</p>
        <button className="play" type="button" onClick={() => setPlaying((value) => !value)}>
          {playing ? "Pause" : "Play"}
        </button>
      </div>
      <div className="pipeline" role="tablist" aria-label="Event path">
        {steps.map((item, itemIndex) => (
          <button
            key={item.title}
            className={itemIndex === index ? "pipe on" : "pipe"}
            type="button"
            role="tab"
            aria-selected={itemIndex === index}
            onClick={() => setIndex(itemIndex)}
          >
            <strong>
              0{itemIndex + 1} {item.title}
            </strong>
            <em>{item.where}</em>
          </button>
        ))}
      </div>
      <div className="grid-2">
        <article className="panel">
          <h3>{step.title}</h3>
          <p>{step.body}</p>
        </article>
        <pre>
          <code>{step.code}</code>
        </pre>
      </div>
    </div>
  );
}
