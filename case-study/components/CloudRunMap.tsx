"use client";

import { useState } from "react";

const services = [
  {
    name: "clouddesk-portal",
    access: "Public",
    blurb: "The only service an agent opens without an identity token. It calls the other two with a Cloud Run ID token when CLOUD_RUN_AUTH is true.",
    iam: ["roles/run.invoker on the ticket service", "roles/run.invoker on the assistant", "roles/cloudtrace.agent for the sidecar"],
  },
  {
    name: "clouddesk-assistant",
    access: "Private",
    blurb: "FastAPI on PORT. Audit rows go to Spanner when ASSISTANT_AUDIT=spanner. It invokes the ticket service and does not publish events.",
    iam: ["roles/spanner.databaseUser", "roles/run.invoker on the ticket service", "roles/cloudtrace.agent for the sidecar"],
  },
  {
    name: "clouddesk-ticket",
    access: "Private",
    blurb: "Spring Boot on PORT. The database id comes from Secret Manager. Topics are not created at startup. Publish is limited to the two ticket topics.",
    iam: ["roles/spanner.databaseUser", "roles/pubsub.publisher on both topics", "roles/secretmanager.secretAccessor on one secret", "roles/cloudtrace.agent for the sidecar"],
  },
];

export function CloudRunMap() {
  const [index, setIndex] = useState(0);
  const service = services[index];

  return (
    <div>
      <div className="run-map">
        {services.map((item, itemIndex) => (
          <button
            key={item.name}
            type="button"
            className={itemIndex === index ? "service on" : "service"}
            onClick={() => setIndex(itemIndex)}
          >
            <span className="tag">{item.access}</span>
            <strong>{item.name}</strong>
            <div className="sidecar">otel-collector → Cloud Trace</div>
          </button>
        ))}
      </div>
      <article className="panel iam">
        <h3>{service.name}</h3>
        <p>{service.blurb}</p>
        <ul>
          {service.iam.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
        <p>
          GitHub Actions assumes clouddesk-deployer through Workload Identity Federation, and only for refs/heads/main on
          the named repository. The deployer can roll a revision and cannot change who may invoke a service. There is no
          JSON key.
        </p>
      </article>
    </div>
  );
}
