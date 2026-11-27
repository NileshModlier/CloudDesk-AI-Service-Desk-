package com.clouddesk.ticket.api;

import com.clouddesk.ticket.domain.FieldValidationException;
import com.clouddesk.ticket.domain.ResourceNotFoundException;
import com.clouddesk.ticket.event.EventPublishException;
import com.google.cloud.spanner.SpannerException;
import java.util.LinkedHashMap;
import java.util.Map;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;

@RestControllerAdvice
public class ApiExceptionHandler {

  private static final Logger log = LoggerFactory.getLogger(ApiExceptionHandler.class);

  @ExceptionHandler(FieldValidationException.class)
  public ResponseEntity<ErrorResponse> validation(FieldValidationException ex) {
    return ResponseEntity.badRequest().body(new ErrorResponse("validation_error", ex.getMessage(), ex.fields(), null));
  }

  @ExceptionHandler(MethodArgumentNotValidException.class)
  public ResponseEntity<ErrorResponse> invalid(MethodArgumentNotValidException ex) {
    Map<String, String> fields = new LinkedHashMap<>();
    ex.getBindingResult().getFieldErrors().forEach(error -> fields.put(error.getField(), error.getDefaultMessage()));
    return ResponseEntity.badRequest().body(new ErrorResponse("validation_error", "Request fields are invalid", fields, null));
  }

  @ExceptionHandler(MethodArgumentTypeMismatchException.class)
  public ResponseEntity<ErrorResponse> mismatch(MethodArgumentTypeMismatchException ex) {
    String name = ex.getName() == null ? "request" : ex.getName();
    return ResponseEntity.badRequest().body(new ErrorResponse(
        "validation_error",
        "Request fields are invalid",
        Map.of(name, name + " is invalid"),
        null));
  }

  @ExceptionHandler(HttpMessageNotReadableException.class)
  public ResponseEntity<ErrorResponse> unreadable(HttpMessageNotReadableException ex) {
    return ResponseEntity.badRequest().body(new ErrorResponse("validation_error", "Request body is invalid", null, null));
  }

  @ExceptionHandler(ResourceNotFoundException.class)
  public ResponseEntity<ErrorResponse> missing(ResourceNotFoundException ex) {
    return ResponseEntity.status(HttpStatus.NOT_FOUND).body(new ErrorResponse("not_found", ex.getMessage(), null, null));
  }

  @ExceptionHandler(EventPublishException.class)
  public ResponseEntity<ErrorResponse> unpublished(EventPublishException ex) {
    return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE).body(new ErrorResponse(
        "unavailable",
        ex.getMessage(),
        null,
        ex.ticketId()));
  }

  @ExceptionHandler(SpannerException.class)
  public ResponseEntity<ErrorResponse> spanner(SpannerException ex) {
    log.error("Spanner request failed", ex);
    return ResponseEntity.internalServerError().body(new ErrorResponse(
        "internal_error",
        "The ticket service could not complete the request",
        null,
        null));
  }

  @ExceptionHandler(Exception.class)
  public ResponseEntity<ErrorResponse> unexpected(Exception ex) {
    log.error("Request failed", ex);
    return ResponseEntity.internalServerError().body(new ErrorResponse(
        "internal_error",
        "The ticket service could not complete the request",
        null,
        null));
  }
}
