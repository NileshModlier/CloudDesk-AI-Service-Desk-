"""Shared names for the local CloudDesk Spanner database."""

PROJECT_ID = "clouddesk-local"
INSTANCE_ID = "clouddesk"
DATABASE_ID = "servicedesk"
EMULATOR_HOST = "localhost:9010"
INSTANCE_CONFIG = f"projects/{PROJECT_ID}/instanceConfigs/emulator-config"

SEED = 42
CUSTOMER_COUNT = 50
AGENT_COUNT = 8
TICKET_COUNT = 300
INACTIVE_CUSTOMERS = 3
BUSY_THRESHOLD = 8

TIER_QUOTAS = (
    ("enterprise", 10),
    ("business", 15),
    ("standard", 25),
)
STATUS_QUOTAS = (
    ("closed", 105),
    ("resolved", 60),
    ("open", 42),
    ("in_progress", 33),
    ("waiting_on_customer", 24),
    ("pending", 21),
    ("new", 15),
)
PRIORITY_QUOTAS = (
    ("medium", 135),
    ("low", 75),
    ("high", 66),
    ("urgent", 24),
)
PRIORITY_RANK = {
    "urgent": 1,
    "high": 2,
    "medium": 3,
    "low": 4,
}
QUEUE_QUOTAS = (
    ("general", 75),
    ("technical", 75),
    ("billing", 60),
    ("account", 50),
    ("access", 40),
)
CHANNEL_QUOTAS = (
    ("email", 150),
    ("portal", 75),
    ("chat", 45),
    ("phone", 30),
)

CATEGORIES = {
    "billing": ("invoice", "payment", "subscription", "refund"),
    "technical": ("outage", "api", "performance", "bug"),
    "account": ("user_admin", "profile", "company_settings"),
    "access": ("sso", "password", "mfa", "permissions"),
    "general": ("question", "feedback", "other"),
}

CUSTOMER_STATUSES = ("active", "inactive")
AGENT_ROLES = ("agent", "senior", "supervisor")
AGENT_STATUSES = ("available", "busy", "away", "offline")
AUTHOR_TYPES = ("customer", "agent", "assistant", "system")
ACTION_TYPES = ("classify", "route", "sentiment", "suggest_reply", "summarize")
ACTION_STATUSES = ("proposed", "applied", "rejected", "failed")
MODEL_NAME = "clouddesk-assist-1"

# Statuses that consume an agent's concurrent capacity.
LIVE_STATUSES = ("open", "in_progress")
# Statuses that count toward the busy / available signal. `new` stays unassigned.
WORKLOAD_STATUSES = ("open", "in_progress", "pending", "waiting_on_customer")
ASSIGNED_STATUSES = (
    "pending",
    "in_progress",
    "waiting_on_customer",
    "resolved",
    "closed",
)
OPEN_STATES = (
    "new",
    "open",
    "pending",
    "in_progress",
    "waiting_on_customer",
)


def _require_sum(pairs: tuple[tuple[str, int], ...], expected: int, label: str) -> None:
    total = sum(count for _, count in pairs)
    if total != expected:
        raise RuntimeError(f"{label} quotas sum to {total}, expected {expected}")


_require_sum(TIER_QUOTAS, CUSTOMER_COUNT, "tier")
_require_sum(STATUS_QUOTAS, TICKET_COUNT, "status")
_require_sum(PRIORITY_QUOTAS, TICKET_COUNT, "priority")
_require_sum(QUEUE_QUOTAS, TICKET_COUNT, "queue")
_require_sum(CHANNEL_QUOTAS, TICKET_COUNT, "channel")
