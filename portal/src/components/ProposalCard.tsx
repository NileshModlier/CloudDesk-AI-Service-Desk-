"use client";

import { CATEGORIES, PRIORITIES, QUEUES, type ProposalView } from "@/lib/types";
import { formatToken } from "@/lib/rules";
import { useState } from "react";

export function ProposalCard({
  proposal,
  pending,
  onDecide,
}: {
  proposal: ProposalView;
  pending: boolean;
  onDecide: (
    decision: "approve" | "reject" | "edit",
    edit?: { body?: string; queue?: string; category?: string; priority?: string },
  ) => Promise<void>;
}) {
  const draft = proposal.proposal;
  const [body, setBody] = useState(draft.body ?? "");
  const [queue, setQueue] = useState(draft.queue ?? "general");
  const [category, setCategory] = useState(draft.category ?? CATEGORIES[draft.queue ?? "general"][0]);
  const [priority, setPriority] = useState(draft.priority ?? "medium");
  const categories = CATEGORIES[queue] ?? [];

  return (
    <article className="panel proposal">
      <p className="eyebrow">{label(proposal.proposalType)}</p>
      <p>{draft.reason}</p>
      {draft.type === "draft_reply" ? <blockquote>{draft.body}</blockquote> : null}
      {draft.type === "suggest_queue" ? (
        <p>
          {formatToken(draft.queue ?? "")} · {formatToken(draft.category ?? "")}
        </p>
      ) : null}
      {draft.type === "suggest_priority" ? <p>{formatToken(draft.priority ?? "")}</p> : null}
      <p className="empty">
        {proposal.model}
        {proposal.audit?.editorName ? ` · ${proposal.audit.decision} by ${proposal.audit.editorName}` : " · waiting for review"}
      </p>
      {proposal.status === "proposed" ? (
        <>
          {draft.type === "draft_reply" ? (
            <label>
              Edited reply
              <textarea value={body} onChange={(event) => setBody(event.target.value)} rows={4} />
            </label>
          ) : null}
          {draft.type === "suggest_queue" ? (
            <div className="filters">
              <label>
                Queue
                <select
                  value={queue}
                  onChange={(event) => {
                    const next = event.target.value;
                    setQueue(next);
                    setCategory(CATEGORIES[next][0]);
                  }}
                >
                  {QUEUES.map((item) => (
                    <option key={item} value={item}>
                      {formatToken(item)}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Category
                <select value={category} onChange={(event) => setCategory(event.target.value)}>
                  {categories.map((item) => (
                    <option key={item} value={item}>
                      {formatToken(item)}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          ) : null}
          {draft.type === "suggest_priority" ? (
            <label>
              Priority
              <select value={priority} onChange={(event) => setPriority(event.target.value)}>
                {PRIORITIES.map((item) => (
                  <option key={item} value={item}>
                    {formatToken(item)}
                  </option>
                ))}
              </select>
            </label>
          ) : null}
          <div className="proposal-actions">
            <button type="button" disabled={pending} onClick={() => void onDecide("approve")}>
              Approve
            </button>
            <button
              type="button"
              className="ghost"
              disabled={pending}
              onClick={() => {
                const edit =
                  draft.type === "draft_reply"
                    ? { body }
                    : draft.type === "suggest_queue"
                      ? { queue, category }
                      : { priority };
                void onDecide("edit", edit);
              }}
            >
              Apply edit
            </button>
            <button type="button" className="ghost" disabled={pending} onClick={() => void onDecide("reject")}>
              Reject
            </button>
          </div>
        </>
      ) : null}
    </article>
  );
}

function label(proposalType: string): string {
  if (proposalType === "draft_reply") {
    return "Reply";
  }
  if (proposalType === "suggest_queue") {
    return "Queue";
  }
  return "Priority";
}
