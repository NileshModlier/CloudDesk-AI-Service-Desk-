package com.clouddesk.ticket.domain;

public record AgentSummary(
    String agentId,
    String displayName,
    String email,
    String role,
    String team,
    String status,
    long maxConcurrent) {
}
