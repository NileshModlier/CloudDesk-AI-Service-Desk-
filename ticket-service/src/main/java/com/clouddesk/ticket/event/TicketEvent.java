package com.clouddesk.ticket.event;

public record TicketEvent(
    String eventType,
    String ticketId,
    String customerId,
    String queue,
    String status,
    String agentId) {
}
