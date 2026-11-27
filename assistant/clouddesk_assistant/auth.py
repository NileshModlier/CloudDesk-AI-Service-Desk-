def can_review(agent: dict | None, ticket: dict) -> bool:
    if not agent:
        return False
    role = agent.get("role")
    if role == "supervisor":
        return True
    if role == "senior":
        return agent.get("team") == ticket.get("queue")
    if role == "agent":
        return bool(ticket.get("agentId")) and ticket.get("agentId") == agent.get("agentId")
    return False
