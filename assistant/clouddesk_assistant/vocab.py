QUEUES = ("general", "technical", "billing", "account", "access")
PRIORITIES = ("urgent", "high", "medium", "low")
PROPOSAL_TYPES = ("draft_reply", "suggest_queue", "suggest_priority")
OPEN_LOAD = ("open", "in_progress", "pending", "waiting_on_customer")

CATEGORIES = {
    "billing": ("invoice", "payment", "subscription", "refund"),
    "technical": ("outage", "api", "performance", "bug"),
    "account": ("user_admin", "profile", "company_settings"),
    "access": ("sso", "password", "mfa", "permissions"),
    "general": ("question", "feedback", "other"),
}

CATEGORY_QUEUE = {
    category: queue
    for queue, categories in CATEGORIES.items()
    for category in categories
}

# Schema ActionType values. Proposal names stay on the audit summary.
ACTION_TYPE_COLUMN = {
    "draft_reply": "suggest_reply",
    "suggest_queue": "route",
    "suggest_priority": "classify",
}

HEADER_FIELDS = (
    "ticketId",
    "customerId",
    "subject",
    "status",
    "priority",
    "queue",
    "category",
    "agentId",
    "createdAt",
)


def header(ticket: dict) -> dict:
    return {field: ticket.get(field) for field in HEADER_FIELDS}


def step_up(priority: str) -> str:
    index = PRIORITIES.index(priority)
    if index == 0:
        return priority
    return PRIORITIES[index - 1]
