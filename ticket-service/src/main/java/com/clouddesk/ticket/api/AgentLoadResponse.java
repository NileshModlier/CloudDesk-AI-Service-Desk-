package com.clouddesk.ticket.api;

public record AgentLoadResponse(
    String agentId,
    String displayName,
    String email,
    String role,
    String team,
    String status,
    long maxConcurrent,
    long openCount) {
}
