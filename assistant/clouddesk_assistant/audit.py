from dataclasses import dataclass

from clouddesk_assistant import MODEL_NAME
from clouddesk_assistant.vocab import ACTION_TYPE_COLUMN

DECISION_STATUS = {
    "proposed": "proposed",
    "approved": "applied",
    "edited": "applied",
    "rejected": "rejected",
    "expired": "failed",
    "failed": "failed",
}

CONFIDENCE = {
    "draft_reply": 0.74,
    "suggest_queue": 0.86,
    "suggest_priority": 0.81,
}


@dataclass
class AuditEntry:
    proposal_id: str
    ticket_id: str
    customer_id: str
    proposal_type: str
    model: str
    decision: str
    status: str
    editor_id: str | None
    editor_name: str | None
    summary: str
    proposed_at: str
    decided_at: str | None
    confidence: float

    def as_dict(self) -> dict:
        return {
            "model": self.model,
            "decision": self.decision,
            "editorId": self.editor_id,
            "editorName": self.editor_name,
            "proposedAt": self.proposed_at,
            "decidedAt": self.decided_at,
            "summary": self.summary,
            "actionType": ACTION_TYPE_COLUMN[self.proposal_type],
            "status": self.status,
        }


def summary_line(proposal_type: str, decision: str, editor_name: str | None, editor_id: str | None) -> str:
    if decision == "proposed":
        return f"{proposal_type} proposed"
    if decision == "expired":
        return f"{proposal_type} expired"
    who = editor_name or "reviewer"
    suffix = f" ({editor_id})" if editor_id else ""
    verb = {
        "approved": "approved",
        "edited": "edited",
        "rejected": "rejected",
        "failed": "failed",
    }.get(decision, decision)
    return f"{proposal_type} {verb} by {who}{suffix}"


def spanner_row(entry: AuditEntry) -> dict:
    return {
        "CustomerId": entry.customer_id,
        "TicketId": entry.ticket_id,
        "ActionId": entry.proposal_id,
        "ActionType": ACTION_TYPE_COLUMN[entry.proposal_type],
        "Model": entry.model or MODEL_NAME,
        "Status": entry.status,
        "Confidence": entry.confidence,
        "Summary": entry.summary,
    }


class MemoryAudit:
    def __init__(self) -> None:
        self.entries: dict[str, AuditEntry] = {}

    def propose(self, entry: AuditEntry) -> None:
        self.entries[entry.proposal_id] = entry

    def decide(self, entry: AuditEntry) -> None:
        self.entries[entry.proposal_id] = entry

    def get(self, proposal_id: str) -> AuditEntry | None:
        return self.entries.get(proposal_id)
