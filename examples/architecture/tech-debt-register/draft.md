---
title: "Technical Debt Register: Larkspur Outfitters Checkout"
doc_type: "tech-debt-register"
subtitle: "Items, principal, interest and repayment"
system: "Larkspur Outfitters checkout"
unit: "person-days"
period: "month"
version: "1.0.0"
status: "Reviewed"
owner: "Software Architecture Team"
language: "en"
date: "2026-12-08"
data:
  items: "data/items.yaml"
document_control:
  version: "1.0.0"
  status: "Reviewed"
  owner: "Software Architecture Team"
  reviewers: ["Architecture Review Board"]
  history:
    - version: "1.0.0"
      date: "2026-12-08"
      author: "Software Architecture Team"
      changes: "Register reviewed after the autumn sale"
---

# Context and Scope {#sec-context}

The register covers the checkout of Larkspur Outfitters, an invented retailer: the web
storefront and the Order service with its Pricing, Ordering, Payment and Customer modules.
Debt is found in retrospectives, architecture reviews and incident postmortems. Principal is
the effort to repay an item now and interest the extra effort it costs each month while it
stays, both in person-days estimated by the team that owns the item.

<!-- standards -->

# Debt Summary {#sec-summary}

Five items are open or in progress, with a principal of 78 person-days and an interest of 13.5
person-days a month. The shared order database alone costs six person-days a month.

<!-- debt-summary -->

Two items were taken on deliberately and prudently, to meet the first sale date; the reckless
ones were not noticed until they hurt.

<!-- debt-quadrant -->

# Debt Register {#sec-register}

<!-- debt-register -->

# Technical Debt Items {#sec-items}

Each item follows the technical debt item template: name, description, consequences,
remediation approach and reporter or assignee.

<!-- debt-items -->

# Repayment Plan {#sec-repayment}

The teams set aside a fifth of each iteration for debt. TD-02 is repaid before the spring sale,
because it costs most for its size; TD-01 continues as planned in ADR-0012.

# Governance and Review {#sec-governance}

The architecture review board accepts new deliberate debt and links accepted items to the risk
register, as TD-05 is to risk R-07. The register is reviewed after each sale season.
