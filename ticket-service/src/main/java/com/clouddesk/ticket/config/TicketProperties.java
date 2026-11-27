package com.clouddesk.ticket.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "clouddesk.tickets")
public record TicketProperties(
    String createdTopic,
    String updatedTopic,
    int defaultLimit,
    int maxLimit) {
}
