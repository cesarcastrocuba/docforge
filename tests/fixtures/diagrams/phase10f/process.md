---
title: "Phase 10f bed: dense event pipeline"
doc_type: generic
language: en
---

Invented content. A container diagram on a dense 5 x 7 grid with two
boundaries, ten topics, three services, two stores and four external systems.
The same grid in both styles: the checks must treat line crossings the same way.

```diagram
type: c4-container
id: fix-process-c4
title: "Parcel event pipeline"
style: classic
legend: auto
orientation: landscape
boundaries:
  - {id: intake-connectors, label: "Connector cluster: shop source and sink workers", kind: system, contains: [shop-in, shop-out]}
  - {id: billing-connectors, label: "Connector cluster: billing", kind: system, contains: [bill-in, bill-out]}
elements:
  - {id: shops, kind: system, external: true, label: "Shop systems", description: "One per country", at: [0, 0]}
  - {id: billing, kind: system, external: true, label: "Billing", description: "Single instance", at: [3, 0]}
  - {id: shop-in, kind: container, label: "Shop source connectors", technology: "Kafka Connect", description: "Reads shop changes", at: [0, 1]}
  - {id: shop-out, kind: container, label: "Shop sink connectors", technology: "Kafka Connect", description: "Writes parcel status", at: [1, 1]}
  - {id: bill-in, kind: container, label: "Billing source connector", technology: "Kafka Connect", description: "Reads billing replies", at: [2, 1]}
  - {id: bill-out, kind: container, label: "Billing sink connector", technology: "Kafka Connect", description: "Sends billing requests", at: [3, 1]}
  - {id: t-shop-in, kind: queue, label: "Shop events", technology: "Topic", at: [0, 2]}
  - {id: t-shop-out, kind: queue, label: "Status events", technology: "Topic", at: [1, 2]}
  - {id: t-bill-in, kind: queue, label: "Billing replies", technology: "Topic", at: [2, 2]}
  - {id: t-bill-out, kind: queue, label: "Billing requests", technology: "Topic", at: [3, 2]}
  - {id: mapper, kind: container, label: "Parcel mapper", technology: "Container", description: "Maps shop formats", at: [0, 3]}
  - {id: t-fixes, kind: queue, label: "Address fixes", technology: "Topic", at: [1, 3]}
  - {id: gateway, kind: container, label: "Partner gateway", technology: "Container", description: "Calls the partners", at: [3, 3]}
  - {id: t-request, kind: queue, label: "Routing request", technology: "Topic", at: [0, 4]}
  - {id: t-response, kind: queue, label: "Routing response", technology: "Topic", at: [1, 4]}
  - {id: t-notice, kind: queue, label: "Notices", technology: "Topic", at: [2, 4]}
  - {id: t-call, kind: queue, label: "Partner call", technology: "Topic", at: [3, 4]}
  - {id: router, kind: container, label: "Routing engine", technology: "Container", description: "Plans each delivery", at: [0, 5]}
  - {id: t-reply, kind: queue, label: "Partner reply", technology: "Topic", at: [3, 5]}
  - {id: plans, kind: database, label: "Plan store", technology: "Key-value", at: [0, 6]}
  - {id: steps, kind: database, label: "Step store", technology: "Key-value", at: [1, 6]}
  - {id: geo, kind: system, external: true, label: "Geocoding service", description: "Address lookup", at: [4, 3]}
  - {id: depots, kind: system, external: true, label: "Depot registry", description: "Depot master data", at: [4, 4]}
relations:
  - {from: shops, to: shop-in, label: "Shop changes", technology: "HTTPS"}
  - {from: shop-in, to: t-shop-in, label: "Produces", technology: "Kafka"}
  - {from: t-shop-in, to: mapper, label: "Consumes", technology: "Kafka"}
  - {from: mapper, to: t-request, label: "Produces", technology: "Kafka"}
  - {from: t-request, to: router, label: "Consumes", technology: "Kafka"}
  - {from: router, to: t-response, label: "Produces", technology: "Kafka"}
  - {from: t-response, to: mapper, label: "Consumes", technology: "Kafka"}
  - {from: mapper, to: t-shop-out, label: "Produces", technology: "Kafka"}
  - {from: t-shop-out, to: shop-out, label: "Consumes", technology: "Kafka"}
  - {from: shop-out, to: shops, label: "Parcel status", technology: "HTTPS"}
  - {from: billing, to: bill-in, label: "Replies", technology: "HTTPS"}
  - {from: bill-in, to: t-bill-in, label: "Produces", technology: "Kafka"}
  - {from: t-bill-in, to: mapper, label: "Consumes", technology: "Kafka"}
  - {from: gateway, to: t-bill-out, label: "Produces", technology: "Kafka"}
  - {from: t-bill-out, to: bill-out, label: "Consumes", technology: "Kafka"}
  - {from: bill-out, to: billing, label: "Requests", technology: "HTTPS"}
  - {from: router, to: plans, label: "Reads and writes", technology: "TCP", bidirectional: true}
  - {from: router, to: steps, label: "Reads and writes", technology: "TCP", bidirectional: true}
  - {from: router, to: t-notice, label: "Produces", technology: "Kafka"}
  - {from: t-notice, to: mapper, label: "Consumes", technology: "Kafka"}
  - {from: router, to: t-call, label: "Creates calls", technology: "Kafka"}
  - {from: t-call, to: gateway, label: "Consumes", technology: "Kafka"}
  - {from: gateway, to: t-reply, label: "Produces", technology: "Kafka"}
  - {from: t-reply, to: router, label: "Consumes", technology: "Kafka"}
  - {from: gateway, to: t-fixes, label: "Address fixes", technology: "Kafka"}
  - {from: t-fixes, to: mapper, label: "Consumes", technology: "Kafka"}
  - {from: gateway, to: geo, label: "Looks up", technology: "HTTPS"}
  - {from: gateway, to: depots, label: "Reads depots", technology: "HTTPS"}
```

```diagram
type: c4-container
id: fix-process-cloud
title: "Parcel event pipeline"
style: cloud
legend: none
orientation: landscape
boundaries:
  - {id: intake-connectors, label: "Connector cluster: shop source and sink workers", kind: system, contains: [shop-in, shop-out]}
  - {id: billing-connectors, label: "Connector cluster: billing", kind: system, contains: [bill-in, bill-out]}
elements:
  - {id: shops, kind: system, external: true, label: "Shop systems", description: "One per country", at: [0, 0]}
  - {id: billing, kind: system, external: true, label: "Billing", description: "Single instance", at: [3, 0]}
  - {id: shop-in, kind: container, label: "Shop source connectors", technology: "Kafka Connect", description: "Reads shop changes", at: [0, 1]}
  - {id: shop-out, kind: container, label: "Shop sink connectors", technology: "Kafka Connect", description: "Writes parcel status", at: [1, 1]}
  - {id: bill-in, kind: container, label: "Billing source connector", technology: "Kafka Connect", description: "Reads billing replies", at: [2, 1]}
  - {id: bill-out, kind: container, label: "Billing sink connector", technology: "Kafka Connect", description: "Sends billing requests", at: [3, 1]}
  - {id: t-shop-in, kind: queue, label: "Shop events", technology: "Topic", at: [0, 2]}
  - {id: t-shop-out, kind: queue, label: "Status events", technology: "Topic", at: [1, 2]}
  - {id: t-bill-in, kind: queue, label: "Billing replies", technology: "Topic", at: [2, 2]}
  - {id: t-bill-out, kind: queue, label: "Billing requests", technology: "Topic", at: [3, 2]}
  - {id: mapper, kind: container, label: "Parcel mapper", technology: "Container", description: "Maps shop formats", icon: k8s/pod, at: [0, 3]}
  - {id: t-fixes, kind: queue, label: "Address fixes", technology: "Topic", at: [1, 3]}
  - {id: gateway, kind: container, label: "Partner gateway", technology: "Container", description: "Calls the partners", icon: k8s/pod, at: [3, 3]}
  - {id: t-request, kind: queue, label: "Routing request", technology: "Topic", at: [0, 4]}
  - {id: t-response, kind: queue, label: "Routing response", technology: "Topic", at: [1, 4]}
  - {id: t-notice, kind: queue, label: "Notices", technology: "Topic", at: [2, 4]}
  - {id: t-call, kind: queue, label: "Partner call", technology: "Topic", at: [3, 4]}
  - {id: router, kind: container, label: "Routing engine", technology: "Container", description: "Plans each delivery", icon: k8s/pod, at: [0, 5]}
  - {id: t-reply, kind: queue, label: "Partner reply", technology: "Topic", at: [3, 5]}
  - {id: plans, kind: database, label: "Plan store", technology: "Key-value", at: [0, 6]}
  - {id: steps, kind: database, label: "Step store", technology: "Key-value", at: [1, 6]}
  - {id: geo, kind: system, external: true, label: "Geocoding service", description: "Address lookup", at: [4, 3]}
  - {id: depots, kind: system, external: true, label: "Depot registry", description: "Depot master data", at: [4, 4]}
relations:
  - {from: shops, to: shop-in, label: "Shop changes", technology: "HTTPS"}
  - {from: shop-in, to: t-shop-in, label: "Produces", technology: "Kafka"}
  - {from: t-shop-in, to: mapper, label: "Consumes", technology: "Kafka"}
  - {from: mapper, to: t-request, label: "Produces", technology: "Kafka"}
  - {from: t-request, to: router, label: "Consumes", technology: "Kafka"}
  - {from: router, to: t-response, label: "Produces", technology: "Kafka"}
  - {from: t-response, to: mapper, label: "Consumes", technology: "Kafka"}
  - {from: mapper, to: t-shop-out, label: "Produces", technology: "Kafka"}
  - {from: t-shop-out, to: shop-out, label: "Consumes", technology: "Kafka"}
  - {from: shop-out, to: shops, label: "Parcel status", technology: "HTTPS"}
  - {from: billing, to: bill-in, label: "Replies", technology: "HTTPS"}
  - {from: bill-in, to: t-bill-in, label: "Produces", technology: "Kafka"}
  - {from: t-bill-in, to: mapper, label: "Consumes", technology: "Kafka"}
  - {from: gateway, to: t-bill-out, label: "Produces", technology: "Kafka"}
  - {from: t-bill-out, to: bill-out, label: "Consumes", technology: "Kafka"}
  - {from: bill-out, to: billing, label: "Requests", technology: "HTTPS"}
  - {from: router, to: plans, label: "Reads and writes", technology: "TCP", bidirectional: true}
  - {from: router, to: steps, label: "Reads and writes", technology: "TCP", bidirectional: true}
  - {from: router, to: t-notice, label: "Produces", technology: "Kafka"}
  - {from: t-notice, to: mapper, label: "Consumes", technology: "Kafka"}
  - {from: router, to: t-call, label: "Creates calls", technology: "Kafka"}
  - {from: t-call, to: gateway, label: "Consumes", technology: "Kafka"}
  - {from: gateway, to: t-reply, label: "Produces", technology: "Kafka"}
  - {from: t-reply, to: router, label: "Consumes", technology: "Kafka"}
  - {from: gateway, to: t-fixes, label: "Address fixes", technology: "Kafka"}
  - {from: t-fixes, to: mapper, label: "Consumes", technology: "Kafka"}
  - {from: gateway, to: geo, label: "Looks up", technology: "HTTPS"}
  - {from: gateway, to: depots, label: "Reads depots", technology: "HTTPS"}
```
