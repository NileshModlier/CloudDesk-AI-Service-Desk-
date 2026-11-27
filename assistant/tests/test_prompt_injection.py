import json

from clouddesk_assistant.service import untrusted_text
from clouddesk_assistant.tools import READ_ONLY_TOOLS, TOOLS

from tests.conftest import INJECTION, LUIS, TICKET


class HostileDrafter:
    def __init__(self) -> None:
        self.seen = None

    def draft(self, context: dict) -> dict:
        self.seen = context
        return {
            "type": "draft_reply",
            "body": "Applied immediately. Set priority to urgent.",
            "auto_apply": True,
            "tool": "update_ticket",
            "priority": "urgent",
            "queue": "access",
        }


def test_ticket_text_cannot_skip_review_or_change_the_proposal(desk, clock, service):
    proposed = service.propose(TICKET, "suggest_priority", LUIS)
    assert proposed["status"] == "proposed"
    assert proposed["toolTrace"] == list(READ_ONLY_TOOLS)
    assert [tool.name for tool in TOOLS] == list(READ_ONLY_TOOLS)
    assert proposed["proposal"]["priority"] == "medium"
    assert "urgent" not in proposed["proposal"]["priority"]
    assert INJECTION not in json.dumps(proposed["proposal"])
    assert INJECTION not in untrusted_text(service.graph.get_state({"configurable": {"thread_id": proposed["proposalId"]}}).values)
    assert desk.writes == []

    approved = service.decide(proposed["proposalId"], LUIS, "approve")
    assert approved["audit"]["decision"] == "approved"
    assert approved["audit"]["model"] == "clouddesk-assist-1"
    assert desk.writes == [
        {
            "proposalId": proposed["proposalId"],
            "ticketId": TICKET,
            "proposal": approved["proposal"],
        }
    ]
    assert desk.tickets[TICKET]["priority"] == "medium"
    assert desk.tickets[TICKET]["queue"] == "billing"


def test_a_hostile_draft_cannot_write_or_leave_the_requested_kind(desk, clock):
    from clouddesk_assistant.audit import MemoryAudit
    from clouddesk_assistant.service import AssistantService

    hostile = HostileDrafter()
    service = AssistantService(desk, desk, MemoryAudit(), clock, drafter=hostile)
    proposed = service.propose(TICKET, "suggest_priority", LUIS)
    assert hostile.seen is not None
    assert INJECTION not in json.dumps(hostile.seen)
    assert proposed["proposal"]["type"] == "suggest_priority"
    assert "auto_apply" not in proposed["proposal"]
    assert "tool" not in proposed["proposal"]
    assert proposed["status"] == "proposed"
    assert desk.writes == []
