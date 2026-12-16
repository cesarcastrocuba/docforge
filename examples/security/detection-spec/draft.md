---
title: "Detection Specification: Password Spraying Against Customer Accounts"
subtitle: "Many accounts, few attempts each, from a small set of sources"
doc_type: "detection-spec"
detection_id: "DET-0042"
status: "test"
level: "high"
attack:
  - "T1110.003"
data_sources:
  - "Identity provider sign-in logs"
  - "Edge proxy access logs"
owner: "Detection Engineering"
version: "0.3.0"
language: "en"
date: "2026-11-20"
data:
  cases: "data/cases.csv"
document_control:
  version: "0.3.0"
  status: "In test"
  owner: "Detection Engineering"
  reviewers:
    - "Security Operations Centre"
  history:
    - version: "0.3.0"
      date: "2026-11-20"
      author: "Detection Engineering"
      changes: "Added the slow-spray case; threshold lowered from 30 to 20 accounts"
contact:
  name: "Detection Engineering"
  email: "detection@example.com"
  location: "Madrid, Spain"
---

# Goal {#sec-goal}

Detect password spraying against the customer accounts of the online store of a fictional retailer: one source trying a few common passwords against many accounts, so that no single account reaches the lockout threshold.

<!-- standards -->

# Categorization {#sec-categorization}

The behaviour is MITRE ATT&CK technique T1110.003, Brute Force: Password Spraying, in the Credential Access tactic.

<!-- detection-summary -->

# Strategy Abstract {#sec-strategy_abstract}

The detection counts, for each source address and each five-minute window, the distinct customer accounts with a failed sign-in. It alerts when one source fails against 20 or more distinct accounts in a window, and enriches the alert with any successful sign-in from the same source in the next hour, because a success after a spray is the account that fell.

# Technical Context {#sec-technical_context}

Customer sign-ins go through the identity provider, which logs every attempt with the account, the result and the client address as the edge proxy saw it. The edge proxy adds the address of the client, not of a shared exit node, so a source is the customer's own address unless they use a public proxy. The rule is written as a Sigma rule and converted for the SIEM:

```yaml
title: Password spraying against customer accounts
status: test
logsource:
  product: identity_provider
  service: signin
detection:
  failed:
    result: failure
  condition: failed | count(account) by source_ip > 19
level: high
```

# Blind Spots and Assumptions {#sec-blind_spots_and_assumptions}

The detection assumes that one attacker uses few addresses. A spray spread over a botnet, with one attempt per address, stays under the threshold; case C-04 shows it, and it is the reason the detection is still in test. It also assumes the edge proxy's client address is honest; traffic through the content delivery network carries the original address in a header the proxy trusts only from the network's ranges.

# False Positives {#sec-false_positives}

The internal load tests sign in with hundreds of synthetic accounts from the test range; the range is excluded by address. A large office or a mobile carrier behind one address could show many customers failing at once after a password policy change; the alert shows the number of distinct user agents so the analyst can tell a crowd from a script.

# Validation {#sec-validation}

Each case is replayed in the test SIEM from recorded or synthetic logs.

<!-- validation-cases -->

# Priority {#sec-priority}

High: a successful spray gives an attacker working customer accounts, with stored cards and addresses, and the alert is rare enough (two to four a month in test) to be handled the same day.

# Response {#sec-response}

The analyst checks the successful sign-ins from the source in the enrichment, blocks the source at the edge for 24 hours and hands any account that signed in successfully to the account takeover playbook (PB-03).
