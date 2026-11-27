import json
import threading
import uuid
from datetime import datetime, timedelta

from langgraph.types import Command

from clouddesk_assistant import MODEL_NAME
from clouddesk_assistant.auth import can_review
from clouddesk_assistant.desk import SystemClock, validate_edit
from clouddesk_assistant.errors import AssistantError
from clouddesk_assistant.graph import compile_graph
from clouddesk_assistant.policy import PolicyDrafter
from clouddesk_assistant.tools import READ_ONLY_TOOLS, bindings, Bindings
from clouddesk_assistant.vocab import PROPOSAL_TYPES


class AssistantService:
    def __init__(self, reader, writer, audit, clock=None, drafter=None, ttl: timedelta | None = None) -> None:
        self.reader = reader
        self.writer = writer
        self.audit = audit
        self.clock = clock or SystemClock()
        self.drafter = drafter or PolicyDrafter()
        self.ttl = ttl or timedelta(minutes=30)
        self.graph = compile_graph()
        self._lock = threading.Lock()
        self._known: set[str] = set()

    def propose(self, ticket_id: str, proposal_type: str, agent_id: str, ttl: timedelta | None = None) -> dict:
        if proposal_type not in PROPOSAL_TYPES:
            raise AssistantError(400, "validation_error", "proposalType must be draft_reply, suggest_queue, or suggest_priority")
        ticket = self.reader.get_ticket(ticket_id)
        agent = self._agent(agent_id)
        if not can_review(agent, ticket):
            raise AssistantError(403, "unauthorized", "You cannot request a proposal for this ticket")
        proposal_id = str(uuid.uuid4())
        ttl_seconds = int((ttl or self.ttl).total_seconds())
        if ttl_seconds < 0:
            raise AssistantError(400, "validation_error", "A proposal expiry cannot be negative")
        self._invoke(
            {
                "proposal_id": proposal_id,
                "ticket_id": ticket_id,
                "proposal_type": proposal_type,
                "requester_id": agent_id,
                "ttl_seconds": ttl_seconds,
            },
            proposal_id,
        )
        self._known.add(proposal_id)
        return self.get(proposal_id)

    def decide(self, proposal_id: str, agent_id: str, decision: str, edit: dict | None = None) -> dict:
        if decision not in ("approve", "reject", "edit"):
            raise AssistantError(400, "validation_error", "decision must be approve, reject, or edit")
        snapshot = self._snapshot(proposal_id)
        if not snapshot.next:
            raise AssistantError(409, "double_resume", "This proposal was already reviewed")
        ticket = self.reader.get_ticket(snapshot.values["ticket_id"])
        agent = self._agent(agent_id)
        if not can_review(agent, ticket):
            raise AssistantError(403, "unauthorized", "You cannot review this proposal")
        if self._expired(snapshot.values.get("expires_at")):
            self._invoke(Command(resume={"decision": "expire", "editorId": agent["agentId"], "editorName": agent["displayName"]}), proposal_id)
            view = self.get(proposal_id)
            raise AssistantError(410, "expired", "This proposal has expired")
        payload = {"decision": decision, "editorId": agent["agentId"], "editorName": agent["displayName"]}
        if decision == "edit":
            payload["decision"] = "edit"
            payload["proposal"] = validate_edit(snapshot.values["proposal_type"], edit or {})
        elif decision == "approve":
            payload["proposal"] = snapshot.values["proposal"]
        self._invoke(Command(resume=payload), proposal_id)
        return self.get(proposal_id)

    def get(self, proposal_id: str) -> dict:
        snapshot = self._snapshot(proposal_id)
        return self._view(proposal_id, snapshot)

    def list_for(self, agent_id: str, status: str | None = "proposed") -> list[dict]:
        agent = self._agent(agent_id)
        rows = []
        for proposal_id in sorted(self._known):
            view = self.get(proposal_id)
            if status and view["status"] != status:
                continue
            ticket = self.reader.get_ticket(view["ticketId"])
            if can_review(agent, ticket):
                rows.append(view)
        return rows

    def _agent(self, agent_id: str) -> dict:
        agent = self.reader.get_agent(agent_id)
        if agent is None:
            raise AssistantError(404, "not_found", "Agent was not found")
        return agent

    def _expired(self, expires_at: str | None) -> bool:
        if not expires_at:
            return False
        deadline = datetime.fromisoformat(expires_at)
        return self.clock.now() >= deadline

    def _snapshot(self, proposal_id: str):
        if proposal_id not in self._known:
            raise AssistantError(404, "not_found", "Proposal was not found")
        return self.graph.get_state({"configurable": {"thread_id": proposal_id}})

    def _invoke(self, value, proposal_id: str):
        token = bindings.set(Bindings(self.reader, self.writer, self.audit, self.clock, self.drafter))
        try:
            with self._lock:
                return self.graph.invoke(value, {"configurable": {"thread_id": proposal_id}})
        finally:
            bindings.reset(token)

    def _view(self, proposal_id: str, snapshot) -> dict:
        values = snapshot.values
        entry = self.audit.get(proposal_id)
        pending = bool(snapshot.next)
        status = "proposed" if pending else (entry.status if entry else "failed")
        proposal = values.get("applied_proposal") or values.get("proposal")
        return {
            "proposalId": proposal_id,
            "ticketId": values.get("ticket_id"),
            "status": status,
            "proposalType": values.get("proposal_type"),
            "proposal": proposal,
            "expiresAt": values.get("expires_at"),
            "model": MODEL_NAME,
            "tools": list(READ_ONLY_TOOLS),
            "toolTrace": list(values.get("tool_trace") or []),
            "audit": entry.as_dict() if entry else None,
        }


def untrusted_text(snapshot_values: dict) -> str:
    return json.dumps(snapshot_values, default=str)
