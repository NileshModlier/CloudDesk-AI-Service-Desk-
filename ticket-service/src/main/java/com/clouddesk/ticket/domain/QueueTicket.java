package com.clouddesk.ticket.domain;

import java.time.Instant;

public record QueueTicket(
    String customerId,
    String ticketId,
    String subject,
    String agentId,
    String channel,
    String category,
    String priority,
    long priorityRank,
    String queue,
    String status,
    Instant createdAt) {
}
