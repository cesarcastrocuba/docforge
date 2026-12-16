---
title: "Threat Model: Fictional Order Service"
subtitle: "STRIDE analysis of the checkout and order path"
doc_type: "threat-model"
system: "Fictional Order Service"
version: "1.2.0"
language: "en"
date: "2026-11-20"
data:
  threats: "data/threats.csv"
document_control:
  version: "1.2.0"
  status: "Reviewed"
  owner: "Security Engineering"
  reviewers:
    - "Security Engineering"
    - "Order Platform Team"
  approvers:
    - "Head of Platform Security"
  history:
    - version: "1.2.0"
      date: "2026-11-20"
      author: "Security Engineering"
      changes: "Added audit and database threats after the design change"
contact:
  name: "Security Engineering"
  email: "security@example.com"
  location: "Madrid, Spain"
---

# Scope and Assets {#sec-scope_and_assets}

This model covers the checkout and order path of the Fictional Order Service, from the customer browser to the payment provider. It follows the OWASP Threat Modeling process and applies STRIDE to each element of the data-flow diagram.

The assets in scope are:

- **Order records**: what the customer bought, the price paid and the delivery address.
- **Payment results**: the provider reference and the authorisation outcome.
- **Audit events**: who changed an order and when.
- **Session credentials**: the tokens that identify a signed-in customer.

<!-- standards -->

# Data-Flow Diagram {#sec-data_flow_diagram}

The diagram shows the checkout process, the order service, the order store, the audit store and the payment provider. The dashed frame marks the order processing trust boundary; the two data stores sit outside it and are reached only through the order service.

```diagram
type: dataflow
id: fig-dfd
orientation: portrait
title: Order processing data flow
elements:
  - {id: customer, kind: external, label: Customer, at: [0, 0]}
  - {id: web, kind: process, label: 1. Checkout, at: [0, 1]}
  - {id: payments, kind: external, label: Payment provider, at: [0, 2]}
  - {id: audit, kind: store, label: D2 Audit log, at: [1, 0]}
  - {id: orders, kind: process, label: 2. Place order, at: [1, 1]}
  - {id: db, kind: store, label: D1 Orders, at: [1, 2]}
boundaries:
  - {id: platform, label: Order processing, contains: [web, orders]}
relations:
  - {from: customer, to: web, label: order request}
  - {from: web, to: orders, label: validated cart}
  - {from: orders, to: db, label: order record}
  - {from: orders, to: audit, label: audit event}
  - {from: orders, to: payments, label: payment request}
  - {from: payments, to: orders, label: payment result}
```

# Trust Boundaries {#sec-trust_boundaries}

- **Browser to platform**: the customer browser is untrusted. Every request is authenticated and validated at the web process.
- **Platform to payment provider**: the provider is an external party. Requests leave the trust boundary and callbacks re-enter it.
- **Application to audit store**: the order service may append audit events but must not read or rewrite them.

# Threats {#sec-threats}

Each threat below is rated with the OWASP Risk Rating Methodology. Likelihood and impact use three levels, and the risk level is their product: 1 to 2 is low, 3 to 4 is medium and 6 to 9 is high.

<!-- threat-table -->

# Mitigations {#sec-mitigations}

- **Session and sign-in (T-01, T-10)**: MFA for account changes, short-lived tokens and progressive lockout with bot detection.
- **Request integrity (T-02, T-07)**: prices are recalculated on the server and provider callbacks are signature-verified.
- **Proof of action (T-03)**: order confirmations are signed and stored with the order record.
- **Data at rest (T-04, T-06, T-08)**: managed-key encryption for backups, row-level security for reporting and a write-only role for the audit log.
- **Availability (T-05, T-09)**: per-account rate limits and a standby database node.

# Residual Risk {#sec-residual_risk}

The matrix below places each threat by its likelihood and impact. A threat whose mitigation is still open keeps its residual rating until the action closes.

<!-- risk-matrix -->

Two residual risks remain medium: unencrypted backup copies (T-04) and the reporting grant on raw ledger tables (T-06). Both are accepted until the next platform release, and both have an owner in the mitigation plan.

# Assumptions {#sec-assumptions}

- The payment provider continues to sign callbacks with the current key.
- The order service is the only writer to the order store.
- The audit log is shipped to immutable storage within one hour.
- The customer browser is outside the platform's control.

# Validation {#sec-validation}

Security Engineering reviewed the diagram with the order platform team on 2026-11-18. The model will be reviewed again when the payment provider changes its callback contract or when a new element joins the data-flow diagram.
