package com.clouddesk.ticket.api;

import jakarta.validation.constraints.NotBlank;

public record AssignAgentRequest(@NotBlank String agentId) {
}
