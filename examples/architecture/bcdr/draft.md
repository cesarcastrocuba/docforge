---
title: "Business Continuity and Disaster Recovery Plan: Meridian Water Services"
subtitle: "Customer, metering and settlement services, reviewed for the 2026 exercise cycle"
doc_type: "bcdr"
organisation: "Meridian Water Services"
version: "2.1.0"
status: "Approved"
owner: "Business Continuity Manager"
review_date: "2026-11-02"
language: "en"
date: "2026-11-22"
data:
  services: "data/services.csv"
document_control:
  version: "2.1.0"
  status: "Approved"
  owner: "Business Continuity Manager"
  reviewers:
    - "Head of Operations"
    - "Security Officer"
    - "Customer Services Director"
  approvers:
    - "Chief Operating Officer"
  history:
    - version: "2.0.0"
      date: "2026-03-16"
      author: "Business Continuity Manager"
      changes: "Annual review; metering moved to warm standby"
    - version: "2.1.0"
      date: "2026-11-02"
      author: "Business Continuity Manager"
      changes: "Exercise results and supplier portal corrective actions"
contact:
  name: "Meridian Water Services"
  email: "continuity@example.com"
  location: "Bristol, United Kingdom"
---

# Scope and Context {#sec-scope_and_context}

Meridian Water Services supplies water and wastewater services to 240,000 households across
three counties. This plan covers the customer, metering, field and settlement services that
run on the central platform, and the people who declare, recover and communicate an incident.

In scope: the eight services in the impact analysis, the primary data centre in Bristol and
the secondary site in Swindon. Out of scope: the treatment works control systems, which have
their own safety case, and the retail bank's settlement clearing, which is a supplier
obligation.

The plan assumes the Bristol data centre is unavailable, in whole or in part, for up to five
working days. It does not assume that both sites fail at once; that scenario is recorded as a
risk and accepted by the board.

<!-- standards -->

# Business Impact Analysis {#sec-business_impact_analysis}

The analysis follows ISO/TS 22317. For each service it records the tier, the maximum
tolerable period of disruption (MTPD), the recovery time objective (RTO), the recovery point
objective (RPO) and the continuity strategy. A tier 1 service loses revenue or breaches a
regulatory duty within hours; a tier 3 service can wait days.

<!-- bcdr-bia -->

# Risk Assessment {#sec-risk_assessment}

| Risk | Affected services | Likelihood | Impact | Treatment |
| :--- | :--- | :--- | :--- | :--- |
| Loss of the Bristol data centre | All tier 1 and 2 | Low | High | Warm standby in Swindon, exercised twice a year |
| Ransomware on the platform | All | Medium | High | Immutable backups and a tested restore runbook |
| Supplier portal outage | Supplier portal | Medium | Medium | Corrective actions from the 2026 exercise |
| Meter data feed corruption | Meter data collection, leak alerts | Medium | High | Replay from the meter head-end buffer |

The board accepts the residual risk of a simultaneous failure of both sites. No control in
this plan reduces it below high.

# Continuity Strategies {#sec-continuity_strategies}

- **Multi-site** for identity and leak alerts, because a loss of either stops every other
  service or hides a public safety event.
- **Warm standby** for billing, metering and settlement, with a running secondary site that
  receives replicated data.
- **Pilot light** for field work scheduling and the supplier portal, where a small core is kept
  running and the rest is built on declaration.
- **Backup and restore** for historical reporting, which can wait two days without a
  regulatory breach.

The strategy per service is the one recorded in the impact analysis; a change to it requires a
plan revision and a board note.

# Recovery Procedures {#sec-recovery_procedures}

1. **Declare.** The duty manager declares an incident and calls the continuity lead. The
   declaration is recorded with the time and the affected services.
2. **Assess.** The platform team confirms which services are down and which site is available.
3. **Recover tier 1.** Identity first, then leak alerts, billing and settlement, in that order,
   using the runbook for the declared strategy.
4. **Recover tier 2 and 3.** Metering, field scheduling, the supplier portal and reporting
   follow once tier 1 meets its objectives.
5. **Return to normal.** Replicate back to the primary site, run the reconciliation checks and
   close the incident with the times achieved against the objectives.

# Roles and Communication {#sec-roles_and_communication}

| Role | Person or team | Responsibility |
| :--- | :--- | :--- |
| Incident owner | Duty manager | Declares the incident and owns the recovery |
| Continuity lead | Business Continuity Manager | Runs the plan and reports to the board |
| Technical lead | Platform Engineering Lead | Executes the runbooks and confirms recovery |
| Communications | Customer Services Director | Publishes customer updates and regulatory notices |
| Supplier liaison | Procurement Lead | Contacts the platform and clearing suppliers |

Customers hear from the contact centre and the service status page within one hour of a
declaration. The regulator hears within four hours when a tier 1 service breaches its MTPD.

# Exercising and Testing {#sec-exercising_and_testing}

Each tier 1 service is exercised twice a year; tier 2 and tier 3 once a year. An exercise
counts as passed when the service meets its RTO and RPO, or when the gap has an owner and a
date.

<!-- bcdr-tests -->

A failed exercise reopens the service in the corrective action log. The supplier portal failed
its 2026 exercise because the pilot light build took longer than the objective; the corrective
action is to pre-build the portal core in the secondary site.

# Maintenance and Review {#sec-maintenance_and_review}

The plan is reviewed every twelve months, and after any of these events: a declared incident,
a change to a tier 1 service, a change of site or supplier, or a failed exercise. Each review
updates the impact analysis, the exercise record and the document history.

The evidence kept for audit is the signed exercise report, the incident log and the list of
corrective actions with their owners and dates.
