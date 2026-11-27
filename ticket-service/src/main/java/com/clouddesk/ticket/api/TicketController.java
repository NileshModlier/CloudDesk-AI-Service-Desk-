package com.clouddesk.ticket.api;

import com.clouddesk.ticket.domain.NewComment;
import com.clouddesk.ticket.domain.NewTicket;
import com.clouddesk.ticket.domain.Ticket;
import com.clouddesk.ticket.service.TicketService;
import jakarta.validation.Valid;
import java.net.URI;
import java.util.List;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api")
public class TicketController {

  private final TicketService tickets;

  public TicketController(TicketService tickets) {
    this.tickets = tickets;
  }

  @PostMapping("/tickets")
  public ResponseEntity<TicketResponse> create(@Valid @RequestBody CreateTicketRequest request) {
    Ticket ticket = tickets.create(new NewTicket(
        request.customerId(),
        request.subject(),
        request.description(),
        request.queue(),
        request.priority(),
        request.channel(),
        request.category()));
    return ResponseEntity.created(URI.create("/api/tickets/" + ticket.ticketId())).body(TicketMapper.toResponse(ticket));
  }

  @GetMapping("/agents")
  public List<AgentResponse> agents() {
    return tickets.listAgents().stream().map(TicketMapper::toResponse).toList();
  }

  @GetMapping("/agents/workload")
  public List<AgentLoadResponse> workload() {
    return tickets.agentWorkload().stream().map(TicketMapper::toResponse).toList();
  }

  @GetMapping("/customers/{customerId}/tickets")
  public List<CustomerTicketResponse> customerTickets(@PathVariable String customerId) {
    return tickets.listCustomerTickets(customerId).stream().map(TicketMapper::toResponse).toList();
  }

  @GetMapping("/tickets/{ticketId}")
  public TicketResponse get(@PathVariable String ticketId) {
    return TicketMapper.toResponse(tickets.get(ticketId));
  }

  @GetMapping("/queues/{queue}")
  public QueueResponse list(
      @PathVariable String queue,
      @RequestParam(required = false) String status,
      @RequestParam(required = false) Integer limit) {
    return TicketMapper.toResponse(tickets.listQueue(queue, status, limit));
  }

  @PostMapping("/tickets/{ticketId}/comments")
  public ResponseEntity<CommentResponse> comment(
      @PathVariable String ticketId,
      @Valid @RequestBody AddCommentRequest request) {
    CommentResponse comment = TicketMapper.toResponse(tickets.addComment(ticketId, new NewComment(
        request.authorType(),
        request.authorId(),
        request.body(),
        request.internal() != null && request.internal())));
    return ResponseEntity.created(URI.create("/api/tickets/" + ticketId + "/comments/" + comment.commentId())).body(comment);
  }

  @PatchMapping("/tickets/{ticketId}/status")
  public TicketResponse status(@PathVariable String ticketId, @Valid @RequestBody UpdateStatusRequest request) {
    return TicketMapper.toResponse(tickets.updateStatus(ticketId, request.status()));
  }

  @PatchMapping("/tickets/{ticketId}/assignee")
  public TicketResponse assign(@PathVariable String ticketId, @Valid @RequestBody AssignAgentRequest request) {
    return TicketMapper.toResponse(tickets.assign(ticketId, request.agentId()));
  }

  @PatchMapping("/tickets/{ticketId}/queue")
  public TicketResponse queue(@PathVariable String ticketId, @Valid @RequestBody UpdateQueueRequest request) {
    return TicketMapper.toResponse(tickets.updateQueue(ticketId, request.queue(), request.category()));
  }

  @PatchMapping("/tickets/{ticketId}/priority")
  public TicketResponse priority(@PathVariable String ticketId, @Valid @RequestBody UpdatePriorityRequest request) {
    return TicketMapper.toResponse(tickets.updatePriority(ticketId, request.priority()));
  }
}
