import { NextRequest, NextResponse } from "next/server";
import { cloudRunHeaders } from "@/server/cloudRunAuth";
import { mergeTrace, withTrace } from "@/server/trace";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

type RouteContext = { params: Promise<{ path: string[] }> };

async function dispatch(request: NextRequest, context: RouteContext): Promise<NextResponse> {
  const { path } = await context.params;
  const base = process.env.ASSISTANT_API_URL;
  if (!base) {
    return NextResponse.json(
      { error: "unavailable", message: "Proposal review is unavailable." },
      { status: 503, headers: { "cache-control": "no-store" } },
    );
  }
  const target = new URL(`/api/${path.join("/")}${request.nextUrl.search}`, base);
  const body = request.method !== "GET" && request.method !== "HEAD" ? await request.text() : undefined;
  return withTrace("portal.assistant", request.headers, async (traceHeaders) => {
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
        headers: {
          "content-type": response.headers.get("content-type") ?? "application/json",
          "cache-control": "no-store",
        },
      });
    } catch {
      return NextResponse.json(
        { error: "unavailable", message: "Proposal review is unavailable." },
        { status: 503, headers: { "cache-control": "no-store" } },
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
