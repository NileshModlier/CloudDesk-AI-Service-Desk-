"""Deterministic CloudDesk seed data for the local Spanner emulator."""

from __future__ import annotations

import random
import uuid
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from spanner.constants import (
    ACTION_STATUSES,
    ACTION_TYPES,
    AGENT_COUNT,
    ASSIGNED_STATUSES,
    AUTHOR_TYPES,
    BUSY_THRESHOLD,
    CATEGORIES,
    CHANNEL_QUOTAS,
    CUSTOMER_COUNT,
    CUSTOMER_STATUSES,
    INACTIVE_CUSTOMERS,
    LIVE_STATUSES,
    MODEL_NAME,
    OPEN_STATES,
    PRIORITY_QUOTAS,
    PRIORITY_RANK,
    QUEUE_QUOTAS,
    SEED,
    STATUS_QUOTAS,
    TICKET_COUNT,
    TIER_QUOTAS,
    WORKLOAD_STATUSES,
)

FIRST = (
    "Avery", "Mina", "Nico", "Farah", "Cole", "Ruth", "Omar", "Leah", "Hugo",
    "Ingrid", "Felix", "Naomi", "Caleb", "Iris", "Malcolm", "Willa", "Sofia",
    "Ethan", "Grace", "Theo", "Nora", "Julian", "Hazel", "Simon", "Adele",
)
LAST = (
    "Adelayo", "Berg", "Cho", "Duarte", "Ellis", "Farooq", "Gallagher", "Holm",
    "Ibarra", "Jensen", "Kapoor", "Laurent", "Morales", "Nagy", "Okonkwo",
    "Petrov", "Quintero", "Rossi", "Sato", "Tremblay", "Ueda", "Vasquez",
    "Walsh", "Yamamoto", "Zimmer",
)
COMPANIES = (
    "Northline Analytics", "Bright Harbor Clinics", "Copperline Logistics",
    "Fieldnote Education", "Glassroom Media", "Harbor and Pine Retail",
    "Juniper Payroll", "Kite Legal Cooperative", "Lumenforge Manufacturing",
    "Marble Street Markets", "Nimbus Cartography", "Oak and Orbit Travel",
    "Paperkite Insurance", "Quill and Cedar Books", "Redlane Transit",
    "Sable Forge Studios", "Timberline Foods", "Umber Coast Fisheries",
    "Vivid Parcel", "Westwind Energy", "Yellowbird Schools", "Aster Metering",
    "Bluefold Textiles", "Cinder Peak Mining", "Driftmail Shipping",
    "Elm Street Dental Group", "Foxglove Labs", "Goldthread Apparel",
    "Halcyon Credit Union", "Ironwood Hardware", "Jasper Ridge Farms",
    "Kindling Software", "Lowtide Brewing", "Moss and Marrow Catering",
    "Newel Architecture", "Orchard Signal Telecom", "Plover Environmental",
    "Quartzline Optics", "Riverbend Municipal", "Summit and Rye Hotels",
    "Thornfield Archives", "Upland Veterinary", "Valebridge Construction",
    "Willowgate Property", "Xenon Print House", "Yardley Office Supply",
    "Zephyr Bike Works", "Amberlane Pharmacy", "Bracken Field Services",
    "Cedarwharf Imports",
)
AGENT_ROSTER = (
    ("Maya Chen", "senior", "billing", 16),
    ("Luis Ortega", "agent", "billing", 12),
    ("Priya Shah", "senior", "technical", 16),
    ("Owen Blake", "agent", "technical", 12),
    ("Hannah Brooks", "agent", "account", 12),
    ("Samir Rahman", "agent", "access", 12),
    ("Elena Voss", "senior", "general", 16),
    ("Jordan Hale", "supervisor", "supervision", 10),
)
SUBJECTS = {
    "invoice": (
        "Invoice {ref} does not match the purchase order",
        "Finance rejected the tax line on invoice {ref}",
    ),
    "payment": (
        "Payment {ref} is stuck in processing",
        "No receipt was issued for payment {ref}",
    ),
    "subscription": (
        "Subscription renewed at the wrong seat count",
        "Need to move subscription {ref} to annual billing",
    ),
    "refund": (
        "Refund {ref} has not reached the card on file",
        "Duplicate charge still needs a refund",
    ),
    "outage": (
        "Workspace is unavailable for the whole office",
        "Export job {ref} has been failing since this morning",
    ),
    "api": (
        "POST /exports returns 500 for tenant job {ref}",
        "Webhook retries stopped after the last deploy",
    ),
    "performance": (
        "Dashboard takes more than a minute to load",
        "Search times out once the result set passes a few thousand rows",
    ),
    "bug": (
        "Saving a draft drops the last paragraph",
        "Assignee field clears itself on ticket {ref}",
    ),
    "user_admin": (
        "Need a billing admin added to the account",
        "Former employee still has an active login",
    ),
    "profile": (
        "Company address on the invoice profile is outdated",
        "Primary contact phone number is wrong",
    ),
    "company_settings": (
        "Timezone on the account should be Pacific",
        "Weekly digest is going to the wrong mailbox",
    ),
    "sso": (
        "SSO login loops back to the identity provider",
        "New domain is not accepted by SSO",
    ),
    "password": (
        "Password reset email never arrives",
        "Reset link for user {ref} expires immediately",
    ),
    "mfa": (
        "Authenticator codes are rejected after a phone change",
        "Need a one-time MFA bypass for the contract owner",
    ),
    "permissions": (
        "Project lead cannot see the billing queue",
        "Read-only auditor was granted edit access",
    ),
    "question": (
        "How do we export a closed-ticket history",
        "Which role can reopen a resolved ticket",
    ),
    "feedback": (
        "Queue filters hide urgent tickets on smaller screens",
        "The reply editor loses formatting when pasted from email",
    ),
    "other": (
        "Not sure which queue should own request {ref}",
        "Please advise on the right category for this request",
    ),
}
DETAILS = {
    "invoice": "The billed amount does not match the approved purchase order.",
    "payment": "The payment never settled and the customer has no receipt.",
    "subscription": "The renewal used the previous seat count.",
    "refund": "The card was charged twice and only one charge was expected.",
    "outage": "Users cannot open the workspace and the status page is still green.",
    "api": "The integration started failing after the last production deploy.",
    "performance": "The page is usable in the morning and times out later in the day.",
    "bug": "The customer can reproduce the problem in a second browser.",
    "user_admin": "The account owner asked for a same-day access change.",
    "profile": "Invoices are being addressed to the previous office.",
    "company_settings": "Notifications are arriving outside the customer's work day.",
    "sso": "Only one domain fails; password login for that domain also fails.",
    "password": "The mailbox is valid and other mail from CloudDesk arrives.",
    "mfa": "The user is locked out and has a scheduled customer call.",
    "permissions": "The role change was requested by the account owner.",
    "question": "The customer is looking for the supported way to do this.",
    "feedback": "The note came from a daily user of the queue view.",
    "other": "The request does not fit the existing categories cleanly.",
}
CUSTOMER_REPLIES = (
    "This is still happening after the last suggestion.",
    "I added the screenshot to the portal thread.",
    "The workaround did not work for our admin account.",
    "Please go ahead with the change we discussed.",
)
AGENT_PUBLIC = (
    "I am looking into this and will update you shortly.",
    "I reproduced the error in our test tenant.",
    "Can you confirm the time window when this started?",
    "A change has been applied. Please retry and tell us if it persists.",
)
AGENT_INTERNAL = (
    "Checked the audit log. The last related change was yesterday.",
    "Billing agrees this should stay in this queue.",
    "Holding the customer reply until the fix is confirmed in staging.",
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def new_uuid(rng: random.Random) -> str:
    return str(uuid.UUID(int=rng.getrandbits(128), version=4))


def slug(value: str) -> str:
    characters = [char.lower() if char.isalnum() else "-" for char in value]
    text = "".join(characters)
    while "--" in text:
        text = text.replace("--", "-")
    return text.strip("-")


def people() -> list[tuple[str, str]]:
    pairs = [(FIRST[index], LAST[index]) for index in range(25)]
    pairs += [(FIRST[index], LAST[(index + 9) % 25]) for index in range(25)]
    names = [f"{first} {last}" for first, last in pairs]
    require(len(names) == CUSTOMER_COUNT, "customer name count")
    require(len(set(names)) == CUSTOMER_COUNT, "customer names are not unique")
    return pairs


def deck(quotas: tuple[tuple[str, int], ...], rng: random.Random) -> list[str]:
    values: list[str] = []
    for value, count in quotas:
        values.extend([value] * count)
    rng.shuffle(values)
    return values


def as_utc(value: datetime) -> datetime:
    return value.astimezone(timezone.utc).replace(microsecond=0)


@dataclass
class Customer:
    customer_id: str
    display_name: str
    email: str
    company: str
    phone: str | None
    tier: str
    status: str
    created_at: datetime
    updated_at: datetime

    COLUMNS = (
        "CustomerId", "DisplayName", "Email", "Company", "Phone", "Tier",
        "Status", "CreatedAt", "UpdatedAt",
    )

    def row(self) -> list:
        return [
            self.customer_id, self.display_name, self.email, self.company,
            self.phone, self.tier, self.status, self.created_at, self.updated_at,
        ]


@dataclass
class Agent:
    agent_id: str
    display_name: str
    email: str
    role: str
    team: str
    status: str
    max_concurrent: int
    created_at: datetime
    updated_at: datetime

    COLUMNS = (
        "AgentId", "DisplayName", "Email", "Role", "Team", "Status",
        "MaxConcurrent", "CreatedAt", "UpdatedAt",
    )

    def row(self) -> list:
        return [
            self.agent_id, self.display_name, self.email, self.role, self.team,
            self.status, self.max_concurrent, self.created_at, self.updated_at,
        ]


@dataclass
class Ticket:
    customer_id: str | None
    ticket_id: str
    agent_id: str | None
    subject: str
    description: str
    status: str
    priority: str
    priority_rank: int
    channel: str
    category: str
    queue: str
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None
    closed_at: datetime | None

    COLUMNS = (
        "CustomerId", "TicketId", "AgentId", "Subject", "Description", "Status",
        "Priority", "PriorityRank", "Channel", "Category", "Queue", "CreatedAt",
        "UpdatedAt", "ResolvedAt", "ClosedAt",
    )

    def row(self) -> list:
        return [
            self.customer_id, self.ticket_id, self.agent_id, self.subject,
            self.description, self.status, self.priority, self.priority_rank,
            self.channel, self.category, self.queue, self.created_at,
            self.updated_at, self.resolved_at, self.closed_at,
        ]


@dataclass
class Comment:
    customer_id: str
    ticket_id: str
    comment_id: str
    author_type: str
    author_id: str | None
    body: str
    is_internal: bool
    created_at: datetime

    COLUMNS = (
        "CustomerId", "TicketId", "CommentId", "AuthorType", "AuthorId",
        "Body", "IsInternal", "CreatedAt",
    )

    def row(self) -> list:
        return [
            self.customer_id, self.ticket_id, self.comment_id, self.author_type,
            self.author_id, self.body, self.is_internal, self.created_at,
        ]


@dataclass
class Action:
    customer_id: str
    ticket_id: str
    action_id: str
    action_type: str
    model: str
    status: str
    confidence: float
    summary: str
    created_at: datetime

    COLUMNS = (
        "CustomerId", "TicketId", "ActionId", "ActionType", "Model", "Status",
        "Confidence", "Summary", "CreatedAt",
    )

    def row(self) -> list:
        return [
            self.customer_id, self.ticket_id, self.action_id, self.action_type,
            self.model, self.status, self.confidence, self.summary, self.created_at,
        ]


@dataclass
class World:
    customers: list[Customer]
    agents: list[Agent]
    tickets: list[Ticket]
    comments: list[Comment]
    actions: list[Action]
    now: datetime


def ticket_timestamps(
    status: str, rng: random.Random, now: datetime
) -> tuple[datetime, datetime, datetime | None, datetime | None]:
    if status == "new":
        created = now - timedelta(minutes=rng.randint(5, 60 * 24 * 3))
    elif status in OPEN_STATES:
        created = now - timedelta(minutes=rng.randint(60, 60 * 24 * 30))
    elif status == "resolved":
        created = now - timedelta(days=rng.randint(2, 60), minutes=rng.randint(0, 300))
    else:
        created = now - timedelta(days=rng.randint(10, 120), minutes=rng.randint(0, 300))
    created = as_utc(created)

    if status == "resolved":
        resolved = as_utc(min(now, created + timedelta(hours=rng.randint(4, 72))))
        if resolved <= created:
            resolved = as_utc(created + timedelta(minutes=30))
        return created, resolved, resolved, None

    if status == "closed":
        resolved = as_utc(min(now, created + timedelta(hours=rng.randint(4, 96))))
        closed = as_utc(min(now, resolved + timedelta(hours=rng.randint(4, 72))))
        if resolved <= created:
            resolved = as_utc(created + timedelta(hours=1))
        if closed < resolved:
            closed = resolved
        return created, closed, resolved, closed

    updated = as_utc(min(now, created + timedelta(minutes=rng.randint(30, 60 * 36))))
    if updated <= created:
        updated = as_utc(created + timedelta(minutes=5))
    return created, updated, None, None


def before_end(ticket: Ticket, when: datetime) -> datetime:
    latest = ticket.updated_at - timedelta(seconds=1)
    if latest < ticket.created_at:
        latest = ticket.created_at
    if when < ticket.created_at:
        return ticket.created_at
    if when > latest:
        return latest
    return when


def build_comments(ticket: Ticket, rng: random.Random) -> list[Comment]:
    require(ticket.customer_id is not None, "comment built before customer assignment")
    comments: list[Comment] = []

    def add(author_type: str, author_id: str | None, body: str, internal: bool, when: datetime) -> None:
        comments.append(Comment(
            customer_id=ticket.customer_id,
            ticket_id=ticket.ticket_id,
            comment_id=new_uuid(rng),
            author_type=author_type,
            author_id=author_id,
            body=body,
            is_internal=internal,
            created_at=when,
        ))

    add(
        "customer",
        ticket.customer_id,
        f"I need help with this {ticket.category.replace('_', ' ')} issue: {ticket.subject}",
        False,
        ticket.created_at,
    )
    extra = {
        "new": 0,
        "open": rng.randint(0, 2),
        "pending": rng.randint(1, 2),
        "in_progress": rng.randint(1, 3),
        "waiting_on_customer": rng.randint(1, 2),
        "resolved": rng.randint(1, 3),
        "closed": rng.randint(1, 3),
    }[ticket.status]
    for _ in range(extra):
        when = before_end(ticket, ticket.created_at + timedelta(minutes=rng.randint(1, 4000)))
        if ticket.agent_id and rng.random() < 0.65:
            internal = rng.random() < 0.3
            body = rng.choice(AGENT_INTERNAL if internal else AGENT_PUBLIC)
            add("agent", ticket.agent_id, body, internal, when)
        else:
            add("customer", ticket.customer_id, rng.choice(CUSTOMER_REPLIES), False, when)

    if ticket.status == "waiting_on_customer":
        require(ticket.agent_id is not None, "waiting ticket has no agent")
        add(
            "agent",
            ticket.agent_id,
            "We are waiting on a reply from you before we can continue.",
            False,
            ticket.updated_at,
        )
    elif ticket.status == "resolved":
        add("system", None, "Marked resolved.", False, ticket.updated_at)
    elif ticket.status == "closed":
        add("system", None, "Closed after the resolution was confirmed.", False, ticket.updated_at)
    return comments


def build_actions(ticket: Ticket, comment_count: int, rng: random.Random) -> list[Action]:
    require(ticket.customer_id is not None, "action built before customer assignment")
    actions: list[Action] = []

    def add(action_type: str, status: str, confidence: float, summary: str, when: datetime) -> None:
        actions.append(Action(
            customer_id=ticket.customer_id,
            ticket_id=ticket.ticket_id,
            action_id=new_uuid(rng),
            action_type=action_type,
            model=MODEL_NAME,
            status=status,
            confidence=round(confidence, 2),
            summary=summary,
            created_at=when,
        ))

    if rng.random() < 0.04:
        add(
            "classify", "failed", rng.uniform(0.12, 0.4),
            "Classification failed and was queued for manual triage.",
            ticket.created_at,
        )
    else:
        add(
            "classify", "applied", rng.uniform(0.72, 0.99),
            f"Classified as {ticket.category} in the {ticket.queue} queue.",
            ticket.created_at,
        )
    add(
        "route", "applied", rng.uniform(0.64, 0.98),
        f"Routed to the {ticket.queue} queue.",
        ticket.created_at,
    )
    add(
        "sentiment", "applied", rng.uniform(0.55, 0.97),
        f"Recorded sentiment on a {ticket.priority} {ticket.status} ticket.",
        before_end(ticket, ticket.created_at + timedelta(minutes=1)),
    )
    if ticket.status != "new":
        rejected = rng.random() < 0.2
        add(
            "suggest_reply",
            "rejected" if rejected else "proposed",
            rng.uniform(0.5, 0.93),
            "Draft reply prepared for an agent to review.",
            ticket.updated_at,
        )
    if comment_count >= 3:
        add(
            "summarize", "applied", rng.uniform(0.6, 0.95),
            "Thread summarized for the next agent.",
            ticket.updated_at,
        )
    return actions


def ensure_action_coverage(actions: list[Action]) -> None:
    statuses = {action.status for action in actions}
    if "failed" not in statuses:
        classify = next(action for action in actions if action.action_type == "classify")
        classify.status = "failed"
        classify.confidence = 0.22
        classify.summary = "Classification failed and was queued for manual triage."
        statuses.add("failed")
    if "rejected" not in statuses or "proposed" not in statuses:
        suggestions = [action for action in actions if action.action_type == "suggest_reply"]
        require(len(suggestions) >= 2, "not enough suggested replies to cover both outcomes")
        suggestions[0].status = "proposed"
        suggestions[1].status = "rejected"
    types = {action.action_type for action in actions}
    missing_types = set(ACTION_TYPES) - types
    require(not missing_types, f"seed is missing action types {sorted(missing_types)}")
    missing_statuses = set(ACTION_STATUSES) - {action.status for action in actions}
    require(not missing_statuses, f"seed is missing action statuses {sorted(missing_statuses)}")


def assign_customers(tickets: list[Ticket], customers: list[Customer], rng: random.Random) -> None:
    inactive = [customer for customer in customers if customer.status == "inactive"]
    active = [customer for customer in customers if customer.status == "active"]
    closed = [ticket for ticket in tickets if ticket.status == "closed"]
    other = [ticket for ticket in tickets if ticket.status != "closed"]
    rng.shuffle(closed)
    require(len(closed) >= len(inactive) * 2, "not enough closed tickets for inactive customers")
    for index, customer in enumerate(inactive):
        closed[index * 2].customer_id = customer.customer_id
        closed[index * 2 + 1].customer_id = customer.customer_id
    pool = closed[len(inactive) * 2:] + other
    rng.shuffle(pool)
    require(len(pool) >= len(active) * 2, "not enough tickets for active customers")
    cursor = 0
    for customer in active:
        pool[cursor].customer_id = customer.customer_id
        pool[cursor + 1].customer_id = customer.customer_id
        cursor += 2
    weights = [{"enterprise": 5, "business": 3, "standard": 1}[customer.tier] for customer in active]
    while cursor < len(pool):
        chosen = rng.choices(active, weights=weights, k=1)[0]
        pool[cursor].customer_id = chosen.customer_id
        cursor += 1


def pick_agent(candidates: list[Agent], rng: random.Random) -> Agent:
    weights = []
    for agent in candidates:
        if agent.role == "supervisor":
            weights.append(1)
        elif agent.role == "senior":
            weights.append(4)
        else:
            weights.append(3)
    return rng.choices(candidates, weights=weights, k=1)[0]


def assign_agents(tickets: list[Ticket], agents: list[Agent], rng: random.Random) -> None:
    by_team: dict[str, list[Agent]] = defaultdict(list)
    supervisor = next(agent for agent in agents if agent.role == "supervisor")
    for agent in agents:
        if agent.role != "supervisor":
            by_team[agent.team].append(agent)
    live_load: Counter[str] = Counter()
    for ticket in tickets:
        unassigned_open = ticket.status == "open" and rng.random() < 0.5
        if ticket.status == "new" or unassigned_open:
            ticket.agent_id = None
            continue
        team = by_team.get(ticket.queue) or by_team["general"]
        candidates = list(team)
        candidates.append(supervisor)
        if ticket.status in LIVE_STATUSES:
            under_cap = [
                agent for agent in candidates
                if live_load[agent.agent_id] < agent.max_concurrent
            ]
            require(
                under_cap,
                f"no agent has capacity for a live {ticket.queue} ticket",
            )
            chosen = pick_agent(under_cap, rng)
            live_load[chosen.agent_id] += 1
        else:
            chosen = pick_agent(candidates, rng)
        ticket.agent_id = chosen.agent_id


def refresh_customer_times(customers: list[Customer], tickets: list[Ticket]) -> None:
    by_customer: dict[str, list[Ticket]] = defaultdict(list)
    for ticket in tickets:
        require(ticket.customer_id is not None, "ticket missing customer")
        by_customer[ticket.customer_id].append(ticket)
    for customer in customers:
        owned = by_customer[customer.customer_id]
        require(owned, f"{customer.company} has no tickets")
        customer.created_at = as_utc(min(ticket.created_at for ticket in owned) - timedelta(days=14))
        customer.updated_at = max(ticket.updated_at for ticket in owned)


def refresh_agent_status(agents: list[Agent], tickets: list[Ticket], now: datetime) -> None:
    load: Counter[str] = Counter(
        ticket.agent_id
        for ticket in tickets
        if ticket.agent_id and ticket.status in WORKLOAD_STATUSES
    )
    for agent in agents:
        current = load[agent.agent_id]
        if current >= BUSY_THRESHOLD:
            agent.status = "busy"
        elif current == 0:
            agent.status = "away"
        else:
            agent.status = "available"
        agent.updated_at = now


def validate(world: World) -> None:
    require(len(world.customers) == CUSTOMER_COUNT, "customer count")
    require(len(world.agents) == AGENT_COUNT, "agent count")
    require(len(world.tickets) == TICKET_COUNT, "ticket count")
    require(len(COMPANIES) == CUSTOMER_COUNT, "company list")
    require(len(AGENT_ROSTER) == AGENT_COUNT, "agent roster")

    def counts(items, attr: str) -> dict[str, int]:
        return dict(Counter(getattr(item, attr) for item in items))

    require(counts(world.customers, "tier") == dict(TIER_QUOTAS), "tier quotas")
    require(counts(world.customers, "status") == {"active": 47, "inactive": 3}, "customer status")
    require(counts(world.tickets, "status") == dict(STATUS_QUOTAS), "status quotas")
    require(counts(world.tickets, "priority") == dict(PRIORITY_QUOTAS), "priority quotas")
    require(counts(world.tickets, "queue") == dict(QUEUE_QUOTAS), "queue quotas")
    require(counts(world.tickets, "channel") == dict(CHANNEL_QUOTAS), "channel quotas")

    customers = {customer.customer_id: customer for customer in world.customers}
    agents = {agent.agent_id: agent for agent in world.agents}
    seen_ids = {
        "customer": [customer.customer_id for customer in world.customers],
        "agent": [agent.agent_id for agent in world.agents],
        "ticket": [ticket.ticket_id for ticket in world.tickets],
        "comment": [comment.comment_id for comment in world.comments],
        "action": [action.action_id for action in world.actions],
    }
    for label, values in seen_ids.items():
        require(len(values) == len(set(values)), f"duplicate {label} ids")
        for value in values:
            parsed = uuid.UUID(value)
            require(str(parsed) == value, f"{label} id {value} is not canonical")
            require(parsed.version == 4, f"{label} id is not UUIDv4")
            require(parsed.variant == uuid.RFC_4122, f"{label} id is not RFC 4122")

    emails = [customer.email for customer in world.customers]
    emails += [agent.email for agent in world.agents]
    require(len(emails) == len(set(emails)), "duplicate email")
    require(all(email.endswith(".example") and email.count("@") == 1 for email in emails), "email domain")

    tickets_by_customer: dict[str, list[Ticket]] = defaultdict(list)
    for ticket in world.tickets:
        require(ticket.customer_id in customers, "ticket customer missing")
        require(ticket.priority_rank == PRIORITY_RANK[ticket.priority], "priority rank")
        require(ticket.category in CATEGORIES[ticket.queue], "category does not match queue")
        require(ticket.created_at <= ticket.updated_at <= world.now, "ticket time order")
        require(ticket.subject and ticket.description, "empty ticket text")
        customer = customers[ticket.customer_id]
        tickets_by_customer[customer.customer_id].append(ticket)
        if customer.status == "inactive":
            require(ticket.status == "closed", "inactive customer has a non-closed ticket")
        if ticket.status == "new":
            require(ticket.agent_id is None, "new ticket is assigned")
            require(ticket.resolved_at is None and ticket.closed_at is None, "new ticket is resolved")
        if ticket.status == "open":
            require(ticket.resolved_at is None and ticket.closed_at is None, "open ticket is resolved")
        if ticket.status in ASSIGNED_STATUSES:
            require(ticket.agent_id in agents, "assigned status has no agent")
        if ticket.status in OPEN_STATES:
            require(ticket.resolved_at is None and ticket.closed_at is None, "open state has a close time")
        if ticket.status == "resolved":
            require(ticket.resolved_at == ticket.updated_at and ticket.closed_at is None, "resolved timestamps")
            require(ticket.created_at <= ticket.resolved_at, "resolved before created")
        if ticket.status == "closed":
            require(ticket.closed_at == ticket.updated_at, "closed timestamp")
            require(ticket.resolved_at is not None and ticket.created_at <= ticket.resolved_at <= ticket.closed_at, "closed order")
        if ticket.agent_id is not None:
            agent = agents[ticket.agent_id]
            require(
                agent.team == ticket.queue or agent.role == "supervisor",
                f"{agent.display_name} assigned outside {agent.team}",
            )
        require(customer.created_at < ticket.created_at, "customer created after a ticket")

    for customer in world.customers:
        require(len(tickets_by_customer[customer.customer_id]) >= 2, "customer has fewer than 2 tickets")
        require(customer.status in CUSTOMER_STATUSES, "customer status")

    open_assigned = [ticket.agent_id is not None for ticket in world.tickets if ticket.status == "open"]
    require(any(open_assigned) and not all(open_assigned), "open tickets are not a mix of assigned and queued")

    live = Counter(
        ticket.agent_id
        for ticket in world.tickets
        if ticket.agent_id and ticket.status in LIVE_STATUSES
    )
    workload = Counter(
        ticket.agent_id
        for ticket in world.tickets
        if ticket.agent_id and ticket.status in WORKLOAD_STATUSES
    )
    historical = Counter(ticket.agent_id for ticket in world.tickets if ticket.agent_id)
    for agent in world.agents:
        require(historical[agent.agent_id] >= 1, f"{agent.display_name} has no tickets")
        require(live[agent.agent_id] <= agent.max_concurrent, f"{agent.display_name} is over capacity")
        current = workload[agent.agent_id]
        if current >= BUSY_THRESHOLD:
            expected = "busy"
        elif current == 0:
            expected = "away"
        else:
            expected = "available"
        require(agent.status == expected, f"{agent.display_name} status {agent.status} != {expected}")

    comments_by_ticket: dict[tuple[str, str], list[Comment]] = defaultdict(list)
    for comment in world.comments:
        key = (comment.customer_id, comment.ticket_id)
        comments_by_ticket[key].append(comment)
        require(comment.author_type in AUTHOR_TYPES, "comment author type")
        require(comment.body, "empty comment")
    actions_by_ticket: dict[tuple[str, str], list[Action]] = defaultdict(list)
    for action in world.actions:
        actions_by_ticket[(action.customer_id, action.ticket_id)].append(action)
        require(action.action_type in ACTION_TYPES, "action type")
        require(action.status in ACTION_STATUSES, "action status")
        require(0 <= action.confidence <= 1, "confidence out of range")
        require(action.summary and action.model == MODEL_NAME, "action text")

    for ticket in world.tickets:
        key = (ticket.customer_id, ticket.ticket_id)
        comments = comments_by_ticket[key]
        actions = actions_by_ticket[key]
        require(comments, "ticket has no comments")
        require({"classify", "route", "sentiment"} <= {action.action_type for action in actions}, "core actions")
        if ticket.status != "new":
            require(any(action.action_type == "suggest_reply" for action in actions), "missing suggested reply")
        for comment in comments:
            require(ticket.created_at <= comment.created_at <= ticket.updated_at, "comment outside ticket window")
            if comment.author_type == "customer":
                require(comment.author_id == ticket.customer_id and not comment.is_internal, "bad customer comment")
            elif comment.author_type == "agent":
                require(comment.author_id == ticket.agent_id, "bad agent comment")
            elif comment.author_type == "system":
                require(comment.author_id is None and not comment.is_internal, "bad system comment")
        for action in actions:
            require(ticket.created_at <= action.created_at <= ticket.updated_at, "action outside ticket window")
        if ticket.status in ("waiting_on_customer", "resolved", "closed"):
            latest = max(comment.created_at for comment in comments)
            terminals = [comment for comment in comments if comment.created_at == latest]
            require(len(terminals) == 1 and latest == ticket.updated_at, "terminal comment is ambiguous")
            if ticket.status == "waiting_on_customer":
                require(terminals[0].author_type == "agent" and not terminals[0].is_internal, "waiting terminal")
            else:
                require(terminals[0].author_type == "system", "resolution terminal")


def build_world(seed: int = SEED) -> World:
    rng = random.Random(seed)
    now = as_utc(datetime.now(timezone.utc) - timedelta(minutes=2))
    contacts = people()
    tier_by_index = []
    for tier, count in TIER_QUOTAS:
        tier_by_index.extend([tier] * count)
    customers: list[Customer] = []
    for index, (first, last) in enumerate(contacts):
        company = COMPANIES[index]
        customers.append(Customer(
            customer_id=new_uuid(rng),
            display_name=f"{first} {last}",
            email=f"{first}.{last}@{slug(company)}.example".lower(),
            company=company,
            phone=f"+1-555-{100 + index:04d}",
            tier=tier_by_index[index],
            status="inactive" if index >= CUSTOMER_COUNT - INACTIVE_CUSTOMERS else "active",
            created_at=now,
            updated_at=now,
        ))
    agents: list[Agent] = []
    for index, (name, role, team, capacity) in enumerate(AGENT_ROSTER):
        first, last = name.split(" ")
        created = as_utc(now - timedelta(days=500 - index))
        agents.append(Agent(
            agent_id=new_uuid(rng),
            display_name=name,
            email=f"{first}.{last}@clouddesk.example".lower(),
            role=role,
            team=team,
            status="available",
            max_concurrent=capacity,
            created_at=created,
            updated_at=now,
        ))

    statuses = deck(STATUS_QUOTAS, rng)
    priorities = deck(PRIORITY_QUOTAS, rng)
    queues = deck(QUEUE_QUOTAS, rng)
    channels = deck(CHANNEL_QUOTAS, rng)
    tickets: list[Ticket] = []
    for index, (status, priority, queue, channel) in enumerate(zip(statuses, priorities, queues, channels, strict=True)):
        category = rng.choice(CATEGORIES[queue])
        reference = 10000 + index
        created, updated, resolved, closed = ticket_timestamps(status, rng, now)
        subject = rng.choice(SUBJECTS[category]).format(ref=reference)
        tickets.append(Ticket(
            customer_id=None,
            ticket_id=new_uuid(rng),
            agent_id=None,
            subject=subject,
            description=f"{DETAILS[category]} Reported via {channel}.",
            status=status,
            priority=priority,
            priority_rank=PRIORITY_RANK[priority],
            channel=channel,
            category=category,
            queue=queue,
            created_at=created,
            updated_at=updated,
            resolved_at=resolved,
            closed_at=closed,
        ))

    assign_customers(tickets, customers, rng)
    assign_agents(tickets, agents, rng)
    refresh_customer_times(customers, tickets)
    comments: list[Comment] = []
    actions: list[Action] = []
    for ticket in tickets:
        ticket_comments = build_comments(ticket, rng)
        comments.extend(ticket_comments)
        actions.extend(build_actions(ticket, len(ticket_comments), rng))
    ensure_action_coverage(actions)
    refresh_agent_status(agents, tickets, now)
    world = World(customers, agents, tickets, comments, actions, now)
    validate(world)
    return world


def insert_rows(database, table: str, columns: tuple[str, ...], rows: list[list]) -> None:
    width = len(columns)
    for row in rows:
        require(len(row) == width, f"{table} row does not match {columns}")
    for start in range(0, len(rows), 80):
        with database.batch() as batch:
            batch.insert(table, list(columns), rows[start:start + 80])


def insert_world(database, world: World) -> None:
    insert_rows(database, "Customers", Customer.COLUMNS, [customer.row() for customer in world.customers])
    insert_rows(database, "Agents", Agent.COLUMNS, [agent.row() for agent in world.agents])
    insert_rows(database, "Tickets", Ticket.COLUMNS, [ticket.row() for ticket in world.tickets])
    insert_rows(database, "TicketComments", Comment.COLUMNS, [comment.row() for comment in world.comments])
    insert_rows(database, "AssistantActions", Action.COLUMNS, [action.row() for action in world.actions])
    print(
        "Seeded "
        f"{len(world.customers)} customers, {len(world.agents)} agents, "
        f"{len(world.tickets)} tickets, {len(world.comments)} comments, "
        f"{len(world.actions)} assistant actions.",
        flush=True,
    )


def main() -> None:
    world = build_world()
    print(
        f"world ok customers={len(world.customers)} agents={len(world.agents)} "
        f"tickets={len(world.tickets)} comments={len(world.comments)} "
        f"actions={len(world.actions)}",
        flush=True,
    )


if __name__ == "__main__":
    main()
