---
title: "Payments platform proposal"
doc_type: proposal
template: modern
language: en
client: "Acme Mobility"
reference: "PROP-2026-014"
date: "2026-11-08"
valid_until: "2026-12-08"
---

# Introduction

Acme Mobility needs a payments platform that prices every order and invoices the merchant.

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

## Scope

The platform receives order payments, prices them, stores each transaction and sends invoices.

## Commercial proposal

The engagement covers design, delivery and a handover period for the Acme Mobility team.
