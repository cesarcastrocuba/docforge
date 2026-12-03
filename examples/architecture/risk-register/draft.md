---
title: "Risk Register: Aldermere Water Billing Platform"
subtitle: "Risks, assumptions, issues, dependencies and technical debt for the 2027 billing migration"
doc_type: "risk-register"
initiative: "Aldermere Water Billing Platform"
version: "1.2.0"
status: "active"
owner: "Solution Architecture Office"
review_date: "2026-12-15"
scale: 5
language: "en"
date: "2026-11-23"
data:
  items: "data/items.csv"
document_control:
  version: "1.2.0"
  status: "Active"
  owner: "Solution Architecture Office"
  reviewers:
    - "Programme Board"
    - "Data Protection Officer"
  approvers:
    - "Chief Information Officer"
  history:
    - version: "1.0.0"
      date: "2026-09-04"
      author: "Solution Architecture Office"
      changes: "First register at programme start"
    - version: "1.1.0"
      date: "2026-10-20"
      author: "Solution Architecture Office"
      changes: "Added the reconciliation risk and the three technical debt items"
    - version: "1.2.0"
      date: "2026-11-23"
      author: "Solution Architecture Office"
      changes: "Review after the architecture board; cutover moved out of the billing peak"
contact:
  name: "Aldermere Water"
  email: "architecture@example.com"
  location: "Leeds, United Kingdom"
---

# Context and Scope {#sec-context_and_scope}

This register covers the renewal of the billing platform of Aldermere Water, a fictitious water
utility, from the first design workshop in September 2026 to the decommissioning of the retired
billing engine in 2027. The initiative replaces the billing database, the tariff engine and the
metering adapter, and keeps the customer service platform unchanged.

The register is the record of ISO 31000:2018, *Risk management - Guidelines*, for that
initiative. Its sections follow the process the standard describes: scope, context and criteria
(clause 6.3), the assessment of each item (clause 6.4), the treatment (clause 6.5), and the
monitoring, review and reporting that keep the register current (clauses 6.6 and 6.7). The
standard names a process, not a document layout; the order of the sections is this register's
choice.

Out of scope: the customer service platform, the contact centre and the tariff policy itself,
which the regulator sets and the commercial team negotiates. The register also leaves out the
metering hardware replacement, which runs as a separate programme with its own risk register.

<!-- standards -->

# Risk Criteria {#sec-risk_criteria}

Only risks and technical debt are scored. Each of them is assessed on two dimensions, from 1
to 5:

- **Likelihood**: 1 is remote within the initiative, 5 is expected unless something changes.
- **Impact**: 1 is a nuisance absorbed inside the sprint, 5 is a failed billing run or a
  regulatory breach.

Assumptions, issues and dependencies are not scored: they carry an owner, a due date and a
status, and the RAID log below lists them.

The score is the product of the two, from 1 to 25; the product, rather than a lookup table, is
DocForge's choice, and so is the word *impact*, where ISO 31000:2018 clause 6.4.3 speaks of
consequences. The bands are DocForge's choice too, not the standard's: **high from 15**,
**medium from 6 to 14**, **low up to 5**. A register that scores on another scale moves the
thresholds with it, and stating the arithmetic is the only way a reader can check them.

The appetite of the programme is stated here, in prose, as clause 6.3.4 asks for risk criteria:
a high risk is accepted only with a named owner and a treatment, a medium risk may be retained by
its owner with a written reason, and a low risk is monitored without further action. The
programme board reviews anything that leaves those bounds.

Three conventions of this register are DocForge's, not ISO 31000's:

- The **RAID grouping** of risks, assumptions, issues and dependencies is common
  project-management practice. ISO 31000:2018 has no such categories and does not treat
  assumptions, issues or dependencies as a separate kind of entry.
- **Technical debt** is scored with the same likelihood x impact product as a risk. The standard
  does not name technical debt, so treating it as a risk of the same shape is DocForge's choice.
- The **bands** and their thresholds are DocForge's, as stated above.

The treatment vocabulary is the standard's. The five values used here map onto the seven options
of clause 6.5.2: `reduce` covers removing the risk source, changing the likelihood and changing
the consequences; the other four are the standard's options with the same names.

| Option | ISO 31000:2018, clause 6.5.2 | Used here when |
| :--- | :--- | :--- |
| Avoid | Avoiding the risk by deciding not to start or continue the activity | The activity can be dropped or moved |
| Reduce | Changing the likelihood, changing the consequences, or removing the risk source | A control lowers the score |
| Share | Sharing the risk, for example through contracts or insurance | Another party carries part of the loss |
| Retain | Retaining the risk by informed decision | The owner accepts the score in writing |
| Pursue | Taking or increasing the risk in order to pursue an opportunity | The exposure buys a benefit worth having |

: Treatment options and the ISO 31000:2018 clause they come from {#tbl-treatment-options}

# Register Summary {#sec-register_summary}

The register holds fourteen entries: six risks, two assumptions, one issue, two dependencies and
three technical debt items. Of the nine scored entries — six risks and three debt items — two are
high and seven are medium; none is low or unscored. Ten entries are open, three are in progress
and one is closed. The two tables below are generated from `data/items.csv`, so the counts cannot
drift from the rows; the per-band table covers the scored kinds alone, and the RAID log that
follows lists the assumptions, issues and dependencies by kind.

<!-- risk-summary -->

<!-- raid-log -->

# Risks {#sec-risks}

The two high risks are R-01, the single cutover window for the billing database, and R-04, the
unreconciled readings from the retired meters. Both have a treatment and an owner, so neither is
left open without a plan.

- **R-01, score 20**: the new schema replaces the live billing tables in one weekend, with no
  dual-write period and no rehearsed rollback. The treatment reduces the likelihood: a rehearsed
  cutover on a full copy of the production data, and a rollback that has been timed by the same
  team. The decision that fixes the schema is ADR-0001.
- **R-04, score 15**: three years of readings from the retired meters disagree with the billing
  history, and no rule says which source wins. The treatment reduces the impact: a reconciliation
  rule agreed with the regulator before the first live invoice, and a report that names every
  account it cannot reconcile.
- **R-02, score 12**: the metering vendor retires the API version the adapter still targets. The
  adapter moves to the supported version in the current sprint, before the cutover.
- **R-03, score 10**: the original cutover date sat in the same month as the winter billing run.
  The treatment avoids the collision rather than managing it: the cutover moved to March 2027.
- **R-05, score 6**: the two contractors who know the tariff engine leave before the migration
  ends. The risk is retained by the delivery manager, with a written acceptance and a knowledge
  transfer plan; a retained risk is a decision, not an omission.
- **R-06, score 9, closed**: the first estimate reused the effort of the 2024 tariff change. The
  estimate was rebuilt and the risk closed in October 2026.

The matrix places every risk and debt item by its likelihood and impact; the register below it
sorts them by score, highest first.

<!-- risk-matrix -->

<!-- risk-register -->

# Assumptions {#sec-assumptions}

- **A-01**: the metering data stays in the European Union for the life of the service. If the
  region changes, the data protection assessment is redone before the next release.
- **A-02**: the regulator publishes the 2027 tariff grid in the first quarter, and the platform
  loads it before the summer campaign. If the grid slips, the campaign starts on the 2026 grid
  and the invoices are reissued.

# Issues {#sec-issues}

- **I-01**: the vendor rotated the sandbox credentials and integration testing stopped for two
  days. The credentials are in the shared vault now, and the owner rotates them on the same
  schedule as the vendor.

# Dependencies {#sec-dependencies}

- **D-01**: the payment provider certifies the new billing interface before the first live
  invoice run. The interface follows the event-driven style that ADR-0002 records.
- **D-02**: the platform team segments the billing subnet before the new cluster is exposed to
  the metering network, a month before the cutover.

# Technical Debt {#sec-technical_debt}

The register holds three debt items, each scored like a risk. This is DocForge's choice: ISO
31000:2018 does not name technical debt, and a debt item that cannot hurt the initiative does
not belong in a risk register.

- **T-01, score 12**: two generations of tariff tables are held in step by a nightly job no one
  owns; R-01 replaces the same pair, so the rewrite removes the job.
- **T-02, score 12**: tax rates are literals in the invoice renderer, so every change ships with
  a release.
- **T-03, score 6**: two spreadsheets reconcile invoices with meter readings every month, and one
  person maintains them; the report of R-04 replaces them.

# Treatment Plan {#sec-treatment_plan}

Every high and medium entry has a treatment, an owner and a date in the register tables. The
plan adds what the data file cannot hold:

- **Reduce** covers every entry whose control lowers its score: the rehearsed cutover for R-01,
  the reconciliation rule for R-04, the adapter upgrade for R-02 and the three debt items, whose
  work ships with the migration.
- **Avoid** applies to R-03 alone: moving the cutover out of the billing peak removes the
  collision for less than a contingency plan for a failed run.
- **Retain** applies to R-05. The delivery manager accepts a medium risk with a named reason:
  the knowledge transfer costs less than replacing both contractors, and the tariff engine is
  replaced in the same year. A retained high risk would need the same explicit acceptance.
- Nothing is **shared** or **pursued** at this revision: the vendor contract already carries
  the service credits a shared risk would need, and no entry buys an opportunity.

The review measures each treatment: the cutover rehearsal inside the window, the reconciliation
report on every account, and the adapter through the vendor's conformance suite.

# Monitoring and Review {#sec-monitoring_and_review}

The register is reviewed every second Friday during delivery and monthly after the first live
invoice run; the next review is 2026-12-15. The programme board reads three indicators: open
high entries, entries past their due date, and treatments that missed their effectiveness
measure. The first indicator is the population `docforge validate` reports as
`risk_high_without_treatment`, narrowed there to the high entries still open without a treatment
or an owner; the second is its `risk_overdue`. The register and the review therefore read the
same rows.

The owner reports to the programme board, which summarises to the audit committee every quarter.
Every change to a score, a treatment or a due date stays in the version history, the record
clause 6.7 asks for.
