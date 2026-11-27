export const QUEUES = ["general", "technical", "billing", "account", "access"] as const;
export const STATUSES = [
  "new",
  "open",
  "pending",
  "in_progress",
  "waiting_on_customer",
  "resolved",
  "closed",
] as const;
export const PRIORITIES = ["urgent", "high", "medium", "low"] as const;
export const CATEGORIES: Record<string, readonly string[]> = {
  billing: ["invoice", "payment", "subscription", "refund"],
  technical: ["outage", "api", "performance", "bug"],
  account: ["user_admin", "profile", "company_settings"],
  access: ["sso", "password", "mfa", "permissions"],
  general: ["question", "feedback", "other"],
};
export const ASSIGNED_STATUSES = ["pending", "in_progress", "waiting_on_customer", "resolved", "closed"];
export const PORTAL_PASSWORD = "desk";

export type QueueName = (typeof QUEUES)[number];
export type StatusName = (typeof STATUSES)[number];
export type PriorityName = (typeof PRIORITIES)[number];

export type Agent = {
  agentId: string;
  displayName: string;
  email: string;
  role: string;
  team: string;
  status: string;
  maxConcurrent: number;
};

export type QueueTicket = {
  customerId: string;
  ticketId: string;
  subject: string;
  agentId: string | null;
  channel: string;
  category: string;
  priority: string;
  priorityRank: number;
  queue: string;
  status: string;
  createdAt: string;
};

export type QueuePage = {
  queue: string;
  status: string | null;
  limit: number;
  tickets: QueueTicket[];
};

export type Comment = {
  commentId: string;
  authorType: string;
  authorId: string | null;
  body: string;
  internal: boolean;
  createdAt: string;
};

export type Ticket = QueueTicket & {
  description: string;
  updatedAt: string;
  resolvedAt: string | null;
  closedAt: string | null;
  comments: Comment[];
};

export type Session = {
  agentId: string;
  displayName: string;
  email: string;
  role: string;
  team: string;
  portalRole: "agent" | "lead";
};

export type ApiFailure = {
  error: string;
  message: string;
  fields?: Record<string, string>;
};

export type DeskProposal = {
  type: "draft_reply" | "suggest_queue" | "suggest_priority";
  body?: string;
  queue?: string;
  category?: string;
  priority?: string;
  reason?: string;
};

export type ProposalAudit = {
  model: string;
  decision: string;
  editorId: string | null;
  editorName: string | null;
  proposedAt: string;
  decidedAt: string | null;
  summary: string;
};

export type ProposalView = {
  proposalId: string;
  ticketId: string;
  status: string;
  proposalType: string;
  proposal: DeskProposal;
  expiresAt: string;
  model: string;
  audit: ProposalAudit | null;
};
