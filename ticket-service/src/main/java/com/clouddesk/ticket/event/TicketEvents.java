package com.clouddesk.ticket.event;

import com.clouddesk.ticket.domain.Ticket;

public interface TicketEvents {

  void created(Ticket ticket);

  void updated(Ticket ticket);
}
