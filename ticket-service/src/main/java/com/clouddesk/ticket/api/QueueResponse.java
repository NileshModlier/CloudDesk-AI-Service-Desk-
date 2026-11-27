package com.clouddesk.ticket.api;

import java.util.List;

public record QueueResponse(String queue, String status, int limit, List<QueueTicketResponse> tickets) {
}
