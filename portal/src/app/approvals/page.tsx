"use client";

import { AppShell } from "@/components/AppShell";
import { ReviewQueue } from "@/components/ReviewQueue";
import { ApiError } from "@/lib/api";
import { decideProposal, fetchProposals } from "@/lib/assistant";
import { useSession } from "@/lib/session";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

export default function ApprovalsPage() {
  return (
    <AppShell>
      <ApprovalsScreen />
    </AppShell>
  );
}

function ApprovalsScreen() {
  const { session } = useSession();
  const client = useQueryClient();
  const proposals = useQuery({
    queryKey: ["proposals", session?.agentId],
    queryFn: () => fetchProposals(session?.agentId ?? ""),
    enabled: Boolean(session),
    retry: false,
  });
  const decision = useMutation({
    mutationFn: (input: {
      proposalId: string;
      decision: "approve" | "reject" | "edit";
      edit?: { body?: string; queue?: string; category?: string; priority?: string };
    }) => decideProposal(input.proposalId, session?.agentId ?? "", input.decision, input.edit),
    onSuccess: () => client.invalidateQueries({ queryKey: ["proposals"] }),
  });

  if (!session) {
    return null;
  }

  return (
    <ReviewQueue
      proposals={proposals.data ?? []}
      unavailable={proposals.isError}
      pending={decision.isPending}
      error={decision.error instanceof ApiError ? decision.error.message : decision.error ? "The review failed." : ""}
      onDecide={async (proposalId, next, edit) => {
        await decision.mutateAsync({ proposalId, decision: next, edit });
      }}
    />
  );
}
