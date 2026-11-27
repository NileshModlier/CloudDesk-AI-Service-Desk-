package com.clouddesk.ticket.event;

public class EventPublishException extends RuntimeException {

  private final String ticketId;

  public EventPublishException(String message, String ticketId, Throwable cause) {
    super(message, cause);
    this.ticketId = ticketId;
  }

  public String ticketId() {
    return ticketId;
  }
}
