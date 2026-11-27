package com.clouddesk.ticket.domain;

public record AgentLoad(
    String agentId,
    String displayName,
    String email,
    String role,
    String team,
    String status,
    long maxConcurrent,
    long openCount) {
}
