package com.clouddesk.ticket.api;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record CreateTicketRequest(
    @NotBlank String customerId,
    @NotBlank @Size(max = 500) String subject,
    @NotBlank @Size(max = 20000) String description,
    @NotBlank String queue,
    @NotBlank String priority,
    @NotBlank String channel,
    @NotBlank String category) {
}
