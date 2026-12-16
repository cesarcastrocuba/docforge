---
title: "Security Requirements: Customer Accounts and Orders"
subtitle: "ASVS level 2 requirements for the online store"
doc_type: "security-requirements"
system: "Online store: customer accounts, orders and customer service tools"
target_level: 2
asvs_version: "5.0.0"
version: "1.0.0"
status: "Reviewed"
owner: "Security Architecture"
language: "en"
date: "2026-11-20"
data:
  requirements: "data/requirements.csv"
document_control:
  version: "1.0.0"
  status: "Reviewed"
  owner: "Security Architecture"
  reviewers:
    - "Web Platform"
    - "Identity Team"
  history:
    - version: "1.0.0"
      date: "2026-11-20"
      author: "Security Architecture"
      changes: "First set, traced to ASVS 5.0.0"
contact:
  name: "Security Architecture"
  email: "security-architecture@example.com"
  location: "Madrid, Spain"
---

# Scope {#sec-scope}

These requirements apply to the customer-facing parts of the online store of a fictional retailer (sign-up, sign-in, sessions and orders) and to the customer service tools that read customer orders. Payments are out of scope: the payment page belongs to the provider.

<!-- standards -->

The requirement texts are the team's own words; the ASVS column gives the requirement they trace to, so a reader can check the standard for the full wording.

# Target Level {#sec-target_level}

The store holds customer accounts with addresses and order history, and lets customers spend stored balances, so it targets ASVS level 2, the level the standard recommends for applications that handle sensitive data. Level 3 requirements are recorded where the team already meets them.

<!-- requirements-summary -->

# Requirements {#sec-requirements}

<!-- requirements-table -->

# Gaps and Plan {#sec-gaps_and_plan}

<!-- requirements-gaps -->

The rate limit per source (SR-03) ships with the password spraying detection in January 2027. Limiting customer service to the orders of their case (SR-07) needs a change in the case tool and is planned for the second quarter of 2027; until then, access is logged and reviewed weekly.

# Verification {#sec-verification}

Requirements marked "test" have automated tests in the pipeline of the service that owns them; "review" means a reviewed pull request; "inspection" a recurring scan; "analysis" a written argument, kept in this document. The security architecture team re-checks every status before each major release.

# Exceptions {#sec-exceptions}

No exception is accepted. A requirement that cannot be met is a gap with an owner, not an exception.
