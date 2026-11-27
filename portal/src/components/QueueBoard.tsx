"use client";

import { formatToken, queueChoices, roleLabel } from "@/lib/rules";
import { PRIORITIES, STATUSES, type QueueTicket, type Session } from "@/lib/types";

export function QueueBoard({
  viewer,
  tickets,
  queue,
  status,
  priority,
  onQueueChange,
  onStatusChange,
  onPriorityChange,
}: {
  viewer: Session;
  tickets: QueueTicket[];
  queue: string;
  status: string;
  priority: string;
  onQueueChange: (queue: string) => void;
  onStatusChange: (status: string) => void;
  onPriorityChange: (priority: string) => void;
}) {
  const visible = priority ? tickets.filter((ticket) => ticket.priority === priority) : tickets;
  const queues = queueChoices(viewer);

  return (
    <section className="board">
      <header className="board-head">
        <div>
          <p className="eyebrow">{roleLabel(viewer.portalRole)}</p>
          <h1>{formatToken(queue)} queue</h1>
        </div>
        <p className="count">{visible.length === 1 ? "1 ticket" : `${visible.length} tickets`}</p>
      </header>
      <div className="filters">
        <label>
          Queue
          <select value={queue} disabled={queues.length === 1} onChange={(event) => onQueueChange(event.target.value)}>
            {queues.map((item) => (
              <option key={item} value={item}>
                {formatToken(item)}
              </option>
            ))}
          </select>
        </label>
        <label>
          Status
          <select value={status} onChange={(event) => onStatusChange(event.target.value)}>
            <option value="">Any status</option>
            {STATUSES.map((item) => (
              <option key={item} value={item}>
                {formatToken(item)}
              </option>
            ))}
          </select>
        </label>
        <label>
          Priority
          <select value={priority} onChange={(event) => onPriorityChange(event.target.value)}>
            <option value="">Any priority</option>
            {PRIORITIES.map((item) => (
              <option key={item} value={item}>
                {formatToken(item)}
              </option>
            ))}
          </select>
        </label>
      </div>
      {visible.length === 0 ? (
        <p className="empty">No tickets match these filters.</p>
      ) : (
        <table>
          <caption className="sr-only">Tickets in the {formatToken(queue)} queue</caption>
          <thead>
            <tr>
              <th>Priority</th>
              <th>Subject</th>
              <th>Status</th>
              <th>Category</th>
              <th>Channel</th>
            </tr>
          </thead>
          <tbody>
            {visible.map((ticket) => (
              <tr key={ticket.ticketId}>
                <td>
                  <span className={`pill priority-${ticket.priority}`}>{formatToken(ticket.priority)}</span>
                </td>
                <td>
                  <a href={`/tickets/${ticket.ticketId}`}>{ticket.subject}</a>
                </td>
                <td>{formatToken(ticket.status)}</td>
                <td>{formatToken(ticket.category)}</td>
                <td>{ticket.channel}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
