package com.clouddesk.ticket.domain;

import java.time.Instant;

public record TicketComment(
    String commentId,
    String authorType,
    String authorId,
    String body,
    boolean internal,
    Instant createdAt) {
}
