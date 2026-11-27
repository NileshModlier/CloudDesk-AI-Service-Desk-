package com.clouddesk.ticket.support;

import com.google.cloud.NoCredentials;
import com.google.cloud.spanner.DatabaseAdminClient;
import com.google.cloud.spanner.ErrorCode;
import com.google.cloud.spanner.InstanceAdminClient;
import com.google.cloud.spanner.InstanceConfigId;
import com.google.cloud.spanner.InstanceId;
import com.google.cloud.spanner.InstanceInfo;
import com.google.cloud.spanner.Spanner;
import com.google.cloud.spanner.SpannerException;
import com.google.cloud.spanner.SpannerOptions;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

public final class EmulatorSchema {

  public static final String PROJECT = "clouddesk-local";
  public static final String INSTANCE = "clouddesk";
  public static final String DATABASE = "servicedesk";

  private EmulatorSchema() {
  }

  public static void create(String emulatorHost) throws Exception {
    SpannerOptions options = SpannerOptions.newBuilder()
        .setProjectId(PROJECT)
        .setEmulatorHost(emulatorHost)
        .setCredentials(NoCredentials.getInstance())
        .build();
    try (Spanner spanner = options.getService()) {
      InstanceAdminClient instances = spanner.getInstanceAdminClient();
      DatabaseAdminClient databases = spanner.getDatabaseAdminClient();
      ensureInstance(instances);
      recreateDatabase(databases, loadDdl(schemaPath()));
    }
  }

  private static void ensureInstance(InstanceAdminClient instances) throws Exception {
    try {
      instances.getInstance(INSTANCE);
    } catch (SpannerException ex) {
      if (ex.getErrorCode() != ErrorCode.NOT_FOUND) {
        throw ex;
      }
      instances.createInstance(InstanceInfo.newBuilder(InstanceId.of(PROJECT, INSTANCE))
          .setInstanceConfigId(InstanceConfigId.of(PROJECT, "emulator-config"))
          .setDisplayName("CloudDesk")
          .setNodeCount(1)
          .build()).get(3, TimeUnit.MINUTES);
    }
  }

  private static void recreateDatabase(DatabaseAdminClient databases, List<String> ddl) throws Exception {
    try {
      databases.getDatabase(INSTANCE, DATABASE);
      databases.dropDatabase(INSTANCE, DATABASE);
    } catch (SpannerException ex) {
      if (ex.getErrorCode() != ErrorCode.NOT_FOUND) {
        throw ex;
      }
    }
    databases.createDatabase(INSTANCE, DATABASE, ddl).get(3, TimeUnit.MINUTES);
  }

  static Path schemaPath() {
    Path sibling = Path.of("..", "spanner", "schema.sql");
    if (Files.exists(sibling)) {
      return sibling;
    }
    Path nested = Path.of("spanner", "schema.sql");
    if (Files.exists(nested)) {
      return nested;
    }
    throw new IllegalStateException("schema.sql was not found from " + Path.of("").toAbsolutePath());
  }

  static List<String> loadDdl(Path path) throws Exception {
    List<String> kept = new ArrayList<>();
    for (String line : Files.readString(path).split("\\R")) {
      String stripped = line.strip();
      if (stripped.isEmpty() || stripped.startsWith("--")) {
        continue;
      }
      kept.add(line);
    }
    List<String> statements = new ArrayList<>();
    for (String part : String.join("\n", kept).split(";")) {
      String statement = part.strip();
      if (!statement.isEmpty()) {
        statements.add(statement);
      }
    }
    return statements;
  }
}
