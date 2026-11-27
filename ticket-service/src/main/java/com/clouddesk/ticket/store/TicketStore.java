package com.clouddesk.ticket.store;

import com.clouddesk.ticket.domain.AgentSummary;
import com.clouddesk.ticket.domain.AssignmentChange;
import com.clouddesk.ticket.domain.CustomerTicket;
import com.clouddesk.ticket.domain.NewComment;
import com.clouddesk.ticket.domain.NewTicket;
import com.clouddesk.ticket.domain.QueueTicket;
import com.clouddesk.ticket.domain.StatusChange;
import com.clouddesk.ticket.domain.Ticket;
import com.clouddesk.ticket.domain.TicketComment;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.function.BiFunction;
import java.util.function.Function;

public interface TicketStore {

  Ticket insert(NewTicket ticket);

  Optional<Ticket> find(String ticketId);

  List<QueueTicket> listQueue(String queue, String status, int limit);

  List<AgentSummary> listAgents();

  List<CustomerTicket> listCustomerTickets(String customerId);

  Map<String, Long> countWorkload();

  TicketComment addComment(String ticketId, Function<Ticket, NewComment> comment);

  Ticket updateStatus(String ticketId, Function<Ticket, StatusChange> change);

  Ticket assign(String ticketId, String agentId, BiFunction<Ticket, String, AssignmentChange> change);

  Ticket updateQueue(String ticketId, String queue, String category);

  Ticket updatePriority(String ticketId, String priority);
}
