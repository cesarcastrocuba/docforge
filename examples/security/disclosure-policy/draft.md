---
title: "Vulnerability Disclosure Policy"
subtitle: "How to report a security vulnerability in our store, apps and services"
doc_type: "disclosure-policy"
organisation: "Fictional Retail Group"
report_to:
  - "security@example.com"
  - "https://example.com/security/report"
policy_url: "https://example.com/security/policy"
expires: "2027-06-30"
languages: ["en", "es"]
encryption: "https://example.com/security/pgp-key.txt"
cra: true
version: "1.0.0"
status: "Published"
owner: "Product Security Team"
language: "en"
date: "2026-11-20"
data:
  timelines: "data/timelines.csv"
document_control:
  version: "1.0.0"
  status: "Published"
  owner: "Product Security Team"
  approvers:
    - "Chief Information Security Officer"
    - "Legal"
  history:
    - version: "1.0.0"
      date: "2026-11-20"
      author: "Product Security Team"
      changes: "First published policy"
---

# Scope {#sec-scope}

This policy covers the online store, the mobile apps and the public interfaces of a fictional retail group, and the firmware of the self-checkout terminals it sells to franchisees. It does not cover the services of our suppliers, which have their own policies.

<!-- standards -->

# How to Report {#sec-how_to_report}

Send your report by e-mail or through the form below. Tell us what is affected, how to reproduce the issue and what an attacker could do with it; a proof of concept helps, data you accessed does not. Encrypt sensitive details with our key. Our `security.txt`, published at `/.well-known/security.txt`, says the same:

<!-- security-txt -->

# What to Expect {#sec-what_to_expect}

<!-- disclosure-timelines -->

We keep you informed at each stage and tell you if a target slips, and why.

# Safe Harbour {#sec-safe_harbour}

We will not take legal action against research that follows this policy: that stays within the scope, avoids harm to customers and data, stops at the minimum needed to show the issue and gives us the time above before anything is published. If in doubt, ask us first.

# Coordinated Disclosure {#sec-coordinated_disclosure}

We agree the publication date with you. We publish an advisory when a fix is available, with a CVE identifier where one applies, and we tell affected franchisees before the advisory goes out.

# Out of Scope {#sec-out_of_scope}

Denial of service, social engineering of staff or customers, physical attacks on stores and reports from automated scanners without a shown impact are out of scope.

# Recognition {#sec-recognition}

With your permission, we name you in the advisory and on our acknowledgements page.

# Regulatory Reporting {#sec-regulatory_reporting}

The self-checkout firmware is a product with digital elements under the Cyber Resilience Act (Regulation (EU) 2024/2847). From 11 September 2026, when we learn that a vulnerability in it is actively exploited, we notify it through ENISA's single reporting platform to the CSIRT designated as coordinator: an early warning within 24 hours, a notification within 72 hours and a final report within 14 days of a corrective measure being available.
