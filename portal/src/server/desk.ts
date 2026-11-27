import type { Agent, Comment, QueuePage, QueueTicket, Ticket } from "@/lib/types";

export const LUIS_ID = "44444444-4444-4444-8444-444444444444";
export const MAYA_ID = "22222222-2222-4222-8222-222222222222";
export const JORDAN_ID = "55555555-5555-4555-8555-555555555555";
export const NEW_TICKET_ID = "66666666-6666-4666-8666-666666666666";
const CUSTOMER_ID = "11111111-1111-4111-8111-111111111111";

type StoredTicket = Ticket;

type DeskState = {
  agents: Agent[];
  tickets: StoredTicket[];
};

const CATEGORIES: Record<string, string[]> = {
  billing: ["invoice", "payment", "subscription", "refund"],
  technical: ["outage", "api", "performance", "bug"],
  account: ["user_admin", "profile", "company_settings"],
  access: ["sso", "password", "mfa", "permissions"],
  general: ["question", "feedback", "other"],
};
const OPEN_LOAD = new Set(["open", "in_progress", "pending", "waiting_on_customer"]);
const RANKS: Record<string, number> = { urgent: 1, high: 2, medium: 3, low: 4 };
const ASSIGNED = new Set(["pending", "in_progress", "waiting_on_customer", "resolved", "closed"]);
const OPEN = new Set(["new", "open", "pending", "in_progress", "waiting_on_customer"]);

function seed(): DeskState {
  const agents: Agent[] = [
    {
      agentId: MAYA_ID,
      displayName: "Maya Chen",
      email: "maya.chen@clouddesk.example",
      role: "senior",
      team: "billing",
      status: "available",
      maxConcurrent: 16,
    },
    {
      agentId: LUIS_ID,
      displayName: "Luis Ortega",
      email: "luis.ortega@clouddesk.example",
      role: "agent",
      team: "billing",
      status: "available",
      maxConcurrent: 12,
    },
    {
      agentId: JORDAN_ID,
      displayName: "Jordan Hale",
      email: "jordan.hale@clouddesk.example",
      role: "supervisor",
      team: "supervision",
      status: "available",
      maxConcurrent: 10,
    },
  ];
  const tickets: StoredTicket[] = [
    ticket({
      ticketId: NEW_TICKET_ID,
      subject: "Invoice 10421 does not match the purchase order",
      description: "The April invoice is missing the support line.",
      status: "new",
      priority: "high",
      category: "invoice",
      queue: "billing",
      channel: "email",
      agentId: null,
      createdAt: "2026-11-20T15:04:00.000Z",
    }),
    ticket({
      ticketId: "77777777-7777-4777-8777-777777777777",
      subject: "Payment 10422 is stuck in processing",
      description: "The card capture succeeded and the ledger still shows pending.",
      status: "open",
      priority: "medium",
      category: "payment",
      queue: "billing",
      channel: "portal",
      agentId: LUIS_ID,
      createdAt: "2026-11-18T11:12:00.000Z",
      comments: [
        comment({
          commentId: "88888888-8888-4888-8888-888888888888",
          authorType: "customer",
          authorId: CUSTOMER_ID,
          body: "The receipt never arrived.",
          internal: false,
          createdAt: "2026-11-18T11:20:00.000Z",
        }),
      ],
    }),
    ticket({
      ticketId: "99999999-9999-4999-8999-999999999999",
      subject: "Workspace outage for the EU region",
      description: "Users cannot open the workspace and the status page is still green.",
      status: "new",
      priority: "urgent",
      category: "outage",
      queue: "technical",
      channel: "chat",
      agentId: null,
      createdAt: "2026-11-21T09:00:00.000Z",
    }),
  ];
  return { agents, tickets };
}

function ticket(input: Partial<StoredTicket> & Pick<StoredTicket, "ticketId" | "subject" | "description" | "status" | "priority" | "category" | "queue" | "channel" | "createdAt">): StoredTicket {
  return {
    customerId: CUSTOMER_ID,
    agentId: input.agentId ?? null,
    priorityRank: RANKS[input.priority] ?? 3,
    updatedAt: input.updatedAt ?? input.createdAt,
    resolvedAt: null,
    closedAt: null,
    comments: input.comments ?? [],
    ...input,
  };
}

function comment(input: Comment): Comment {
  return input;
}

function state(): DeskState {
  const holder = globalThis as unknown as { __clouddeskDesk?: DeskState };
  if (!holder.__clouddeskDesk) {
    holder.__clouddeskDesk = seed();
  }
  return holder.__clouddeskDesk;
}

function board(item: StoredTicket): QueueTicket {
  return {
    customerId: item.customerId,
    ticketId: item.ticketId,
    subject: item.subject,
    agentId: item.agentId,
    channel: item.channel,
    category: item.category,
    priority: item.priority,
    priorityRank: item.priorityRank,
    queue: item.queue,
    status: item.status,
    createdAt: item.createdAt,
  };
}

export function listAgents(): Agent[] {
  return [...state().agents].sort((left, right) => left.displayName.localeCompare(right.displayName));
}

export function listCustomerTickets(customerId: string) {
  return state()
    .tickets.filter((item) => item.customerId === customerId)
    .map(board)
    .sort((left, right) => right.createdAt.localeCompare(left.createdAt) || right.ticketId.localeCompare(left.ticketId));
}

export function agentWorkload() {
  const counts = new Map<string, number>();
  for (const ticket of state().tickets) {
    if (ticket.agentId && OPEN_LOAD.has(ticket.status)) {
      counts.set(ticket.agentId, (counts.get(ticket.agentId) ?? 0) + 1);
    }
  }
  return listAgents().map((agent) => ({ ...agent, openCount: counts.get(agent.agentId) ?? 0 }));
}

export function listQueue(queue: string, status: string | null, limit: number): QueuePage {
  const allowed = ["general", "technical", "billing", "account", "access"];
  if (!allowed.includes(queue)) {
    throw failure(400, "validation_error", "queue must be one of general, technical, billing, account, access", {
      queue: "queue must be one of general, technical, billing, account, access",
    });
  }
  let rows = state().tickets.filter((item) => item.queue === queue);
  if (status) {
    const statuses = ["new", "open", "pending", "in_progress", "waiting_on_customer", "resolved", "closed"];
    if (!statuses.includes(status)) {
      throw failure(400, "validation_error", "status must be one of " + statuses.join(", "), {
        status: "status must be one of " + statuses.join(", "),
      });
    }
    rows = rows.filter((item) => item.status === status);
    rows.sort(compareFiltered);
  } else {
    rows.sort(compareOpen);
  }
  return { queue, status, limit, tickets: rows.slice(0, limit).map(board) };
}

export function getTicket(ticketId: string): StoredTicket {
  const found = state().tickets.find((item) => item.ticketId === ticketId);
  if (!found) {
    throw failure(404, "not_found", "Ticket was not found");
  }
  return structuredClone(found);
}

export function patchStatus(ticketId: string, status: string): StoredTicket {
  const found = requireTicket(ticketId);
  if (status === "new" && found.agentId) {
    throw failure(400, "validation_error", "status new cannot have an assigned agent", {
      status: "status new cannot have an assigned agent",
    });
  }
  if (ASSIGNED.has(status) && !found.agentId) {
    throw failure(400, "validation_error", `status ${status} requires an assigned agent`, {
      status: `status ${status} requires an assigned agent`,
    });
  }
  const now = new Date().toISOString();
  found.status = status;
  found.updatedAt = now;
  if (OPEN.has(status)) {
    found.resolvedAt = null;
    found.closedAt = null;
  } else if (status === "resolved") {
    found.resolvedAt = now;
    found.closedAt = null;
  } else if (status === "closed") {
    found.resolvedAt = found.resolvedAt && found.resolvedAt <= now ? found.resolvedAt : now;
    found.closedAt = now;
  }
  return structuredClone(found);
}

export function patchAssignee(ticketId: string, agentId: string): StoredTicket {
  const found = requireTicket(ticketId);
  if (!state().agents.some((agent) => agent.agentId === agentId)) {
    throw failure(404, "not_found", "Agent was not found");
  }
  found.agentId = agentId;
  if (found.status === "new") {
    found.status = "open";
  }
  found.updatedAt = new Date().toISOString();
  return structuredClone(found);
}

export function patchQueue(ticketId: string, queue: string, category: string): StoredTicket {
  const found = requireTicket(ticketId);
  const categories = CATEGORIES[queue];
  if (!categories) {
    throw failure(400, "validation_error", "queue must be one of general, technical, billing, account, access", {
      queue: "queue must be one of general, technical, billing, account, access",
    });
  }
  if (!categories.includes(category)) {
    throw failure(400, "validation_error", `category must be one of ${categories.join(", ")}`, {
      category: `category must be one of ${categories.join(", ")}`,
    });
  }
  found.queue = queue;
  found.category = category;
  found.updatedAt = new Date().toISOString();
  return structuredClone(found);
}

export function patchPriority(ticketId: string, priority: string): StoredTicket {
  const found = requireTicket(ticketId);
  if (!(priority in RANKS)) {
    throw failure(400, "validation_error", "priority must be one of urgent, high, medium, low", {
      priority: "priority must be one of urgent, high, medium, low",
    });
  }
  found.priority = priority;
  found.priorityRank = RANKS[priority];
  found.updatedAt = new Date().toISOString();
  return structuredClone(found);
}

export function addComment(
  ticketId: string,
  authorType: string,
  authorId: string,
  body: string,
  internal: boolean,
): Comment {
  const found = requireTicket(ticketId);
  const text = body.trim();
  if (!text) {
    throw failure(400, "validation_error", "body is required", { body: "body is required" });
  }
  if (authorType === "assistant") {
    if (authorId) {
      throw failure(400, "validation_error", "authorId must be empty for assistant", {
        authorId: "authorId must be empty for assistant",
      });
    }
    if (internal) {
      throw failure(400, "validation_error", "assistant comments are public", {
        internal: "assistant comments are public",
      });
    }
  } else if (authorType === "agent") {
    if (found.agentId !== authorId) {
      throw failure(400, "validation_error", "agent comments require the assigned agent", {
        authorId: "agent comments require the assigned agent",
      });
    }
  } else {
    throw failure(400, "validation_error", "authorType must be agent or assistant", {
      authorType: "authorType must be agent or assistant",
    });
  }
  const created: Comment = {
    commentId: crypto.randomUUID(),
    authorType,
    authorId: authorId || null,
    body: text,
    internal,
    createdAt: new Date().toISOString(),
  };
  found.comments.push(created);
  found.updatedAt = created.createdAt;
  return created;
}

function requireTicket(ticketId: string): StoredTicket {
  const found = state().tickets.find((item) => item.ticketId === ticketId);
  if (!found) {
    throw failure(404, "not_found", "Ticket was not found");
  }
  return found;
}

function compareFiltered(left: StoredTicket, right: StoredTicket): number {
  return left.priorityRank - right.priorityRank || left.createdAt.localeCompare(right.createdAt) || left.ticketId.localeCompare(right.ticketId);
}

function compareOpen(left: StoredTicket, right: StoredTicket): number {
  return left.status.localeCompare(right.status) || compareFiltered(left, right);
}

export class DeskFailure extends Error {
  constructor(
    readonly status: number,
    readonly error: string,
    message: string,
    readonly fields?: Record<string, string>,
  ) {
    super(message);
  }
}

function failure(status: number, error: string, message: string, fields?: Record<string, string>): DeskFailure {
  return new DeskFailure(status, error, message, fields);
}
