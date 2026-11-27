package com.clouddesk.ticket.domain;

public record NewComment(String authorType, String authorId, String body, boolean internal) {
}
