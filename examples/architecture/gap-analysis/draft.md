---
title: "Gap Analysis: Larkspur Outfitters Order Management"
doc_type: "gap-analysis"
subtitle: "Baseline versus Target Architecture"
scope: "Order management, all channels"
baseline_date: "2026-11-30"
target_date: "2028-06-30"
version: "1.0.0"
status: "Reviewed"
owner: "Enterprise Architecture Team"
language: "en"
date: "2026-12-08"
data:
  blocks: "data/blocks.csv"
document_control:
  version: "1.0.0"
  status: "Reviewed"
  owner: "Enterprise Architecture Team"
  reviewers: ["Architecture Review Board"]
  history:
    - version: "1.0.0"
      date: "2026-12-08"
      author: "Enterprise Architecture Team"
      changes: "Gap analysis for the order management programme"
---

# Purpose and Scope {#sec-purpose_scope}

Larkspur Outfitters, an invented retailer, takes orders on the web, in its stores and by phone.
Orders today run through a module of its legacy ERP. The architecture vision moves order
management to a dedicated service and adds click and collect. This analysis compares the
baseline and target building blocks in the business, data, application and technology domains
and lists every gap the programme must close.

<!-- standards -->

# Baseline Architecture {#sec-baseline}

The baseline comes from the application portfolio of November 2026 and from interviews with
store operations and the ERP team. Orders are keyed in by store staff, by the web storefront or
by the phone team, and all of them land in the ERP order module, which runs nightly batch jobs on
the mainframe in the company data centre.

# Target Architecture {#sec-target}

In the target, an Order service on a managed container platform owns orders for every channel.
Stock is visible in real time through a bought inventory service, which makes click and collect
possible. Product data moves from spreadsheets to a product master.

# Gap Matrices {#sec-gap_matrix}

Each matrix follows the TOGAF gap analysis technique: baseline building blocks as rows, with a
final row New, and target building blocks as columns, with a final column Eliminated. Anything
under Eliminated or New is a gap.

<!-- gap-summary -->

<!-- gap-matrix -->

# Consolidated Gaps, Solutions and Dependencies {#sec-consolidated}

The table lists every gap with its potential solution, the work package that closes it and
the building blocks it depends on.

<!-- gap-consolidated -->

# Stakeholder Concerns and Impact {#sec-impact}

Store operations asked how associates will learn the new order screens; that concern became the
training gap B-05. Finance asked about the data centre lease, which the technology gaps answer.

# Transition and Next Steps {#sec-next_steps}

The gaps group into three work packages. WP-1 builds the Order service and retires the ERP
order module, WP-2 adds click and collect with its inventory and product data, and WP-3 leaves
the data centre. The roadmap orders them in two transition architectures.
