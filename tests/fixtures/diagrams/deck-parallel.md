---
title: 'Platform flows'
doc_type: 'presentation'
language: 'en'
template: 'modern'
---

<!-- layout: content -->
# Platform flows

```diagram
type: c4-container
elements:
  - id: api
    kind: container
    label: Payments API
    technology: Java
    description: Receives order payments
    at: [0, 0]
  - id: merchant
    kind: system
    external: true
    label: Merchant systems
    description: Bills the merchant
    at: [0, 2]
  - id: bus
    kind: queue
    label: Invoice queue
    technology: Service Bus
    at: [1, 2]
boundaries:
  - id: platform
    label: Payments platform
    contains: [api]
relations:
  - from: api
    to: merchant
    label: Sends invoices to
    technology: HTTPS/JSON
  - from: merchant
    to: api
    label: Confirms
  - from: api
    to: bus
    label: Publishes
```
