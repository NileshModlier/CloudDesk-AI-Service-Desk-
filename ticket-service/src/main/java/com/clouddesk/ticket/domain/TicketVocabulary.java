package com.clouddesk.ticket.domain;

import java.util.List;
import java.util.Map;
import java.util.Set;

public final class TicketVocabulary {

  public static final List<String> STATUSES = List.of(
      "new",
      "open",
      "pending",
      "in_progress",
      "waiting_on_customer",
      "resolved",
      "closed");

  public static final Set<String> ASSIGNED_STATUSES = Set.of(
      "pending",
      "in_progress",
      "waiting_on_customer",
      "resolved",
      "closed");

  public static final Set<String> OPEN_STATES = Set.of(
      "new",
      "open",
      "pending",
      "in_progress",
      "waiting_on_customer");

  public static final List<String> QUEUES = List.of(
      "general",
      "technical",
      "billing",
      "account",
      "access");

  public static final List<String> PRIORITIES = List.of("urgent", "high", "medium", "low");

  public static final Map<String, Integer> PRIORITY_RANK = Map.of(
      "urgent", 1,
      "high", 2,
      "medium", 3,
      "low", 4);

  public static final List<String> CHANNELS = List.of("email", "portal", "chat", "phone");

  public static final Map<String, List<String>> CATEGORIES = Map.of(
      "billing", List.of("invoice", "payment", "subscription", "refund"),
      "technical", List.of("outage", "api", "performance", "bug"),
      "account", List.of("user_admin", "profile", "company_settings"),
      "access", List.of("sso", "password", "mfa", "permissions"),
      "general", List.of("question", "feedback", "other"));

  public static final List<String> AUTHOR_TYPES = List.of("customer", "agent", "assistant", "system");

  public static final int MAX_SUBJECT = 500;
  public static final int MAX_TEXT = 20_000;

  private TicketVocabulary() {
  }

  public static int rank(String priority) {
    return PRIORITY_RANK.get(priority);
  }

  public static String join(List<String> values) {
    return String.join(", ", values);
  }
}
