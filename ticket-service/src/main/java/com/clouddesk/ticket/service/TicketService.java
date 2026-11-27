package com.clouddesk.ticket.service;

import com.clouddesk.ticket.config.TicketProperties;
import com.clouddesk.ticket.domain.AgentLoad;
import com.clouddesk.ticket.domain.AgentSummary;
import com.clouddesk.ticket.domain.CustomerTicket;
import com.clouddesk.ticket.domain.NewComment;
import com.clouddesk.ticket.domain.NewTicket;
import com.clouddesk.ticket.domain.QueuePage;
import com.clouddesk.ticket.domain.QueuePlacement;
import com.clouddesk.ticket.domain.ResourceNotFoundException;
import com.clouddesk.ticket.domain.Ticket;
import com.clouddesk.ticket.domain.TicketComment;
import com.clouddesk.ticket.domain.TicketRules;
import com.clouddesk.ticket.event.TicketEvents;
import com.clouddesk.ticket.store.TicketStore;
import java.util.List;
import java.util.Map;
import org.springframework.stereotype.Service;

@Service
public class TicketService {

  private final TicketStore store;
  private final TicketEvents events;
  private final TicketRules rules;
  private final TicketProperties properties;

  public TicketService(TicketStore store, TicketEvents events, TicketRules rules, TicketProperties properties) {
    this.store = store;
    this.events = events;
    this.rules = rules;
    this.properties = properties;
  }

  public Ticket create(NewTicket raw) {
    NewTicket ticket = rules.normalizeNewTicket(raw);
    Ticket saved = store.insert(ticket);
    events.created(saved);
    return saved;
  }

  public List<AgentSummary> listAgents() {
    return store.listAgents();
  }

  public List<CustomerTicket> listCustomerTickets(String customerId) {
    return store.listCustomerTickets(rules.requireUuid("customerId", customerId));
  }

  public List<AgentLoad> agentWorkload() {
    Map<String, Long> counts = store.countWorkload();
    return store.listAgents().stream()
        .map(agent -> new AgentLoad(
            agent.agentId(),
            agent.displayName(),
            agent.email(),
            agent.role(),
            agent.team(),
            agent.status(),
            agent.maxConcurrent(),
            counts.getOrDefault(agent.agentId(), 0L)))
        .toList();
  }

  public Ticket get(String ticketId) {
    String id = rules.requireUuid("ticketId", ticketId);
    return store.find(id).orElseThrow(() -> new ResourceNotFoundException("Ticket was not found"));
  }

  public QueuePage listQueue(String queue, String status, Integer limit) {
    String normalizedQueue = rules.requireQueue(queue);
    String normalizedStatus = status == null || status.isBlank() ? null : rules.requireStatus(status);
    int applied = rules.limit(limit, properties.defaultLimit(), properties.maxLimit());
    return new QueuePage(normalizedQueue, normalizedStatus, applied, store.listQueue(normalizedQueue, normalizedStatus, applied));
  }

  public TicketComment addComment(String ticketId, NewComment raw) {
    String id = rules.requireUuid("ticketId", ticketId);
    NewComment comment = rules.normalizeComment(raw);
    TicketComment saved = store.addComment(id, current -> {
      rules.validateComment(current, comment);
      return comment;
    });
    events.updated(store.find(id).orElseThrow(() -> new ResourceNotFoundException("Ticket was not found")));
    return saved;
  }

  public Ticket updateStatus(String ticketId, String status) {
    String id = rules.requireUuid("ticketId", ticketId);
    String normalized = rules.requireStatus(status);
    Ticket updated = store.updateStatus(id, current -> rules.planStatus(current, normalized));
    events.updated(updated);
    return updated;
  }

  public Ticket assign(String ticketId, String agentId) {
    String id = rules.requireUuid("ticketId", ticketId);
    String agent = rules.requireUuid("agentId", agentId);
    Ticket updated = store.assign(id, agent, rules::planAssignment);
    events.updated(updated);
    return updated;
  }

  public Ticket updateQueue(String ticketId, String queue, String category) {
    String id = rules.requireUuid("ticketId", ticketId);
    QueuePlacement placement = rules.requirePlacement(queue, category);
    Ticket updated = store.updateQueue(id, placement.queue(), placement.category());
    events.updated(updated);
    return updated;
  }

  public Ticket updatePriority(String ticketId, String priority) {
    String id = rules.requireUuid("ticketId", ticketId);
    String normalized = rules.requirePriority(priority);
    Ticket updated = store.updatePriority(id, normalized);
    events.updated(updated);
    return updated;
  }
}
