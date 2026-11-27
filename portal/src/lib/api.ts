import type { Agent, ApiFailure, Comment, QueuePage, Ticket } from "./types";

export class ApiError extends Error {
  readonly status: number;
  readonly fields: Record<string, string>;

  constructor(status: number, body: ApiFailure) {
    super(body.message || "The desk could not complete the request");
    this.status = status;
    this.fields = body.fields ?? {};
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/ticket-api${path}`, {
    ...init,
    headers: {
      "content-type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  if (!response.ok) {
    let body: ApiFailure = { error: "internal_error", message: "The desk could not complete the request" };
    try {
      body = (await response.json()) as ApiFailure;
    } catch {
      body = { error: "internal_error", message: response.statusText || body.message };
    }
    throw new ApiError(response.status, body);
  }
  return (await response.json()) as T;
}

export function fetchAgents(): Promise<Agent[]> {
  return request("/agents");
}

export function fetchQueue(queue: string, status: string): Promise<QueuePage> {
  const query = new URLSearchParams({ limit: "100" });
  if (status) {
    query.set("status", status);
  }
  return request(`/queues/${encodeURIComponent(queue)}?${query.toString()}`);
}

export function fetchTicket(ticketId: string): Promise<Ticket> {
  return request(`/tickets/${encodeURIComponent(ticketId)}`);
}

export function updateStatus(ticketId: string, status: string): Promise<Ticket> {
  return request(`/tickets/${encodeURIComponent(ticketId)}/status`, {
    method: "PATCH",
    body: JSON.stringify({ status }),
  });
}

export function assignAgent(ticketId: string, agentId: string): Promise<Ticket> {
  return request(`/tickets/${encodeURIComponent(ticketId)}/assignee`, {
    method: "PATCH",
    body: JSON.stringify({ agentId }),
  });
}

export function addComment(ticketId: string, authorId: string, body: string, internal: boolean): Promise<Comment> {
  return request(`/tickets/${encodeURIComponent(ticketId)}/comments`, {
    method: "POST",
    body: JSON.stringify({ authorType: "agent", authorId, body, internal }),
  });
}
