"""Checks shared by the smoke test and the deployment tests."""

from __future__ import annotations

import json


def require_health(body: dict, service: str) -> None:
    if body.get("status") != "ok" or body.get("service") != service:
        raise ValueError(f"{service} health was {body}")


def require_event(data: bytes, attributes: dict, expected_type: str) -> dict:
    if attributes.get("eventType") != expected_type:
        raise ValueError(f"attribute eventType was {attributes.get('eventType')}")
    try:
        body = json.loads(data.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as error:
        raise ValueError("event body is not JSON") from error
    if body.get("eventType") != expected_type:
        raise ValueError(f"body eventType was {body.get('eventType')}")
    missing = [field for field in ("ticketId", "customerId", "queue", "status") if field not in body]
    if missing:
        raise ValueError(f"event is missing {', '.join(missing)}")
    if "agentId" not in body:
        raise ValueError("event is missing agentId")
    return body
