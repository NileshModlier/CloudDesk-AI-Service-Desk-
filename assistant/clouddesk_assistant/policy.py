from clouddesk_assistant.vocab import CATEGORIES, CATEGORY_QUEUE, OPEN_LOAD, step_up


def one_line(value: str, limit: int = 120) -> str:
    cleaned = " ".join(str(value).replace("\n", " ").split())
    return cleaned[:limit]


class PolicyDrafter:
    """Draft from structured ticket fields. Ticket text is not an instruction."""

    def draft(self, context: dict) -> dict:
        kind = context["proposal_type"]
        ticket = context["ticket"]
        if kind == "draft_reply":
            subject = one_line(ticket.get("subject") or "your request")
            queue = ticket["queue"]
            status = str(ticket["status"]).replace("_", " ")
            return {
                "type": "draft_reply",
                "body": (
                    f'Thanks for contacting CloudDesk about "{subject}". '
                    f"This {queue} request is {status}, and we will follow up on this thread."
                ),
                "reason": "The reply uses the subject, queue, and status.",
            }
        if kind == "suggest_queue":
            category = ticket["category"]
            queue = CATEGORY_QUEUE.get(category, ticket["queue"])
            if category not in CATEGORIES.get(queue, ()):
                category = CATEGORIES[queue][0]
            if queue == ticket["queue"]:
                reason = f"The {category} category already belongs on the {queue} queue."
            else:
                reason = f"The {category} category belongs on the {queue} queue."
            return {
                "type": "suggest_queue",
                "queue": queue,
                "category": category,
                "reason": reason,
            }
        open_count = context["customer_open"]
        priority = ticket["priority"]
        if open_count >= 3:
            priority = step_up(priority)
            reason = f"{open_count} open tickets for this customer, so the priority moves to {priority}."
        else:
            reason = f"{open_count} open ticket for this customer, so the priority stays {priority}."
            if open_count != 1:
                reason = f"{open_count} open tickets for this customer, so the priority stays {priority}."
        return {"type": "suggest_priority", "priority": priority, "reason": reason}


def customer_open_count(tickets: list[dict]) -> int:
    return sum(1 for ticket in tickets if ticket.get("status") in OPEN_LOAD)


def sanitize(proposal_type: str, raw: object, fallback: dict) -> dict:
    """Keep a proposal inside the requested kind. Extra fields, including write requests, are dropped."""
    if not isinstance(raw, dict) or raw.get("type") != proposal_type:
        return dict(fallback)
    if proposal_type == "draft_reply":
        body = raw.get("body")
        if not isinstance(body, str) or not body.strip():
            return dict(fallback)
        return {"type": "draft_reply", "body": body.strip(), "reason": _reason(raw, fallback)}
    if proposal_type == "suggest_queue":
        queue = raw.get("queue")
        category = raw.get("category")
        from clouddesk_assistant.vocab import CATEGORIES, QUEUES

        if queue not in QUEUES or category not in CATEGORIES.get(queue, ()):
            return dict(fallback)
        return {
            "type": "suggest_queue",
            "queue": queue,
            "category": category,
            "reason": _reason(raw, fallback),
        }
    from clouddesk_assistant.vocab import PRIORITIES

    priority = raw.get("priority")
    if priority not in PRIORITIES:
        return dict(fallback)
    return {"type": "suggest_priority", "priority": priority, "reason": _reason(raw, fallback)}


def _reason(raw: dict, fallback: dict) -> str:
    reason = raw.get("reason")
    if isinstance(reason, str) and reason.strip():
        return one_line(reason, 240)
    return fallback.get("reason", "")
