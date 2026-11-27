import { ApiError } from "./api";
import type { ApiFailure, ProposalView } from "./types";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/assistant-api${path}`, {
    ...init,
    headers: {
      "content-type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  if (!response.ok) {
    let body: ApiFailure = { error: "unavailable", message: "Proposal review is unavailable." };
    try {
      body = (await response.json()) as ApiFailure;
    } catch {
      body = { error: "unavailable", message: body.message };
    }
    throw new ApiError(response.status, body);
  }
  return (await response.json()) as T;
}

export function requestProposal(ticketId: string, proposalType: string, agentId: string): Promise<ProposalView> {
  return request("/proposals", {
    method: "POST",
    body: JSON.stringify({ ticketId, proposalType, agentId }),
  });
}

export function fetchProposals(agentId: string): Promise<ProposalView[]> {
  return request(`/proposals?agentId=${encodeURIComponent(agentId)}&status=proposed`);
}

export function decideProposal(
  proposalId: string,
  agentId: string,
  decision: "approve" | "reject" | "edit",
  edit?: { body?: string; queue?: string; category?: string; priority?: string },
): Promise<ProposalView> {
  return request(`/proposals/${encodeURIComponent(proposalId)}/decision`, {
    method: "POST",
    body: JSON.stringify({ agentId, decision, ...edit }),
  });
}
