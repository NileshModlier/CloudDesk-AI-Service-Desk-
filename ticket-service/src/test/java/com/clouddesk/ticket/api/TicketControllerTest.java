package com.clouddesk.ticket.api;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.clouddesk.ticket.domain.AgentLoad;
import com.clouddesk.ticket.domain.AgentSummary;
import com.clouddesk.ticket.domain.FieldValidationException;
import com.clouddesk.ticket.domain.NewTicket;
import com.clouddesk.ticket.domain.QueuePage;
import com.clouddesk.ticket.domain.ResourceNotFoundException;
import com.clouddesk.ticket.domain.Ticket;
import com.clouddesk.ticket.event.EventPublishException;
import com.clouddesk.ticket.service.TicketService;
import java.time.Instant;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(controllers = {TicketController.class, HealthController.class})
@Import(ApiExceptionHandler.class)
class TicketControllerTest {

  private static final String TICKET_ID = "44444444-4444-4444-8444-444444444444";

  @Autowired
  private MockMvc mockMvc;

  @MockitoBean
  private TicketService tickets;

  @Test
  void createReturnsCreated() throws Exception {
    when(tickets.create(any(NewTicket.class))).thenReturn(sample());
    mockMvc.perform(post("/api/tickets")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"customerId":"11111111-1111-4111-8111-111111111111","subject":"Subject","description":"Details","queue":"billing","priority":"high","channel":"email","category":"invoice"}
                """))
        .andExpect(status().isCreated())
        .andExpect(jsonPath("$.ticketId").value(TICKET_ID))
        .andExpect(jsonPath("$.status").value("new"));
  }

  @Test
  void missingSubjectIsRejectedBeforeTheService() throws Exception {
    mockMvc.perform(post("/api/tickets")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"customerId":"11111111-1111-4111-8111-111111111111","description":"Details","queue":"billing","priority":"high","channel":"email","category":"invoice"}
                """))
        .andExpect(status().isBadRequest())
        .andExpect(jsonPath("$.error").value("validation_error"))
        .andExpect(jsonPath("$.fields.subject").exists());
    verifyNoInteractions(tickets);
  }

  @Test
  void missingTicketIsNotFound() throws Exception {
    when(tickets.get(TICKET_ID)).thenThrow(new ResourceNotFoundException("Ticket was not found"));
    mockMvc.perform(get("/api/tickets/{id}", TICKET_ID))
        .andExpect(status().isNotFound())
        .andExpect(jsonPath("$.error").value("not_found"));
  }

  @Test
  void fieldErrorsUseTheValidationShape() throws Exception {
    when(tickets.get(any())).thenThrow(FieldValidationException.of("ticketId", "ticketId must be a uuid v4"));
    mockMvc.perform(get("/api/tickets/not-a-uuid"))
        .andExpect(status().isBadRequest())
        .andExpect(jsonPath("$.fields.ticketId").value("ticketId must be a uuid v4"));
  }

  @Test
  void emptyQueueIsOk() throws Exception {
    when(tickets.listQueue("billing", null, null)).thenReturn(new QueuePage("billing", null, 50, List.of()));
    mockMvc.perform(get("/api/queues/billing"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.tickets").isEmpty())
        .andExpect(jsonPath("$.limit").value(50));
  }

  @Test
  void badLimitIsAValidationError() throws Exception {
    mockMvc.perform(get("/api/queues/billing").param("limit", "abc"))
        .andExpect(status().isBadRequest())
        .andExpect(jsonPath("$.fields.limit").exists());
  }

  @Test
  void unpublishedEventIsUnavailable() throws Exception {
    when(tickets.create(any(NewTicket.class))).thenThrow(new EventPublishException(
        "The ticket was saved but the event was not published", TICKET_ID, new RuntimeException("down")));
    mockMvc.perform(post("/api/tickets")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"customerId":"11111111-1111-4111-8111-111111111111","subject":"Subject","description":"Details","queue":"billing","priority":"high","channel":"email","category":"invoice"}
                """))
        .andExpect(status().isServiceUnavailable())
        .andExpect(jsonPath("$.error").value("unavailable"))
        .andExpect(jsonPath("$.ticketId").value(TICKET_ID));
  }

  @Test
  void healthIsOk() throws Exception {
    mockMvc.perform(get("/health"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.status").value("ok"))
        .andExpect(jsonPath("$.service").value("ticket"));
  }

  @Test
  void agentsAreListed() throws Exception {
    when(tickets.listAgents()).thenReturn(List.of(new AgentSummary(
        "22222222-2222-4222-8222-222222222222",
        "Maya Chen",
        "maya.chen@clouddesk.example",
        "senior",
        "billing",
        "available",
        16)));
    mockMvc.perform(get("/api/agents"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$[0].displayName").value("Maya Chen"))
        .andExpect(jsonPath("$[0].role").value("senior"));
  }

  @Test
  void workloadAndPriorityAreExposed() throws Exception {
    when(tickets.agentWorkload()).thenReturn(List.of(new AgentLoad(
        "22222222-2222-4222-8222-222222222222",
        "Maya Chen",
        "maya.chen@clouddesk.example",
        "senior",
        "billing",
        "available",
        16,
        2)));
    mockMvc.perform(get("/api/agents/workload"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$[0].openCount").value(2));

    when(tickets.updatePriority(TICKET_ID, "urgent")).thenReturn(sample());
    mockMvc.perform(patch("/api/tickets/{id}/priority", TICKET_ID)
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"priority\":\"urgent\"}"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.ticketId").value(TICKET_ID));
  }

  private static Ticket sample() {
    return new Ticket(
        "11111111-1111-4111-8111-111111111111",
        TICKET_ID,
        null,
        "Subject",
        "Details",
        "new",
        "high",
        2,
        "email",
        "invoice",
        "billing",
        Instant.parse("2026-01-01T00:00:00Z"),
        Instant.parse("2026-01-01T00:00:00Z"),
        null,
        null,
        List.of());
  }
}
