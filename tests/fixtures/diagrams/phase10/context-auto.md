# Context, automatic layout

```diagram
type: c4-context
id: fig-context
title: "Order platform: system context"
layout: auto
legend: auto
elements:
  - {id: shops, kind: system, external: true, label: "Regional shops", description: "One instance per region; staff create orders"}
  - {id: bus, kind: system, external: true, label: "Event streaming platform", description: "Managed topics and connectors"}
  - {id: service, kind: system, label: "Order platform", description: "Validates, enriches and settles orders"}
  - {id: billing, kind: system, external: true, label: "Billing platform", description: "Single instance for the company"}
  - {id: registry, kind: system, external: true, label: "Product registry", description: "Third-party SaaS; owns product data"}
  - {id: checks, kind: system, external: true, label: "Fraud check services", description: "Scoring and verification"}
  - {id: clerk, kind: person, label: "Order clerk", description: "Resolves orders the registry cannot match"}
relations:
  - {from: shops, to: bus, label: "Order changes (connectors)"}
  - {from: service, to: bus, label: "Consumes and produces events"}
  - {from: bus, to: billing, label: "Settled orders (connectors)"}
  - {from: service, to: registry, label: "Looks up products"}
  - {from: service, to: checks, label: "Scores, verifies"}
  - {from: clerk, to: registry, label: "Resolves unmatched products"}
```
