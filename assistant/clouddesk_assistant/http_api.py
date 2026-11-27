import os

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from clouddesk_assistant.audit import MemoryAudit
from clouddesk_assistant.desk import SystemClock
from clouddesk_assistant.errors import AssistantError
from clouddesk_assistant.service import AssistantService
from clouddesk_assistant.ticket_http import HttpTicketDesk
from clouddesk_assistant.tracing import setup_tracing


def create_app(service: AssistantService | None = None) -> FastAPI:
    app = FastAPI()
    app.state.service = service or service_from_env()

    @app.exception_handler(AssistantError)
    def handle_error(_request, error: AssistantError):
        return JSONResponse(status_code=error.status, content={"error": error.code, "message": error.message})

    @app.get("/health")
    def health():
        return {"status": "ok", "service": "assistant"}

    @app.post("/api/proposals")
    def propose(body: dict):
        return app.state.service.propose(
            str(body.get("ticketId") or ""),
            str(body.get("proposalType") or ""),
            str(body.get("agentId") or ""),
        )

    @app.get("/api/proposals")
    def listing(agentId: str, status: str = "proposed"):
        return app.state.service.list_for(agentId, status or None)

    @app.get("/api/proposals/{proposal_id}")
    def one(proposal_id: str):
        return app.state.service.get(proposal_id)

    @app.post("/api/proposals/{proposal_id}/decision")
    def decision(proposal_id: str, body: dict):
        edit = {key: body.get(key) for key in ("body", "queue", "category", "priority") if key in body}
        return app.state.service.decide(proposal_id, str(body.get("agentId") or ""), str(body.get("decision") or ""), edit)

    setup_tracing(app)
    return app


def service_from_env() -> AssistantService:
    base = os.environ.get("TICKET_API_URL", "http://127.0.0.1:8080/api")
    desk = HttpTicketDesk(base)
    audit = MemoryAudit()
    if os.environ.get("ASSISTANT_AUDIT") == "spanner":
        from clouddesk_assistant.spanner_audit import SpannerAudit, open_database

        audit = SpannerAudit(audit, open_database())
    return AssistantService(desk, desk, audit, SystemClock())
