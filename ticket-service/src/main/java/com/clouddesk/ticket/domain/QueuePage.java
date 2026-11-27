package com.clouddesk.ticket.domain;

import java.util.List;

public record QueuePage(String queue, String status, int limit, List<QueueTicket> tickets) {

  public QueuePage {
    tickets = tickets == null ? List.of() : List.copyOf(tickets);
  }
}
