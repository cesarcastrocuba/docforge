---
title: "Migration Plan: Orchard Lane Order Platform"
subtitle: "From a single data centre to managed cloud services in four waves"
doc_type: "migration-plan"
program: "Order Platform Cloud Migration"
version: "1.0.0"
status: "Review"
owner: "Enterprise Architecture Office"
start: "2026-01-12"
end: "2026-12-18"
language: "en"
date: "2026-11-22"
data:
  workloads: "data/workloads.csv"
document_control:
  version: "1.0.0"
  status: "Review"
  owner: "Enterprise Architecture Office"
  reviewers:
    - "Platform Engineering Lead"
    - "Order Domain Architect"
    - "Finance Business Partner"
  approvers:
    - "Chief Information Officer"
  history:
    - version: "0.9.0"
      date: "2026-10-08"
      author: "Enterprise Architecture Office"
      changes: "Inventory and strategy per workload"
    - version: "1.0.0"
      date: "2026-11-22"
      author: "Enterprise Architecture Office"
      changes: "Waves, cutover and rollback ready for review"
contact:
  name: "Orchard Lane Retail Group"
  email: "architecture@example.com"
  location: "Leeds, United Kingdom"
---

# Context and Scope {#sec-context_and_scope}

Orchard Lane runs its order platform in a single data centre in Leeds. The server refresh
falls due in 2026, a new carrier takes eleven weeks to onboard, and flash sales saturate the
single write database. The programme moves the order platform to managed cloud services in
`eu-west-2` over four waves between January and December 2026.

In scope: order capture, checkout, catalogue search, carrier labels, finance reconciliation
and the data stores behind them. Out of scope: the warehouse management system, the store
point-of-sale estate and the pricing engine, which stays on-premises until the 2028 review.

<!-- standards -->

# Baseline {#sec-baseline}

The baseline is a three-tier monolith: a web front end, an order application and a relational
database, all on hardware that reaches end of life in 2026. Carrier routing rules, label
formats and order logic ship in one release train, so a change to any of them waits for the
next release.

| Area | Baseline | Constraint |
| :--- | :--- | :--- |
| Compute | Twelve virtual machines in Leeds | Hardware refresh due in 2026 |
| Data | One write database, nightly backup | Peak load saturates the primary |
| Releases | One monthly release train | A carrier change waits up to four weeks |
| Cost | One allocated data-centre block | No cost view per product team |

# Target {#sec-target}

The target is a landing zone in `eu-west-2` with managed containers for the order services,
a managed PostgreSQL cluster for transactional data, a managed search service for the
catalogue and a serverless workflow for checkout orchestration. Every workload carries an
owner and a target in the inventory.

Acceptance for a wave means: the workload serves production traffic from the target, the
baseline component is drained, and the service level of the wave is met for two consecutive
weeks.

# Strategy by Workload {#sec-strategy_by_workload}

Each workload takes one of the AWS 7 Rs. Retire and retain take work out of the migration
without a like-for-like replacement; rehost, relocate, repurchase, replatform and refactor
move it with different amounts of change.

<!-- migration-inventory -->

<!-- migration-strategy-summary -->

# Waves and Schedule {#sec-waves_and_schedule}

Wave 1 builds the landing zone and clears the inventory. Wave 2 moves identity and the order
capture path. Wave 3 moves checkout, catalogue search and carrier labels. Wave 4 reconciles
finance, retires the legacy database and closes the programme.

A wave starts only when the previous wave has met its acceptance criteria, even when the
calendar allows an earlier start.

<!-- migration-waves -->

# Dependencies {#sec-dependencies}

- Checkout orchestration depends on the order capture service, which must serve production
  traffic from the target before the workflow is built.
- Finance reconciliation depends on checkout orchestration and the carrier label service.
- Identity and access management gates every other workload, because no target service
  accepts a local account.
- The carrier label service depends on the order capture service for order identifiers.

A workload may start in the same wave as a workload it depends on, but never before it.

# Cutover {#sec-cutover}

Every cutover runs in a four-hour window on a Saturday night, in this order:

1. Freeze order intake and drain the message queue.
2. Replicate the final database changes to the target cluster.
3. Switch the DNS record and the carrier webhook endpoint.
4. Run the smoke checks: place an order, print a label, reconcile one settlement batch.
5. Reopen order intake and watch the error rate for two hours.

The operations lead holds the go/no-go decision at each step. A failed smoke check stops the
cutover and starts the rollback.

# Rollback {#sec-rollback}

Rollback restores the DNS record and the webhook endpoint to the baseline within thirty
minutes, because the baseline stays warm until the wave is accepted. Database changes written
on the target after the switch are replayed to the baseline from the replication log.

A wave is rolled back when a smoke check fails, when the error rate stays above one percent
for fifteen minutes, or when the carrier confirms missing labels. The decision belongs to the
operations lead, and the programme board is informed the same night.

# Validation and Acceptance {#sec-validation_and_acceptance}

Each wave is accepted by the order domain architect and the platform engineering lead. The
evidence is a two-week service-level report, a reconciliation of a full day of orders against
the baseline, and a signed cutover record.

Non-functional checks cover the p95 checkout latency, the carrier label error rate and the
replication lag at cutover. A wave that misses any of them returns to the backlog before the
next wave starts.

# Decommissioning {#sec-decommissioning}

The legacy order database is switched off four weeks after wave 4 is accepted. Before the
switch-off, the data platform team keeps a final encrypted backup, confirms that no report
reads the database, and records the network flows that stop with it. The data-centre hardware
leaves with the 2026 refresh.

# Risks {#sec-risks}

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Carrier onboarding takes longer than planned | High | Onboard one carrier in wave 3 as a pilot before the full switch |
| Peak load exceeds the target quota | Medium | Load test at twice the flash-sale peak before wave 3 |
| Identity migration locks out staff | High | Run identity in parallel for two weeks and keep break-glass accounts |
| Finance reconciliation misses a batch | Medium | Reconcile a full day against the baseline in every wave |

# Communication {#sec-communication}

The programme board receives a weekly status note with the wave, the open risks and the next
go/no-go date. Product teams receive a short note two weeks before a cutover and a summary
after it. The service desk holds the runbook for the cutover night and the rollback trigger.
