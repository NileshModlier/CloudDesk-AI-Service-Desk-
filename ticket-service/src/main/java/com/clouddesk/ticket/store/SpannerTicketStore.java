package com.clouddesk.ticket.store;

import com.clouddesk.ticket.domain.AgentSummary;
import com.clouddesk.ticket.domain.AssignmentChange;
import com.clouddesk.ticket.domain.CustomerTicket;
import com.clouddesk.ticket.domain.FieldValidationException;
import com.clouddesk.ticket.domain.NewComment;
import com.clouddesk.ticket.domain.NewTicket;
import com.clouddesk.ticket.domain.QueueTicket;
import com.clouddesk.ticket.domain.ResourceNotFoundException;
import com.clouddesk.ticket.domain.StatusChange;
import com.clouddesk.ticket.domain.Ticket;
import com.clouddesk.ticket.domain.TicketComment;
import com.clouddesk.ticket.domain.TicketVocabulary;
import com.google.cloud.Timestamp;
import com.google.cloud.spanner.DatabaseClient;
import com.google.cloud.spanner.Key;
import com.google.cloud.spanner.Mutation;
import com.google.cloud.spanner.ReadOnlyTransaction;
import com.google.cloud.spanner.ResultSet;
import com.google.cloud.spanner.SpannerException;
import com.google.cloud.spanner.Statement;
import com.google.cloud.spanner.Struct;
import com.google.cloud.spanner.StructReader;
import com.google.cloud.spanner.TransactionContext;
import com.google.cloud.spanner.Value;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.function.Supplier;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Repository;

@Repository
public class SpannerTicketStore implements TicketStore {

  private static final List<String> TICKET_COLUMNS = List.of(
      "CustomerId",
      "TicketId",
      "AgentId",
      "Subject",
      "Description",
      "Status",
      "Priority",
      "PriorityRank",
      "Channel",
      "Category",
      "Queue",
      "CreatedAt",
      "UpdatedAt",
      "ResolvedAt",
      "ClosedAt");

  private static final String FIND_SQL = """
      SELECT CustomerId, TicketId, AgentId, Subject, Description, Status, Priority,
             PriorityRank, Channel, Category, Queue, CreatedAt, UpdatedAt, ResolvedAt, ClosedAt
      FROM Tickets@{FORCE_INDEX=TicketLookup}
      WHERE TicketId = @ticketId
      """;

  private static final String COMMENT_SQL = """
      SELECT CommentId, AuthorType, AuthorId, Body, IsInternal, CreatedAt
      FROM TicketComments
      WHERE CustomerId = @customerId AND TicketId = @ticketId
      ORDER BY CreatedAt, CommentId
      """;

  private static final String QUEUE_COLUMNS = """
      CustomerId, TicketId, Subject, AgentId, Channel, Category, Priority,
      Queue, Status, PriorityRank, CreatedAt
      """;

  private final DatabaseClient databaseClient;

  public SpannerTicketStore(@Qualifier("databaseClientProvider") Supplier<DatabaseClient> databaseClient) {
    this.databaseClient = databaseClient.get();
  }

  @Override
  public Ticket insert(NewTicket ticket) {
    Struct customer = databaseClient.singleUse().readRow(
        "Customers",
        Key.of(ticket.customerId()),
        List.of("CustomerId", "Status"));
    if (customer == null) {
      throw new ResourceNotFoundException("Customer was not found");
    }
    if (!"active".equals(customer.getString("Status"))) {
      throw FieldValidationException.of("customerId", "customer must be active");
    }
    String ticketId = UUID.randomUUID().toString();
    databaseClient.write(List.of(Mutation.newInsertBuilder("Tickets")
        .set("CustomerId").to(ticket.customerId())
        .set("TicketId").to(ticketId)
        .set("AgentId").to((String) null)
        .set("Subject").to(ticket.subject())
        .set("Description").to(ticket.description())
        .set("Status").to("new")
        .set("Priority").to(ticket.priority())
        .set("PriorityRank").to(TicketVocabulary.rank(ticket.priority()))
        .set("Channel").to(ticket.channel())
        .set("Category").to(ticket.category())
        .set("Queue").to(ticket.queue())
        .set("CreatedAt").to(Value.COMMIT_TIMESTAMP)
        .set("UpdatedAt").to(Value.COMMIT_TIMESTAMP)
        .set("ResolvedAt").to((Timestamp) null)
        .set("ClosedAt").to((Timestamp) null)
        .build()));
    return find(ticketId).orElseThrow(() -> new IllegalStateException("Inserted ticket was not readable"));
  }

  @Override
  public Optional<Ticket> find(String ticketId) {
    try (ReadOnlyTransaction txn = databaseClient.readOnlyTransaction()) {
      Ticket header;
      try (ResultSet rows = txn.executeQuery(Statement.newBuilder(FIND_SQL).bind("ticketId").to(ticketId).build())) {
        if (!rows.next()) {
          return Optional.empty();
        }
        header = mapTicket(rows, List.of());
      }
      return Optional.of(new Ticket(
          header.customerId(),
          header.ticketId(),
          header.agentId(),
          header.subject(),
          header.description(),
          header.status(),
          header.priority(),
          header.priorityRank(),
          header.channel(),
          header.category(),
          header.queue(),
          header.createdAt(),
          header.updatedAt(),
          header.resolvedAt(),
          header.closedAt(),
          readComments(txn, header.customerId(), header.ticketId())));
    }
  }

  @Override
  public List<QueueTicket> listQueue(String queue, String status, int limit) {
    boolean filtered = status != null;
    String sql = filtered
        ? """
        SELECT %s
        FROM Tickets@{FORCE_INDEX=QueueStatus}
        WHERE Queue = @queue AND Status = @status
        ORDER BY PriorityRank, CreatedAt, CustomerId, TicketId
        LIMIT @limit
        """.formatted(QUEUE_COLUMNS)
        : """
        SELECT %s
        FROM Tickets@{FORCE_INDEX=QueueStatus}
        WHERE Queue = @queue
        ORDER BY Status, PriorityRank, CreatedAt, CustomerId, TicketId
        LIMIT @limit
        """.formatted(QUEUE_COLUMNS);
    Statement.Builder statement = Statement.newBuilder(sql).bind("queue").to(queue).bind("limit").to(limit);
    if (filtered) {
      statement.bind("status").to(status);
    }
    List<QueueTicket> tickets = new ArrayList<>();
    try (ResultSet rows = databaseClient.singleUse().executeQuery(statement.build())) {
      while (rows.next()) {
        tickets.add(mapQueue(rows));
      }
    }
    return List.copyOf(tickets);
  }

  @Override
  public List<AgentSummary> listAgents() {
    List<AgentSummary> agents = new ArrayList<>();
    try (ResultSet rows = databaseClient.singleUse().executeQuery(Statement.of("""
        SELECT AgentId, DisplayName, Email, Role, Team, Status, MaxConcurrent
        FROM Agents
        ORDER BY DisplayName
        """))) {
      while (rows.next()) {
        agents.add(new AgentSummary(
            rows.getString("AgentId"),
            rows.getString("DisplayName"),
            rows.getString("Email"),
            rows.getString("Role"),
            rows.getString("Team"),
            rows.getString("Status"),
            rows.getLong("MaxConcurrent")));
      }
    }
    return List.copyOf(agents);
  }

  @Override
  public List<CustomerTicket> listCustomerTickets(String customerId) {
    List<CustomerTicket> tickets = new ArrayList<>();
    Statement statement = Statement.newBuilder("""
        SELECT CustomerId, TicketId, Subject, AgentId, Category, Priority, Queue, Status, CreatedAt
        FROM Tickets
        WHERE CustomerId = @customerId
        ORDER BY CreatedAt DESC, TicketId
        """).bind("customerId").to(customerId).build();
    try (ResultSet rows = databaseClient.singleUse().executeQuery(statement)) {
      while (rows.next()) {
        tickets.add(new CustomerTicket(
            rows.getString("CustomerId"),
            rows.getString("TicketId"),
            rows.getString("Subject"),
            nullableString(rows, "AgentId"),
            rows.getString("Category"),
            rows.getString("Priority"),
            rows.getString("Queue"),
            rows.getString("Status"),
            instant(rows, "CreatedAt")));
      }
    }
    return List.copyOf(tickets);
  }

  @Override
  public Map<String, Long> countWorkload() {
    Map<String, Long> counts = new HashMap<>();
    try (ResultSet rows = databaseClient.singleUse().executeQuery(Statement.of("""
        SELECT AgentId
        FROM Tickets
        WHERE AgentId IS NOT NULL
          AND Status IN ('open', 'in_progress', 'pending', 'waiting_on_customer')
        """))) {
      while (rows.next()) {
        String agentId = rows.getString("AgentId");
        counts.merge(agentId, 1L, Long::sum);
      }
    }
    return Map.copyOf(counts);
  }

  @Override
  public TicketComment addComment(String ticketId, Function<Ticket, NewComment> comment) {
    Ticket current = requireTicket(ticketId);
    String commentId = run(txn -> {
      Ticket locked = readLocked(txn, current.customerId(), current.ticketId());
      NewComment value = comment.apply(locked);
      String id = UUID.randomUUID().toString();
      txn.buffer(Mutation.newInsertBuilder("TicketComments")
          .set("CustomerId").to(locked.customerId())
          .set("TicketId").to(locked.ticketId())
          .set("CommentId").to(id)
          .set("AuthorType").to(value.authorType())
          .set("AuthorId").to(value.authorId())
          .set("Body").to(value.body())
          .set("IsInternal").to(value.internal())
          .set("CreatedAt").to(Value.COMMIT_TIMESTAMP)
          .build());
      txn.buffer(touch(locked));
      return id;
    });
    return find(ticketId).orElseThrow(() -> new ResourceNotFoundException("Ticket was not found"))
        .comments()
        .stream()
        .filter(item -> item.commentId().equals(commentId))
        .findFirst()
        .orElseThrow(() -> new IllegalStateException("Inserted comment was not readable"));
  }

  @Override
  public Ticket updateStatus(String ticketId, Function<Ticket, StatusChange> change) {
    Ticket current = requireTicket(ticketId);
    run(txn -> {
      Ticket locked = readLocked(txn, current.customerId(), current.ticketId());
      StatusChange value = change.apply(locked);
      txn.buffer(Mutation.newUpdateBuilder("Tickets")
          .set("CustomerId").to(locked.customerId())
          .set("TicketId").to(locked.ticketId())
          .set("Status").to(value.status())
          .set("UpdatedAt").to(Value.COMMIT_TIMESTAMP)
          .set("ResolvedAt").to(timestamp(value.resolvedAt()))
          .set("ClosedAt").to(timestamp(value.closedAt()))
          .build());
      return null;
    });
    return requireTicket(ticketId);
  }

  @Override
  public Ticket assign(String ticketId, String agentId, BiFunction<Ticket, String, AssignmentChange> change) {
    Ticket current = requireTicket(ticketId);
    run(txn -> {
      if (txn.readRow("Agents", Key.of(agentId), List.of("AgentId")) == null) {
        throw new ResourceNotFoundException("Agent was not found");
      }
      Ticket locked = readLocked(txn, current.customerId(), current.ticketId());
      AssignmentChange value = change.apply(locked, agentId);
      txn.buffer(Mutation.newUpdateBuilder("Tickets")
          .set("CustomerId").to(locked.customerId())
          .set("TicketId").to(locked.ticketId())
          .set("AgentId").to(value.agentId())
          .set("Status").to(value.status())
          .set("UpdatedAt").to(Value.COMMIT_TIMESTAMP)
          .build());
      return null;
    });
    return requireTicket(ticketId);
  }

  @Override
  public Ticket updateQueue(String ticketId, String queue, String category) {
    Ticket current = requireTicket(ticketId);
    run(txn -> {
      Ticket locked = readLocked(txn, current.customerId(), current.ticketId());
      txn.buffer(Mutation.newUpdateBuilder("Tickets")
          .set("CustomerId").to(locked.customerId())
          .set("TicketId").to(locked.ticketId())
          .set("Queue").to(queue)
          .set("Category").to(category)
          .set("UpdatedAt").to(Value.COMMIT_TIMESTAMP)
          .build());
      return null;
    });
    return requireTicket(ticketId);
  }

  @Override
  public Ticket updatePriority(String ticketId, String priority) {
    Ticket current = requireTicket(ticketId);
    run(txn -> {
      Ticket locked = readLocked(txn, current.customerId(), current.ticketId());
      txn.buffer(Mutation.newUpdateBuilder("Tickets")
          .set("CustomerId").to(locked.customerId())
          .set("TicketId").to(locked.ticketId())
          .set("Priority").to(priority)
          .set("PriorityRank").to(TicketVocabulary.rank(priority))
          .set("UpdatedAt").to(Value.COMMIT_TIMESTAMP)
          .build());
      return null;
    });
    return requireTicket(ticketId);
  }

  private Ticket requireTicket(String ticketId) {
    return find(ticketId).orElseThrow(() -> new ResourceNotFoundException("Ticket was not found"));
  }

  private Ticket readLocked(TransactionContext txn, String customerId, String ticketId) {
    Struct row = txn.readRow("Tickets", Key.of(customerId, ticketId), TICKET_COLUMNS);
    if (row == null) {
      throw new ResourceNotFoundException("Ticket was not found");
    }
    return mapTicket(row, List.of());
  }

  private List<TicketComment> readComments(ReadOnlyTransaction txn, String customerId, String ticketId) {
    List<TicketComment> comments = new ArrayList<>();
    Statement statement = Statement.newBuilder(COMMENT_SQL)
        .bind("customerId").to(customerId)
        .bind("ticketId").to(ticketId)
        .build();
    try (ResultSet rows = txn.executeQuery(statement)) {
      while (rows.next()) {
        comments.add(new TicketComment(
            rows.getString("CommentId"),
            rows.getString("AuthorType"),
            nullableString(rows, "AuthorId"),
            rows.getString("Body"),
            rows.getBoolean("IsInternal"),
            instant(rows, "CreatedAt")));
      }
    }
    return List.copyOf(comments);
  }

  private <T> T run(Function<TransactionContext, T> work) {
    try {
      return databaseClient.readWriteTransaction().run(work::apply);
    } catch (RuntimeException ex) {
      throw unwrap(ex);
    }
  }

  private static RuntimeException unwrap(RuntimeException ex) {
    Throwable cursor = ex;
    while (cursor != null) {
      if (cursor instanceof FieldValidationException || cursor instanceof ResourceNotFoundException) {
        return (RuntimeException) cursor;
      }
      cursor = cursor.getCause();
    }
    if (ex instanceof SpannerException) {
      return ex;
    }
    return ex;
  }

  private static Mutation touch(Ticket ticket) {
    return Mutation.newUpdateBuilder("Tickets")
        .set("CustomerId").to(ticket.customerId())
        .set("TicketId").to(ticket.ticketId())
        .set("UpdatedAt").to(Value.COMMIT_TIMESTAMP)
        .build();
  }

  private static Ticket mapTicket(StructReader row, List<TicketComment> comments) {
    return new Ticket(
        row.getString("CustomerId"),
        row.getString("TicketId"),
        nullableString(row, "AgentId"),
        row.getString("Subject"),
        row.getString("Description"),
        row.getString("Status"),
        row.getString("Priority"),
        row.getLong("PriorityRank"),
        row.getString("Channel"),
        row.getString("Category"),
        row.getString("Queue"),
        instant(row, "CreatedAt"),
        instant(row, "UpdatedAt"),
        instant(row, "ResolvedAt"),
        instant(row, "ClosedAt"),
        comments);
  }

  private static QueueTicket mapQueue(StructReader row) {
    return new QueueTicket(
        row.getString("CustomerId"),
        row.getString("TicketId"),
        row.getString("Subject"),
        nullableString(row, "AgentId"),
        row.getString("Channel"),
        row.getString("Category"),
        row.getString("Priority"),
        row.getLong("PriorityRank"),
        row.getString("Queue"),
        row.getString("Status"),
        instant(row, "CreatedAt"));
  }

  private static String nullableString(StructReader row, String column) {
    return row.isNull(column) ? null : row.getString(column);
  }

  private static Instant instant(StructReader row, String column) {
    if (row.isNull(column)) {
      return null;
    }
    Timestamp timestamp = row.getTimestamp(column);
    return Instant.ofEpochSecond(timestamp.getSeconds(), timestamp.getNanos());
  }

  private static Timestamp timestamp(Instant instant) {
    if (instant == null) {
      return null;
    }
    return Timestamp.ofTimeSecondsAndNanos(instant.getEpochSecond(), instant.getNano());
  }
}
