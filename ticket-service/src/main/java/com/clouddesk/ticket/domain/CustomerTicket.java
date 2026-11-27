package com.clouddesk.ticket.domain;

import java.time.Instant;

public record CustomerTicket(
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
