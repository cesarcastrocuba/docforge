---
title: "Distributed Message Streaming Engine Evaluation"
doc_type: "tech-eval"
question: "Which event streaming broker should Acme Retail Core adopt for high-throughput order and inventory state synchronization?"
options:
  - "Apache Kafka"
  - "RabbitMQ"
  - "AWS SQS/SNS"
scale: "1-5"
recommendation: "Apache Kafka"
related_adr: 1
language: "en"
date: "2026-11-20"
data:
  scores: "scores.csv"
---

# Context and Question {#sec-context_and_question}

As part of Acme Retail Core's transition to an event-driven architecture, the engineering organization requires an enterprise-grade event backbone capable of ingesting over 50,000 order lifecycle and inventory state change events per second. The chosen messaging engine must provide strict partition-level message ordering, historical offset replay for service recovery, and predictable p99 latency under 20 milliseconds during promotional retail surges.

<!-- standards -->

# Evaluated Options {#sec-options}

- **Apache Kafka**: A distributed, partitioned commit log designed for high-throughput stream processing, persistent topic storage, and horizontal consumer group scaling.
- **RabbitMQ**: An AMQP-compliant message broker offering flexible routing keys, lightweight consumer channels, and exchange-to-queue topologies, with optional quorum queues.
- **AWS SQS/SNS**: A fully managed cloud messaging service providing decoupled pub/sub notification and FIFO queueing without self-managed infrastructure maintenance.

# Criteria and Weights {#sec-criteria_and_weights}

Criteria were formulated according to ISO/IEC 25010:2023 product quality characteristics, alongside operational cost and ecosystem viability:

- **Throughput & Latency (25%, Performance Efficiency)**: Maximum sustained message ingestion rate and p99 delivery latency under high consumer concurrency.
- **Message Ordering & Replay (25%, Functional Suitability)**: Guaranteed partition ordering and long-term event stream replay capabilities.
- **Operational Simplicity (20%, Maintainability)**: Ease of deployment, monitoring overhead, cluster maintenance, and self-healing resilience.
- **Infrastructure Cost (15%, Cost)**: Total compute, network egress, and persistent storage expenditure per million messages.
- **Ecosystem & Tooling (15%, Vendor & Community)**: Client SDK support across Go and Python, connector ecosystems, and enterprise operational tooling.

# Scoring Matrix {#sec-scoring_matrix}

<!-- tech-eval-matrix -->

# Sensitivity Analysis {#sec-sensitivity_analysis}

A sensitivity check was conducted by shifting the weight allocation towards Operational Simplicity (increasing it from 20% to 40%) while decreasing Throughput from 25% to 15%. Even under heavy operational penalization, Apache Kafka retains top ranking (3.80 vs 3.75 for AWS SQS/SNS and 3.45 for RabbitMQ) due to its overwhelming advantages in ordered partitioned event replay.

# Recommendation {#sec-recommendation}

We recommend selecting **Apache Kafka** as the standard event streaming platform for Acme Retail Core. Apache Kafka achieved the highest weighted score (4.30 out of 5.00), demonstrating decisive superiority in throughput, latency, and offset-based message replay—the two critical non-negotiable requirements for distributed order inventory consistency. While RabbitMQ and AWS SQS/SNS offer simpler operational postures, neither supports distributed append-only log replay at our target transaction scale.

# Risks and Mitigations {#sec-risks}

- **Cluster Management Complexity**: Kafka cluster maintenance requires dedicated observability and KRaft consensus oversight. *Mitigation*: Deploy automated Strimzi operators on Kubernetes with automated partition rebalancing.
- **Client Producer Tuning**: Misconfigured producer batching can introduce artificial latency. *Mitigation*: Provide centralized internal client SDKs with vetted producer defaults (`acks=all`, `linger.ms=5`).

# References {#sec-references}

- ISO/IEC 25010:2023: Systems and software Quality Requirements and Evaluation (SQuaRE) — Product quality model.
- Enterprise Messaging Benchmark Report: Performance Evaluation of Kafka, RabbitMQ, and Cloud Queues (Acme Tech Labs, 2026).
- Apache Kafka Documentation (v3.8): Distributed Commit Log Architecture.
