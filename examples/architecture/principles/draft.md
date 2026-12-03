---
title: "Architecture Principles: Lumen Grid Customer Platform"
subtitle: "Principles and standards for the customer data platform programme"
doc_type: "principles"
scope: "Lumen Grid customer data platform programme, 2026 to 2028"
owner: "Architecture Review Board"
language: "en"
date: "2026-11-22"
data:
  principles: "data/principles.yaml"
document_control:
  version: "2.0"
  status: "Approved"
  owner: "Architecture Review Board"
  reviewers:
    - "Chief Information Security Officer"
    - "Head of Customer Operations"
  approvers:
    - "Technology Steering Committee"
  history:
    - version: "1.0"
      date: "2025-05-12"
      author: "Enterprise Architect"
      changes: "First set of platform principles"
    - version: "2.0"
      date: "2026-11-22"
      author: "Enterprise Architect"
      changes: "Added data and technology principles and the waiver process"
contact:
  name: "Architecture Review Board"
  email: "architecture@lumengrid.example"
  location: "Bristol, United Kingdom"
---

# Purpose and Scope {#sec-purpose}

These principles guide every architecture decision in the Lumen Grid customer data
platform programme. They apply to the customer portal, the metering data services and
the partner integration layer, whether a team builds a new service or changes one that
already runs.

Each principle is deliberately short. The statement is the rule a review can test; the
rationale explains the risk it removes; the implications state what compliance costs in
process, tooling or budget. A principle that cannot be tested in a design review is
rewritten or retired.

<!-- standards -->

# Principles {#sec-principles}

The principles below follow the TOGAF architecture principle template and are grouped
by the four architecture domains. The table of principles is generated from the
declared data file, so the same wording reaches every programme document.

<!-- principles -->

# Standards and Guidelines {#sec-standards}

A standard is mandatory when a principle needs a concrete technology or format to be
testable. A guideline is the recommended way to meet a standard when more than one
option is acceptable. @tbl-standards lists the standards the review board enforces
today.

| Standard | Scope | Status |
| :--- | :--- | :--- |
| OpenAPI 3.1 | Every synchronous HTTP interface exposed outside the platform | Mandatory |
| AsyncAPI 3.0 | Every event stream published to another domain | Mandatory |
| RFC 9457 problem details | Every HTTP error returned by a platform service | Mandatory |
| Semantic Versioning 2.0.0 | Every published interface and every shared library | Mandatory |
| MADR decision records | Every architecture decision that changes a quality attribute | Guideline |

: Standards baseline {#tbl-standards}

A team that cannot meet a mandatory standard requests a waiver before the design review,
not after delivery. The waiver records the standard, the reason and the date the
exception is reviewed again.

# Exceptions and Waivers Process {#sec-exceptions}

1. The team raises a waiver request naming the principle or standard, the affected
   service, the reason and the proposed duration.
2. The architecture review board assesses the residual risk with the security and
   operations representatives and records the decision in the review minutes.
3. An approved waiver carries an expiry date of no more than twelve months and a named
   owner; the next review checks whether the exception is still needed.
4. An expired waiver is a finding in the next architecture assessment until the team
   either complies or requests a new waiver.

An approved waiver is never a silent precedent: it applies only to the named service
and the recorded duration.

# Governance and Review {#sec-governance}

The architecture review board owns these principles and reviews them every six months,
and sooner when a new regulation, a major platform change or a repeated waiver changes
the risk. A principle is retired when no current service can be tested against it, or
when a standard replaces it. Retiring a principle requires the same approval as adding
one, and the change appears in the history of this document.
