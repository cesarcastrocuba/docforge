# Container, automatic layout

```diagram
type: c4-container
id: fig-container
title: "Order platform: containers"
layout: auto
legend: auto
boundaries:
  - {id: platform, label: "Order platform", kind: system, contains: [adapter, workflow, gateway]}
elements:
  - {id: inbound, kind: queue, label: "Public topics", technology: "Event streaming", description: "Boundary with shops and billing"}
  - {id: adapter, kind: container, label: "Order adapter", technology: "Java, container", description: "Maps shop orders in and out"}
  - {id: workflow, kind: container, label: "Order workflow", technology: "Java, container", description: "Drives validation and settlement"}
  - {id: gateway, kind: container, label: "Partner gateway", technology: "Java, container", description: "Calls the registry and checks"}
  - {id: internal, kind: queue, label: "Internal topics", technology: "Event streaming", description: "Events between the services"}
  - {id: registry, kind: system, external: true, label: "Product registry", description: "Third-party SaaS"}
  - {id: checks, kind: system, external: true, label: "Fraud check services", description: "Scoring and verification"}
relations:
  - {from: inbound, to: adapter, label: "Boundary events", technology: "Kafka"}
  - {from: adapter, to: internal, label: "Requests", technology: "Kafka"}
  - {from: workflow, to: internal, label: "Workflow events", technology: "Kafka"}
  - {from: gateway, to: internal, label: "Partner events", technology: "Kafka"}
  - {from: gateway, to: registry, label: "Looks up products", technology: "HTTPS"}
  - {from: gateway, to: checks, label: "Scores", technology: "HTTPS"}
```
