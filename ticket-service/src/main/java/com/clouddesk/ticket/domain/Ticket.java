package com.clouddesk.ticket.domain;

import java.time.Instant;
import java.util.List;

public record Ticket(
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
    List<TicketComment> comments) {

  public Ticket {
    comments = comments == null ? List.of() : List.copyOf(comments);
  }
}
