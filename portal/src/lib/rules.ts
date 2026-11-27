import { ASSIGNED_STATUSES, QUEUES, type Agent, type Session, type Ticket } from "./types";

export function portalRole(role: string): Session["portalRole"] {
  return role === "senior" || role === "supervisor" ? "lead" : "agent";
}

export function roleLabel(portalRole: Session["portalRole"]): string {
  return portalRole === "lead" ? "Lead" : "Agent";
}

export function queueChoices(viewer: Session): readonly string[] {
  if (viewer.portalRole === "lead") {
    return QUEUES;
  }
  return QUEUES.includes(viewer.team as (typeof QUEUES)[number]) ? [viewer.team] : ["general"];
}

export function defaultQueue(viewer: Session): string {
  const choices = queueChoices(viewer);
  return choices.includes(viewer.team) ? viewer.team : choices[0];
}

export function canTake(viewer: Session, ticket: { agentId: string | null; queue: string }): boolean {
  if (ticket.agentId) {
    return false;
  }
  if (viewer.role === "supervisor") {
    return true;
  }
  return viewer.team === ticket.queue;
}

export function assignableAgents(viewer: Session, ticket: { queue: string }, agents: Agent[]): Agent[] {
  if (viewer.portalRole !== "lead") {
    return [];
  }
  if (viewer.role === "supervisor") {
    return agents;
  }
  if (viewer.team !== ticket.queue) {
    return [];
  }
  return agents.filter((agent) => agent.team === ticket.queue);
}

export function canComment(viewer: Session, ticket: { agentId: string | null }): boolean {
  return ticket.agentId === viewer.agentId;
}

export function canReview(viewer: Session, ticket: { agentId: string | null; queue: string }): boolean {
  if (viewer.role === "supervisor") {
    return true;
  }
  if (viewer.role === "senior") {
    return viewer.team === ticket.queue;
  }
  return ticket.agentId === viewer.agentId;
}

export function statusChoices(ticket: { status: string; agentId: string | null }): string[] {
  return ["new", "open", "pending", "in_progress", "waiting_on_customer", "resolved", "closed"].filter((status) => {
    if (status === "new") {
      return ticket.agentId === null;
    }
    if (ASSIGNED_STATUSES.includes(status)) {
      return ticket.agentId !== null;
    }
    return true;
  });
}

export function authorLabel(comment: { authorType: string; authorId: string | null }, agents: Agent[]): string {
  if (comment.authorType === "customer") {
    return "Customer";
  }
  if (comment.authorType === "system") {
    return "System";
  }
  if (comment.authorType === "agent") {
    return agents.find((agent) => agent.agentId === comment.authorId)?.displayName ?? "Agent";
  }
  return "Desk record";
}

export function toSession(agent: Agent): Session {
  return {
    agentId: agent.agentId,
    displayName: agent.displayName,
    email: agent.email,
    role: agent.role,
    team: agent.team,
    portalRole: portalRole(agent.role),
  };
}

export function formatToken(value: string): string {
  return value
    .split("_")
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

export function formatWhen(value: string | null): string {
  if (!value) {
    return "—";
  }
  return new Intl.DateTimeFormat("en", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(new Date(value));
}

export type { Ticket };
