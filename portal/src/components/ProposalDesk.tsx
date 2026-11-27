"use client";

import { ProposalCard } from "@/components/ProposalCard";
import { canReview } from "@/lib/rules";
import type { ProposalView, Session, Ticket } from "@/lib/types";

export function ProposalDesk({
  viewer,
  ticket,
  proposals,
  unavailable,
  pending,
  error,
  onRequest,
  onDecide,
}: {
  viewer: Session;
  ticket: Ticket;
  proposals: ProposalView[];
  unavailable: boolean;
  pending: boolean;
  error: string;
  onRequest: (proposalType: string) => void;
  onDecide: (
    proposalId: string,
    decision: "approve" | "reject" | "edit",
    edit?: { body?: string; queue?: string; category?: string; priority?: string },
  ) => Promise<void>;
}) {
  if (!canReview(viewer, ticket)) {
    return null;
  }
  const mine = proposals.filter((item) => item.ticketId === ticket.ticketId);
  return (
    <section className="panel">
      <h2>Proposal</h2>
      <div className="proposal-actions">
        <button type="button" disabled={pending} onClick={() => onRequest("draft_reply")}>
          Draft a reply
        </button>
        <button type="button" className="ghost" disabled={pending} onClick={() => onRequest("suggest_queue")}>
          Suggest a queue
        </button>
        <button type="button" className="ghost" disabled={pending} onClick={() => onRequest("suggest_priority")}>
          Suggest a priority
        </button>
      </div>
      {unavailable ? <p className="empty">Proposal review is unavailable.</p> : null}
      {error ? (
        <p className="alert" role="alert">
          {error}
        </p>
      ) : null}
      {mine.map((proposal) => (
        <ProposalCard
          key={proposal.proposalId}
          proposal={proposal}
          pending={pending}
          onDecide={(decision, edit) => onDecide(proposal.proposalId, decision, edit)}
        />
      ))}
    </section>
  );
}
