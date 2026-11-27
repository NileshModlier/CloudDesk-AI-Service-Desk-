package com.clouddesk.ticket.api;

import jakarta.validation.constraints.NotBlank;

public record UpdateQueueRequest(@NotBlank String queue, @NotBlank String category) {
}
