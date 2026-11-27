import { TicketDesk } from "@/components/TicketDesk";
import type { Agent, Session, Ticket } from "@/lib/types";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

const luis: Session = {
  agentId: "44444444-4444-4444-8444-444444444444",
  displayName: "Luis Ortega",
  email: "luis.ortega@clouddesk.example",
  role: "agent",
  team: "billing",
  portalRole: "agent",
};

const maya: Session = {
  ...luis,
  agentId: "22222222-2222-4222-8222-222222222222",
  displayName: "Maya Chen",
  email: "maya.chen@clouddesk.example",
  role: "senior",
  portalRole: "lead",
};

const agents: Agent[] = [
  {
    agentId: luis.agentId,
    displayName: luis.displayName,
    email: luis.email,
    role: "agent",
    team: "billing",
    status: "available",
    maxConcurrent: 12,
  },
  {
    agentId: maya.agentId,
    displayName: maya.displayName,
    email: maya.email,
    role: "senior",
    team: "billing",
    status: "available",
    maxConcurrent: 16,
  },
];

function sample(overrides: Partial<Ticket> = {}): Ticket {
  return {
    customerId: "11111111-1111-4111-8111-111111111111",
    ticketId: "66666666-6666-4666-8666-666666666666",
    subject: "Invoice 10421 does not match the purchase order",
    description: "The April invoice is missing the support line.",
    agentId: null,
    channel: "email",
    category: "invoice",
    priority: "high",
    priorityRank: 2,
    queue: "billing",
    status: "new",
    createdAt: "2026-11-20T15:04:00.000Z",
    updatedAt: "2026-11-20T15:04:00.000Z",
    resolvedAt: null,
    closedAt: null,
    comments: [],
    ...overrides,
  };
}

function renderDesk(viewer: Session, ticket: Ticket) {
  render(
    <TicketDesk
      viewer={viewer}
      ticket={ticket}
      agents={agents}
      pending={false}
      error=""
      onStatus={vi.fn()}
      onAssign={vi.fn()}
      onComment={vi.fn()}
    />,
  );
}

describe("TicketDesk", () => {
  it("lets an agent take an unassigned ticket and holds comments until assignment", () => {
    renderDesk(luis, sample());
    expect(screen.getByRole("button", { name: "Take ticket" })).toBeInTheDocument();
    expect(screen.getByText("Only the assigned agent can add a comment.")).toBeInTheDocument();
    expect(screen.getByLabelText("Next status")).toBeInTheDocument();
    expect(screen.queryByRole("option", { name: "Pending" })).not.toBeInTheDocument();
    expect(screen.getByRole("option", { name: "Open" })).toBeInTheDocument();
  });

  it("opens the comment box for the assignee and assignment for a lead", () => {
    renderDesk(luis, sample({ agentId: luis.agentId, status: "open" }));
    expect(screen.getByLabelText("Comment")).toBeInTheDocument();
    expect(screen.getByText("Assigned to you")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Take ticket" })).not.toBeInTheDocument();

    renderDesk(maya, sample());
    expect(screen.getByLabelText("Assign to")).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "Luis Ortega" })).toBeInTheDocument();
  });
});
