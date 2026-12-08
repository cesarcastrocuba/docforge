---
title: "Domain Model: Larkspur Outfitters Checkout"
doc_type: "domain-model"
subtitle: "Bounded contexts, context map, ubiquitous language and aggregates"
domain: "Online retail checkout"
version: "1.0.0"
status: "Proposed"
owner: "Software Architecture Team"
language: "en"
date: "2026-12-08"
data:
  contexts: "data/contexts.yaml"
  relationships: "data/relationships.yaml"
  terms: "data/terms.yaml"
  aggregates: "data/aggregates.yaml"
document_control:
  version: "1.0.0"
  status: "Proposed"
  owner: "Software Architecture Team"
  reviewers: ["Architecture Review Board"]
  history:
    - version: "1.0.0"
      date: "2026-12-08"
      author: "Software Architecture Team"
      changes: "First domain model of the checkout"
---

# Domain Overview {#sec-domain_overview}

Larkspur Outfitters, an invented online retailer, sells outdoor clothing through its web store.
The checkout domain turns a basket into a paid, confirmed order. Two subdomains are core
because they set the retailer apart: ordering, which must never lose or double-charge an order,
and pricing, which runs the promotions the marketing team designs every week. Catalog, payments
and fulfilment are supporting subdomains built in house; identity is generic and bought as a
managed service.

<!-- standards -->

# Bounded Contexts {#sec-bounded_contexts}

The model has six bounded contexts, one per team. @tbl-context-catalog lists them with their
type and responsibility.

<!-- context-catalog -->

# Context Map {#sec-context_map}

@fig-context-map shows how the models relate. Ordering sits downstream of four contexts and
upstream of fulfilment. The pricing and ordering teams work as a partnership because a price
change and an order change usually ship together. Fulfilment protects its shipment model with an
anticorruption layer over the order events.

<!-- context-map -->

<!-- context-relationships -->

# Bounded Context Canvases {#sec-context_canvases}

Each context is described with the Bounded Context Canvas. The two core contexts have a full
canvas; the supporting and generic ones record their classification and role.

<!-- context-canvas -->

# Ubiquitous Language {#sec-ubiquitous_language}

Each term means one thing inside its context. "Order" appears twice on purpose: in ordering it is
the customer's commitment to pay, in fulfilment it is the shipment request.

<!-- ubiquitous-language -->

# Aggregates {#sec-aggregates}

Three aggregates hold the invariants the checkout cannot break. Each one is changed in a single
transaction and publishes domain events for the other contexts.

<!-- aggregate-catalog -->

# Design Decisions {#sec-design_decisions}

Pricing is a separate context, not part of ordering, because its rules change weekly and are
owned by another team. Payments exposes an open host service so the mobile app and the store
reuse one payment API.
