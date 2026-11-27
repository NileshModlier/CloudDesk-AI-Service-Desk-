package com.clouddesk.ticket.api;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record AddCommentRequest(
    @NotBlank String authorType,
    String authorId,
    @NotBlank @Size(max = 20000) String body,
    Boolean internal) {
}
