---
title: "API Design Guidelines: Larkspur Outfitters"
doc_type: "api-guidelines"
subtitle: "Rules for designing HTTP APIs"
scope: "Public, partner and internal HTTP APIs"
openapi_version: "3.1"
version: "1.0.0"
status: "Approved"
owner: "Integration team"
language: "en"
date: "2026-12-08"
data:
  rules: "data/rules.yaml"
  problems: "data/problems.yaml"
document_control:
  version: "1.0.0"
  status: "Approved"
  owner: "Integration team"
  reviewers: ["Architecture Review Board"]
  history:
    - version: "1.0.0"
      date: "2026-12-08"
      author: "Integration team"
      changes: "Guidelines approved by the review board"
---

# Introduction {#sec-introduction}

These guidelines apply to every HTTP API that Larkspur Outfitters, an invented retailer, builds
for its storefront, its partners and its own systems. They make the APIs look like one product to
the teams that use them. Event interfaces follow their own guidelines.

<!-- api-conformance -->

<!-- standards -->

# Principles {#sec-principles}

An API is designed before it is built: the OpenAPI document is the contract, and the code follows
it. An API is a product with an owner and consumers, so it changes without breaking them. The
guidelines prefer the standards of the web (HTTP semantics, problem details, RFC 3339 dates) over
conventions of our own.

# Rules {#sec-rules}

Each rule has an identifier that reviews and linter reports quote. A rule that a linter checks
names its lint rule; the others are checked in the design review.

<!-- api-rules-summary -->

<!-- api-rules -->

# Errors {#sec-errors}

Errors are returned as problem details (RFC 9457), with the media type application/problem+json.
When the status code says everything, the type is about:blank and the title is the status phrase.

<!-- api-problem-types -->

# Versioning and Compatibility {#sec-versioning}

Adding an optional field, an operation or a new response is compatible. Removing or renaming
anything, making an optional field required or changing a type is breaking and needs a new major
version. The previous major version is kept for twelve months after the new one is released.

# Governance and Exceptions {#sec-governance}

Every pull request that changes an OpenAPI document runs the linter. The design review checks the
rules a linter cannot. A team that cannot follow a MUST rule asks the review board for an
exception, which is recorded with its reason and expiry date. The integration team reviews these
guidelines every six months.
