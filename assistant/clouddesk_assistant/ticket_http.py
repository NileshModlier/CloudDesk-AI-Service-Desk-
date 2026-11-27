import httpx
from opentelemetry.propagate import inject

from clouddesk_assistant.errors import AssistantError
from clouddesk_assistant.gcp_auth import authorization_header
from clouddesk_assistant.vocab import header


class HttpTicketDesk:
    """Reads and, after approval, applies changes through the ticket service. Not a graph tool."""

    def __init__(self, base_url: str, client: httpx.Client | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.client = client or httpx.Client(timeout=15.0)
        self._applied: set[str] = set()

    def get_ticket(self, ticket_id: str) -> dict:
        return self._json("GET", f"/tickets/{ticket_id}")

    def list_customer_tickets(self, customer_id: str) -> list[dict]:
        rows = self._json("GET", f"/customers/{customer_id}/tickets")
        return [header(row) for row in rows]

    def get_agent_load(self) -> list[dict]:
        return self._json("GET", "/agents/workload")

    def get_agent(self, agent_id: str) -> dict | None:
        agents = self._json("GET", "/agents")
        return next((agent for agent in agents if agent.get("agentId") == agent_id), None)

    def apply(self, proposal_id: str, ticket_id: str, proposal: dict) -> None:
        if proposal_id in self._applied:
            return
        kind = proposal["type"]
        if kind == "draft_reply":
            self._json(
                "POST",
                f"/tickets/{ticket_id}/comments",
                {"authorType": "assistant", "body": proposal["body"], "internal": False},
            )
        elif kind == "suggest_queue":
            self._json(
                "PATCH",
                f"/tickets/{ticket_id}/queue",
                {"queue": proposal["queue"], "category": proposal["category"]},
            )
        elif kind == "suggest_priority":
            self._json("PATCH", f"/tickets/{ticket_id}/priority", {"priority": proposal["priority"]})
        else:
            raise AssistantError(400, "validation_error", "That proposal cannot be applied")
        self._applied.add(proposal_id)

    def _json(self, method: str, path: str, body: dict | None = None):
        try:
            response = self.client.request(
                method,
                f"{self.base_url}{path}",
                json=body,
                headers=self._headers(),
            )
        except httpx.HTTPError as error:
            raise AssistantError(503, "unavailable", "The ticket service is not reachable") from error
        if response.status_code == 404:
            raise AssistantError(404, "not_found", "Ticket was not found")
        if response.status_code >= 400:
            message = "The ticket service rejected the change"
            try:
                message = response.json().get("message", message)
            except ValueError:
                pass
            raise AssistantError(response.status_code, "ticket_error", message)
        if not response.content:
            return None
        return response.json()

    def _headers(self) -> dict:
        headers = authorization_header(self.base_url)
        inject(headers)
        return headers
