---
title: "Total Cost of Ownership: Orchard Lane Fulfilment Platform"
subtitle: "Five-year business case for the composable commerce transition"
doc_type: "tco"
currency: "EUR"
horizon_years: 5
discount_rate: 7.5
scenarios:
  - "Baseline"
  - "Target"
language: "en"
date: "2026-11-22"
data:
  costs: "data/costs.csv"
  benefits: "data/benefits.csv"
document_control:
  version: "1.0.0"
  status: "Review"
  owner: "Enterprise Architecture Office"
  reviewers:
    - "Finance Business Partner"
    - "Platform Engineering Lead"
  approvers:
    - "Chief Information Officer"
  history:
    - version: "0.9.0"
      date: "2026-11-05"
      author: "Enterprise Architecture Office"
      changes: "First cost model with the baseline scenario"
    - version: "1.0.0"
      date: "2026-11-22"
      author: "Enterprise Architecture Office"
      changes: "Target scenario, benefits and recommendation"
contact:
  name: "Orchard Lane Retail Group"
  email: "architecture@example.com"
  location: "Leeds, United Kingdom"
---

# Executive Summary {#sec-executive_summary}

Orchard Lane Retail Group operates a fulfilment platform that is approaching the end of its
hardware life. Keeping it in the current data centre costs more every year, while a
containerised platform on managed cloud services removes the refresh cycle and shortens the
delivery lead time for new carriers.

Over five years the target scenario costs less in total and appears in @tbl-tco-comparison with
a payback in year four. This document records the model, its assumptions and the conditions
under which the recommendation still holds.

<!-- standards -->

# Scope and Assumptions {#sec-scope_and_assumptions}

The model covers the fulfilment platform only: warehouse routing, carrier integration, stock
allocation and the supporting data stores. Store systems, the e-commerce front end and
corporate finance remain out of scope.

The figures rest on five assumptions:

- Labour is costed at the internal charge-out rate of the platform team, not at agency rates.
- Cloud prices follow the provider's published list price with no committed-use discount.
- The baseline hardware refresh in year one is unavoidable if the migration does not happen.
- Benefits start when a capability reaches production, not when the work package closes.
- No inflation is applied; all amounts are in nominal euros.

# Cost Model {#sec-cost_model}

Costs follow the FinOps Foundation total-cost-of-ownership categories. Capital expenditure
(CAPEX) covers assets bought and owned, and operating expenditure (OPEX) covers consumption
and subscriptions. Both scenarios use the same five-year horizon so the comparison is
like-for-like.

| Category | Baseline data centre | Target cloud platform |
| :--- | :--- | :--- |
| Hardware and migration | Server refresh in year one | Landing zone and service migration |
| Hosting | Data centre and disaster recovery site | Cloud platform and network |
| Software | Database and middleware licences | Managed data services |
| People | Platform team at the internal rate | Platform team at the internal rate |

: Cost categories in both scenarios {#tbl-tco-categories}

# Scenarios Compared {#sec-scenarios_compared}

The tables below are generated from `data/costs.csv` and `data/benefits.csv`. The summary
compares the total cost, the net present value at a 7.5% discount rate, the quantified
benefits, the return on investment and the payback year. The annual profiles show where the
money is spent in each scenario.

<!-- tco-summary -->

# Benefits and ROI {#sec-benefits_and_roi}

The target scenario recovers part of its cost through two benefits that the baseline cannot
deliver: a lower cost of unplanned downtime once traffic moves to the resilient platform, and
productivity gains in the operations team when carrier onboarding stops requiring manual
configuration.

Benefits are counted from the year a capability reaches production. Year one therefore shows
a partial benefit for the order and checkout migration only.

# Sensitivity and Risks {#sec-sensitivity_and_risks}

The recommendation survives a ten percent increase in cloud consumption in every year. It
does not survive a two-year delay to the order migration, because the baseline refresh would
then overlap with the cloud run rate.

- **Price risk:** provider discounts are not included, so the target scenario is conservative.
- **Delivery risk:** a late data platform delays every dependent work package by one quarter.
- **Scope risk:** carrier integration is the largest single migration item; a new carrier
  contract during the migration would change the estimate.
- **Currency risk:** the provider bills in euros under the current agreement. A move to US
  dollar billing would add an exchange-rate exposure the model does not carry.

# Recommendation {#sec-recommendation}

Approve the target cloud platform scenario and fund the platform foundation and order
migration in the first year. Keep the baseline hardware refresh limited to the capacity needed
until the order service is live, then stop buying data centre assets.

Approval is conditional on three checks at the end of the first quarter: the landing zone
passes the security review, the data platform meets its recovery objectives, and the run rate
stays within ten percent of the model.

# Annexes {#sec-annexes}

The line-item detail lives in `data/costs.csv` and `data/benefits.csv` beside this document.
Both files are hashed into the build record, so a change to either one marks the document
stale until it is rebuilt.
