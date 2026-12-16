---
title: "Control Matrix: Online Store and Fulfilment"
subtitle: "Statement of Applicability for the information security management system"
doc_type: "control-matrix"
scope: "Online store, order management and fulfilment of a fictional retailer"
framework: "iso27001-2022"
version: "2.0.0"
status: "Approved"
owner: "Information Security"
review_date: "2027-06-30"
language: "en"
date: "2026-11-20"
data:
  controls: "data/controls.csv"
document_control:
  version: "2.0.0"
  status: "Approved"
  owner: "Information Security"
  reviewers:
    - "Risk Committee"
  approvers:
    - "Chief Information Security Officer"
  history:
    - version: "2.0.0"
      date: "2026-11-20"
      author: "Information Security"
      changes: "Annual review after the risk assessment of October 2026"
contact:
  name: "Information Security"
  email: "security@example.com"
  location: "Madrid, Spain"
---

# Scope and Context {#sec-scope_and_context}

The information security management system of this fictional retailer covers the online store, order management and the fulfilment centres that ship online orders. Stores and their tills are outside it and are covered by the card industry programme. The controls protect customer accounts and orders, payment results, stock and the data the retailer shares with carriers.

<!-- standards -->

The control names in this matrix are short labels written by the security team; the full requirement of each control is in the standard, which the team holds under licence.

# Method {#sec-method}

Controls were selected from the risk assessment of October 2026: each risk above the appetite was treated, and the controls of the treatment were compared with Annex A, as clause 6.1.3 asks. Every Annex A control is listed below, with the reason it is included or excluded. Each included control names the NIST CSF 2.0 subcategory it serves where the team reports against both, so the board sees one picture.

The risk committee reviewed the matrix on 18 November 2026 and the CISO approved it two days later.

# Statement of Applicability {#sec-statement_of_applicability}

<!-- control-summary -->

<!-- control-matrix -->

# Exclusions {#sec-exclusions}

Three controls are excluded. Each exclusion was challenged in the risk committee and kept because the risk it treats does not exist in scope.

<!-- control-exclusions -->

# Implementation Status {#sec-implementation_status}

Most controls are implemented. The partial and planned ones are listed in the matrix above, and each has a treatment plan.

<!-- control-coverage -->

# Gaps and Treatment {#sec-gaps_and_treatment}

Every control that is partial or planned has a treatment plan in the risk register, with an owner and a date. The two largest gaps are data leakage prevention for the customer service tools (A.8.12) and the separation of the test environments of the new order platform (A.8.31); both are due by the end of the second quarter of 2027.

# Approval {#sec-approval}

Approved by the Chief Information Security Officer on 20 November 2026. The next review is due by 30 June 2027, or earlier if the scope changes.
