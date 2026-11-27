package com.clouddesk.ticket.event;

import com.clouddesk.ticket.config.TicketProperties;
import com.clouddesk.ticket.domain.Ticket;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.google.cloud.spring.pubsub.core.PubSubTemplate;
import java.util.Map;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Component
public class PubSubTicketEventPublisher implements TicketEvents {

  private static final Logger log = LoggerFactory.getLogger(PubSubTicketEventPublisher.class);

  private final PubSubTemplate pubSubTemplate;
  private final TicketProperties properties;
  private final ObjectMapper objectMapper;

  public PubSubTicketEventPublisher(
      PubSubTemplate pubSubTemplate,
      TicketProperties properties,
      ObjectMapper objectMapper) {
    this.pubSubTemplate = pubSubTemplate;
    this.properties = properties;
    this.objectMapper = objectMapper;
  }

  @Override
  public void created(Ticket ticket) {
    publish(properties.createdTopic(), "ticket.created", ticket);
  }

  @Override
  public void updated(Ticket ticket) {
    publish(properties.updatedTopic(), "ticket.updated", ticket);
  }

  private void publish(String topic, String eventType, Ticket ticket) {
    TicketEvent event = new TicketEvent(
        eventType,
        ticket.ticketId(),
        ticket.customerId(),
        ticket.queue(),
        ticket.status(),
        ticket.agentId());
    try {
      Future<?> published = pubSubTemplate.publish(topic, objectMapper.writeValueAsString(event), Map.of("eventType", eventType));
      published.get(10, TimeUnit.SECONDS);
    } catch (JsonProcessingException ex) {
      log.error("Pub/Sub publish failed for {}", ticket.ticketId(), ex);
      throw new EventPublishException("The ticket was saved but the event was not published", ticket.ticketId(), ex);
    } catch (InterruptedException ex) {
      Thread.currentThread().interrupt();
      log.error("Pub/Sub publish failed for {}", ticket.ticketId(), ex);
      throw new EventPublishException("The ticket was saved but the event was not published", ticket.ticketId(), ex);
    } catch (RuntimeException | ExecutionException | TimeoutException ex) {
      log.error("Pub/Sub publish failed for {}", ticket.ticketId(), ex);
      throw new EventPublishException("The ticket was saved but the event was not published", ticket.ticketId(), ex);
    }
  }
}
