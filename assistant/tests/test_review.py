from datetime import timedelta

import pytest

from clouddesk_assistant.audit import spanner_row
from clouddesk_assistant.errors import AssistantError

from tests.conftest import LUIS, MAYA, OWEN, TICKET


def test_a_second_resume_does_not_apply_again(service, desk):
    proposed = service.propose(TICKET, "draft_reply", LUIS)
    service.decide(proposed["proposalId"], LUIS, "approve")
    with pytest.raises(AssistantError) as caught:
        service.decide(proposed["proposalId"], LUIS, "approve")
    assert caught.value.code == "double_resume"
    assert len(desk.writes) == 1
    assert len(desk.tickets[TICKET]["comments"]) == 2


def test_an_expired_proposal_is_not_applied(service, desk, clock):
    proposed = service.propose(TICKET, "suggest_queue", LUIS, ttl=timedelta(minutes=15))
    clock.advance(timedelta(minutes=15))
    with pytest.raises(AssistantError) as caught:
        service.decide(proposed["proposalId"], LUIS, "approve")
    assert caught.value.code == "expired"
    saved = service.get(proposed["proposalId"])
    assert saved["audit"]["decision"] == "expired"
    assert saved["audit"]["status"] == "failed"
    assert saved["status"] == "failed"
    assert desk.writes == []
    with pytest.raises(AssistantError) as again:
        service.decide(proposed["proposalId"], LUIS, "approve")
    assert again.value.code == "double_resume"


def test_an_unauthorized_agent_cannot_approve(service, desk):
    proposed = service.propose(TICKET, "draft_reply", MAYA)
    with pytest.raises(AssistantError) as caught:
        service.decide(proposed["proposalId"], OWEN, "approve")
    assert caught.value.code == "unauthorized"
    assert service.get(proposed["proposalId"])["status"] == "proposed"
    assert desk.writes == []

    approved = service.decide(proposed["proposalId"], LUIS, "approve")
    assert approved["audit"]["decision"] == "approved"
    assert approved["audit"]["editorName"] == "Luis Ortega"
    assert approved["audit"]["editorId"] == LUIS
    assert approved["audit"]["decidedAt"]
    row = spanner_row(service.audit.get(proposed["proposalId"]))
    assert row["Model"] == "clouddesk-assist-1"
    assert row["Status"] == "applied"
    assert row["ActionType"] == "suggest_reply"
    assert "Luis Ortega" in row["Summary"]
    assert LUIS in row["Summary"]
    assert len(desk.writes) == 1


def test_an_edit_is_what_gets_applied(service, desk):
    proposed = service.propose(TICKET, "draft_reply", LUIS)
    edited = service.decide(
        proposed["proposalId"],
        MAYA,
        "edit",
        {"body": "We are matching invoice 10421 to the purchase order."},
    )
    assert edited["audit"]["decision"] == "edited"
    assert edited["audit"]["editorName"] == "Maya Chen"
    assert desk.tickets[TICKET]["comments"][-1]["body"] == "We are matching invoice 10421 to the purchase order."
    assert desk.tickets[TICKET]["comments"][-1]["authorType"] == "assistant"
    assert desk.tickets[TICKET]["comments"][-1]["authorId"] is None


def test_a_bad_edit_leaves_the_proposal_open(service, desk):
    proposed = service.propose(TICKET, "suggest_priority", LUIS)
    with pytest.raises(AssistantError) as caught:
        service.decide(proposed["proposalId"], LUIS, "edit", {"priority": "critical"})
    assert caught.value.code == "validation_error"
    assert service.get(proposed["proposalId"])["status"] == "proposed"
    assert desk.writes == []
    approved = service.decide(proposed["proposalId"], LUIS, "approve")
    assert approved["proposal"]["priority"] == "medium"
