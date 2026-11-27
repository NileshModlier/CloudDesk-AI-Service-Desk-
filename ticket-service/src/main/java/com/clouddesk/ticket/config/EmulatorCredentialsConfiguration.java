package com.clouddesk.ticket.config;

import com.google.api.gax.core.CredentialsProvider;
import com.google.api.gax.core.FixedCredentialsProvider;
import com.google.cloud.NoCredentials;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;

@Configuration
public class EmulatorCredentialsConfiguration {

  @Bean
  @Primary
  @ConditionalOnProperty(prefix = "spring.cloud.gcp.spanner.emulator", name = "enabled", havingValue = "true")
  public CredentialsProvider googleCredentials() {
    return FixedCredentialsProvider.create(NoCredentials.getInstance());
  }
}
