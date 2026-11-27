package com.clouddesk.ticket.api;

import jakarta.validation.constraints.NotBlank;

public record UpdatePriorityRequest(@NotBlank String priority) {
}
