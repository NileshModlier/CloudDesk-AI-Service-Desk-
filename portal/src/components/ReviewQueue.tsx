"use client";

import { ProposalCard } from "@/components/ProposalCard";
import type { ProposalView } from "@/lib/types";

export function ReviewQueue({
  proposals,
  unavailable,
  pending,
  error,
  onDecide,
}: {
  proposals: ProposalView[];
  unavailable: boolean;
  pending: boolean;
  error: string;
  onDecide: (
    proposalId: string,
    decision: "approve" | "reject" | "edit",
    edit?: { body?: string; queue?: string; category?: string; priority?: string },
  ) => Promise<void>;
}) {
  return (
    <section className="placeholder">
      <p className="eyebrow">Lead review</p>
      <h1>Approvals</h1>
      {proposals.length === 0 ? <p className="lede">No approval requests.</p> : null}
      {unavailable ? <p>Proposal review is unavailable.</p> : null}
      {proposals.length === 0 && !unavailable ? (
        <p>Status changes and assignments are applied on the ticket. A proposal waits here until someone approves it.</p>
      ) : null}
      {error ? (
        <p className="alert" role="alert">
          {error}
        </p>
      ) : null}
      <div className="stack">
        {proposals.map((proposal) => (
          <div key={proposal.proposalId}>
            <p>
              <a href={`/tickets/${proposal.ticketId}`}>Open ticket</a>
            </p>
            <ProposalCard
              proposal={proposal}
              pending={pending}
              onDecide={(decision, edit) => onDecide(proposal.proposalId, decision, edit)}
            />
          </div>
        ))}
      </div>
    </section>
  );
}
