"use client";

import { AppShell } from "@/components/AppShell";
import { ProposalDesk } from "@/components/ProposalDesk";
import { TicketDesk } from "@/components/TicketDesk";
import { ApiError, addComment, assignAgent, fetchAgents, fetchTicket, updateStatus } from "@/lib/api";
import { decideProposal, fetchProposals, requestProposal } from "@/lib/assistant";
import { useSession } from "@/lib/session";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { use } from "react";

export default function TicketPage({ params }: { params: Promise<{ ticketId: string }> }) {
  const { ticketId } = use(params);
  return (
    <AppShell>
      <TicketScreen ticketId={ticketId} />
    </AppShell>
  );
}

function TicketScreen({ ticketId }: { ticketId: string }) {
  const { session } = useSession();
  const client = useQueryClient();
  const ticket = useQuery({
    queryKey: ["ticket", ticketId],
    queryFn: () => fetchTicket(ticketId),
    enabled: Boolean(session),
  });
  const agents = useQuery({ queryKey: ["agents"], queryFn: fetchAgents, enabled: Boolean(session) });
  const proposals = useQuery({
    queryKey: ["proposals", session?.agentId],
    queryFn: () => fetchProposals(session?.agentId ?? ""),
    enabled: Boolean(session),
    retry: false,
  });

  function refresh() {
    return Promise.all([
      client.invalidateQueries({ queryKey: ["ticket", ticketId] }),
      client.invalidateQueries({ queryKey: ["queue"] }),
    ]);
  }

  const status = useMutation({
    mutationFn: (next: string) => updateStatus(ticketId, next),
    onSuccess: refresh,
  });
  const assign = useMutation({
    mutationFn: (agentId: string) => assignAgent(ticketId, agentId),
    onSuccess: refresh,
  });
  const comment = useMutation({
    mutationFn: (input: { body: string; internal: boolean }) =>
      addComment(ticketId, session?.agentId ?? "", input.body, input.internal),
    onSuccess: refresh,
  });
  const proposal = useMutation({
    mutationFn: (proposalType: string) => requestProposal(ticketId, proposalType, session?.agentId ?? ""),
    onSuccess: () => client.invalidateQueries({ queryKey: ["proposals"] }),
  });
  const decision = useMutation({
    mutationFn: (input: {
      proposalId: string;
      decision: "approve" | "reject" | "edit";
      edit?: { body?: string; queue?: string; category?: string; priority?: string };
    }) => decideProposal(input.proposalId, session?.agentId ?? "", input.decision, input.edit),
    onSuccess: () =>
      Promise.all([
        client.invalidateQueries({ queryKey: ["proposals"] }),
        client.invalidateQueries({ queryKey: ["ticket", ticketId] }),
        client.invalidateQueries({ queryKey: ["queue"] }),
      ]),
  });
  const error = status.error ?? assign.error ?? comment.error;

  if (!session) {
    return null;
  }

  return (
    <>
      <p className="page-pad">
        <a href="/queue">Back to queue</a>
      </p>
      {ticket.isError ? (
        <p className="alert page-pad" role="alert">
          {ticket.error instanceof ApiError ? ticket.error.message : "The ticket could not be loaded."}
        </p>
      ) : null}
      {ticket.data && agents.data ? (
        <TicketDesk
          viewer={session}
          ticket={ticket.data}
          agents={agents.data}
          pending={status.isPending || assign.isPending || comment.isPending}
          error={error instanceof ApiError ? error.message : error ? "The update failed." : ""}
          onStatus={(next) => status.mutate(next)}
          onAssign={(agentId) => assign.mutate(agentId)}
          onComment={async (body, internal) => {
            await comment.mutateAsync({ body, internal });
          }}
        />
      ) : ticket.isLoading ? (
        <p className="muted page-pad">Loading the ticket…</p>
      ) : null}
      {ticket.data ? (
        <ProposalDesk
          viewer={session}
          ticket={ticket.data}
          proposals={proposals.data ?? []}
          unavailable={proposals.isError}
          pending={proposal.isPending || decision.isPending}
          error={
            proposal.error instanceof ApiError
              ? proposal.error.message
              : decision.error instanceof ApiError
                ? decision.error.message
                : proposal.error || decision.error
                  ? "The proposal could not be saved."
                  : ""
          }
          onRequest={(proposalType) => proposal.mutate(proposalType)}
          onDecide={async (proposalId, next, edit) => {
            await decision.mutateAsync({ proposalId, decision: next, edit });
          }}
        />
      ) : null}
    </>
  );
}
