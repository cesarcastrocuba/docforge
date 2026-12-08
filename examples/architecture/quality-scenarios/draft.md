---
title: "Quality Scenarios: Larkspur Outfitters Checkout"
doc_type: "quality-scenarios"
subtitle: "Utility tree, scenarios and fitness functions"
system: "Larkspur Outfitters checkout"
version: "1.0.0"
status: "Reviewed"
owner: "Software Architecture Team"
language: "en"
date: "2026-12-08"
data:
  scenarios: "data/scenarios.csv"
document_control:
  version: "1.0.0"
  status: "Reviewed"
  owner: "Software Architecture Team"
  reviewers: ["Architecture Review Board"]
  history:
    - version: "1.0.0"
      date: "2026-12-08"
      author: "Software Architecture Team"
      changes: "Scenarios from the quality attribute workshop"
---

# Business Drivers {#sec-business_drivers}

Larkspur Outfitters, an invented online retailer, takes most of its yearly orders in a few sale
weeks. Two drivers rank the qualities: the checkout must hold peak traffic without slowing down,
and it must never charge a customer twice when the payment provider fails. A new payment method
is requested about twice a year.

<!-- standards -->

# Utility Tree {#sec-utility_tree}

The workshop produced eight scenarios under six ISO/IEC 25010:2023 characteristics. Four are rated
high importance, and two of them, QS-01 and QS-02, are also hard to achieve: they drive the
architecture.

<!-- utility-tree -->

# Quality Attribute Scenarios {#sec-scenarios}

Each scenario states its six parts, so a test can check its response measure.

<!-- scenario-catalog -->

# Fitness Functions {#sec-fitness_functions}

Seven scenarios have a fitness function and six of them run automatically. QS-03 is checked by a
monthly game day, and QS-06 has no fitness function yet because it is a delivery-time target.

<!-- fitness-functions -->

# Trade-offs and Sensitivity Points {#sec-tradeoffs}

Retrying a timed-out payment (QS-02) adds up to 15 minutes before a pending order is resolved,
which the latency scenario (QS-01) does not cover: the customer sees the order as pending. The
payment port that makes QS-06 possible is a sensitivity point for QS-02, because every adapter
must keep the idempotency key.
