import { NextRequest, NextResponse } from "next/server";
import { cloudRunHeaders } from "@/server/cloudRunAuth";
import { mergeTrace, withTrace } from "@/server/trace";
import {
  DeskFailure,
  addComment,
  agentWorkload,
  getTicket,
  listAgents,
  listCustomerTickets,
  listQueue,
  patchAssignee,
  patchPriority,
  patchQueue,
  patchStatus,
} from "@/server/desk";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

type RouteContext = { params: Promise<{ path: string[] }> };

async function dispatch(request: NextRequest, context: RouteContext): Promise<NextResponse> {
  const { path } = await context.params;
  if (process.env.TICKET_API_URL) {
    return proxy(request, path);
  }
  try {
    return NextResponse.json(await fixture(request, path), { headers: { "cache-control": "no-store" } });
  } catch (error) {
    if (error instanceof DeskFailure) {
      return NextResponse.json(
        { error: error.error, message: error.message, fields: error.fields },
        { status: error.status, headers: { "cache-control": "no-store" } },
      );
    }
    if (error instanceof SyntaxError) {
      return NextResponse.json(
        { error: "validation_error", message: "Request body is invalid" },
        { status: 400 },
      );
    }
    throw error;
  }
}

async function fixture(request: NextRequest, path: string[]): Promise<unknown> {
  const [root, id, action] = path;
  if (request.method === "GET" && root === "agents" && path.length === 1) {
    return listAgents();
  }
  if (request.method === "GET" && root === "agents" && id === "workload") {
    return agentWorkload();
  }
  if (request.method === "GET" && root === "customers" && action === "tickets") {
    return listCustomerTickets(id);
  }
  if (request.method === "GET" && root === "queues" && path.length === 2) {
    const status = request.nextUrl.searchParams.get("status");
    const limit = Number(request.nextUrl.searchParams.get("limit") ?? "50");
    return listQueue(id, status, Number.isFinite(limit) ? limit : 50);
  }
  if (request.method === "GET" && root === "tickets" && path.length === 2) {
    return getTicket(id);
  }
  const body = request.method === "GET" ? {} : ((await request.json()) as Record<string, unknown>);
  if (request.method === "PATCH" && root === "tickets" && action === "status") {
    return patchStatus(id, String(body.status ?? ""));
  }
  if (request.method === "PATCH" && root === "tickets" && action === "assignee") {
    return patchAssignee(id, String(body.agentId ?? ""));
  }
  if (request.method === "PATCH" && root === "tickets" && action === "queue") {
    return patchQueue(id, String(body.queue ?? ""), String(body.category ?? ""));
  }
  if (request.method === "PATCH" && root === "tickets" && action === "priority") {
    return patchPriority(id, String(body.priority ?? ""));
  }
  if (request.method === "POST" && root === "tickets" && action === "comments") {
    return addComment(
      id,
      String(body.authorType ?? "agent"),
      String(body.authorId ?? ""),
      String(body.body ?? ""),
      Boolean(body.internal),
    );
  }
  return Promise.reject(new DeskFailure(404, "not_found", "That desk route was not found"));
}

async function proxy(request: NextRequest, path: string[]): Promise<NextResponse> {
  const target = new URL(`/api/${path.join("/")}${request.nextUrl.search}`, process.env.TICKET_API_URL);
  const body = request.method !== "GET" && request.method !== "HEAD" ? await request.text() : undefined;
  return withTrace("portal.ticket", request.headers, async (traceHeaders) => {
    const init: RequestInit = {
      method: request.method,
      headers: mergeTrace(await cloudRunHeaders(target.origin), traceHeaders),
    };
    if (body !== undefined) {
      init.body = body;
    }
    try {
      const response = await fetch(target, init);
      const text = await response.text();
      return new NextResponse(text, {
        status: response.status,
        headers: { "content-type": response.headers.get("content-type") ?? "application/json", "cache-control": "no-store" },
      });
    } catch {
      return NextResponse.json(
        { error: "unavailable", message: "The ticket service is not reachable" },
        { status: 503 },
      );
    }
  });
}

export function GET(request: NextRequest, context: RouteContext) {
  return dispatch(request, context);
}

export function POST(request: NextRequest, context: RouteContext) {
  return dispatch(request, context);
}

export function PATCH(request: NextRequest, context: RouteContext) {
  return dispatch(request, context);
}
