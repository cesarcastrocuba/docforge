---
title: "Reference Architecture: Cloud-Native Event Integration Platform"
subtitle: "Enterprise reference architecture for decoupled microservices and event distribution"
doc_type: "reference-arch"
name: "Cloud-Native Event Integration Platform"
domain:
  - "application"
  - "technology"
  - "data"
version: "1.0.0"
status: "approved"
owner: "Enterprise Architecture Board"
review_date: "2026-11-23"
language: "en"
date: "2026-11-23"
data:
  building_blocks: "data/building_blocks.csv"
document_control:
  version: "1.0.0"
  status: "Approved"
  owner: "Enterprise Architecture Board"
  reviewers:
    - "Cloud Platform Steering Committee"
    - "Principal Architecture Working Group"
  approvers:
    - "Chief Enterprise Architect"
  history:
    - version: "0.9.0"
      date: "2026-10-15"
      author: "Enterprise Architecture Board"
      changes: "Initial candidate draft with core ABBs"
    - version: "1.0.0"
      date: "2026-11-23"
      author: "Enterprise Architecture Board"
      changes: "Formally approved reference architecture baseline"
contact:
  name: "Enterprise Architecture Board"
  email: "architecture-board@example.com"
  location: "Bristol, United Kingdom"
---

# Purpose and Scope {#sec-purpose_and_scope}

This reference architecture establishes standard architectural patterns and reusable building blocks for designing, building, and deploying event-driven distributed systems across the enterprise. It provides normative guidance for engineering squads delivering microservices that interact asynchronously through high-throughput domain events while exposing standardized synchronous APIs for external and inter-system interactions.

Out of scope are legacy mainframe integration channels, physical datacenter mainframe hosting, batch file exchange pipelines, and standalone desktop applications, which remain governed by their respective domain architectures.

<!-- standards -->

# Problem and Context {#sec-problem_and_context}

Modern digital products require continuous scalability, independent deployment lifecycles, and low coupling between business capabilities. Point-to-point synchronous HTTP integration between services introduces tight temporal coupling, cascading latency degradation, and operational brittleness during upstream outages.

This reference architecture applies to:

- Greenfield service developments requiring independent scaling and autonomous data ownership.
- Systems requiring reliable cross-boundary event dissemination with at-least-once delivery semantics.
- Workloads exposed to external partners and web consumers through secure API contracts.

This reference architecture should not be used for low-latency hard real-time systems (sub-millisecond trading loops) or monolithic single-tenant reporting utilities.

# Principles Applied {#sec-principles_applied}

The architecture adheres to core enterprise principles:

1. **Decoupled Asynchronous Communication**: Systems communicate domain state changes via immutable events, preserving temporal independence between publishers and subscribers.
2. **Standard-Based Integration**: APIs expose OpenAPI 3.1 specifications and event schemas adhere to the CloudEvents 1.0 specification.
3. **Database-per-Service**: Each service controls its transactional storage private schema; cross-boundary queries execute via asynchronous event replication or federated APIs.
4. **Cloud-Native Automation**: Deployments are containerized, declarative, immutable, and orchestrated via managed Kubernetes clusters.

# Architecture Overview {#sec-architecture_overview}

@fig-overview-diagram illustrates the structural composition of the reference architecture, showing ingress routing, service container execution, transactional persistence, and event fabric distribution.

```diagram
type: c4-container
id: fig-overview-diagram
title: Cloud-Native Event Integration Platform Overview
legend: auto
elements:
  - id: client_app
    kind: container
    label: Consumer Client
    technology: Web / Mobile
    description: Consumes external business services
  - id: api_gateway
    kind: container
    label: Kong API Gateway
    technology: Lua / OpenResty
    description: Manages ingress routing and JWT validation
  - id: core_service
    kind: container
    label: Order Service
    technology: .NET 8 / C#
    description: Encapsulates domain logic and business rules
  - id: database
    kind: container
    label: Managed PostgreSQL
    technology: PostgreSQL 16
    description: Private transactional ACID persistence store
  - id: event_stream
    kind: container
    label: Apache Kafka
    technology: Kafka Cluster
    description: Publishes and persists immutable domain events
relations:
  - from: client_app
    to: api_gateway
    label: Ingress API requests
    technology: HTTPS / REST
  - from: api_gateway
    to: core_service
    label: Forward authenticated requests
    technology: gRPC / Internal HTTPS
  - from: core_service
    to: database
    label: ACID state persistence
    technology: PostgreSQL Wire
  - from: core_service
    to: event_stream
    label: Publish domain events
    technology: Kafka Protocol
```

# Architecture Building Blocks {#sec-architecture_building_blocks}

Architecture Building Blocks (ABBs) capture the conceptual and functional requirements of the platform independently of specific vendor software or implementation tooling.

<!-- reference-abbs -->

# Solution Building Blocks {#sec-solution_building_blocks}

Solution Building Blocks (SBBs) define the concrete candidate products, protocols, and technical implementations selected to realise the ABBs.

<!-- reference-sbbs -->

## ABB Coverage {#sec-abb_coverage}

Every declared ABB must be realised by at least one approved current SBB to ensure engineering teams have production-ready implementations available.

<!-- reference-coverage -->

# Key Decisions {#sec-key_decisions}

Key foundational architectural choices are governed by formal architecture decision records:

- ADR-0001 establishes PostgreSQL as the default relational transactional store for domain services, providing reliable ACID transactions, JSONB document capabilities, and mature managed clustering.
- ADR-0002 mandates event-driven architecture with Apache Kafka for inter-service choreography, decoupling operational dependencies and ensuring durable replayable event streams.

# Quality Attributes {#sec-quality_attributes}

The reference architecture optimizes for four critical quality attributes:

- **Availability**: All platform components are deployed across a minimum of three availability zones with automated failover and zero single points of failure.
- **Resilience**: Services employ the outbox pattern, circuit breakers, and bounded backoff retries when communicating with external dependencies.
- **Scalability**: Stateless container workloads scale horizontally via Horizontal Pod Autoscalers (HPA) based on CPU and memory thresholds.
- **Observability**: Distributed tracing (W3C Trace Context), Prometheus metrics scraping, and structured JSON logging are required across all building blocks.

# Variations and Options {#sec-variations_and_options}

Engineering teams may adopt approved variations based on workload classification:

- **High-throughput streaming analytics**: Projects with real-time stream processing may introduce Apache Flink as an approved SBB realizing `ABB-APP-02`.
- **Read-intensive caching**: Services with extreme read concurrency may complement `ABB-DATA-01` with an approved Redis caching tier.

# Constraints {#sec-constraints}

Implementation teams must operate within the following constraints:

1. **Security**: All traffic in transit must enforce TLS 1.3 encryption. Storage volumes and event topics must use AES-256 encryption at rest.
2. **Sovereignty**: Workload clusters and event data must reside within authorized cloud regions under corporate compliance oversight.
3. **Container Standards**: Container images must derive from certified enterprise base images and pass automated CVE vulnerability scanning before deployment.

# Conformance {#sec-conformance}

A solution is deemed conformant with this reference architecture when:

1. It realises all applicable ABBs using approved `current` SBBs.
2. Inter-service events conform to CloudEvents 1.0 schemas registered in the central schema catalog.
3. Synchronous public endpoints provide validated OpenAPI 3.1 specifications.
4. Departures or legacy adaptations obtain formal dispensation approval from the Architecture Review Board prior to implementation.

# Governance {#sec-governance}

This reference architecture is reviewed biannually by the Enterprise Architecture Board. SBB lifecycle states are updated as technology matures or approaches deprecation. Proposals to introduce new SBBs or revise existing ABBs require submission to the architecture review board with technical evaluation evidence.
