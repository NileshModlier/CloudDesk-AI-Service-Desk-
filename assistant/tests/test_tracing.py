import httpx
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from clouddesk_assistant.ticket_http import HttpTicketDesk
from tests.conftest import MAYA, agents, billing_ticket
from clouddesk_assistant.audit import MemoryAudit
from clouddesk_assistant.desk import ManualClock, MemoryDesk
from clouddesk_assistant.service import AssistantService
from datetime import datetime, timezone


def test_a_proposal_records_one_trace_across_gather_and_tools():
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    trace.set_tracer_provider(provider)
    clock = ManualClock(datetime(2026, 11, 26, 12, 0, tzinfo=timezone.utc))
    desk = MemoryDesk(agents(), [billing_ticket()])
    service = AssistantService(desk, desk, MemoryAudit(), clock)
    service.propose(billing_ticket()["ticketId"], "draft_reply", MAYA)
    spans = exporter.get_finished_spans()
    by_name = {span.name: span for span in spans}
    assert set(by_name) >= {
        "assistant.gather",
        "assistant.draft",
        "assistant.review",
        "tool.get_ticket",
        "tool.get_agent_load",
        "tool.list_customer_tickets",
    }
    gather = by_name["assistant.gather"].context
    assert by_name["tool.get_ticket"].parent.span_id == gather.span_id
    assert by_name["assistant.draft"].parent is None or by_name["assistant.draft"].parent.span_id != gather.span_id


def test_ticket_calls_forward_the_traceparent():
    if type(trace.get_tracer_provider()).__name__ == "ProxyTracerProvider":
        provider = TracerProvider()
        provider.add_span_processor(SimpleSpanProcessor(InMemorySpanExporter()))
        trace.set_tracer_provider(provider)
    seen: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["traceparent"] = request.headers.get("traceparent", "")
        return httpx.Response(
            200,
            json={
                "ticketId": "66666666-6666-4666-8666-666666666666",
                "customerId": "11111111-1111-4111-8111-111111111111",
                "subject": "Invoice",
                "status": "open",
                "priority": "medium",
                "queue": "billing",
                "category": "invoice",
                "agentId": None,
                "createdAt": "2026-11-20T15:04:00+00:00",
            },
        )

    desk = HttpTicketDesk("http://ticket.test/api", httpx.Client(transport=httpx.MockTransport(handler)))
    tracer = trace.get_tracer("clouddesk-test")
    with tracer.start_as_current_span("assistant.call"):
        desk.get_ticket("66666666-6666-4666-8666-666666666666")
    assert seen["traceparent"].startswith("00-")
