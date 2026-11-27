package com.clouddesk.ticket.domain;

import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Pattern;
import org.springframework.stereotype.Component;

@Component
public class TicketRules {

  private static final Pattern UUID_V4 = Pattern.compile(
      "^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$");

  public NewTicket normalizeNewTicket(NewTicket raw) {
    Map<String, String> errors = new LinkedHashMap<>();
    String customerId = uuid(errors, "customerId", raw.customerId());
    String subject = text(errors, "subject", raw.subject(), TicketVocabulary.MAX_SUBJECT);
    String description = text(errors, "description", raw.description(), TicketVocabulary.MAX_TEXT);
    String queue = oneOf(errors, "queue", raw.queue(), TicketVocabulary.QUEUES);
    String priority = oneOf(errors, "priority", raw.priority(), TicketVocabulary.PRIORITIES);
    String channel = oneOf(errors, "channel", raw.channel(), TicketVocabulary.CHANNELS);
    String category = category(errors, queue, raw.category());
    if (!errors.isEmpty()) {
      throw new FieldValidationException("Request fields are invalid", errors);
    }
    return new NewTicket(customerId, subject, description, queue, priority, channel, category);
  }

  public NewComment normalizeComment(NewComment raw) {
    Map<String, String> errors = new LinkedHashMap<>();
    String authorType = oneOf(errors, "authorType", raw.authorType(), TicketVocabulary.AUTHOR_TYPES);
    String body = text(errors, "body", raw.body(), TicketVocabulary.MAX_TEXT);
    String authorId = trimToNull(raw.authorId());
    if (authorType != null && requiresAuthor(authorType)) {
      authorId = uuid(errors, "authorId", raw.authorId());
    } else if (authorType != null && authorId != null) {
      errors.put("authorId", "authorId must be empty for " + authorType);
    }
    if (authorType != null && raw.internal() && !allowsInternal(authorType)) {
      errors.put("internal", authorType + " comments are public");
    }
    if (!errors.isEmpty()) {
      throw new FieldValidationException("Request fields are invalid", errors);
    }
    return new NewComment(authorType, authorId, body, raw.internal());
  }

  public void validateComment(Ticket ticket, NewComment comment) {
    if ("customer".equals(comment.authorType()) && !comment.authorId().equals(ticket.customerId())) {
      throw FieldValidationException.of("authorId", "authorId must be the ticket customer");
    }
    if ("agent".equals(comment.authorType())) {
      if (ticket.agentId() == null || !comment.authorId().equals(ticket.agentId())) {
        throw FieldValidationException.of("authorId", "agent comments require the assigned agent");
      }
    }
  }

  public StatusChange planStatus(Ticket ticket, String status) {
    if ("new".equals(status) && ticket.agentId() != null) {
      throw FieldValidationException.of("status", "status new cannot have an assigned agent");
    }
    if (TicketVocabulary.ASSIGNED_STATUSES.contains(status) && ticket.agentId() == null) {
      throw FieldValidationException.of("status", "status " + status + " requires an assigned agent");
    }
    Instant now = Instant.now();
    if (TicketVocabulary.OPEN_STATES.contains(status)) {
      return new StatusChange(status, null, null);
    }
    if ("resolved".equals(status)) {
      return new StatusChange(status, now, null);
    }
    Instant resolvedAt = ticket.resolvedAt();
    if (resolvedAt == null || resolvedAt.isAfter(now)) {
      resolvedAt = now;
    }
    return new StatusChange(status, resolvedAt, now);
  }

  public AssignmentChange planAssignment(Ticket ticket, String agentId) {
    String status = "new".equals(ticket.status()) ? "open" : ticket.status();
    return new AssignmentChange(agentId, status);
  }

  public String requireUuid(String field, String value) {
    Map<String, String> errors = new LinkedHashMap<>();
    String id = uuid(errors, field, value);
    if (!errors.isEmpty()) {
      throw new FieldValidationException("Request fields are invalid", errors);
    }
    return id;
  }

  public String requireQueue(String value) {
    return requireOne("queue", value, TicketVocabulary.QUEUES);
  }

  public String requirePriority(String value) {
    return requireOne("priority", value, TicketVocabulary.PRIORITIES);
  }

  public QueuePlacement requirePlacement(String queue, String category) {
    Map<String, String> errors = new LinkedHashMap<>();
    String normalizedQueue = oneOf(errors, "queue", queue, TicketVocabulary.QUEUES);
    String normalizedCategory = category(errors, normalizedQueue, category);
    if (!errors.isEmpty()) {
      throw new FieldValidationException("Request fields are invalid", errors);
    }
    return new QueuePlacement(normalizedQueue, normalizedCategory);
  }

  public String requireStatus(String value) {
    return requireOne("status", value, TicketVocabulary.STATUSES);
  }

  public int limit(Integer requested, int fallback, int max) {
    if (requested == null) {
      return fallback;
    }
    if (requested < 1 || requested > max) {
      throw FieldValidationException.of("limit", "limit must be between 1 and " + max);
    }
    return requested;
  }

  private String requireOne(String field, String value, List<String> allowed) {
    Map<String, String> errors = new LinkedHashMap<>();
    String normalized = oneOf(errors, field, value, allowed);
    if (!errors.isEmpty()) {
      throw new FieldValidationException("Request fields are invalid", errors);
    }
    return normalized;
  }

  private static boolean requiresAuthor(String authorType) {
    return "customer".equals(authorType) || "agent".equals(authorType);
  }

  private static boolean allowsInternal(String authorType) {
    return "agent".equals(authorType) || "assistant".equals(authorType);
  }

  private static String category(Map<String, String> errors, String queue, String value) {
    String category = trimToNull(value);
    if (category == null) {
      errors.put("category", "category is required");
      return null;
    }
    if (queue == null) {
      return category;
    }
    List<String> allowed = TicketVocabulary.CATEGORIES.get(queue);
    if (allowed == null || !allowed.contains(category)) {
      errors.put("category", "category must be one of " + TicketVocabulary.join(allowed == null ? List.of() : allowed));
      return null;
    }
    return category;
  }

  private static String uuid(Map<String, String> errors, String field, String value) {
    String id = trimToNull(value);
    if (id == null) {
      errors.put(field, field + " is required");
      return null;
    }
    id = id.toLowerCase(Locale.ROOT);
    if (!UUID_V4.matcher(id).matches()) {
      errors.put(field, field + " must be a uuid v4");
      return null;
    }
    return id;
  }

  private static String text(Map<String, String> errors, String field, String value, int max) {
    String text = trimToNull(value);
    if (text == null) {
      errors.put(field, field + " is required");
      return null;
    }
    if (text.length() > max) {
      errors.put(field, field + " must be at most " + max + " characters");
      return null;
    }
    return text;
  }

  private static String oneOf(Map<String, String> errors, String field, String value, List<String> allowed) {
    String token = trimToNull(value);
    if (token == null) {
      errors.put(field, field + " is required");
      return null;
    }
    if (!allowed.contains(token)) {
      errors.put(field, field + " must be one of " + TicketVocabulary.join(allowed));
      return null;
    }
    return token;
  }

  private static String trimToNull(String value) {
    if (value == null) {
      return null;
    }
    String trimmed = value.trim();
    return trimmed.isEmpty() ? null : trimmed;
  }
}
