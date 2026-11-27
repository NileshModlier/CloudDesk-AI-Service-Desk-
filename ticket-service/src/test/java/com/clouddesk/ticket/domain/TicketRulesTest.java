package com.clouddesk.ticket.domain;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Instant;
import java.util.List;
import org.junit.jupiter.api.Test;

class TicketRulesTest {

  private final TicketRules rules = new TicketRules();
  private static final String CUSTOMER = "11111111-1111-4111-8111-111111111111";
  private static final String AGENT = "22222222-2222-4222-8222-222222222222";

  @Test
  void highPriorityRanksSecond() {
    NewTicket ticket = rules.normalizeNewTicket(new NewTicket(
        CUSTOMER, " Subject ", " Details ", " billing ", " high ", " email ", " invoice "));
    assertEquals("billing", ticket.queue());
    assertEquals("invoice", ticket.category());
    assertEquals(2, TicketVocabulary.rank(ticket.priority()));
  }

  @Test
  void categoryMustBelongToQueue() {
    FieldValidationException error = assertThrows(FieldValidationException.class, () -> rules.normalizeNewTicket(
        new NewTicket(CUSTOMER, "Subject", "Details", "billing", "low", "email", "outage")));
    assertTrue(error.fields().get("category").contains("invoice"));
  }

  @Test
  void resolvedRequiresAnAgentAndOpenClearsTimes() {
    Ticket unassigned = ticket("new", null, null, null);
    FieldValidationException error = assertThrows(
        FieldValidationException.class, () -> rules.planStatus(unassigned, "resolved"));
    assertEquals("status", error.fields().keySet().iterator().next());

    Instant resolvedAt = Instant.parse("2026-01-01T00:00:00Z");
    Ticket assigned = ticket("resolved", AGENT, resolvedAt, null);
    StatusChange opened = rules.planStatus(assigned, "open");
    assertEquals("open", opened.status());
    assertNull(opened.resolvedAt());
    assertNull(opened.closedAt());
  }

  @Test
  void closingKeepsAnEarlierResolution() {
    Instant resolvedAt = Instant.parse("2026-01-01T00:00:00Z");
    StatusChange closed = rules.planStatus(ticket("resolved", AGENT, resolvedAt, null), "closed");
    assertEquals(resolvedAt, closed.resolvedAt());
    assertFalse(closed.closedAt().isBefore(resolvedAt));
  }

  @Test
  void assigningANewTicketOpensIt() {
    AssignmentChange change = rules.planAssignment(ticket("new", null, null, null), AGENT);
    assertEquals("open", change.status());
    assertEquals(AGENT, change.agentId());
    assertEquals("pending", rules.planAssignment(ticket("pending", AGENT, null, null), AGENT).status());
  }

  @Test
  void newStatusRejectsAnAssignedTicket() {
    assertThrows(FieldValidationException.class, () -> rules.planStatus(ticket("open", AGENT, null, null), "new"));
  }

  @Test
  void commentAuthorsFollowTheTicket() {
    Ticket unassigned = ticket("new", null, null, null);
    NewComment customer = rules.normalizeComment(new NewComment("customer", CUSTOMER, "Hello", false));
    rules.validateComment(unassigned, customer);

    FieldValidationException internal = assertThrows(FieldValidationException.class, () -> rules.normalizeComment(
        new NewComment("customer", CUSTOMER, "Hello", true)));
    assertTrue(internal.fields().containsKey("internal"));

    FieldValidationException agent = assertThrows(FieldValidationException.class, () -> rules.validateComment(
        unassigned, rules.normalizeComment(new NewComment("agent", AGENT, "Note", true))));
    assertEquals("agent comments require the assigned agent", agent.fields().get("authorId"));

    FieldValidationException system = assertThrows(FieldValidationException.class, () -> rules.normalizeComment(
        new NewComment("system", AGENT, "Note", false)));
    assertTrue(system.fields().containsKey("authorId"));
  }

  @Test
  void limitRejectsValuesOutsideTheCap() {
    assertEquals(50, rules.limit(null, 50, 100));
    assertEquals(10, rules.limit(10, 50, 100));
    assertThrows(FieldValidationException.class, () -> rules.limit(101, 50, 100));
    assertThrows(FieldValidationException.class, () -> rules.limit(0, 50, 100));
  }

  private static Ticket ticket(String status, String agentId, Instant resolvedAt, Instant closedAt) {
    return new Ticket(
        CUSTOMER,
        "44444444-4444-4444-8444-444444444444",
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
        resolvedAt,
        closedAt,
        List.of());
  }
}
