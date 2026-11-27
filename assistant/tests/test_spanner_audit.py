from clouddesk_assistant.audit import CONFIDENCE, AuditEntry, MemoryAudit
from clouddesk_assistant.spanner_audit import SpannerAudit


class FakeDatabase:
    def __init__(self) -> None:
        self.calls = []

    def run_in_transaction(self, work) -> None:
        class Transaction:
            def insert(self, table, columns, values):
                database.calls.append(("insert", table, columns, values))

            def update(self, table, columns, values):
                database.calls.append(("update", table, columns, values))

        database = self
        work(Transaction())


def entry(decision: str = "proposed") -> AuditEntry:
    return AuditEntry(
        proposal_id="66666666-6666-4666-8666-666666666666",
        ticket_id="77777777-7777-4777-8777-777777777777",
        customer_id="11111111-1111-4111-8111-111111111111",
        proposal_type="draft_reply",
        model="clouddesk-assist-1",
        decision=decision,
        status="proposed" if decision == "proposed" else "applied",
        editor_id=None if decision == "proposed" else "22222222-2222-4222-8222-222222222222",
        editor_name=None if decision == "proposed" else "Maya Chen",
        summary="draft_reply proposed" if decision == "proposed" else "draft_reply approved by Maya Chen (22222222-2222-4222-8222-222222222222)",
        proposed_at="2026-11-26T12:00:00+00:00",
        decided_at=None if decision == "proposed" else "2026-11-26T12:05:00+00:00",
        confidence=CONFIDENCE["draft_reply"],
    )


def test_a_proposal_is_inserted_and_the_decision_updates_the_same_row():
    database = FakeDatabase()
    audit = SpannerAudit(MemoryAudit(), database)
    audit.propose(entry())
    audit.decide(entry("approved"))

    inserted = database.calls[0]
    updated = database.calls[1]
    assert inserted[0] == "insert"
    assert inserted[1] == "AssistantActions"
    assert inserted[2][inserted[2].index("Model")] == "Model"
    assert inserted[3][0][inserted[2].index("Model")] == "clouddesk-assist-1"
    assert "CreatedAt" in inserted[2]
    assert updated[0] == "update"
    assert updated[3][0][updated[2].index("Status")] == "applied"
    assert "Maya Chen" in updated[3][0][updated[2].index("Summary")]
    assert audit.get(entry().proposal_id).decision == "approved"
