---
title: "Business Case: Larkspur Outfitters Order Management"
doc_type: "business-case"
subtitle: "Five Case Model, outline business case"
proposal: "Replace the ERP order module and add click and collect"
stage: "obc"
sponsor: "Chief Operating Officer"
currency: "EUR thousand"
discount_rate: 3.5
version: "1.0.0"
status: "Reviewed"
owner: "Enterprise Architecture Team"
language: "en"
date: "2026-12-08"
data:
  objectives: "data/objectives.yaml"
  csfs: "data/csfs.yaml"
  options: "data/options.csv"
  cashflows: "data/cashflows.csv"
document_control:
  version: "1.0.0"
  status: "Reviewed"
  owner: "Enterprise Architecture Team"
  reviewers: ["Investment Committee"]
  history:
    - version: "1.0.0"
      date: "2026-12-08"
      author: "Enterprise Architecture Team"
      changes: "Outline business case for the investment committee"
---

# Executive Summary {#sec-executive_summary}

Larkspur Outfitters, an invented retailer, asks the investment committee to fund a new Order
service and a bought stock visibility service, replacing the order module of its legacy ERP and
adding click and collect in its 120 stores. Over six years this option has a net present social
value of about 0.6 million euros, the only positive one on the short list. The committee is asked
to approve the outline business case and the procurement of the stock visibility service. All
figures are fictitious.

<!-- standards -->

# Strategic Case {#sec-strategic_case}

Orders from every channel run through a module of the ERP whose support contract ends in 2028.
Stock in stores is not visible in real time, so click and collect cannot be offered and one order
in twenty misses its promised date. The omnichannel strategy asks for both to change.

<!-- spending-objectives -->

The scope is order management for the web, the stores and the phone team; payments and the
storefront stay as they are. The main risks are the migration of open orders and the readiness
of store staff; the main dependency is the container platform.

# Economic Case {#sec-economic_case}

The options were judged against the five critical success factors of the Green Book.

<!-- critical-success-factors -->

Six options were on the long list. Outsourcing was discarded; the other five form the short list,
with business as usual as the benchmark.

<!-- options-longlist -->

Costs include optimism bias, from 10% for the smaller changes to 40% for the full suite. The
preferred option is the only one whose benefits exceed its costs.

<!-- economic-appraisal -->

The appraisal leaves out the reputational benefit of reliable delivery dates. With benefits 10%
lower, the preferred option still has a positive value; with benefits 20% lower, its costs exceed them.

# Commercial Case {#sec-commercial_case}

The Order service is built by the internal ordering team. The stock visibility service is bought
as a subscription through an open tender, with payment per store and service credits for missed
availability.

# Financial Case {#sec-financial_case}

The capital cost of 2.1 million euros over two years fits the capital budget of 4 million euros.
Running costs fall from the third year, when the ERP order module is retired. A contingency of
15% is held by the programme board.

# Management Case {#sec-management_case}

The chief operating officer is the senior responsible owner, with a programme board that meets
monthly. Delivery follows the three work packages of the gap analysis. Benefits are measured
against the spending objectives each quarter, and an evaluation follows a year after the ERP
module is retired.
