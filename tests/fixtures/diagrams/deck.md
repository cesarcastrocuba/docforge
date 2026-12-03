---
title: 'Online shop payments platform'
doc_type: 'presentation'
language: 'en'
template: 'modern'
---

<!-- layout: title -->
# Online shop payments platform
C4 container view

Note:
Introduce the platform before the diagram.

---

<!-- layout: content -->
# The platform at a glance

```diagram
type: c4-container
title: Online shop payments platform
elements:
  - id: shopper
    kind: person
    label: Online shopper
    description: Buys goods from the online shop
    at: [0, 1]
  - id: api
    kind: container
    label: Payments API
    technology: Java, Spring Boot
    description: Receives order payments and settles them
    at: [1, 1]
  - id: db
    kind: database
    label: Transactions DB
    technology: Azure SQL
    at: [2, 1]
  - id: merchant
    kind: system
    external: true
    label: Merchant systems
    description: Receives the daily invoices
    at: [1, 3]
boundaries:
  - id: platform
    label: Payments platform
    contains: [api, db]
relations:
  - from: shopper
    to: api
    label: Sends order payments to
    technology: HTTPS
  - from: api
    to: db
    label: Reads and writes
    technology: JDBC
  - from: api
    to: merchant
    label: Sends invoices to
    technology: HTTPS/JSON
```

Note: Walk through the flow from the customer to the invoice.
