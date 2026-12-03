---
title: "Use a queue between ordering and kitchen"
subtitle: "Bakery orders platform"
author: "Bakery platform team"
date: "2026-12-02"
language: "en"
---

# Use a queue between ordering and kitchen

<!-- layout hint only DocForge reads -->

## Context

The ordering app calls the kitchen service directly. At the Saturday peak the kitchen service
slows down and orders time out.

## Decision

Put a queue between the two services, so orders wait instead of failing.

```diagram
type: c4-container
id: orders-flow
title: Orders with a queue
alt: The ordering app puts each order on a queue; the kitchen service takes orders from the queue.
elements:
  - {id: app, kind: container, label: Ordering app, technology: TypeScript, description: Takes orders}
  - {id: queue, kind: queue, label: Order queue, technology: Managed queue, description: Holds orders}
  - {id: kitchen, kind: container, label: Kitchen service, technology: Go, description: Plans baking}
relations:
  - {from: app, to: queue, label: Puts orders on, technology: AMQP}
  - {from: kitchen, to: queue, label: Takes orders from, technology: AMQP}
```

## Consequences

| Effect | Note |
| --- | --- |
| Orders survive a slow kitchen | They wait in the queue |
| One more service to run | Managed by the provider |

## Follow-up

Measure the queue depth at the next Saturday peak.
