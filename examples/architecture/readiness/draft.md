---
title: "Production Readiness Review: Order Intake Service 2.0"
subtitle: "Launch review across the six AWS Well-Architected pillars"
doc_type: "readiness"
service: "Order Intake Service 2.0"
review_date: "2026-11-18"
launch_date: "2026-12-02"
decision: "go-with-conditions"
reviewers:
  - "Lead Architect"
  - "Site Reliability Lead"
  - "Security Engineering Lead"
  - "Finance Business Partner"
language: "en"
date: "2026-11-19"
data:
  checklist: "data/checklist.csv"
document_control:
  version: "1.0.0"
  status: "Reviewed"
  owner: "Order Platform Team"
  reviewers:
    - "Site Reliability"
    - "Security Engineering"
  approvers:
    - "Production Readiness Review Board"
  history:
    - version: "1.0.0"
      date: "2026-11-19"
      author: "Order Platform Team"
      changes: "Review of release 2.0 of the order intake service"
contact:
  name: "Order Platform Team"
  email: "order-platform@example.com"
  location: "Madrid, Spain"
---

# Summary and Decision {#sec-summary_and_decision}

Release 2.0 of the Order Intake Service introduces the outbox publisher and the idempotency
store. The review panel met on 2026-11-18 and recommends **go with conditions**: the service may
launch on 2026-12-02 once the five conditions below are met. No high-risk item is recorded as
not met, so no blocker prevents the decision.

The conditions are: a rollback rehearsal, the threat model review, a load test at twice the
forecast peak, the two missing database indexes, and a named owner for the cost anomaly alert.
The two not-met items are the missing index on the order lines, at medium risk, and the
retention decision, at low risk; both carry a due date.

<!-- standards -->

# Scope and Service Description {#sec-scope_and_service}

The review covers the order intake service, its PostgreSQL ledger and outbox, the API gateway
policy in front of it and the dashboards and alerts it feeds. The service receives about 40
submissions per second at peak and is the only writer of the order ledger.

Out of scope: the storefront, the payment service, the warehouse allocation service and the
event consumers downstream of the order bus. Those services have their own reviews.

# Review Method {#sec-review_method}

The panel used the six pillars of the AWS Well-Architected Framework as the checklist
structure, inside the production readiness review process described by Google SRE. Each
checklist item names one pillar, a status, a risk and the evidence the panel examined.

| Pillar | What the panel examined |
| :--- | :--- |
| Operational excellence | Runbook, rotation, dashboards, pipeline and rollback |
| Security | Authentication, secrets, threat model and data handling |
| Reliability | Recovery objective, outbox behaviour and load evidence |
| Performance efficiency | Latency objectives and query plans |
| Cost optimization | Forecast, environment schedules and anomaly alerting |
| Sustainability | Region choice, retention and instance sizing |

The checklist was collected in `data/checklist.csv` before the session. Statuses are `met`,
`partial`, `not-met` or `n/a`; risks are `high`, `medium` or `low`.

# Results by Pillar {#sec-results_by_pillar}

The table counts applicable items per pillar. Items marked `n/a` are excluded from the count and
from the percentage, so each row adds up. A met item carries evidence; the review rejects a met
item without any.

<!-- readiness-summary -->

Operational excellence is the strongest pillar: the runbook, the dashboards and the pipeline are
in place, and only the rollback rehearsal is pending. Performance is the weakest: the latency
objective is met, but two queries on `order_lines` still lack an index.

# Open Items and Conditions {#sec-open_items}

The table lists every partial or not-met item, worst risk first. An item without an owner or a
due date is reported by `docforge validate` as `readiness_condition_without_owner`.

<!-- readiness-open-items -->

The two high-risk items are the threat model review and the final load test. Both have an owner
and a due date before 2026-12-02. The two low-risk items may close after launch, provided the
retention decision is recorded before the first quarterly review.

# Sign-off {#sec-sign_off}

| Name | Role | Decision | Date |
| :--- | :--- | :--- | :--- |
| Ana Torres | Lead Architect | Go with conditions | 2026-11-18 |
| Miguel Santos | Site Reliability Lead | Go with conditions | 2026-11-18 |
| Priya Raman | Security Engineering Lead | Go with conditions, threat model due 2026-11-26 | 2026-11-18 |
| Jonas Weber | Finance Business Partner | Go with conditions, cost owner due 2026-11-30 | 2026-11-18 |

The panel reviews the open items again on 2026-11-27 and confirms the launch decision in the
release channel on 2026-12-01.
