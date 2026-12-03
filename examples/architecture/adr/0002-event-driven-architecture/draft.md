---
title: "Adopt Event-Driven Architecture for Order Processing"
doc_type: "adr"
adr_id: 2
status: "proposed"
date: "2026-11-21"
decision_makers:
  - "Lead Architect"
  - "Integration Engineer"
consulted:
  - "Site Reliability Lead"
  - "Fraud Analytics Lead"
informed:
  - "Warehouse Integration Team"
tags:
  - "messaging"
  - "event-driven"
  - "async"
language: "en"
---

# Context and Problem Statement {#sec-context}

The retail platform must notify multiple downstream systems upon order placement (payment authorization, warehouse logistics, fraud detection, email notifications, and analytics). Synchronous point-to-point HTTP calls between these services create tight coupling, high tail latency, and cascade failure vulnerabilities during peak traffic events.

<!-- standards -->

# Decision Drivers {#sec-decision_drivers}

- Decouple checkout throughput from downstream fulfillment latency.
- Provide reliable message delivery with replay capabilities for disaster recovery.
- Enable independent scalability and autonomous deployments of fulfillment consumers.
- Preserve temporal order of domain events per customer partition.

# Considered Options {#sec-considered_options}

The following communication patterns were considered:

- Option 1: Event-Driven Kafka Messaging
- Option 2: Synchronous REST Calls
- Option 3: Traditional Message Queue

# Decision Outcome {#sec-decision_outcome}

Chosen option: "Option 1: Event-Driven Kafka Messaging", because it decouples order ingestion from fulfillment, enables replayable event streams for auditing and fraud analysis, and sustains high burst throughput during retail flash sales.

### Consequences {#sec-consequences}

- Good, because the checkout API achieves sub-50ms response times by publishing an OrderPlaced event and acknowledging immediately.
- Good, because downstream services can be scaled, updated, or temporarily stopped without impacting order intake.
- Good, because the event log acts as an immutable audit trail for dispute resolution.
- Bad, because it requires operational expertise to manage topic partitions, consumer lag, and broker replication.
- Bad, because eventual consistency requires designing asynchronous state machines and compensating workflows (Saga pattern).

### Confirmation {#sec-confirmation}

The checkout service contract tests assert that order placement publishes an OrderPlaced event and makes no synchronous call to fulfillment services. Consumer lag per partition is reviewed weekly during the first quarter after rollout.

# Pros and Cons of the Options {#sec-pros_and_cons}

Detailed architectural trade-offs:

### Option 1: Event-Driven Kafka Messaging

Distributed event log providing partitioned, immutable event streams with configurable retention and high consumer throughput.

- Good, because of high throughput, message replayability, and partition ordering.
- Good, because decoupled consumers can process events at their own pace.
- Bad, because of the operational complexity of cluster management and consumer group rebalancing.

### Option 2: Synchronous REST Calls

Direct HTTP REST invocations with client-side retry loops and circuit breakers.

- Good, because of a simple conceptual model and immediate call feedback.
- Bad, because cascading failures and latency accumulation degrade checkout reliability.

### Option 3: Traditional Message Queue

Broker-mediated queuing (RabbitMQ) with AMQP routing and point-to-point delivery semantics.

- Good, because flexible routing and low operational overhead for small fleets.
- Bad, because destructive consumption prevents replaying past events for audit or recovery.

# More Information {#sec-more_information}

- [Enterprise Integration Patterns: Event-Driven Messaging](https://www.enterpriseintegrationpatterns.com/)
- [ADR-0001: PostgreSQL Persistence](../0001-use-postgresql/draft.md)
