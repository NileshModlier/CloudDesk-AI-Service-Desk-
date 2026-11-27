from contextvars import ContextVar

from langchain_core.tools import tool

from clouddesk_assistant.vocab import header

bindings: ContextVar["Bindings"] = ContextVar("clouddesk_bindings")


class Bindings:
    def __init__(self, reader, writer, audit, clock, drafter) -> None:
        self.reader = reader
        self.writer = writer
        self.audit = audit
        self.clock = clock
        self.drafter = drafter


READ_ONLY_TOOLS = ("get_ticket", "get_agent_load", "list_customer_tickets")


@tool
def get_ticket(ticket_id: str) -> dict:
    """Read one ticket, including its description and comments. This does not change the ticket."""
    return bindings.get().reader.get_ticket(ticket_id)


@tool
def get_agent_load() -> list:
    """Read how many open tickets each agent is carrying. This does not change assignments."""
    return bindings.get().reader.get_agent_load()


@tool
def list_customer_tickets(customer_id: str) -> list:
    """Read the customer's other ticket headers. Descriptions and comments are not included."""
    rows = bindings.get().reader.list_customer_tickets(customer_id)
    return [header(row) for row in rows]


TOOLS = (get_ticket, get_agent_load, list_customer_tickets)
