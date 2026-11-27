"""Checks for the CloudDesk Spanner schema, seed, indexes, and interleaved reads."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from google.cloud import spanner

from spanner.constants import (
    ACTION_STATUSES,
    ACTION_TYPES,
    AGENT_COUNT,
    ASSIGNED_STATUSES,
    AUTHOR_TYPES,
    BUSY_THRESHOLD,
    CHANNEL_QUOTAS,
    CUSTOMER_COUNT,
    CUSTOMER_STATUSES,
    INACTIVE_CUSTOMERS,
    MODEL_NAME,
    PRIORITY_QUOTAS,
    PRIORITY_RANK,
    QUEUE_QUOTAS,
    STATUS_QUOTAS,
    TICKET_COUNT,
    TIER_QUOTAS,
)
from spanner.seed import World

PROBE_CUSTOMER = "00000000-0000-4000-8000-0000000000c1"
PROBE_TICKET = "00000000-0000-4000-8000-000000000071"
PROBE_COMMENT = "00000000-0000-4000-8000-000000000072"
PROBE_ACTION = "00000000-0000-4000-8000-000000000073"
MISSING_CUSTOMER = "00000000-0000-4000-8000-000000000099"
MISSING_TICKET = "00000000-0000-4000-8000-000000000098"
MISSING_AGENT = "00000000-0000-4000-8000-000000000097"
PAST = "TIMESTAMP '2024-06-01T00:00:00Z'"

INDEXES = {
    "QueueStatus": {
        "unique": False,
        "null_filtered": False,
        "parent": None,
        "keys": (
            ("Queue", "ASC"),
            ("Status", "ASC"),
            ("PriorityRank", "ASC"),
            ("CreatedAt", "ASC"),
        ),
        "storing": {"Subject", "AgentId", "Channel", "Category", "Priority"},
    },
    "TicketLookup": {
        "unique": True,
        "null_filtered": False,
        "parent": None,
        "keys": (("TicketId", "ASC"),),
        "storing": {
            "Status", "Priority", "Subject", "Queue", "AgentId", "Channel",
            "CreatedAt", "UpdatedAt",
        },
    },
    "AgentWorkload": {
        "unique": False,
        "null_filtered": True,
        "parent": None,
        "keys": (
            ("AgentId", "ASC"),
            ("Status", "ASC"),
            ("PriorityRank", "ASC"),
        ),
        "storing": {"Subject", "Queue", "Priority", "Channel", "UpdatedAt"},
    },
    "CustomerTickets": {
        "unique": False,
        "null_filtered": False,
        "parent": "Customers",
        "keys": (
            ("CustomerId", "ASC"),
            ("Status", "ASC"),
            ("CreatedAt", "DESC"),
        ),
        "storing": {"Subject", "Priority", "PriorityRank", "Queue", "AgentId"},
    },
}
PRIMARY_KEY = ("CustomerId", "TicketId")


class CheckFailure(RuntimeError):
    """A schema, seed, or query check did not hold."""


def query(database, sql: str, params=None, param_types=None, query_mode=None):
    try:
        with database.snapshot() as snapshot:
            result = snapshot.execute_sql(
                sql,
                params=params,
                param_types=param_types,
                query_mode=query_mode,
            )
            rows = list(result)
            return rows, result
    except CheckFailure:
        raise
    except Exception as exc:
        raise CheckFailure(f"query failed: {exc}\n{sql}") from exc


def rows(database, sql: str, params=None, param_types=None) -> list:
    found, _result = query(database, sql, params, param_types)
    return found


def scalar(database, sql: str, params=None, param_types=None):
    found = rows(database, sql, params, param_types)
    if len(found) != 1:
        raise CheckFailure(f"expected one row, found {len(found)}:\n{sql}")
    return found[0][0]


def strings(*names: str) -> dict:
    return {name: spanner.param_types.STRING for name in names}


def norm_time(value) -> datetime:
    if not isinstance(value, datetime):
        raise CheckFailure(f"expected a timestamp, found {value!r}")
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).replace(microsecond=0)


def same(actual, expected) -> bool:
    if isinstance(actual, datetime) or isinstance(expected, datetime):
        return norm_time(actual) == norm_time(expected)
    if isinstance(actual, float) or isinstance(expected, float):
        if actual is None or expected is None:
            return actual is expected
        return abs(float(actual) - float(expected)) < 1e-6
    return actual == expected


def index_source(index_name: str) -> str:
    """Table hint that forces a secondary index on this emulator.

    The emulator refuses a null-filtered index unless its extra check is disabled.
    That hint is emulator-only and is not part of the application query.
    """
    if index_name == "AgentWorkload":
        return (
            "Tickets@{FORCE_INDEX=AgentWorkload, "
            "spanner_emulator.disable_query_null_filtered_index_check=true}"
        )
    return f"Tickets@{{FORCE_INDEX={index_name}}}"


def assert_same_rows(left: list, right: list, label: str) -> None:
    if len(left) != len(right):
        raise CheckFailure(f"{label}: {len(left)} rows versus {len(right)} rows")
    for index, (actual, expected) in enumerate(zip(left, right)):
        if len(actual) != len(expected) or any(not same(a, b) for a, b in zip(actual, expected)):
            raise CheckFailure(
                f"{label}: row {index} differs\n  index path: {actual}\n  base path: {expected}"
            )


def grouped(database, sql: str) -> dict:
    return {row[0]: row[1] for row in rows(database, sql)}


def check(condition: bool, message: str) -> None:
    if not condition:
        raise CheckFailure(message)


def check_counts(database, world: World) -> None:
    print("  counts and quotas", flush=True)
    expected = {
        "Customers": (len(world.customers), CUSTOMER_COUNT),
        "Agents": (len(world.agents), AGENT_COUNT),
        "Tickets": (len(world.tickets), TICKET_COUNT),
        "TicketComments": (len(world.comments), None),
        "AssistantActions": (len(world.actions), None),
    }
    for table, (world_count, exact) in expected.items():
        stored = scalar(database, f"SELECT COUNT(*) FROM {table}")
        check(stored == world_count, f"{table} stored {stored}, seed built {world_count}")
        if exact is not None:
            check(stored == exact, f"{table} count {stored} != {exact}")
    check(scalar(database, "SELECT COUNT(*) FROM TicketComments") >= TICKET_COUNT, "missing comments")
    check(scalar(database, "SELECT COUNT(*) FROM AssistantActions") >= TICKET_COUNT * 3, "missing actions")
    comparisons = (
        ("SELECT Tier, COUNT(*) FROM Customers GROUP BY Tier", dict(TIER_QUOTAS)),
        ("SELECT Status, COUNT(*) FROM Customers GROUP BY Status", {"active": 47, "inactive": INACTIVE_CUSTOMERS}),
        ("SELECT Status, COUNT(*) FROM Tickets GROUP BY Status", dict(STATUS_QUOTAS)),
        ("SELECT Priority, COUNT(*) FROM Tickets GROUP BY Priority", dict(PRIORITY_QUOTAS)),
        ("SELECT Queue, COUNT(*) FROM Tickets GROUP BY Queue", dict(QUEUE_QUOTAS)),
        ("SELECT Channel, COUNT(*) FROM Tickets GROUP BY Channel", dict(CHANNEL_QUOTAS)),
    )
    for sql, expected_counts in comparisons:
        actual = grouped(database, sql)
        check(actual == expected_counts, f"quota mismatch for {sql}: {actual}")


def check_readback(database, world: World) -> None:
    print("  read back a row from each table", flush=True)
    samples = (
        ("Customers", world.customers[0].COLUMNS, "CustomerId = @id", {"id": world.customers[0].customer_id}, world.customers[0].row()),
        ("Agents", world.agents[0].COLUMNS, "AgentId = @id", {"id": world.agents[0].agent_id}, world.agents[0].row()),
        (
            "Tickets",
            world.tickets[0].COLUMNS,
            "CustomerId = @customer_id AND TicketId = @ticket_id",
            {"customer_id": world.tickets[0].customer_id, "ticket_id": world.tickets[0].ticket_id},
            world.tickets[0].row(),
        ),
        (
            "TicketComments",
            world.comments[0].COLUMNS,
            "CustomerId = @customer_id AND TicketId = @ticket_id AND CommentId = @comment_id",
            {
                "customer_id": world.comments[0].customer_id,
                "ticket_id": world.comments[0].ticket_id,
                "comment_id": world.comments[0].comment_id,
            },
            world.comments[0].row(),
        ),
        (
            "AssistantActions",
            world.actions[0].COLUMNS,
            "CustomerId = @customer_id AND TicketId = @ticket_id AND ActionId = @action_id",
            {
                "customer_id": world.actions[0].customer_id,
                "ticket_id": world.actions[0].ticket_id,
                "action_id": world.actions[0].action_id,
            },
            world.actions[0].row(),
        ),
    )
    for table, columns, predicate, params, expected in samples:
        sql = f"SELECT {', '.join(columns)} FROM {table} WHERE {predicate}"
        found = rows(database, sql, params, strings(*params))
        check(len(found) == 1, f"{table} sample was not found")
        for column, actual, wanted in zip(columns, found[0], expected, strict=True):
            if not same(actual, wanted):
                raise CheckFailure(f"{table}.{column} is {actual!r}, expected {wanted!r}")


def check_realism(database) -> None:
    print("  realistic ticket lifecycle", flush=True)
    bad_rank = scalar(
        database,
        """
        SELECT COUNT(*) FROM Tickets
        WHERE PriorityRank != CASE Priority
          WHEN 'urgent' THEN 1
          WHEN 'high' THEN 2
          WHEN 'medium' THEN 3
          WHEN 'low' THEN 4
          ELSE -1
        END
        """,
    )
    check(bad_rank == 0, "PriorityRank does not match Priority")
    bad_time = scalar(
        database,
        """
        SELECT COUNT(*) FROM Tickets
        WHERE CreatedAt > UpdatedAt
           OR (Status = 'resolved' AND (ResolvedAt IS NULL OR ClosedAt IS NOT NULL OR AgentId IS NULL OR ResolvedAt != UpdatedAt))
           OR (Status = 'closed' AND (ResolvedAt IS NULL OR ClosedAt IS NULL OR AgentId IS NULL OR ClosedAt != UpdatedAt OR ResolvedAt > ClosedAt))
           OR (Status IN ('new', 'open', 'pending', 'in_progress', 'waiting_on_customer')
               AND (ResolvedAt IS NOT NULL OR ClosedAt IS NOT NULL))
        """,
    )
    check(bad_time == 0, "ticket status timestamps are inconsistent")
    assignment = rows(
        database,
        """
        SELECT Status, AgentId IS NULL AS Unassigned, COUNT(*) AS Total
        FROM Tickets
        GROUP BY Status, Unassigned
        """,
    )
    by_status: dict[str, dict[bool, int]] = {}
    for status, unassigned, total in assignment:
        by_status.setdefault(status, {})[unassigned] = total
    check(by_status["new"] == {True: 15}, f"new tickets should all be unassigned, found {by_status['new']}")
    for status in ASSIGNED_STATUSES:
        check(False in by_status[status] and True not in by_status[status], f"{status} tickets include an unassigned row")
    check(True in by_status["open"] and False in by_status["open"], "open tickets are not mixed between the queue and agents")
    inactive_open = scalar(
        database,
        """
        SELECT COUNT(*)
        FROM Tickets AS t
        JOIN Customers AS c ON c.CustomerId = t.CustomerId
        WHERE c.Status = 'inactive' AND t.Status != 'closed'
        """,
    )
    check(inactive_open == 0, "an inactive customer still has an open ticket")
    bad_category = scalar(
        database,
        """
        SELECT COUNT(*) FROM Tickets
        WHERE (Queue = 'billing' AND Category NOT IN ('invoice', 'payment', 'subscription', 'refund'))
           OR (Queue = 'technical' AND Category NOT IN ('outage', 'api', 'performance', 'bug'))
           OR (Queue = 'account' AND Category NOT IN ('user_admin', 'profile', 'company_settings'))
           OR (Queue = 'access' AND Category NOT IN ('sso', 'password', 'mfa', 'permissions'))
           OR (Queue = 'general' AND Category NOT IN ('question', 'feedback', 'other'))
        """,
    )
    check(bad_category == 0, "a ticket category is outside its queue")
    unknown_author = scalar(
        database,
        """
        SELECT COUNT(*) FROM TicketComments
        WHERE AuthorType NOT IN ('customer', 'agent', 'assistant', 'system')
           OR (AuthorType = 'customer' AND IsInternal)
           OR (AuthorType = 'system' AND (AuthorId IS NOT NULL OR IsInternal))
        """,
    )
    check(unknown_author == 0, "a comment breaks the author rules")
    authors = set(grouped(database, "SELECT AuthorType, COUNT(*) FROM TicketComments GROUP BY AuthorType"))
    check({"customer", "agent", "system"} <= authors <= set(AUTHOR_TYPES), f"comment authors are {authors}")
    action_types = set(grouped(database, "SELECT ActionType, COUNT(*) FROM AssistantActions GROUP BY ActionType"))
    action_statuses = set(grouped(database, "SELECT Status, COUNT(*) FROM AssistantActions GROUP BY Status"))
    check(action_types == set(ACTION_TYPES), f"action types are {action_types}")
    check(action_statuses == set(ACTION_STATUSES), f"action statuses are {action_statuses}")
    check(
        set(grouped(database, "SELECT Status, COUNT(*) FROM Customers GROUP BY Status")) <= set(CUSTOMER_STATUSES),
        "unexpected customer status",
    )
    waiting_comments = rows(
        database,
        """
        SELECT t.TicketId, c.AuthorType, c.CreatedAt, c.CommentId
        FROM Tickets AS t
        JOIN TicketComments AS c
          ON c.CustomerId = t.CustomerId AND c.TicketId = t.TicketId
        WHERE t.Status = 'waiting_on_customer' AND NOT c.IsInternal
        """,
    )
    latest_public: dict[str, tuple] = {}
    for ticket_id, author_type, created_at, comment_id in waiting_comments:
        current = latest_public.get(ticket_id)
        candidate = (norm_time(created_at), comment_id, author_type)
        if current is None or candidate[:2] > current[:2]:
            latest_public[ticket_id] = candidate
    waiting_tickets = scalar(
        database,
        "SELECT COUNT(*) FROM Tickets WHERE Status = 'waiting_on_customer'",
    )
    check(len(latest_public) == waiting_tickets, "a waiting ticket has no public comment")
    bad_waiting = [ticket_id for ticket_id, latest in latest_public.items() if latest[2] != "agent"]
    check(not bad_waiting, f"waiting tickets do not end with a public agent reply: {bad_waiting[:5]}")
    agents = rows(
        database,
        """
        SELECT
          a.DisplayName,
          a.Status,
          a.MaxConcurrent,
          (SELECT COUNT(*) FROM Tickets AS t
            WHERE t.AgentId = a.AgentId
              AND t.Status IN ('open', 'in_progress')) AS LiveLoad,
          (SELECT COUNT(*) FROM Tickets AS t
            WHERE t.AgentId = a.AgentId
              AND t.Status IN ('open', 'in_progress', 'pending', 'waiting_on_customer')) AS Workload,
          (SELECT COUNT(*) FROM Tickets AS t WHERE t.AgentId = a.AgentId) AS Historical
        FROM Agents AS a
        """,
    )
    check(len(agents) == AGENT_COUNT, "agent count changed")
    for name, status, capacity, live_load, workload, historical in agents:
        check(historical >= 1, f"{name} has no tickets")
        check(live_load <= capacity, f"{name} has {live_load} live tickets and capacity {capacity}")
        if workload >= BUSY_THRESHOLD:
            expected = "busy"
        elif workload == 0:
            expected = "away"
        else:
            expected = "available"
        check(status == expected, f"{name} is {status}, workload {workload} implies {expected}")
    outside_team = scalar(
        database,
        """
        SELECT COUNT(*)
        FROM Tickets AS t
        JOIN Agents AS a ON a.AgentId = t.AgentId
        WHERE a.Team != t.Queue AND a.Role != 'supervisor'
        """,
    )
    check(outside_team == 0, "an agent is assigned outside their team")


def blank(value):
    if value is None or value == "":
        return None
    return value


def check_catalog(database) -> None:
    print("  schema catalog", flush=True)
    parents = {
        row[0]: (blank(row[1]), blank(row[2]))
        for row in rows(
            database,
            """
            SELECT TABLE_NAME, PARENT_TABLE_NAME, ON_DELETE_ACTION
            FROM INFORMATION_SCHEMA.TABLES
            WHERE TABLE_NAME IN (
              'Customers', 'Agents', 'Tickets', 'TicketComments', 'AssistantActions'
            )
            """,
        )
    }
    expected_parents = {
        "Customers": (None, "NO ACTION"),
        "Agents": (None, "NO ACTION"),
        "Tickets": ("Customers", "CASCADE"),
        "TicketComments": ("Tickets", "CASCADE"),
        "AssistantActions": ("Tickets", "CASCADE"),
    }
    for table, expected in expected_parents.items():
        actual = parents.get(table)
        check(actual is not None, f"{table} is missing from INFORMATION_SCHEMA")
        parent, action = actual
        expected_parent, expected_action = expected
        check(parent == expected_parent, f"{table} parent is {parent}, expected {expected_parent}")
        if expected_action == "NO ACTION":
            check(action in (None, "NO ACTION"), f"{table} delete action is {action}")
        else:
            check(action == expected_action, f"{table} delete action is {action}, expected {expected_action}")

    indexes = {
        row[0]: {
            "unique": row[1],
            "null_filtered": row[2],
            "parent": blank(row[3]),
        }
        for row in rows(
            database,
            """
            SELECT INDEX_NAME, IS_UNIQUE, IS_NULL_FILTERED, PARENT_TABLE_NAME
            FROM INFORMATION_SCHEMA.INDEXES
            WHERE TABLE_NAME = 'Tickets' AND INDEX_TYPE = 'INDEX'
            """,
        )
    }
    columns: dict[str, list[tuple]] = {name: [] for name in INDEXES}
    for index_name, column_name, ordinal, ordering in rows(
        database,
        """
        SELECT INDEX_NAME, COLUMN_NAME, ORDINAL_POSITION, COLUMN_ORDERING
        FROM INFORMATION_SCHEMA.INDEX_COLUMNS
        WHERE TABLE_NAME = 'Tickets'
          AND INDEX_NAME IN ('QueueStatus', 'TicketLookup', 'AgentWorkload', 'CustomerTickets')
        """,
    ):
        columns[index_name].append((ordinal, column_name, ordering))

    for name, expected in INDEXES.items():
        actual = indexes.get(name)
        check(actual is not None, f"index {name} is missing")
        check(actual["unique"] == expected["unique"], f"{name} unique flag is {actual['unique']}")
        check(
            actual["null_filtered"] == expected["null_filtered"],
            f"{name} null-filtered flag is {actual['null_filtered']}",
        )
        check(actual["parent"] == expected["parent"], f"{name} parent is {actual['parent']}")
        key_rows = sorted(
            (ordinal, column_name, ordering)
            for ordinal, column_name, ordering in columns[name]
            if ordinal is not None
        )
        stored = {
            column_name
            for ordinal, column_name, _ordering in columns[name]
            if ordinal is None
        }
        actual_keys = [(column_name, ordering) for _ordinal, column_name, ordering in key_rows]
        declared = list(expected["keys"])
        check(
            actual_keys[:len(declared)] == declared,
            f"{name} key is {actual_keys}, expected prefix {declared}",
        )
        remaining = [column for column, _ordering in actual_keys[len(declared):]]
        expected_remaining = [column for column in PRIMARY_KEY if column not in {name for name, _ordering in declared}]
        # Production catalogs append the base primary key. This emulator lists
        # only the key columns written in the DDL.
        check(
            remaining in ([], expected_remaining),
            f"{name} appended key is {remaining}, expected {expected_remaining} or nothing",
        )
        check(stored == expected["storing"], f"{name} STORING columns are {stored}")
        print(f"    {name}: key {actual_keys}, storing {sorted(stored)}", flush=True)


def from_sql(source: str, select: str, where: str, order: str) -> str:
    sql = f"SELECT {select}\nFROM {source}\nWHERE {where}"
    if order:
        sql += f"\nORDER BY {order}"
    return sql


def compare_paths(database, select: str, where: str, order: str, params, param_types, index_name: str) -> None:
    base = from_sql("Tickets@{FORCE_INDEX=_BASE_TABLE}", select, where, order)
    indexed = from_sql("Tickets", select, where, order)
    forced = from_sql(index_source(index_name), select, where, order)
    base_rows = rows(database, base, params, param_types)
    indexed_rows = rows(database, indexed, params, param_types)
    forced_rows = rows(database, forced, params, param_types)
    assert_same_rows(indexed_rows, base_rows, index_name)
    assert_same_rows(forced_rows, base_rows, f"{index_name} forced")
    print(f"    {index_name} matches the base table ({len(forced_rows)} rows)", flush=True)


def check_indexes(database) -> None:
    print("  QueueStatus", flush=True)
    queue_select = (
        "CustomerId, TicketId, Subject, Priority, AgentId, Channel, Category, "
        "CreatedAt, PriorityRank"
    )
    queue_order = "PriorityRank, CreatedAt, CustomerId, TicketId"
    pairs = rows(
        database,
        """
        SELECT Queue, Status, COUNT(*) AS TicketCount
        FROM Tickets
        GROUP BY Queue, Status
        ORDER BY TicketCount DESC
        """,
    )
    check(pairs, "no queue/status pairs")
    seen_queues = set()
    for queue, status, ticket_count in pairs:
        params = {"queue": queue, "status": status}
        types = strings("queue", "status")
        if queue not in seen_queues:
            compare_paths(
                database,
                queue_select,
                "Queue = @queue AND Status = @status",
                queue_order,
                params,
                types,
                "QueueStatus",
            )
            seen_queues.add(queue)
        else:
            found = rows(
                database,
                from_sql("Tickets", queue_select, "Queue = @queue AND Status = @status", queue_order),
                params,
                types,
            )
            check(len(found) == ticket_count, f"{queue}/{status} returned {len(found)} rows, expected {ticket_count}")

    print("  TicketLookup", flush=True)
    lookup_select = (
        "CustomerId, TicketId, Subject, Status, Priority, Queue, AgentId, "
        "Channel, CreatedAt, UpdatedAt"
    )
    sample = rows(database, f"SELECT {lookup_select} FROM Tickets@{{FORCE_INDEX=_BASE_TABLE}}")
    check(len(sample) == TICKET_COUNT, "ticket sample is incomplete")
    for offset in range(0, TICKET_COUNT, 12):
        expected = sample[offset]
        params = {"ticket_id": expected[1]}
        found = rows(
            database,
            from_sql("Tickets", lookup_select, "TicketId = @ticket_id", ""),
            params,
            strings("ticket_id"),
        )
        check(len(found) == 1, f"TicketId {expected[1]} returned {len(found)} rows")
        assert_same_rows(found, [expected], "TicketLookup")
    forced_lookup = rows(
        database,
        from_sql(index_source("TicketLookup"), lookup_select, "TicketId = @ticket_id", ""),
        {"ticket_id": sample[0][1]},
        strings("ticket_id"),
    )
    assert_same_rows(forced_lookup, [sample[0]], "TicketLookup forced")
    print("    TicketLookup matches the base table", flush=True)
    for source in ("Tickets", index_source("TicketLookup"), "Tickets@{FORCE_INDEX=_BASE_TABLE}"):
        missing = rows(
            database,
            from_sql(source, "TicketId", "TicketId = @ticket_id", ""),
            {"ticket_id": MISSING_TICKET},
            strings("ticket_id"),
        )
        check(missing == [], f"{source} returned a row for a missing ticket id")
    description = rows(
        database,
        """
        SELECT Subject, Description
        FROM Tickets
        WHERE TicketId = @ticket_id
        """,
        {"ticket_id": sample[0][1]},
        strings("ticket_id"),
    )
    base_description = rows(
        database,
        """
        SELECT Subject, Description
        FROM Tickets@{FORCE_INDEX=_BASE_TABLE}
        WHERE TicketId = @ticket_id
        """,
        {"ticket_id": sample[0][1]},
        strings("ticket_id"),
    )
    assert_same_rows(description, base_description, "ticket description")

    print("  AgentWorkload", flush=True)
    workload_select = (
        "CustomerId, TicketId, Subject, Queue, Priority, Channel, UpdatedAt, "
        "PriorityRank, Status"
    )
    workload_order = "PriorityRank, CustomerId, TicketId"
    agents = rows(
        database,
        """
        SELECT AgentId, Status, COUNT(*) AS TicketCount
        FROM Tickets
        WHERE AgentId IS NOT NULL
        GROUP BY AgentId, Status
        ORDER BY TicketCount DESC
        """,
    )
    planned_agent = False
    seen_agents = set()
    for agent_id, status, ticket_count in agents:
        if agent_id in seen_agents:
            continue
        seen_agents.add(agent_id)
        params = {"agent_id": agent_id, "status": status}
        types = strings("agent_id", "status")
        if not planned_agent:
            compare_paths(
                database,
                workload_select,
                "AgentId = @agent_id AND Status = @status",
                workload_order,
                params,
                types,
                "AgentWorkload",
            )
            planned_agent = True
        else:
            found = rows(
                database,
                from_sql(
                    "Tickets",
                    workload_select,
                    "AgentId = @agent_id AND Status = @status",
                    workload_order,
                ),
                params,
                types,
            )
            check(len(found) == ticket_count, f"agent workload returned {len(found)}, expected {ticket_count}")
    check(len(seen_agents) == AGENT_COUNT, "not every agent was covered by AgentWorkload")
    unassigned = scalar(database, "SELECT COUNT(*) FROM Tickets WHERE AgentId IS NULL")
    check(unassigned > 0, "seed has no unassigned tickets")
    try:
        rows(
            database,
            """
            SELECT TicketId
            FROM Tickets@{FORCE_INDEX=AgentWorkload}
            WHERE AgentId IS NULL
            """,
        )
    except CheckFailure as exc:
        text = str(exc).lower()
        check(
            "null filtered" in text and "agentworkload" in text,
            f"unassigned AgentWorkload query failed unexpectedly: {exc}",
        )
    else:
        raise CheckFailure("AgentWorkload accepted a query for unassigned tickets")
    print("    AgentWorkload rejects unassigned tickets", flush=True)

    print("  CustomerTickets", flush=True)
    customer_select = (
        "CustomerId, TicketId, Subject, Priority, PriorityRank, Queue, AgentId, "
        "Status, CreatedAt"
    )
    customer_order = "CreatedAt DESC, TicketId"
    groups = rows(
        database,
        """
        SELECT CustomerId, Status, COUNT(*) AS TicketCount
        FROM Tickets
        GROUP BY CustomerId, Status
        ORDER BY TicketCount DESC
        """,
    )
    check(groups, "no customer/status pairs")
    customer_id, status, _ticket_count = groups[0]
    compare_paths(
        database,
        customer_select,
        "CustomerId = @customer_id AND Status = @status",
        customer_order,
        {"customer_id": customer_id, "status": status},
        strings("customer_id", "status"),
        "CustomerTickets",
    )
    inactive = rows(
        database,
        """
        SELECT c.CustomerId
        FROM Customers AS c
        WHERE c.Status = 'inactive'
        ORDER BY c.CustomerId
        LIMIT 1
        """,
    )
    check(inactive, "no inactive customer")
    inactive_rows = rows(
        database,
        from_sql(
            "Tickets",
            customer_select,
            "CustomerId = @customer_id AND Status = 'closed'",
            customer_order,
        ),
        {"customer_id": inactive[0][0]},
        strings("customer_id"),
    )
    inactive_base = rows(
        database,
        from_sql(
            "Tickets@{FORCE_INDEX=_BASE_TABLE}",
            customer_select,
            "CustomerId = @customer_id AND Status = 'closed'",
            customer_order,
        ),
        {"customer_id": inactive[0][0]},
        strings("customer_id"),
    )
    assert_same_rows(inactive_rows, inactive_base, "inactive customer history")
    check(len(inactive_rows) >= 2, "inactive customer does not have closed-ticket history")


def check_interleaved_reads(database) -> None:
    print("  interleaved reads", flush=True)
    customer_id, ticket_count = rows(
        database,
        """
        SELECT CustomerId, COUNT(*) AS TicketCount
        FROM Tickets
        GROUP BY CustomerId
        ORDER BY TicketCount DESC
        LIMIT 1
        """,
    )[0]
    joined = rows(
        database,
        """
        SELECT c.DisplayName, t.TicketId, t.Subject
        FROM Customers AS c
        JOIN Tickets AS t ON t.CustomerId = c.CustomerId
        WHERE c.CustomerId = @customer_id
        ORDER BY t.TicketId
        """,
        {"customer_id": customer_id},
        strings("customer_id"),
    )
    check(len(joined) == ticket_count, "customer join did not return that customer's tickets")
    names = {row[0] for row in joined}
    check(len(names) == 1 and names.pop(), "joined customer name is missing")

    prefix_comments = rows(
        database,
        """
        SELECT TicketId, CommentId, AuthorType
        FROM TicketComments
        WHERE CustomerId = @customer_id
        ORDER BY TicketId, CommentId
        """,
        {"customer_id": customer_id},
        strings("customer_id"),
    )
    ticket_ids = [row[0] for row in rows(
        database,
        "SELECT TicketId FROM Tickets WHERE CustomerId = @customer_id",
        {"customer_id": customer_id},
        strings("customer_id"),
    )]
    per_ticket = []
    for ticket_id in ticket_ids:
        per_ticket.extend(rows(
            database,
            """
            SELECT TicketId, CommentId, AuthorType
            FROM TicketComments
            WHERE CustomerId = @customer_id AND TicketId = @ticket_id
            ORDER BY CommentId
            """,
            {"customer_id": customer_id, "ticket_id": ticket_id},
            strings("customer_id", "ticket_id"),
        ))
    per_ticket.sort()
    check(prefix_comments == per_ticket, "customer-wide comment read does not match per-ticket reads")
    check(prefix_comments, "interleaved comment read was empty")

    prefix_actions = scalar(
        database,
        "SELECT COUNT(*) FROM AssistantActions WHERE CustomerId = @customer_id",
        {"customer_id": customer_id},
        strings("customer_id"),
    )
    action_sum = scalar(
        database,
        """
        SELECT COUNT(*)
        FROM AssistantActions
        WHERE CustomerId = @customer_id
          AND TicketId IN (SELECT TicketId FROM Tickets WHERE CustomerId = @customer_id)
        """,
        {"customer_id": customer_id},
        strings("customer_id"),
    )
    check(prefix_actions == action_sum and prefix_actions > 0, "assistant-action prefix read mismatch")
    print(
        f"    customer {customer_id} has {ticket_count} tickets, "
        f"{len(prefix_comments)} comments, {prefix_actions} actions",
        flush=True,
    )


def assert_rejected(database, fn, needles: tuple[str, ...], label: str) -> None:
    try:
        database.run_in_transaction(fn)
    except CheckFailure:
        raise
    except Exception as exc:
        text = f"{exc.__class__.__name__}: {exc}"
        if any(needle.lower() in text.lower() for needle in needles):
            print(f"    {label}: rejected", flush=True)
            return
        raise CheckFailure(f"{label} was rejected for an unexpected reason: {text}") from exc
    raise CheckFailure(f"{label} was committed")


def check_rejected_writes(database) -> None:
    print("  parent, foreign key, and unique index rejections", flush=True)
    before = scalar(database, "SELECT COUNT(*) FROM Tickets")
    sample = rows(database, "SELECT CustomerId, TicketId FROM Tickets LIMIT 2")
    check(len(sample) == 2, "need two tickets")
    customers = rows(database, "SELECT CustomerId FROM Customers LIMIT 2")
    other_customer = next(row[0] for row in customers if row[0] != sample[0][0])
    source_ticket = sample[0][1]

    def duplicate_ticket(transaction) -> None:
        transaction.execute_update(
            """
            INSERT INTO Tickets (
              CustomerId, TicketId, AgentId, Subject, Description, Status, Priority,
              PriorityRank, Channel, Category, Queue, CreatedAt, UpdatedAt, ResolvedAt, ClosedAt
            )
            SELECT @customer_id, TicketId, AgentId, Subject, Description, Status, Priority,
                   PriorityRank, Channel, Category, Queue, CreatedAt, UpdatedAt, ResolvedAt, ClosedAt
            FROM Tickets
            WHERE TicketId = @ticket_id
            """,
            params={"customer_id": other_customer, "ticket_id": source_ticket},
            param_types=strings("customer_id", "ticket_id"),
        )

    def orphan_ticket(transaction) -> None:
        transaction.execute_update(
            f"""
            INSERT INTO Tickets (
              CustomerId, TicketId, Subject, Description, Status, Priority, PriorityRank,
              Channel, Category, Queue, CreatedAt, UpdatedAt
            ) VALUES (
              @customer_id, @ticket_id, 'Orphan ticket', 'This row has no parent customer.',
              'open', 'low', 4, 'email', 'other', 'general', {PAST}, {PAST}
            )
            """,
            params={"customer_id": MISSING_CUSTOMER, "ticket_id": MISSING_TICKET},
            param_types=strings("customer_id", "ticket_id"),
        )

    def orphan_comment(transaction) -> None:
        transaction.execute_update(
            f"""
            INSERT INTO TicketComments (
              CustomerId, TicketId, CommentId, AuthorType, Body, IsInternal, CreatedAt
            ) VALUES (
              @customer_id, @ticket_id, @comment_id, 'system', 'Orphan comment.', FALSE, {PAST}
            )
            """,
            params={
                "customer_id": sample[0][0],
                "ticket_id": MISSING_TICKET,
                "comment_id": PROBE_COMMENT,
            },
            param_types=strings("customer_id", "ticket_id", "comment_id"),
        )

    def bad_agent(transaction) -> None:
        transaction.execute_update(
            f"""
            INSERT INTO Tickets (
              CustomerId, TicketId, AgentId, Subject, Description, Status, Priority,
              PriorityRank, Channel, Category, Queue, CreatedAt, UpdatedAt
            ) VALUES (
              @customer_id, @ticket_id, @agent_id, 'Bad agent', 'This agent does not exist.',
              'open', 'low', 4, 'email', 'other', 'general', {PAST}, {PAST}
            )
            """,
            params={
                "customer_id": sample[0][0],
                "ticket_id": "00000000-0000-4000-8000-000000000096",
                "agent_id": MISSING_AGENT,
            },
            param_types=strings("customer_id", "ticket_id", "agent_id"),
        )

    assert_rejected(database, duplicate_ticket, ("TicketLookup", "unique", "already exists"), "duplicate TicketId")
    assert_rejected(database, orphan_ticket, ("parent", "not found", "missing"), "ticket without a customer")
    assert_rejected(database, orphan_comment, ("parent", "not found", "missing"), "comment without a ticket")
    assert_rejected(database, bad_agent, ("FK_Tickets_Agent", "foreign key"), "ticket for a missing agent")
    after = scalar(database, "SELECT COUNT(*) FROM Tickets")
    check(before == after == TICKET_COUNT, "a rejected write changed the ticket count")


def check_commit_timestamp_and_cascade(database) -> None:
    print("  commit timestamps and cascade delete", flush=True)

    def insert_probe(transaction) -> None:
        transaction.insert(
            "Customers",
            [
                "CustomerId", "DisplayName", "Email", "Company", "Tier", "Status",
                "CreatedAt", "UpdatedAt",
            ],
            [[
                PROBE_CUSTOMER, "Probe Customer", "probe-timestamp@clouddesk.example",
                "Probe Company", "standard", "active",
                spanner.COMMIT_TIMESTAMP, spanner.COMMIT_TIMESTAMP,
            ]],
        )
        transaction.insert(
            "Tickets",
            [
                "CustomerId", "TicketId", "Subject", "Description", "Status", "Priority",
                "PriorityRank", "Channel", "Category", "Queue", "CreatedAt", "UpdatedAt",
            ],
            [[
                PROBE_CUSTOMER, PROBE_TICKET, "Probe ticket", "Commit timestamp probe.",
                "open", "low", 4, "email", "other", "general",
                spanner.COMMIT_TIMESTAMP, spanner.COMMIT_TIMESTAMP,
            ]],
        )
        transaction.insert(
            "TicketComments",
            [
                "CustomerId", "TicketId", "CommentId", "AuthorType", "Body",
                "IsInternal", "CreatedAt",
            ],
            [[
                PROBE_CUSTOMER, PROBE_TICKET, PROBE_COMMENT, "system", "Probe comment.",
                False, spanner.COMMIT_TIMESTAMP,
            ]],
        )
        transaction.insert(
            "AssistantActions",
            [
                "CustomerId", "TicketId", "ActionId", "ActionType", "Model", "Status",
                "Confidence", "Summary", "CreatedAt",
            ],
            [[
                PROBE_CUSTOMER, PROBE_TICKET, PROBE_ACTION, "classify", MODEL_NAME,
                "applied", 0.91, "Probe action.", spanner.COMMIT_TIMESTAMP,
            ]],
        )

    database.run_in_transaction(insert_probe)
    stamps = [
        norm_time(scalar(
            database,
            "SELECT CreatedAt FROM Customers WHERE CustomerId = @id",
            {"id": PROBE_CUSTOMER},
            strings("id"),
        )),
        norm_time(scalar(
            database,
            "SELECT UpdatedAt FROM Customers WHERE CustomerId = @id",
            {"id": PROBE_CUSTOMER},
            strings("id"),
        )),
        norm_time(scalar(
            database,
            "SELECT CreatedAt FROM Tickets WHERE TicketId = @id",
            {"id": PROBE_TICKET},
            strings("id"),
        )),
        norm_time(scalar(
            database,
            "SELECT CreatedAt FROM TicketComments WHERE CommentId = @id",
            {"id": PROBE_COMMENT},
            strings("id"),
        )),
        norm_time(scalar(
            database,
            "SELECT CreatedAt FROM AssistantActions WHERE ActionId = @id",
            {"id": PROBE_ACTION},
            strings("id"),
        )),
    ]
    check(len(set(stamps)) == 1, f"commit timestamps differ: {stamps}")
    written = stamps[0]
    current = datetime.now(timezone.utc)
    check(
        current - timedelta(minutes=10) <= written <= current + timedelta(minutes=5),
        f"commit timestamp {written.isoformat()} is not the commit time",
    )

    def delete_probe(transaction) -> None:
        transaction.execute_update(
            "DELETE FROM Customers WHERE CustomerId = @id",
            params={"id": PROBE_CUSTOMER},
            param_types=strings("id"),
        )

    database.run_in_transaction(delete_probe)
    for table, column in (
        ("Customers", "CustomerId"),
        ("Tickets", "CustomerId"),
        ("TicketComments", "CustomerId"),
        ("AssistantActions", "CustomerId"),
    ):
        remaining = scalar(
            database,
            f"SELECT COUNT(*) FROM {table} WHERE {column} = @id",
            {"id": PROBE_CUSTOMER},
            strings("id"),
        )
        check(remaining == 0, f"cascade left {remaining} {table} rows for the probe customer")
    check(scalar(database, "SELECT COUNT(*) FROM Customers") == CUSTOMER_COUNT, "customer count did not return to 50")
    check(scalar(database, "SELECT COUNT(*) FROM Tickets") == TICKET_COUNT, "ticket count did not return to 300")
    check(scalar(database, "SELECT COUNT(*) FROM Agents") == AGENT_COUNT, "cascade removed an agent")
    print("    one commit timestamp was stored, then cascade removed the probe tree", flush=True)


def verify(database, world: World) -> None:
    print("Verifying", flush=True)
    check_counts(database, world)
    check_readback(database, world)
    check_realism(database)
    check_catalog(database)
    check_indexes(database)
    check_interleaved_reads(database)
    check_rejected_writes(database)
    check_commit_timestamp_and_cascade(database)
