import { QueueBoard } from "@/components/QueueBoard";
import type { QueueTicket, Session } from "@/lib/types";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

const viewer: Session = {
  agentId: "44444444-4444-4444-8444-444444444444",
  displayName: "Luis Ortega",
  email: "luis.ortega@clouddesk.example",
  role: "agent",
  team: "billing",
  portalRole: "agent",
};

const tickets: QueueTicket[] = [
  {
    customerId: "11111111-1111-4111-8111-111111111111",
    ticketId: "66666666-6666-4666-8666-666666666666",
    subject: "Invoice 10421 does not match the purchase order",
    agentId: null,
    channel: "email",
    category: "invoice",
    priority: "high",
    priorityRank: 2,
    queue: "billing",
    status: "new",
    createdAt: "2026-11-20T15:04:00.000Z",
  },
  {
    customerId: "11111111-1111-4111-8111-111111111111",
    ticketId: "99999999-9999-4999-8999-999999999999",
    subject: "Workspace outage for the EU region",
    agentId: null,
    channel: "chat",
    category: "outage",
    priority: "urgent",
    priorityRank: 1,
    queue: "billing",
    status: "new",
    createdAt: "2026-11-21T09:00:00.000Z",
  },
];

describe("QueueBoard", () => {
  it("filters by priority and keeps an agent on one queue", async () => {
    const user = userEvent.setup();
    const onStatusChange = vi.fn();
    render(
      <QueueBoard
        viewer={viewer}
        tickets={tickets}
        queue="billing"
        status=""
        priority=""
        onQueueChange={vi.fn()}
        onStatusChange={onStatusChange}
        onPriorityChange={vi.fn()}
      />,
    );

    expect(screen.getByRole("heading", { name: "Billing queue" })).toBeInTheDocument();
    expect(screen.getByLabelText("Queue")).toBeDisabled();
    expect(screen.getByRole("link", { name: /Invoice 10421/ })).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText("Status"), "new");
    expect(onStatusChange).toHaveBeenCalledWith("new");
  });

  it("shows only the selected priority", () => {
    render(
      <QueueBoard
        viewer={viewer}
        tickets={tickets}
        queue="billing"
        status="new"
        priority="urgent"
        onQueueChange={vi.fn()}
        onStatusChange={vi.fn()}
        onPriorityChange={vi.fn()}
      />,
    );
    expect(screen.queryByRole("link", { name: /Invoice 10421/ })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Workspace outage/ })).toBeInTheDocument();
  });
});
