package com.clouddesk.ticket.config;

import com.google.api.gax.rpc.AlreadyExistsException;
import com.google.cloud.spring.pubsub.PubSubAdmin;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(prefix = "clouddesk.tickets", name = "manage-topics", havingValue = "true")
public class TopicInitializer implements ApplicationRunner {

  private static final Logger log = LoggerFactory.getLogger(TopicInitializer.class);

  private final PubSubAdmin pubSubAdmin;
  private final TicketProperties properties;

  public TopicInitializer(PubSubAdmin pubSubAdmin, TicketProperties properties) {
    this.pubSubAdmin = pubSubAdmin;
    this.properties = properties;
  }

  @Override
  public void run(ApplicationArguments args) {
    ensure(properties.createdTopic());
    ensure(properties.updatedTopic());
  }

  private void ensure(String topic) {
    try {
      pubSubAdmin.createTopic(topic);
      log.info("Created Pub/Sub topic {}", topic);
    } catch (AlreadyExistsException ex) {
      log.info("Pub/Sub topic {} already exists", topic);
    }
  }
}
