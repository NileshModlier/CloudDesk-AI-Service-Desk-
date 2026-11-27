package com.clouddesk.ticket.api;

public record AgentResponse(
    String agentId,
    String displayName,
    String email,
    String role,
    String team,
    String status,
    long maxConcurrent) {
}
