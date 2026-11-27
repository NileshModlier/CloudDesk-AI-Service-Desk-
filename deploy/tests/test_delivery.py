import base64
import json

import pytest

from checks import require_event, require_health
from event_delivery import messages_from_pull


def test_health_bodies_name_the_service():
    require_health({"status": "ok", "service": "ticket"}, "ticket")
    require_health({"status": "ok", "service": "assistant"}, "assistant")
    require_health({"status": "ok", "service": "portal"}, "portal")
    with pytest.raises(ValueError):
        require_health({"status": "ok", "service": "ticket"}, "portal")


def test_a_created_event_must_match_the_attribute_and_body():
    payload = {
        "eventType": "ticket.created",
        "ticketId": "66666666-6666-4666-8666-666666666666",
        "customerId": "11111111-1111-4111-8111-111111111111",
        "queue": "general",
        "status": "new",
        "agentId": None,
    }
    raw = json.dumps(payload).encode("utf-8")
    body = require_event(raw, {"eventType": "ticket.created"}, "ticket.created")
    assert body["ticketId"] == payload["ticketId"]
    assert body["agentId"] is None
    with pytest.raises(ValueError):
        require_event(raw, {"eventType": "ticket.updated"}, "ticket.created")


def test_pull_payloads_decode_the_pubsub_message():
    data = base64.b64encode(b'{"eventType":"ticket.created"}').decode("ascii")
    decoded = messages_from_pull(
        [{"message": {"data": data, "attributes": {"eventType": "ticket.created"}}}]
    )
    assert decoded == [(b'{"eventType":"ticket.created"}', {"eventType": "ticket.created"})]
