from datetime import timedelta
from typing import TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from clouddesk_assistant import MODEL_NAME
from clouddesk_assistant.audit import CONFIDENCE, DECISION_STATUS, AuditEntry, summary_line
from clouddesk_assistant.policy import PolicyDrafter, customer_open_count, sanitize
from clouddesk_assistant.tools import TOOLS, bindings, get_agent_load, get_ticket, list_customer_tickets
from clouddesk_assistant.tracing import span
from clouddesk_assistant.vocab import header


class GraphState(TypedDict, total=False):
    proposal_id: str
    ticket_id: str
    proposal_type: str
    requester_id: str
    ttl_seconds: int
    ticket: dict
    customer_tickets: list
    agent_load: list
    tool_trace: list
    proposal: dict
    expires_at: str
    proposed_at: str
    decision: dict
    outcome: str
    applied_proposal: dict


def gather(state: GraphState) -> dict:
    with span("assistant.gather"):
        with span("tool.get_ticket"):
            ticket = get_ticket.invoke({"ticket_id": state["ticket_id"]})
        with span("tool.get_agent_load"):
            load = get_agent_load.invoke({})
        with span("tool.list_customer_tickets"):
            others = list_customer_tickets.invoke({"customer_id": ticket["customerId"]})
    return {
        "ticket": header(ticket),
        "agent_load": load,
        "customer_tickets": others,
        "tool_trace": [tool.name for tool in TOOLS],
    }


def draft(state: GraphState) -> dict:
    with span("assistant.draft"):
        return _draft(state)


def _draft(state: GraphState) -> dict:
    bound = bindings.get()
    context = {
        "proposal_type": state["proposal_type"],
        "ticket": state["ticket"],
        "customer_open": customer_open_count(state["customer_tickets"]),
        "agent_load": state["agent_load"],
    }
    fallback = PolicyDrafter().draft(context)
    proposal = sanitize(state["proposal_type"], bound.drafter.draft(context), fallback)
    now = bound.clock.now()
    proposed_at = now.isoformat()
    expires_at = (now + timedelta(seconds=state["ttl_seconds"])).isoformat()
    bound.audit.propose(
        AuditEntry(
            proposal_id=state["proposal_id"],
            ticket_id=state["ticket_id"],
            customer_id=state["ticket"]["customerId"],
            proposal_type=state["proposal_type"],
            model=MODEL_NAME,
            decision="proposed",
            status="proposed",
            editor_id=None,
            editor_name=None,
            summary=summary_line(state["proposal_type"], "proposed", None, None),
            proposed_at=proposed_at,
            decided_at=None,
            confidence=CONFIDENCE[state["proposal_type"]],
        )
    )
    return {"proposal": proposal, "proposed_at": proposed_at, "expires_at": expires_at}


def review(state: GraphState) -> dict:
    with span("assistant.review"):
        decision = interrupt(
            {
                "proposalId": state["proposal_id"],
                "ticketId": state["ticket_id"],
                "proposal": state["proposal"],
                "expiresAt": state["expires_at"],
                "model": MODEL_NAME,
            }
        )
    return {"decision": decision}


def finish(state: GraphState) -> dict:
    with span("assistant.finish"):
        return _finish(state)


def _finish(state: GraphState) -> dict:
    bound = bindings.get()
    decision = state["decision"]
    kind = decision["decision"]
    editor_id = decision.get("editorId")
    editor_name = decision.get("editorName")
    decided_at = bound.clock.now().isoformat()
    if kind in ("approve", "edit"):
        applied = decision["proposal"]
        try:
            bound.writer.apply(state["proposal_id"], state["ticket_id"], applied)
        except Exception:
            _record(state, "failed", editor_id, editor_name, decided_at)
            return {"outcome": "failed"}
        label = "edited" if kind == "edit" else "approved"
        _record(state, label, editor_id, editor_name, decided_at)
        return {"outcome": "applied", "applied_proposal": applied}
    label = "expired" if kind == "expire" else "rejected"
    _record(state, label, editor_id, editor_name, decided_at)
    return {"outcome": label}


def _record(state: GraphState, decision: str, editor_id: str | None, editor_name: str | None, decided_at: str) -> None:
    audit = bindings.get().audit
    previous = audit.get(state["proposal_id"])
    audit.decide(
        AuditEntry(
            proposal_id=state["proposal_id"],
            ticket_id=state["ticket_id"],
            customer_id=state["ticket"]["customerId"],
            proposal_type=state["proposal_type"],
            model=MODEL_NAME,
            decision=decision,
            status=DECISION_STATUS[decision],
            editor_id=editor_id,
            editor_name=editor_name,
            summary=summary_line(state["proposal_type"], decision, editor_name, editor_id),
            proposed_at=previous.proposed_at if previous else state["proposed_at"],
            decided_at=decided_at,
            confidence=CONFIDENCE[state["proposal_type"]],
        )
    )


def compile_graph():
    graph = StateGraph(GraphState)
    graph.add_node("gather", gather)
    graph.add_node("draft", draft)
    graph.add_node("review", review)
    graph.add_node("finish", finish)
    graph.add_edge(START, "gather")
    graph.add_edge("gather", "draft")
    graph.add_edge("draft", "review")
    graph.add_edge("review", "finish")
    graph.add_edge("finish", END)
    return graph.compile(checkpointer=MemorySaver())
