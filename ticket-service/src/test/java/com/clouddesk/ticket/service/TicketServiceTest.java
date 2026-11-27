package com.clouddesk.ticket.service;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import com.clouddesk.ticket.config.TicketProperties;
import com.clouddesk.ticket.domain.FieldValidationException;
import com.clouddesk.ticket.domain.NewComment;
import com.clouddesk.ticket.domain.NewTicket;
import com.clouddesk.ticket.domain.ResourceNotFoundException;
import com.clouddesk.ticket.domain.Ticket;
import com.clouddesk.ticket.domain.TicketComment;
import com.clouddesk.ticket.domain.TicketRules;
import com.clouddesk.ticket.event.TicketEvents;
import com.clouddesk.ticket.store.TicketStore;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.function.Function;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class TicketServiceTest {

  private static final String CUSTOMER = "11111111-1111-4111-8111-111111111111";
  private static final String AGENT = "22222222-2222-4222-8222-222222222222";
  private static final String TICKET_ID = "44444444-4444-4444-8444-444444444444";

  @Mock
  private TicketStore store;

  @Mock
  private TicketEvents events;

  private TicketService service;

  @BeforeEach
  void setUp() {
    service = new TicketService(store, events, new TicketRules(), new TicketProperties(
        "ticket.created", "ticket.updated", 50, 100));
  }

  @Test
  void createPublishesCreatedOnly() {
    Ticket saved = sample("new", null);
    when(store.insert(any())).thenReturn(saved);

    Ticket created = service.create(new NewTicket(
        CUSTOMER, "Subject", "Details", "billing", "high", "email", "invoice"));

    assertEquals(saved, created);
    verify(events).created(saved);
    verify(events, never()).updated(any());
  }

  @Test
  void invalidCreateDoesNotTouchTheStoreOrEvents() {
    assertThrows(FieldValidationException.class, () -> service.create(new NewTicket(
        CUSTOMER, "Subject", "Details", "nowhere", "high", "email", "invoice")));
    verifyNoInteractions(store, events);
  }

  @Test
  void storeFailureDoesNotPublish() {
    when(store.insert(any())).thenThrow(new ResourceNotFoundException("Customer was not found"));
    assertThrows(ResourceNotFoundException.class, () -> service.create(new NewTicket(
        CUSTOMER, "Subject", "Details", "billing", "high", "email", "invoice")));
    verifyNoInteractions(events);
  }

  @Test
  void resolvingAnUnassignedTicketDoesNotPublish() {
    when(store.updateStatus(eq(TICKET_ID), any())).thenAnswer(invocation -> {
      Function<Ticket, ?> planner = invocation.getArgument(1);
      planner.apply(sample("new", null));
      return sample("resolved", null);
    });

    assertThrows(FieldValidationException.class, () -> service.updateStatus(TICKET_ID, "resolved"));
    verifyNoInteractions(events);
  }

  @Test
  void statusAndAssignmentPublishUpdated() {
    Ticket open = sample("open", AGENT);
    Ticket resolved = sample("resolved", AGENT);
    when(store.assign(eq(TICKET_ID), eq(AGENT), any())).thenReturn(open);
    when(store.updateStatus(eq(TICKET_ID), any())).thenReturn(resolved);

    assertEquals(open, service.assign(TICKET_ID, AGENT));
    assertEquals(resolved, service.updateStatus(TICKET_ID, "resolved"));
    verify(events).updated(open);
    verify(events).updated(resolved);
    verify(events, never()).created(any());
  }

  @Test
  void commentPublishesUpdated() {
    TicketComment comment = new TicketComment("55555555-5555-4555-8555-555555555555", "customer", CUSTOMER, "Hello", false, Instant.parse("2026-01-02T00:00:00Z"));
    Ticket ticket = sample("new", null);
    when(store.addComment(eq(TICKET_ID), any())).thenReturn(comment);
    when(store.find(TICKET_ID)).thenReturn(Optional.of(ticket));

    assertEquals(comment, service.addComment(TICKET_ID, new NewComment("customer", CUSTOMER, "Hello", false)));
    verify(events).updated(ticket);
    verify(events, never()).created(any());
  }

  @Test
  void priorityChangePublishesUpdatedAndABadQueueDoesNot() {
    Ticket updated = sample("open", AGENT);
    when(store.updatePriority(TICKET_ID, "urgent")).thenReturn(updated);

    assertEquals(updated, service.updatePriority(TICKET_ID, "urgent"));
    verify(events).updated(updated);

    assertThrows(FieldValidationException.class, () -> service.updateQueue(TICKET_ID, "billing", "outage"));
    verify(store, never()).updateQueue(any(), any(), any());
    verify(events, times(1)).updated(updated);
  }

  private static Ticket sample(String status, String agentId) {
    return new Ticket(
        CUSTOMER,
        TICKET_ID,
        agentId,
        "Subject",
        "Details",
        status,
        "high",
        2,
        "email",
        "invoice",
        "billing",
        Instant.parse("2026-01-01T00:00:00Z"),
        Instant.parse("2026-01-01T00:00:00Z"),
        "resolved".equals(status) ? Instant.parse("2026-01-03T00:00:00Z") : null,
        null,
        List.of());
  }
}
