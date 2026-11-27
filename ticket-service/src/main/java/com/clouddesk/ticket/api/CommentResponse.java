package com.clouddesk.ticket.api;

import java.time.Instant;

public record CommentResponse(
    String commentId,
    String authorType,
    String authorId,
    String body,
    boolean internal,
    Instant createdAt) {
}
