from datetime import datetime, timedelta, timezone

from clouddesk_assistant.errors import AssistantError
from clouddesk_assistant.vocab import CATEGORIES, OPEN_LOAD, PRIORITIES, QUEUES, header


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(timezone.utc)


class ManualClock:
    def __init__(self, moment: datetime) -> None:
        self.moment = moment

    def now(self) -> datetime:
        return self.moment

    def advance(self, delta: timedelta) -> None:
        self.moment = self.moment + delta


class MemoryDesk:
    """Ticket stand-in for tests and for running without the Java service."""

    def __init__(self, agents: list[dict], tickets: list[dict]) -> None:
        self.agents = {agent["agentId"]: dict(agent) for agent in agents}
        self.tickets = {ticket["ticketId"]: _copy_ticket(ticket) for ticket in tickets}
        self.writes: list[dict] = []
        self._applied: set[str] = set()

    def get_ticket(self, ticket_id: str) -> dict:
        ticket = self.tickets.get(ticket_id)
        if ticket is None:
            raise AssistantError(404, "not_found", "Ticket was not found")
        return _copy_ticket(ticket)

    def list_customer_tickets(self, customer_id: str) -> list[dict]:
        rows = [header(ticket) for ticket in self.tickets.values() if ticket["customerId"] == customer_id]
        return sorted(rows, key=lambda row: (row.get("createdAt") or "", row["ticketId"]), reverse=True)

    def get_agent_load(self) -> list[dict]:
        counts: dict[str, int] = {}
        for ticket in self.tickets.values():
            if ticket.get("agentId") and ticket.get("status") in OPEN_LOAD:
                counts[ticket["agentId"]] = counts.get(ticket["agentId"], 0) + 1
        load = []
        for agent in self.agents.values():
            row = dict(agent)
            row["openCount"] = counts.get(agent["agentId"], 0)
            load.append(row)
        return sorted(load, key=lambda row: row["displayName"])

    def get_agent(self, agent_id: str) -> dict | None:
        agent = self.agents.get(agent_id)
        return dict(agent) if agent else None

    def apply(self, proposal_id: str, ticket_id: str, proposal: dict) -> None:
        if proposal_id in self._applied:
            return
        ticket = self.tickets.get(ticket_id)
        if ticket is None:
            raise AssistantError(404, "not_found", "Ticket was not found")
        kind = proposal["type"]
        if kind == "draft_reply":
            ticket["comments"].append(
                {
                    "commentId": proposal_id,
                    "authorType": "assistant",
                    "authorId": None,
                    "body": proposal["body"],
                    "internal": False,
                }
            )
        elif kind == "suggest_queue":
            ticket["queue"] = proposal["queue"]
            ticket["category"] = proposal["category"]
        elif kind == "suggest_priority":
            ticket["priority"] = proposal["priority"]
        else:
            raise AssistantError(400, "validation_error", "That proposal cannot be applied")
        self._applied.add(proposal_id)
        self.writes.append({"proposalId": proposal_id, "ticketId": ticket_id, "proposal": dict(proposal)})


def _copy_ticket(ticket: dict) -> dict:
    copied = dict(ticket)
    copied["comments"] = [dict(comment) for comment in ticket.get("comments", [])]
    return copied


def validate_edit(proposal_type: str, incoming: dict) -> dict:
    if proposal_type == "draft_reply":
        body = incoming.get("body")
        if not isinstance(body, str) or not body.strip() or len(body.strip()) > 20000:
            raise AssistantError(400, "validation_error", "A reply needs a body of at most 20000 characters")
        return {"type": "draft_reply", "body": body.strip(), "reason": "Edited before it was applied."}
    if proposal_type == "suggest_queue":
        queue = incoming.get("queue")
        category = incoming.get("category")
        if queue not in QUEUES or category not in CATEGORIES.get(queue, ()):
            raise AssistantError(400, "validation_error", "Queue and category do not match")
        return {
            "type": "suggest_queue",
            "queue": queue,
            "category": category,
            "reason": "Edited before it was applied.",
        }
    priority = incoming.get("priority")
    if priority not in PRIORITIES:
        raise AssistantError(400, "validation_error", "Priority is not one of urgent, high, medium, low")
    return {"type": "suggest_priority", "priority": priority, "reason": "Edited before it was applied."}
