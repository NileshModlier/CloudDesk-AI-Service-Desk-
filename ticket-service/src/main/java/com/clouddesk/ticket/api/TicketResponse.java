package com.clouddesk.ticket.api;

import java.time.Instant;
import java.util.List;

public record TicketResponse(
    String customerId,
    String ticketId,
    String agentId,
    String subject,
    String description,
    String status,
    String priority,
    long priorityRank,
    String channel,
    String category,
    String queue,
    Instant createdAt,
    Instant updatedAt,
    Instant resolvedAt,
    Instant closedAt,
    List<CommentResponse> comments) {
}
