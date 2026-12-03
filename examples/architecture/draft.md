---
title: "Fictional Retail Platform Architecture Document"
subtitle: "Software Architecture and Systems Engineering Specification"
doc_type: "sad"
system: "Fictional Retail Platform"
version: "1.0.0"
status: "approved"
owner: "Architecture Board"
language: "en"
date: "2026-11-22"
sources: "sources.yaml"
glossary: "glossary.yaml"
data:
  costs: "data/infrastructure_costs.csv"
document_control:
  version: "1.0.0"
  status: "Approved"
  owner: "Architecture Board"
  reviewers:
    - "Lead Systems Architect"
    - "Security Engineering Lead"
  approvers:
    - "VP of Technology"
  history:
    - version: "1.0.0"
      date: "2026-11-22"
      author: "Lead Systems Architect"
      changes: "Initial architectural baseline and views"
contact:
  name: "Architecture Board"
  email: "architecture@example.com"
  location: "Madrid, Spain"
---

# Introduction and Goals {#sec-introduction_and_goals}

The **Fictional Retail Platform** is a distributed, high-concurrency e-commerce platform designed to serve retail customers, manage merchant product catalogs, and orchestrate fulfillment operations. This Software Architecture Document (SAD) follows the arc42 template and describes the system boundaries, building blocks, runtime behaviour, deployment, quality requirements and the decisions that govern the solution.

<!-- standards -->

## Requirements Overview {#sec-requirements_overview}

Customers browse the catalog, manage a basket and place orders. Merchants publish and update their products. Every order is paid through an external payment gateway and handed to a logistics partner for fulfillment. The functional requirements are maintained in the product backlog, release 2026.4.

## Quality Goals {#sec-quality_goals}

| Priority | Quality goal (ISO/IEC 25010:2023) | Concrete scenario |
| :--- | :--- | :--- |
| 1 | Performance efficiency | Catalog pages and checkout respond in under 100 ms at the 99th percentile. |
| 2 | Flexibility (scalability) | A tenfold traffic spike during a flash sale causes no service degradation. |
| 3 | Reliability (fault tolerance) | No order is charged without being recorded, and none is recorded twice. |

## Stakeholders {#sec-stakeholders}

| Role | Contact | Expectations of this documentation | Concerns |
| :--- | :--- | :--- | :--- |
| Retail customers | Customer Experience Lead | Not a reader; represented by the product team | Fast pages, reliable checkout |
| Merchant partners | Merchant Success Manager | How catalog synchronisation works | Accurate real-time inventory |
| Development teams | Engineering Managers | Building blocks, interfaces and decisions | Clear responsibilities, independent releases |
| Operations and SRE | Site Reliability Lead | Deployment, observability and recovery | Distributed tracing, automated failover, zero-downtime deployments |

# Architecture Constraints {#sec-architecture_constraints}

| Constraint | Type | Background |
| :--- | :--- | :--- |
| PCI-DSS Level 1 | Regulatory | Cardholder payment data must stay isolated. |
| GDPR | Regulatory | Personal customer data is processed in the European Union. |
| Managed Kubernetes with infrastructure as code | Organisational | Company-wide platform standard for every new service. |

# Context and Scope {#sec-context_and_scope}

The platform sits between retail customers, a third-party payment gateway and a logistics provider. All customer traffic enters through the API gateway, with token authentication and WAF filtering.

## Business Context {#sec-business_context}

@fig-c4-context shows the platform as a black box with its communication partners.

```diagram
type: c4-context
id: fig-c4-context
title: "System Context: Fictional Retail Platform"
legend: auto
elements:
  - id: customer
    kind: person
    label: "Retail Customer"
    description: "Online shopper browsing products and placing orders"
  - id: retail-platform
    kind: system
    label: "Fictional Retail Platform"
    description: "Provides product catalog, cart management, and order orchestration"
  - id: payment-gateway
    kind: system
    external: true
    label: "Payment Gateway"
    description: "Third-party gateway authorizing payment transactions"
  - id: logistics-provider
    kind: system
    external: true
    label: "Logistics Partner"
    description: "External warehouse fulfillment and parcel carrier dispatch"
relations:
  - from: customer
    to: retail-platform
    label: "Places orders"
  - from: retail-platform
    to: payment-gateway
    label: "Authorizes charges"
    technology: "HTTPS/JSON"
  - from: retail-platform
    to: logistics-provider
    label: "Dispatches orders"
    technology: "REST"
```

| Communication partner | Inputs to the system | Outputs from the system |
| :--- | :--- | :--- |
| Retail Customer | Searches, basket changes, orders | Product pages, order confirmations |
| Payment Gateway | Authorisation results | Charge requests |
| Logistics Partner | Shipment status updates | Fulfillment orders |

## Technical Context {#sec-technical_context}

| Channel | Protocol or technology | Inputs and outputs carried |
| :--- | :--- | :--- |
| Public web | HTTPS through the CDN and API gateway | Customer searches, basket changes and orders |
| Payment API | HTTPS/JSON with mutual TLS | Charge requests and authorisation results |
| Logistics API | REST over HTTPS | Fulfillment orders and shipment status |

# Solution Strategy {#sec-solution_strategy}

| Goal or constraint | Approach | Details |
| :--- | :--- | :--- |
| Performance efficiency | Separate read-heavy catalog queries from write-heavy order processing | @sec-building_blocks_level_1 |
| Reliability | ACID transactions in PostgreSQL for orders and inventory | ADR-0001 |
| Scalability | Asynchronous fulfillment through domain events | ADR-0002 |
| PCI-DSS | Payments handled only by the external gateway | @sec-business_context |

# Building Block View {#sec-building_block_view}

The platform is decomposed into containers, and the order service into its main components.

## Whitebox Overall System (Level 1) {#sec-building_blocks_level_1}

@fig-c4-container shows the containers of the platform.

```diagram
type: c4-container
id: fig-c4-container
title: "Container Diagram: Fictional Retail Platform"
legend: auto
boundaries:
  - id: platform-boundary
    label: "Fictional Retail Platform Boundary"
    kind: enterprise
    contains:
      - web-app
      - api-gateway
      - order-service
      - catalog-service
      - postgres-db
      - kafka-broker
elements:
  - id: web-app
    kind: container
    label: "Web Storefront SPA"
    shape: web-browser
    technology: "React"
    description: "Customer storefront delivered via CDN"
  - id: api-gateway
    kind: container
    label: "API Gateway"
    technology: "FastAPI"
    description: "Routes requests to backend services"
  - id: order-service
    kind: container
    label: "Order Service"
    technology: "Python"
    description: "Orchestrates checkout workflows"
  - id: catalog-service
    kind: container
    label: "Catalog Service"
    technology: "Go"
    description: "Serves cached product queries"
  - id: postgres-db
    kind: container
    label: "Transactional DB"
    shape: bucket
    technology: "PostgreSQL"
    description: "Primary relational storage"
  - id: kafka-broker
    kind: container
    label: "Streaming Platform"
    shape: bucket
    technology: "Kafka"
    description: "Domain event streams"
relations:
  - from: web-app
    to: api-gateway
    label: "HTTPS requests"
    technology: "TLS"
  - from: api-gateway
    to: catalog-service
    label: "Catalog calls"
    technology: "gRPC"
  - from: api-gateway
    to: order-service
    label: "Checkout calls"
    technology: "gRPC"
  - from: order-service
    to: postgres-db
    label: "ACID transactions"
    technology: "TCP/SSL"
  - from: order-service
    to: kafka-broker
    label: "Order events"
    technology: "Kafka"
```

**Motivation.** Fast, read-heavy catalog queries are isolated from write-heavy order processing, so each scales on its own.

| Building block | Responsibility | Interfaces |
| :--- | :--- | :--- |
| Web Storefront SPA | Customer user interface | Calls the API gateway over HTTPS |
| API Gateway | Authentication, routing and rate limiting | Public HTTPS API; gRPC to the services |
| Order Service | Checkout, payment and order state | gRPC; publishes order events |
| Catalog Service | Product search and detail pages | gRPC |
| Transactional DB | Orders, inventory and customer accounts | SQL over TLS |
| Streaming Platform | Domain event streams | Kafka topics |

## Level 2 {#sec-building_blocks_level_2}

@fig-order-components opens the white box of the order service.

```diagram
type: c4-component
id: fig-order-components
title: "Components: Order Service"
legend: auto
boundaries:
  - id: order-boundary
    label: "Order Service"
    kind: container
    contains:
      - checkout-api
      - order-workflow
      - event-publisher
elements:
  - id: checkout-api
    kind: component
    label: "Checkout API"
    technology: "gRPC"
    description: "Receives checkout requests"
  - id: order-workflow
    kind: component
    label: "Order Workflow"
    technology: "Python"
    description: "Runs the checkout saga"
  - id: event-publisher
    kind: component
    label: "Event Publisher"
    technology: "Kafka client"
    description: "Publishes order events"
  - id: postgres-db
    kind: database
    label: "Transactional DB"
    technology: "PostgreSQL"
relations:
  - from: checkout-api
    to: order-workflow
    label: "Starts checkout"
  - from: order-workflow
    to: postgres-db
    label: "Stores orders"
  - from: order-workflow
    to: event-publisher
    label: "Emits events"
```

| Building block | Responsibility | Interfaces |
| :--- | :--- | :--- |
| Checkout API | Validates and accepts checkout requests | gRPC from the API gateway |
| Order Workflow | Runs the checkout saga and its compensations | Calls the payment gateway; writes to the database |
| Event Publisher | Publishes OrderPlaced and related events | Kafka producer |

# Runtime View {#sec-runtime_view}

The checkout is the scenario with the strictest quality goals.

## Scenario 1: Checkout {#sec-runtime_checkout}

```diagram
type: sequence
id: fig-checkout
title: "Checkout"
participants:
  - {id: api-gateway, kind: container, label: "API Gateway"}
  - {id: order-service, kind: container, label: "Order Service"}
  - {id: payment-gateway, kind: system, external: true, label: "Payment Gateway"}
  - {id: postgres-db, kind: database, label: "Transactional DB"}
messages:
  - {from: api-gateway, to: order-service, label: "Place order"}
  - {from: order-service, to: payment-gateway, label: "Authorize charge"}
  - {from: payment-gateway, to: order-service, label: "Authorized", kind: reply}
  - {from: order-service, to: postgres-db, label: "Store order"}
  - {from: order-service, to: api-gateway, label: "Order confirmed", kind: reply}
```

@fig-checkout shows the steps:

1. The API gateway forwards the authenticated order to the order service.
2. The order service asks the payment gateway to authorise the charge.
3. The order and the stock reservation are stored in one transaction.
4. The customer gets the confirmation, and an OrderPlaced event is then published to the streaming platform for fulfillment (ADR-0002).

# Deployment View {#sec-deployment_view}

The production environment runs in a high-availability configuration across three availability zones.

## Infrastructure Level 1 {#sec-infrastructure_level_1}

```diagram
type: deployment
id: fig-deployment
title: "Production Deployment"
legend: auto
nodes:
  - {id: cloud-region, label: "Cloud Region", technology: "3 availability zones", contains: [k8s-cluster, managed-db]}
  - {id: k8s-cluster, label: "Kubernetes Cluster", technology: "Managed Kubernetes", contains: [api-gateway, order-service, catalog-service]}
  - {id: managed-db, label: "Managed Database", technology: "Multi-zone", contains: [postgres-db]}
elements:
  - {id: api-gateway, kind: container, label: "API Gateway", technology: "FastAPI", description: "Routes requests", at: [0, 0]}
  - {id: order-service, kind: container, label: "Order Service", technology: "Python", description: "Runs checkout", at: [0, 1]}
  - {id: catalog-service, kind: container, label: "Catalog Service", technology: "Go", description: "Serves the catalog", at: [1, 0]}
  - {id: postgres-db, kind: database, label: "Transactional DB", technology: "PostgreSQL 16", description: "Orders and stock", at: [2, 1]}
relations:
  - {from: order-service, to: postgres-db, label: "ACID transactions"}
```

@fig-deployment shows the production nodes. **Motivation.** Three availability zones keep the platform running when one zone fails. **Quality and performance.** The edge network terminates TLS with automated DDoS defence before traffic reaches the Kubernetes worker nodes.

| Building block | Node or environment |
| :--- | :--- |
| Web Storefront SPA | CDN edge locations |
| API Gateway, Order Service, Catalog Service | Kubernetes cluster |
| Transactional DB | Managed multi-zone database |
| Streaming Platform | Managed Kafka service in the same region |

## Infrastructure Level 2 {#sec-infrastructure_level_2}

Each service runs at least three replicas spread across the availability zones, with pod disruption budgets that keep two replicas during rolling deployments.

# Cross-cutting Concepts {#sec-cross_cutting_concepts}

Two concepts apply to every container.

## Security {#sec-concept_security}

Database credentials are rotated automatically, and all traffic between internal containers uses mutual TLS.

## Observability {#sec-concept_observability}

Every service container is instrumented with OpenTelemetry and exports metrics and distributed traces to central dashboards.

# Architecture Decisions {#sec-architecture_decisions}

Architectural choices are formally recorded as Architecture Decision Records (ADRs). The following index summarizes all active decisions:

<!-- adr-index -->

As detailed in ADR-0001, transactional storage relies on PostgreSQL 16. Furthermore, ADR-0002 introduces Kafka event streaming for downstream fulfillment coordination.

# Quality Requirements {#sec-quality_requirements}

The quality goals in @sec-quality_goals are the most important of these requirements.

## Quality Requirements Overview {#sec-quality_requirements_overview}

| Characteristic (ISO/IEC 25010:2023) | Requirement |
| :--- | :--- |
| Reliability (availability) | 99.95% uptime for customer-facing endpoints, excluding planned maintenance. |
| Performance efficiency | 15,000 requests per second at a p99 latency under 80 ms, in line with industry benchmarks [@retail-benchmark, p. 14]. |
| Reliability (recoverability) | Automated recovery from a single-zone failure within 30 seconds. |

## Quality Scenarios {#sec-quality_scenarios}

| ID | Scenario (source, stimulus, environment) | Expected response | Measure |
| :--- | :--- | :--- | :--- |
| Q-1 | A customer searches the catalog during a flash sale | Results are returned from cache | p95 below 50 ms |
| Q-2 | A customer submits a checkout at peak load | The order is confirmed | p99 below 95 ms |
| Q-3 | One availability zone fails | Traffic moves to the other zones | Recovery within 30 s |

# Risks and Technical Debts {#sec-risks_and_technical_debt}

| Risk or technical debt | Likelihood and impact | Planned measure |
| :--- | :--- | :--- |
| Kafka consumer lag during sales events delays logistics | Medium likelihood, medium impact | Auto-scaling consumer workers |
| Catalog updates take up to 200 ms to reach read replicas | High likelihood, low impact | Localised cache invalidation |

# Glossary {#sec-glossary}

Terms used in this document:

# Annexes {#sec-annexes}

Supplementary architecture material.

# Viewpoints and Correspondences (ISO/IEC/IEEE 42010) {#ann-viewpoints}

Each view in this document follows a viewpoint that states which concerns from @sec-stakeholders it answers:

| Viewpoint | Concerns framed | Stakeholders | Model kinds | View |
| :--- | :--- | :--- | :--- | :--- |
| Context | Scope, external interfaces, payment isolation | Merchant partners, development teams | C4 system context, interface tables | @sec-context_and_scope |
| Building blocks | Responsibilities, independent releases | Development teams | C4 containers and components | @sec-building_block_view |
| Runtime | Checkout reliability and latency | Development teams, operations and SRE | Sequence diagrams | @sec-runtime_view |
| Deployment | Failover, zero-downtime deployments | Operations and SRE | Deployment diagrams | @sec-deployment_view |

Correspondence rules between the views:

- Every communication partner in the business context appears as an interface in level 1 of the building block view.
- Every container in the building block view runs on a node in the deployment view.
- The runtime scenarios only use building blocks from the building block view.
- Every stakeholder concern is answered by at least one view.
- Every ADR cited exists; DocForge checks this on validation.

# Infrastructure Budget {#ann-budget}

The estimated annual cloud infrastructure costs for the platform are outlined below:

<!-- table: costs columns="component,monthly_cost,annual_cost" headers="Infrastructure Component,Monthly Cost,Annual Cost" align="left,right,right" format="monthly_cost:money(EUR),annual_cost:money(EUR)" total="annual_cost" -->

# Performance SLA {#ann-performance}

System performance guarantees are measured continuously under load:

- **P95 Latency**: Below 50ms for catalog search operations.
- **P99 Latency**: Below 95ms for checkout submission operations.
- **Error Budget**: Maximum 0.05% unhandled 5xx server responses per calendar month.
