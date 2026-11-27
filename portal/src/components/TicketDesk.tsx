"use client";

import { assignableAgents, authorLabel, canComment, canTake, formatToken, formatWhen, statusChoices } from "@/lib/rules";
import type { Agent, Session, Ticket } from "@/lib/types";
import { useEffect, useMemo, useState } from "react";

export function TicketDesk({
  viewer,
  ticket,
  agents,
  pending,
  error,
  onStatus,
  onAssign,
  onComment,
}: {
  viewer: Session;
  ticket: Ticket;
  agents: Agent[];
  pending: boolean;
  error: string;
  onStatus: (status: string) => void;
  onAssign: (agentId: string) => void;
  onComment: (body: string, internal: boolean) => Promise<void>;
}) {
  const choices = statusChoices(ticket);
  const [status, setStatus] = useState(ticket.status);
  const assignees = useMemo(() => assignableAgents(viewer, ticket, agents), [agents, ticket, viewer]);
  const [assignee, setAssignee] = useState(ticket.agentId ?? assignees[0]?.agentId ?? "");
  const [body, setBody] = useState("");
  const [internal, setInternal] = useState(false);
  const commentAllowed = canComment(viewer, ticket);
  const take = canTake(viewer, ticket);

  useEffect(() => {
    setStatus(ticket.status);
  }, [ticket.status]);

  useEffect(() => {
    setAssignee((current) => {
      if (ticket.agentId) {
        return ticket.agentId;
      }
      if (current && assignees.some((agent) => agent.agentId === current)) {
        return current;
      }
      return assignees[0]?.agentId ?? "";
    });
  }, [assignees, ticket.agentId]);

  return (
    <article className="ticket">
      <header className="ticket-head">
        <p className="eyebrow">{formatToken(ticket.queue)} · {ticket.channel}</p>
        <h1>{ticket.subject}</h1>
        <p>
          <span className={`pill status-${ticket.status}`} data-testid="ticket-status">
            {formatToken(ticket.status)}
          </span>
          <span className={`pill priority-${ticket.priority}`}>{formatToken(ticket.priority)}</span>
        </p>
      </header>
      <div className="ticket-grid">
        <div>
          <section className="panel">
            <h2>Request</h2>
            <p>{ticket.description}</p>
            <dl className="meta">
              <div>
                <dt>Category</dt>
                <dd>{formatToken(ticket.category)}</dd>
              </div>
              <div>
                <dt>Opened</dt>
                <dd>{formatWhen(ticket.createdAt)}</dd>
              </div>
              <div>
                <dt>Updated</dt>
                <dd>{formatWhen(ticket.updatedAt)}</dd>
              </div>
              <div>
                <dt>Assignee</dt>
                <dd>{agents.find((agent) => agent.agentId === ticket.agentId)?.displayName ?? "Unassigned"}</dd>
              </div>
            </dl>
          </section>
          <section className="panel">
            <h2>Comments</h2>
            {ticket.comments.length === 0 ? <p className="empty">No comments yet.</p> : null}
            <ol className="thread">
              {ticket.comments.map((comment) => (
                <li key={comment.commentId} className={comment.internal ? "internal" : ""}>
                  <p className="comment-meta">
                    <strong>{authorLabel(comment, agents)}</strong>
                    {comment.internal ? <span>Internal</span> : null}
                    <time dateTime={comment.createdAt}>{formatWhen(comment.createdAt)}</time>
                  </p>
                  <p>{comment.body}</p>
                </li>
              ))}
            </ol>
            {commentAllowed ? (
              <form
                className="stack"
                onSubmit={(event) => {
                  event.preventDefault();
                  void onComment(body, internal)
                    .then(() => {
                      setBody("");
                      setInternal(false);
                    })
                    .catch(() => undefined);
                }}
              >
                <label>
                  Comment
                  <textarea value={body} onChange={(event) => setBody(event.target.value)} rows={4} />
                </label>
                <label className="check">
                  <input type="checkbox" checked={internal} onChange={(event) => setInternal(event.target.checked)} />
                  Internal note
                </label>
                <button type="submit" disabled={pending || body.trim().length === 0}>
                  Add comment
                </button>
              </form>
            ) : (
              <p className="hint">Only the assigned agent can add a comment.</p>
            )}
          </section>
        </div>
        <aside className="panel actions">
          <h2>Update</h2>
          {error ? (
            <p className="alert" role="alert">
              {error}
            </p>
          ) : null}
          <form
            className="stack"
            onSubmit={(event) => {
              event.preventDefault();
              onStatus(status);
            }}
          >
            <label>
              Next status
              <select value={choices.includes(status) ? status : ticket.status} onChange={(event) => setStatus(event.target.value)}>
                {choices.map((item) => (
                  <option key={item} value={item}>
                    {formatToken(item)}
                  </option>
                ))}
              </select>
            </label>
            <button type="submit" disabled={pending || status === ticket.status}>
              Update status
            </button>
          </form>
          {take ? (
            <button type="button" disabled={pending} onClick={() => onAssign(viewer.agentId)}>
              Take ticket
            </button>
          ) : null}
          {viewer.agentId === ticket.agentId ? <p className="hint">Assigned to you</p> : null}
          {assignees.length > 0 ? (
            <form
              className="stack"
              onSubmit={(event) => {
                event.preventDefault();
                onAssign(assignee);
              }}
            >
              <label>
                Assign to
                <select value={assignee} onChange={(event) => setAssignee(event.target.value)}>
                  {assignees.map((agent) => (
                    <option key={agent.agentId} value={agent.agentId}>
                      {agent.displayName}
                    </option>
                  ))}
                </select>
              </label>
              <button type="submit" disabled={pending || !assignee || assignee === ticket.agentId}>
                Assign agent
              </button>
            </form>
          ) : null}
        </aside>
      </div>
    </article>
  );
}
