---
title: "Architecture Review: Fictional Ledger Platform"
subtitle: "Payments ledger and settlement services"
doc_type: "arch-review"
system: "Fictional Ledger Platform"
review_date: "2026-11-18"
reviewers:
  - "Priya Raman (Lead Reviewer)"
  - "Marcus Vale (Security Engineering)"
  - "Elena Roth (Operations)"
scope: "Payments ledger, settlement services and reporting interfaces"
method: "atam"
language: "en"
date: "2026-11-18"
data:
  findings: "data/findings.csv"
  utility_tree: "data/utility-tree.csv"
document_control:
  version: "1.0.0"
  status: "Reviewed"
  owner: "Architecture Review Board"
  reviewers:
    - "Priya Raman"
    - "Marcus Vale"
  approvers:
    - "VP of Engineering"
  history:
    - version: "1.0.0"
      date: "2026-11-18"
      author: "Priya Raman"
      changes: "Initial review of the ledger platform"
contact:
  name: "Architecture Review Board"
  email: "review@example.com"
  location: "Madrid, Spain"
---

# Executive Summary {#sec-executive_summary}

The Fictional Ledger Platform is sound in its core boundaries: the ledger writes through one service, settlement batches are isolated and reporting reads from a replica. The review found two critical issues. Settlement retries can duplicate ledger entries, and the payment queue has no backlog alert. Neither defect changes the architecture, but both must close before the next settlement release.

<!-- standards -->

# Scope and Method {#sec-scope_and_method}

The review followed the SEI Architecture Tradeoff Analysis Method (ATAM) with a lightweight documentation pass against ISO/IEC/IEEE 42010. Quality attributes use the ISO/IEC 25010:2023 vocabulary. The review covered the ledger, settlement and reporting services, their interfaces with the payment provider and the operational runbooks that support them. It did not review the customer web application or the analytics warehouse.

The review board examined the architecture description, interviewed the ledger and operations teams and walked two settlement scenarios. Findings are recorded in @tbl-review-findings and counted in @tbl-review-summary.

# Business Drivers {#sec-business_drivers}

- **Correct settlement**: every settlement batch must post exactly once to the ledger.
- **Auditability**: every money movement must be reconstructable for seven years.
- **Operational confidence**: the on-call team must see a backlog before customers do.
- **Reporting isolation**: reporting load must never slow ledger writes.

# Architectural Approaches {#sec-architectural_approaches}

- **Single ledger writer**: one service writes the ledger, which serves correctness and removes distributed write conflicts.
- **Replayable settlement batches**: a failed batch can run again, which serves reliability.
- **Reporting replica**: reports read a replica, which serves performance efficiency for ledger writes.
- **Signed provider callbacks**: the payment provider signs each callback, which serves integrity.

# Quality Attribute Utility Tree {#sec-quality_attribute_utility_tree}

Each scenario is ranked by its importance to the business and by how hard it is
to achieve, high (H), medium (M) or low (L). The (H, H) and (H, M) scenarios are
the ones the review analysed first.

<!-- utility-tree -->

# Scenarios Analysed {#sec-scenarios_analysed}

| Scenario | Attribute | Stimulus | Response | Measure |
| :--- | :--- | :--- | :--- | :--- |
| S-01 | Reliability | Settlement call times out and the batch is retried | The ledger rejects the duplicate batch | Exactly one posting per batch |
| S-02 | Reliability | Payment queue grows during a promotion | On-call receives an alert | Alert within five minutes |
| S-03 | Security | An analyst opens the reporting tool | Raw ledger tables are not visible | No direct table grant |
| S-04 | Performance efficiency | A monthly report scans a year of postings | Ledger write latency stays flat | p95 write latency below 40 ms |

: Scenarios used in the review {#tbl-scenarios}

# Findings {#sec-findings}

The findings below are ordered by severity. Each finding names the affected quality attribute, an owner and a recommendation.

<!-- review-findings -->

The summary in @tbl-review-summary counts findings by severity and status.

<!-- review-summary -->

# Risks and Non-Risks {#sec-risks_and_non_risks}

**Risks**

- The settlement idempotency gap is the highest exposure because a retry is routine after a timeout.
- Reporting still holds a read grant on the ledger database, so an expensive query can affect writes.
- Audit retention depends on a log-store setting that no test protects.

**Non-risks**

- The single ledger writer is deliberate and removes distributed write conflicts.
- Settlement batches are already replayable; only the duplicate guard is missing.
- The payment provider contract includes signed callbacks, so payload tampering is covered.

# Risk Themes {#sec-risk_themes}

- **Retries without a duplicate guard** threaten *Correct settlement*: the idempotency gap.
- **Shared ledger resources** threaten *Reporting isolation*: the read grant reporting still holds.
- **Settings no test protects** threaten *Auditability*: the audit retention setting.

# Sensitivity Points and Trade-offs {#sec-sensitivity_points_and_trade_offs}

- **Sensitivity point**: the settlement retry window controls the duplicate-posting risk. Shortening it reduces exposure but increases manual recovery.
- **Sensitivity point**: the reporting replica lag controls report freshness. A larger lag protects ledger writes at the cost of stale totals.
- **Trade-off**: encrypting backups raises restore time. The review accepts the slower restore because the retention policy requires encryption at rest.
- **Trade-off**: strict rate limits on bulk orders protect the queue but can reject a legitimate batch. The limit should be per account and observable.

# Recommendations {#sec-recommendations}

1. Add an idempotency key to every settlement batch and reject a repeated key.
2. Alert on payment queue depth and on settlement batch age.
3. Move reporting to the read replica and revoke the ledger read grant.
4. Extend audit retention to 400 days and add a check that fails when it regresses.
5. Rewrite the checkout retry message and link it to the support page.

# Action Plan {#sec-action_plan}

| Action | Owner | Due | Status |
| :--- | :--- | :--- | :--- |
| Add the settlement idempotency key | Priya Raman | 2026-12-15 | Open |
| Add the queue backlog alert | Marcus Vale | 2026-12-05 | In progress |
| Move reporting to the read replica | Marcus Vale | 2026-12-20 | Accepted |
| Extend audit retention | Elena Roth | 2027-01-31 | Open |
| Rewrite the retry message | Priya Raman | 2026-11-30 | Closed |

: Actions agreed in the review {#tbl-actions}

# Annexes {#sec-annexes}

The review board kept the interview notes, the architecture description snapshot and the scenario worksheets with the review record. They are available to the architecture board on request.
