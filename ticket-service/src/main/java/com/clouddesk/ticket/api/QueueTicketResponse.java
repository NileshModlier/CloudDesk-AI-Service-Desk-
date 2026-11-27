package com.clouddesk.ticket.api;

import java.time.Instant;

public record QueueTicketResponse(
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
