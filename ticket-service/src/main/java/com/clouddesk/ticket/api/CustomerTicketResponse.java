package com.clouddesk.ticket.api;

import java.time.Instant;

public record CustomerTicketResponse(
    String customerId,
    String ticketId,
    String subject,
    String agentId,
    String category,
    String priority,
    String queue,
    String status,
    Instant createdAt) {
}
