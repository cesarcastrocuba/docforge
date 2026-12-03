---
title: "Low-Level Design: Order Intake Service"
subtitle: "Detailed design of the order intake component of the Fictional Retail Platform"
doc_type: "lld"
system: "Fictional Retail Platform"
component: "Order Intake Service"
version: "1.3.0"
status: "review"
owner: "Order Platform Team"
sad: "../draft.md"
requirements: "data/requirements.csv"
language: "en"
date: "2026-11-22"
document_control:
  version: "1.3.0"
  status: "In review"
  owner: "Order Platform Team"
  reviewers:
    - "Lead Architect"
    - "Site Reliability Lead"
  approvers:
    - "Architecture Review Board"
  history:
    - version: "1.0.0"
      date: "2026-10-02"
      author: "Order Platform Team"
      changes: "First detailed design, before the outbox was introduced"
    - version: "1.3.0"
      date: "2026-11-22"
      author: "Order Platform Team"
      changes: "Outbox publisher, idempotency store and traceability matrix"
contact:
  name: "Order Platform Team"
  email: "order-platform@example.com"
  location: "Madrid, Spain"
---

# Introduction {#sec-introduction}

This document is the detailed design of the Order Intake Service, one building block of the
Fictional Retail Platform. It follows IEEE Std 1016-2009, *IEEE Standard for Information
Technology - Systems Design - Software Design Descriptions*, and each section names the
design viewpoint it documents. The SAD keeps the system-level decisions; this design settles
what a developer has to build inside the component.

<!-- standards -->

## Purpose {#sec-purpose}

The design fixes the internal modules of the service, its interfaces, its persisted state and
the behaviour of the two order intake scenarios that carry the highest risk: a successful
submission and a submission with an unavailable line. It also records the traceability matrix
from the component requirements to design elements and tests.

## Scope {#sec-scope}

The design covers the service, its database schema and the outbox publisher that ships events
to the order event bus. Pricing, payment authorisation, warehouse allocation and the customer
storefront stay outside this component and reach it only through the interfaces described
here.

## References {#sec-references}

- Fictional Retail Platform, software architecture document, version 1.0.0 (`../draft.md`).
- ADR-0002, *Adopt Event-Driven Architecture for Order Processing*.
- Interface specification of the order intake API, version 2.1.0.
- IEEE Std 1016-2009, *Software Design Descriptions*.

# Design Stakeholders and Concerns {#sec-stakeholders}

| Stakeholder | Concern | View that answers it |
| :--- | :--- | :--- |
| Storefront team, as caller | Which errors it must handle and which are retried by the service | Interfaces, Error Handling |
| Order Platform Team, as maintainer | How the modules divide the rules and the state | Composition, Logical Structure |
| Site Reliability Lead | What happens when the broker or the database is slow | Interaction, Resources, Error Handling |
| Data steward | Which order data is persisted, for how long and where | Information |
| Architecture Review Board | Whether the component still matches ADR-0002 and the SAD | Context, Traceability |

Concerns are the design stakeholders and their concerns of IEEE 1016-2009 clause 4.3, a
clause the standard aligned with IEEE Std 1471-2000.

# Context {#sec-context}

The service sits between the storefront and the rest of the order estate. It is the only writer
of the order ledger and the only producer of `OrderAccepted` events. It does not price an
order, authorise a payment or reserve stock; it records the order the storefront has already
qualified.

| Neighbour | Input to the component | Output from the component | Protocol |
| :--- | :--- | :--- | :--- |
| Customer storefront | `POST /orders` with the cart and an idempotency key | Order identifier and order status, or a rejection with its lines | HTTPS, JSON |
| Product catalogue | Availability per product line, cached for 60 seconds | — | HTTPS, JSON |
| Order event bus | — | `OrderAccepted` events from the outbox | AMQP 1.0 |
| Payment service | — | — (the storefront calls it before submission) | HTTPS, JSON |

# Composition {#sec-composition}

@fig-lld-composition opens the component into three modules: the adapter that owns the
protocol, the domain module that owns the rules and the ledger module that owns persistence and
the outbox.

```diagram
type: c4-component
id: fig-lld-composition
title: Order Intake Service, internal composition
legend: auto
boundaries:
  - id: order-intake
    label: Order Intake Service
    kind: container
    contains: [intake-adapter, order-domain, order-ledger]
elements:
  - id: intake-adapter
    kind: component
    label: Intake Adapter
    technology: ASP.NET Core 10
    description: Authenticates the caller, validates the payload and maps errors to problem details
  - id: order-domain
    kind: component
    label: Order Domain
    technology: C# 14
    description: Applies availability, state and identifier rules to a submitted cart
  - id: order-ledger
    kind: component
    label: Order Ledger
    technology: PostgreSQL 17
    description: Stores orders, their state journal and the events waiting for the bus
relations:
  - from: intake-adapter
    to: order-domain
    label: Submits the validated cart
  - from: order-domain
    to: order-ledger
    label: Writes the order and its outbox event
```

The ledger returns the stored identifier to the domain module inside the same call; the diagram
shows only the direction that writes, to keep the pair of modules readable.

# Logical Structure {#sec-logical_structure}

| Module or class | Responsibility | Depends on |
| :--- | :--- | :--- |
| `OrdersEndpoint` | Binds the HTTP request, checks the idempotency key and returns the response | `SubmitOrder`, `IdempotencyStore` |
| `SubmitOrder` | Orchestrates one submission: availability, identifier, ledger write, outbox append | `AvailabilityRule`, `OrderLedger`, `IDateClock` |
| `AvailabilityRule` | Decides whether every cart line can be accepted and names the lines that cannot | `IProductCatalogue` |
| `OrderLedger` | Persists an order, records its journal entry and appends the outbox row in one transaction | `OrdersDbContext` |
| `OutboxPublisher` | Reads unpublished outbox rows in order and confirms them on the bus | `OrderLedger`, `IOrderEventBus` |
| `IdempotencyStore` | Maps an idempotency key to the order it produced, for 24 hours | `OrdersDbContext` |

`SubmitOrder` is the only class allowed to write an order; `OrderLedger` never decides a rule
and `AvailabilityRule` never persists. Dependencies point inwards: the adapter depends on the
domain, and the domain depends on interfaces the ledger implements.

# Interfaces {#sec-interfaces}

| Operation | Input | Output | Errors |
| :--- | :--- | :--- | :--- |
| `POST /orders` | Cart with product lines and quantities, customer reference, `Idempotency-Key` | `201` with order identifier and status, `200` when the key was already used | `400` invalid payload, `409` unavailable lines, `503` ledger unavailable |
| `GET /orders/{id}` | Order identifier | Order with status and journal summary | `404` unknown order |
| `IOrderEventBus.Publish` | `OrderAccepted` event with event identifier | Acknowledgement | Transport failure, retried by the publisher |

The HTTP contract is described in the interface specification of the order intake API, version
2.1.0. Errors use RFC 9457 problem details, with the unavailable lines listed in an `errors`
extension member.

# Information {#sec-information}

| Entity | Attributes | Relations | Persistence |
| :--- | :--- | :--- | :--- |
| `Order` | identifier, customer reference, status, accepted timestamp | Has many `OrderLine` | `orders` table, append-only status through the journal |
| `OrderLine` | product reference, quantity, unit price at submission | Belongs to one `Order` | `order_lines` table |
| `OrderEvent` | event identifier, type, payload, published timestamp | Belongs to one `Order` | `outbox` table, deleted after confirmation and archival |
| `IdempotencyRecord` | key hash, order identifier, created timestamp | Refers to one `Order` | `idempotency_keys` table, expires after 24 hours |

The ledger is append-only for status: a status change adds a journal row and never rewrites the
previous one. Unit prices are copied at submission so a later catalogue change cannot alter an
accepted order.

# Interaction {#sec-interaction}

The two scenarios below carry the highest risk of the component: the successful submission that
writes the ledger and the outbox row, and the rejection that must leave no order behind.

## Successful submission {#sec-interaction-success}

@fig-lld-interaction-success shows the path of an accepted order, from the adapter to the
outbox row that the publisher ships to the bus afterwards, without the caller waiting for it.

```diagram
type: sequence
id: fig-lld-interaction-success
title: Successful order submission
participants:
  - {id: storefront, kind: system, label: Storefront, external: true}
  - {id: adapter, kind: container, label: Intake Adapter}
  - {id: domain, kind: container, label: Order Domain}
  - {id: ledger, kind: database, label: Order Ledger}
messages:
  - {from: storefront, to: adapter, label: "POST /orders"}
  - {from: adapter, to: domain, label: Submit cart}
  - {from: domain, to: ledger, label: Write order and outbox}
  - {from: ledger, to: domain, label: Order identifier, kind: reply}
  - {from: domain, to: adapter, label: Accepted order, kind: reply}
  - {from: adapter, to: storefront, label: "201, order id", kind: reply}
```

## Submission with an unavailable line {#sec-interaction-rejected}

@fig-lld-interaction-rejected shows the rejection path. Nothing is written: the availability
rule answers before the ledger is touched.

```diagram
type: sequence
id: fig-lld-interaction-rejected
title: Submission with an unavailable line
participants:
  - {id: storefront, kind: system, label: Storefront, external: true}
  - {id: adapter, kind: container, label: Intake Adapter}
  - {id: domain, kind: container, label: Order Domain}
  - {id: catalogue, kind: system, label: Product catalogue, external: true}
messages:
  - {from: storefront, to: adapter, label: "POST /orders"}
  - {from: adapter, to: domain, label: Submit cart}
  - {from: domain, to: catalogue, label: Check each line}
  - {from: catalogue, to: domain, label: Line two sold out, kind: reply}
  - {from: domain, to: adapter, label: Reject line two, kind: reply}
  - {from: adapter, to: storefront, label: "409, line two", kind: reply}
```

# State Dynamics {#sec-state_dynamics}

| State | Event | Guard | Action | Next state |
| :--- | :--- | :--- | :--- | :--- |
| `New` | `Submit` | Every line available | Assign identifier, write journal and outbox row | `Accepted` |
| `New` | `Submit` | A line unavailable | Return the unavailable lines | `Rejected` |
| `Accepted` | `Publish confirmed` | Outbox row confirmed by the bus | Stamp the event as published | `Accepted` |
| `Accepted` | `Cancel` | Order not yet allocated | Append a cancellation journal row and publish `OrderCancelled` | `Cancelled` |

`Rejected` is terminal and is never persisted: a rejected submission leaves no order row.

# Algorithms {#sec-algorithms}

The order identifier is a UUID version 7 generated inside the ledger transaction, so its
timestamp order matches the insertion order and the primary index stays append-friendly.

Availability is evaluated line by line against the catalogue cache. A line is unavailable when
the cached quantity is lower than the requested quantity or when the product is retired. The
rule collects every unavailable line instead of failing on the first one, because the storefront
shows them together.

The outbox publisher reads rows in identifier order, publishes one event at a time and confirms
it in the same connection. A row is retried with exponential backoff from 1 to 30 seconds; after
ten failures the publisher raises an alert and keeps the row unpublished rather than skipping
it.

# Resources {#sec-resources}

| Resource | Limit | Capacity | Concurrency |
| :--- | :--- | :--- | :--- |
| HTTP thread pool | 200 concurrent requests per instance | 40 submissions per second at p95 under 400 ms | Asynchronous handlers, no blocking calls |
| Ledger connections | 20 per instance | 60 concurrent transactions across three instances | Pooled, 5-second acquisition timeout |
| Outbox publisher | One active publisher per database | 500 events per second | Leader election through an advisory lock |
| Catalogue cache | 64 MB per instance | 20 000 product lines | Refreshed every 60 seconds, stale reads allowed for one cycle |

# Error Handling {#sec-error_handling}

| Failure | Detection | Response | Log |
| :--- | :--- | :--- | :--- |
| Invalid payload | Schema validation in the adapter | `400` problem details, no write | Warning with the request identifier, no payload |
| Unavailable line | Availability rule | `409` problem details with the line numbers | Information with order draft identifier |
| Ledger unavailable | Connection or transaction timeout | `503` with `Retry-After`, the caller retries | Error with the SQL state, no payload |
| Broker unavailable | Publish timeout in the publisher | The outbox row stays unpublished and is retried | Error once per minute, not once per event |
| Duplicate idempotency key | Key lookup before the transaction | `200` with the original order | Information with both request identifiers |

Failures never roll back an accepted order: once the ledger transaction commits, the event stays
in the outbox until the bus confirms it.

# Configuration {#sec-configuration}

| Parameter | Default | Environments | Effect |
| :--- | :--- | :--- | :--- |
| `Orders__MaxLinesPerOrder` | 100 | All | Rejects a cart above the limit with `400` |
| `Orders__IdempotencyWindowHours` | 24 | All | How long a key maps to its order |
| `Outbox__BatchSize` | 50 | All | Events read per publisher iteration |
| `Outbox__MaxAttempts` | 10 | All | Failures before the publisher alerts |
| `Catalogue__CacheSeconds` | 60 | All | Freshness of the availability cache |

Configuration is environment variables with the double-underscore convention; no secret is
stored in the draft or in the repository.

# Test Approach {#sec-test_approach}

| Level | What it covers | Tool | Exit criterion |
| :--- | :--- | :--- | :--- |
| Unit | Availability rules, identifier generation, state guards | xUnit and FsCheck | Every rule has a property test and every guard a counter-example test |
| Integration | Ledger transaction, outbox append, idempotency lookup | Testcontainers with PostgreSQL 17 | Every journal and outbox invariant holds under 10 000 concurrent submissions |
| Contract | HTTP request and response shapes against the interface specification | Schemathesis | No schema deviation in the contract suite |
| Performance | Submission latency with the broker stopped | k6 | p95 under 400 ms with the broker down |

# Traceability {#sec-traceability}

The matrix below is generated from `data/requirements.csv`; a requirement without a design
element or without a test is reported by `docforge validate` as `lld_requirement_untraced`.

<!-- lld-traceability -->
