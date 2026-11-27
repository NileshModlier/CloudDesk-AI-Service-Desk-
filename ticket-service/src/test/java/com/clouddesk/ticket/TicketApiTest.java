package com.clouddesk.ticket;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import com.clouddesk.ticket.api.CommentResponse;
import com.clouddesk.ticket.api.ErrorResponse;
import com.clouddesk.ticket.api.QueueResponse;
import com.clouddesk.ticket.api.TicketResponse;
import com.clouddesk.ticket.event.TicketEvent;
import com.clouddesk.ticket.support.EmulatorSchema;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.google.cloud.spanner.DatabaseClient;
import com.google.cloud.spanner.Mutation;
import com.google.cloud.spanner.Value;
import com.google.cloud.spring.pubsub.PubSubAdmin;
import com.google.cloud.spring.pubsub.core.PubSubTemplate;
import com.google.cloud.spring.pubsub.support.AcknowledgeablePubsubMessage;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.function.Supplier;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PubSubEmulatorContainer;
import org.testcontainers.containers.SpannerEmulatorContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Testcontainers
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class TicketApiTest {

  private static final String CUSTOMER = "11111111-1111-4111-8111-111111111111";
  private static final String AGENT = "22222222-2222-4222-8222-222222222222";
  private static final String INACTIVE = "33333333-3333-4333-8333-333333333333";
  private static final String CREATED_SUBSCRIPTION = "ticket-created-it";
  private static final String UPDATED_SUBSCRIPTION = "ticket-updated-it";

  @Container
  static final SpannerEmulatorContainer SPANNER = new SpannerEmulatorContainer(
      DockerImageName.parse("gcr.io/cloud-spanner-emulator/emulator:1.5.59"))
      .withStartupTimeout(Duration.ofMinutes(3));

  @Container
  static final PubSubEmulatorContainer PUBSUB = new PubSubEmulatorContainer(
      DockerImageName.parse("gcr.io/google.com/cloudsdktool/google-cloud-cli:emulators"))
      .withStartupTimeout(Duration.ofMinutes(3));

  static {
    SPANNER.start();
    PUBSUB.start();
  }

  @DynamicPropertySource
  static void emulator(DynamicPropertyRegistry registry) throws Exception {
    SPANNER.start();
    PUBSUB.start();
    registry.add("spring.cloud.gcp.project-id", () -> EmulatorSchema.PROJECT);
    registry.add("spring.cloud.gcp.spanner.instance-id", () -> EmulatorSchema.INSTANCE);
    registry.add("spring.cloud.gcp.spanner.database", () -> EmulatorSchema.DATABASE);
    registry.add("spring.cloud.gcp.spanner.emulator.enabled", () -> "true");
    registry.add("spring.cloud.gcp.spanner.emulator-host", SPANNER::getEmulatorGrpcEndpoint);
    registry.add("spring.cloud.gcp.pubsub.emulator-host", PUBSUB::getEmulatorEndpoint);
    registry.add("clouddesk.tickets.manage-topics", () -> "true");
    EmulatorSchema.create(SPANNER.getEmulatorGrpcEndpoint());
  }

  @Autowired
  private TestRestTemplate http;

  @Autowired
  @Qualifier("databaseClientProvider")
  private Supplier<DatabaseClient> databaseClient;

  @Autowired
  private PubSubAdmin pubSubAdmin;

  @Autowired
  private PubSubTemplate pubSubTemplate;

  @Autowired
  private ObjectMapper objectMapper;

  private final List<TicketEvent> createdEvents = new ArrayList<>();
  private final List<TicketEvent> updatedEvents = new ArrayList<>();

  @BeforeAll
  void seed() {
    databaseClient.get().write(List.of(
        customer(CUSTOMER, "active", "ada@example.com", "Ada Lovelace"),
        customer(INACTIVE, "inactive", "inactive@example.com", "Inactive Customer"),
        Mutation.newInsertBuilder("Agents")
            .set("AgentId").to(AGENT)
            .set("DisplayName").to("Maya Chen")
            .set("Email").to("maya@example.com")
            .set("Role").to("senior")
            .set("Team").to("billing")
            .set("Status").to("available")
            .set("MaxConcurrent").to(16)
            .set("CreatedAt").to(Value.COMMIT_TIMESTAMP)
            .set("UpdatedAt").to(Value.COMMIT_TIMESTAMP)
            .build()));
    pubSubAdmin.createSubscription(CREATED_SUBSCRIPTION, "ticket.created");
    pubSubAdmin.createSubscription(UPDATED_SUBSCRIPTION, "ticket.updated");
  }

  @Test
  void ticketLifecyclePublishesAfterCommit() throws Exception {
    ResponseEntity<TicketResponse> created = http.postForEntity("/api/tickets", request(CUSTOMER), TicketResponse.class);
    assertThat(created.getStatusCode()).isEqualTo(HttpStatus.CREATED);
    TicketResponse ticket = created.getBody();
    assertThat(ticket).isNotNull();
    assertThat(ticket.status()).isEqualTo("new");
    assertThat(ticket.agentId()).isNull();
    assertThat(ticket.priorityRank()).isEqualTo(2);
    assertThat(ticket.createdAt()).isNotNull();
    assertThat(created.getHeaders().getLocation().getPath()).endsWith("/api/tickets/" + ticket.ticketId());

    awaitCreated(ticket.ticketId());

    ResponseEntity<TicketResponse> loaded = http.getForEntity("/api/tickets/{id}", TicketResponse.class, ticket.ticketId());
    assertThat(loaded.getStatusCode()).isEqualTo(HttpStatus.OK);
    assertThat(loaded.getBody().description()).contains("April invoice");
    assertThat(loaded.getBody().comments()).isEmpty();

    ResponseEntity<QueueResponse> queue = http.getForEntity(
        "/api/queues/billing?status=new&limit=50", QueueResponse.class);
    assertThat(queue.getBody().tickets()).extracting(item -> item.ticketId()).contains(ticket.ticketId());
    assertThat(queue.getBody().tickets().getFirst().subject()).isEqualTo("Invoice does not match the purchase order");

    ResponseEntity<CommentResponse> comment = http.postForEntity(
        "/api/tickets/{id}/comments",
        Map.of("authorType", "customer", "authorId", CUSTOMER, "body", "We are checking the ledger."),
        CommentResponse.class,
        ticket.ticketId());
    assertThat(comment.getStatusCode()).isEqualTo(HttpStatus.CREATED);
    assertThat(comment.getBody().authorType()).isEqualTo("customer");
    assertThat(comment.getBody().internal()).isFalse();
    assertThat(comment.getBody().createdAt()).isNotNull();
    awaitUpdated(ticket.ticketId(), "new");

    ResponseEntity<ErrorResponse> tooSoon = http.exchange(
        "/api/tickets/{id}/status",
        HttpMethod.PATCH,
        new HttpEntity<>(Map.of("status", "resolved")),
        ErrorResponse.class,
        ticket.ticketId());
    assertThat(tooSoon.getStatusCode()).isEqualTo(HttpStatus.BAD_REQUEST);
    assertThat(tooSoon.getBody().fields()).containsKey("status");

    ResponseEntity<TicketResponse> assigned = http.exchange(
        "/api/tickets/{id}/assignee",
        HttpMethod.PATCH,
        new HttpEntity<>(Map.of("agentId", AGENT)),
        TicketResponse.class,
        ticket.ticketId());
    assertThat(assigned.getStatusCode()).isEqualTo(HttpStatus.OK);
    assertThat(assigned.getBody().status()).isEqualTo("open");
    assertThat(assigned.getBody().agentId()).isEqualTo(AGENT);
    awaitUpdated(ticket.ticketId(), "open");

    ResponseEntity<QueueResponse> stillNew = http.getForEntity(
        "/api/queues/billing?status=new", QueueResponse.class);
    assertThat(stillNew.getBody().tickets()).extracting(item -> item.ticketId()).doesNotContain(ticket.ticketId());
    ResponseEntity<QueueResponse> open = http.getForEntity(
        "/api/queues/billing?status=open", QueueResponse.class);
    assertThat(open.getBody().tickets()).extracting(item -> item.ticketId()).contains(ticket.ticketId());

    ResponseEntity<CommentResponse> note = http.postForEntity(
        "/api/tickets/{id}/comments",
        Map.of("authorType", "agent", "authorId", AGENT, "body", "Looking at the ledger.", "internal", true),
        CommentResponse.class,
        ticket.ticketId());
    assertThat(note.getStatusCode()).isEqualTo(HttpStatus.CREATED);
    assertThat(note.getBody().internal()).isTrue();

    ResponseEntity<TicketResponse> resolved = http.exchange(
        "/api/tickets/{id}/status",
        HttpMethod.PATCH,
        new HttpEntity<>(Map.of("status", "resolved")),
        TicketResponse.class,
        ticket.ticketId());
    assertThat(resolved.getStatusCode()).isEqualTo(HttpStatus.OK);
    assertThat(resolved.getBody().status()).isEqualTo("resolved");
    assertThat(resolved.getBody().resolvedAt()).isNotNull();
    assertThat(resolved.getBody().closedAt()).isNull();
    assertThat(resolved.getBody().comments()).hasSize(2);
    awaitUpdated(ticket.ticketId(), "resolved");

    ResponseEntity<QueueResponse> resolvedQueue = http.getForEntity(
        "/api/queues/billing?status=resolved", QueueResponse.class);
    assertThat(resolvedQueue.getBody().tickets()).extracting(item -> item.ticketId()).contains(ticket.ticketId());
  }

  @Test
  void rejectsInvalidRequests() {
    ResponseEntity<ErrorResponse> missingSubject = http.postForEntity(
        "/api/tickets",
        Map.of(
            "customerId", CUSTOMER,
            "description", "Details",
            "queue", "billing",
            "priority", "high",
            "channel", "email",
            "category", "invoice"),
        ErrorResponse.class);
    assertThat(missingSubject.getStatusCode()).isEqualTo(HttpStatus.BAD_REQUEST);
    assertThat(missingSubject.getBody().error()).isEqualTo("validation_error");
    assertThat(missingSubject.getBody().fields()).containsKey("subject");

    ResponseEntity<ErrorResponse> badQueue = http.postForEntity(
        "/api/tickets",
        Map.of(
            "customerId", CUSTOMER,
            "subject", "Subject",
            "description", "Details",
            "queue", "nowhere",
            "priority", "high",
            "channel", "email",
            "category", "invoice"),
        ErrorResponse.class);
    assertThat(badQueue.getStatusCode()).isEqualTo(HttpStatus.BAD_REQUEST);
    assertThat(badQueue.getBody().fields()).containsKey("queue");

    ResponseEntity<ErrorResponse> queue = http.getForEntity("/api/queues/nowhere", ErrorResponse.class);
    assertThat(queue.getStatusCode()).isEqualTo(HttpStatus.BAD_REQUEST);

    ResponseEntity<ErrorResponse> limit = http.getForEntity("/api/queues/billing?limit=500", ErrorResponse.class);
    assertThat(limit.getStatusCode()).isEqualTo(HttpStatus.BAD_REQUEST);
    assertThat(limit.getBody().fields()).containsKey("limit");

    ResponseEntity<ErrorResponse> missing = http.getForEntity(
        "/api/tickets/{id}", ErrorResponse.class, "44444444-4444-4444-8444-444444444444");
    assertThat(missing.getStatusCode()).isEqualTo(HttpStatus.NOT_FOUND);
    assertThat(missing.getBody().error()).isEqualTo("not_found");

    ResponseEntity<ErrorResponse> inactive = http.postForEntity("/api/tickets", request(INACTIVE), ErrorResponse.class);
    assertThat(inactive.getStatusCode()).isEqualTo(HttpStatus.BAD_REQUEST);
    assertThat(inactive.getBody().fields().get("customerId")).isEqualTo("customer must be active");

    ResponseEntity<ErrorResponse> unknownCustomer = http.postForEntity(
        "/api/tickets",
        request("55555555-5555-4555-8555-555555555555"),
        ErrorResponse.class);
    assertThat(unknownCustomer.getStatusCode()).isEqualTo(HttpStatus.NOT_FOUND);

    ResponseEntity<ErrorResponse> unknownAgent = http.exchange(
        "/api/tickets/{id}/assignee",
        HttpMethod.PATCH,
        new HttpEntity<>(Map.of("agentId", "66666666-6666-4666-8666-666666666666")),
        ErrorResponse.class,
        "44444444-4444-4444-8444-444444444444");
    assertThat(unknownAgent.getStatusCode()).isEqualTo(HttpStatus.NOT_FOUND);
  }

  private void awaitCreated(String ticketId) {
    await().atMost(Duration.ofSeconds(20)).pollInterval(Duration.ofMillis(300)).until(() -> {
      drain();
      return createdEvents.stream().anyMatch(event -> ticketId.equals(event.ticketId())
          && "ticket.created".equals(event.eventType())
          && "new".equals(event.status())
          && event.agentId() == null);
    });
  }

  private void awaitUpdated(String ticketId, String status) {
    await().atMost(Duration.ofSeconds(20)).pollInterval(Duration.ofMillis(300)).until(() -> {
      drain();
      return updatedEvents.stream().anyMatch(event -> ticketId.equals(event.ticketId())
          && "ticket.updated".equals(event.eventType())
          && status.equals(event.status()));
    });
  }

  private void drain() throws Exception {
    createdEvents.addAll(pull(CREATED_SUBSCRIPTION));
    updatedEvents.addAll(pull(UPDATED_SUBSCRIPTION));
  }

  private List<TicketEvent> pull(String subscription) throws Exception {
    List<AcknowledgeablePubsubMessage> messages = pubSubTemplate.pull(subscription, 10, true);
    List<TicketEvent> events = new ArrayList<>();
    for (AcknowledgeablePubsubMessage message : messages) {
      String json = message.getPubsubMessage().getData().toStringUtf8();
      TicketEvent event = objectMapper.readValue(json, TicketEvent.class);
      assertThat(message.getPubsubMessage().getAttributesMap()).containsEntry("eventType", event.eventType());
      events.add(event);
      message.ack().get();
    }
    return events;
  }

  private static Map<String, String> request(String customerId) {
    return Map.of(
        "customerId", customerId,
        "subject", "Invoice does not match the purchase order",
        "description", "The April invoice is missing the support line.",
        "queue", "billing",
        "priority", "high",
        "channel", "email",
        "category", "invoice");
  }

  private static Mutation customer(String id, String status, String email, String name) {
    return Mutation.newInsertBuilder("Customers")
        .set("CustomerId").to(id)
        .set("DisplayName").to(name)
        .set("Email").to(email)
        .set("Company").to("Analytical Engines")
        .set("Phone").to("+1-555-0100")
        .set("Tier").to("business")
        .set("Status").to(status)
        .set("CreatedAt").to(Value.COMMIT_TIMESTAMP)
        .set("UpdatedAt").to(Value.COMMIT_TIMESTAMP)
        .build();
  }
}
