---
title: "Two diagrams"
doc_type: generic
template: modern
language: en
---

# Two diagrams

The note keeps two diagrams so their drawings share one document.

```diagram
type: c4-context
title: Online banking
elements:
  - id: customer
    kind: person
    label: Bank customer
    description: Checks balances and moves money
    at: [0, 0]
  - id: bank
    kind: system
    label: Online banking system
    description: Holds accounts and moves money
    at: [0, 1]
relations:
  - from: customer
    to: bank
    label: Views accounts
```

Between the two diagrams there is a sentence.

```diagram
type: c4-container
title: Card payments
elements:
  - id: merchant
    kind: system
    label: Merchant terminal
    description: Captures card payments
    at: [0, 0]
  - id: gateway
    kind: container
    label: Payment gateway
    technology: Go
    description: Authorises each payment
    at: [0, 1]
  - id: ledger
    kind: database
    label: Ledger DB
    technology: PostgreSQL
    at: [0, 2]
boundaries:
  - id: acquiring
    label: Acquiring platform
    contains: [gateway, ledger]
relations:
  - from: merchant
    to: gateway
    label: Sends authorisations
  - from: gateway
    to: ledger
    label: Records
```
