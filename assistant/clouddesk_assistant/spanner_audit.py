from clouddesk_assistant.audit import AuditEntry, MemoryAudit, spanner_row


class SpannerAudit:
    """Writes the same audit the review API returns into AssistantActions."""

    def __init__(self, inner: MemoryAudit, database) -> None:
        self.inner = inner
        self.database = database

    def propose(self, entry: AuditEntry) -> None:
        self.inner.propose(entry)
        row = spanner_row(entry)
        columns = list(row.keys()) + ["CreatedAt"]
        values = list(row.values()) + [_commit_timestamp()]
        self.database.run_in_transaction(lambda transaction: transaction.insert("AssistantActions", columns, [values]))

    def decide(self, entry: AuditEntry) -> None:
        self.inner.decide(entry)
        columns = ["CustomerId", "TicketId", "ActionId", "Status", "Summary"]
        values = [entry.customer_id, entry.ticket_id, entry.proposal_id, entry.status, entry.summary]
        self.database.run_in_transaction(lambda transaction: transaction.update("AssistantActions", columns, [values]))

    def get(self, proposal_id: str) -> AuditEntry | None:
        return self.inner.get(proposal_id)


def open_database():
    import os

    from google.cloud import spanner

    project = os.environ.get("SPANNER_PROJECT", os.environ.get("GOOGLE_CLOUD_PROJECT", "clouddesk-local"))
    instance = os.environ.get("SPANNER_INSTANCE", "clouddesk")
    database = os.environ.get("SPANNER_DATABASE", "servicedesk")
    client = spanner.Client(project=project, disable_builtin_metrics=True)
    return client.instance(instance).database(database)


def _commit_timestamp():
    try:
        from google.cloud.spanner_v1 import COMMIT_TIMESTAMP

        return COMMIT_TIMESTAMP
    except ImportError:
        return "COMMIT_TIMESTAMP"
