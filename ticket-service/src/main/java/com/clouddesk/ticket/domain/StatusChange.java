package com.clouddesk.ticket.domain;

import java.time.Instant;

public record StatusChange(String status, Instant resolvedAt, Instant closedAt) {
}
