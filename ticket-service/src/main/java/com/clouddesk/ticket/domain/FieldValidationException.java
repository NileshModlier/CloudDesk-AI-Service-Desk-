package com.clouddesk.ticket.domain;

import java.util.Map;

public class FieldValidationException extends RuntimeException {

  private final Map<String, String> fields;

  public FieldValidationException(String message, Map<String, String> fields) {
    super(message);
    this.fields = Map.copyOf(fields);
  }

  public static FieldValidationException of(String field, String message) {
    return new FieldValidationException(message, Map.of(field, message));
  }

  public Map<String, String> fields() {
    return fields;
  }
}
