package com.clouddesk.ticket.api;

import com.clouddesk.ticket.domain.AgentLoad;
import com.clouddesk.ticket.domain.AgentSummary;
import com.clouddesk.ticket.domain.CustomerTicket;
import com.clouddesk.ticket.domain.QueuePage;
import com.clouddesk.ticket.domain.Ticket;
import com.clouddesk.ticket.domain.TicketComment;
import java.util.List;

public final class TicketMapper {

  private TicketMapper() {
  }

  public static TicketResponse toResponse(Ticket ticket) {
    List<CommentResponse> comments = ticket.comments().stream().map(TicketMapper::toResponse).toList();
    return new TicketResponse(
        ticket.customerId(),
        ticket.ticketId(),
        ticket.agentId(),
        ticket.subject(),
        ticket.description(),
        ticket.status(),
        ticket.priority(),
        ticket.priorityRank(),
        ticket.channel(),
        ticket.category(),
        ticket.queue(),
        ticket.createdAt(),
        ticket.updatedAt(),
        ticket.resolvedAt(),
        ticket.closedAt(),
        comments);
  }

  public static AgentResponse toResponse(AgentSummary agent) {
    return new AgentResponse(
        agent.agentId(),
        agent.displayName(),
        agent.email(),
        agent.role(),
        agent.team(),
        agent.status(),
        agent.maxConcurrent());
  }

  public static AgentLoadResponse toResponse(AgentLoad agent) {
    return new AgentLoadResponse(
        agent.agentId(),
        agent.displayName(),
        agent.email(),
        agent.role(),
        agent.team(),
        agent.status(),
        agent.maxConcurrent(),
        agent.openCount());
  }

  public static CustomerTicketResponse toResponse(CustomerTicket ticket) {
    return new CustomerTicketResponse(
        ticket.customerId(),
        ticket.ticketId(),
        ticket.subject(),
        ticket.agentId(),
        ticket.category(),
        ticket.priority(),
        ticket.queue(),
        ticket.status(),
        ticket.createdAt());
  }

  public static CommentResponse toResponse(TicketComment comment) {
    return new CommentResponse(
        comment.commentId(),
        comment.authorType(),
        comment.authorId(),
        comment.body(),
        comment.internal(),
        comment.createdAt());
  }

  public static QueueResponse toResponse(QueuePage page) {
    return new QueueResponse(
        page.queue(),
        page.status(),
        page.limit(),
        page.tickets().stream().map(ticket -> new QueueTicketResponse(
            ticket.customerId(),
            ticket.ticketId(),
            ticket.subject(),
            ticket.agentId(),
            ticket.channel(),
            ticket.category(),
            ticket.priority(),
            ticket.priorityRank(),
            ticket.queue(),
            ticket.status(),
            ticket.createdAt())).toList());
  }
}
