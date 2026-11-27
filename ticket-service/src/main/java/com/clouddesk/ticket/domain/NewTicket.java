package com.clouddesk.ticket.domain;

public record NewTicket(
    String customerId,
    String subject,
    String description,
    String queue,
    String priority,
    String channel,
    String category) {
}
