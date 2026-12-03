---
title: "Application Portfolio Assessment: Bright Harbour Logistics"
subtitle: "TIME assessment of the transport and customer estate"
doc_type: "app-portfolio"
organisation: "Bright Harbour Logistics"
version: "1.0.0"
status: "Review"
owner: "Enterprise Architecture Office"
currency: "EUR"
language: "en"
date: "2026-11-22"
data:
  applications: "data/applications.csv"
document_control:
  version: "1.0.0"
  status: "Review"
  owner: "Enterprise Architecture Office"
  reviewers:
    - "Finance Business Partner"
    - "Application Support Manager"
  approvers:
    - "Chief Information Officer"
  history:
    - version: "0.9.0"
      date: "2026-10-14"
      author: "Enterprise Architecture Office"
      changes: "First inventory and scoring workshop"
    - version: "1.0.0"
      date: "2026-11-22"
      author: "Enterprise Architecture Office"
      changes: "TIME decisions, cost by quadrant and recommendations"
contact:
  name: "Bright Harbour Logistics"
  email: "architecture@example.com"
  location: "Rotterdam, Netherlands"
---

# Purpose and Scope {#sec-purpose_and_scope}

This assessment covers the nine business applications that Bright Harbour Logistics, a
fictitious freight forwarder, runs for its transport, customer and finance operations. It
scores each application on business value and technical fit, records the resulting TIME
decision and states what the group should invest in, migrate, tolerate or eliminate over the
next three years.

Corporate HR, payroll and the workshop scheduling tool of the maintenance division are out of
scope: they belong to a shared services agreement that is reviewed separately.

<!-- standards -->

# Method {#sec-method}

The method follows the Gartner TIME model and the TOGAF Application Portfolio Catalog. Every
application is scored on two axes:

- **Business value** from 1 to 5: how much the application contributes to revenue, service
  quality or a regulatory obligation today.
- **Technical fit** from 1 to 5: how well the technology, the vendor support and the skills
  of the team match the target architecture.

The 1 to 5 scale and the threshold of 3 are this assessment's choice; Gartner names the four
decisions but does not prescribe the scores. The TIME decision is then derived from them:

| Business value | Technical fit | TIME decision |
| :--- | :--- | :--- |
| 3 or more | 3 or more | Invest |
| 3 or more | below 3 | Migrate |
| below 3 | 3 or more | Tolerate |
| below 3 | below 3 | Eliminate |

: The rule that derives TIME from the two scores {#tbl-portfolio-rule}

A row may state its own `time` value. The assessment then records the decision as an explicit
judgement; `docforge validate` warns when it disagrees with the scores, so the difference is
always visible and never silent.

# Application Catalog {#sec-catalog}

The catalog and assessment below are generated from `data/applications.csv`, sorted by
application id. The first table records the owner, capability and lifecycle state of each
application; the second records its scores, the annual cost, its users and the TIME
decision.

<!-- portfolio-catalog -->

# TIME Assessment {#sec-time_assessment}

Reading the matrix by quadrant:

- **Invest** holds the CRM suite, the billing engine and the data warehouse. All three score
  high on value and fit: the first two carry the customer relationship and the billing run,
  and the warehouse is the reference source for reporting.
- **Migrate** holds the pricing engine and the route planner. They matter to the business but
  their technology is two generations behind the target platform, so the value is better
  served by a replacement than by another upgrade.
- **Tolerate** holds the contact centre and the document archive. They are stable and cheap to
  run, and no business case supports replacing them before the current contract ends.
- **Eliminate** holds the timesheet tool and the fax gateway. The timesheet tool duplicates a
  time-recording capability that the workforce module already provides, and only fifteen people
  still use the fax gateway.

<!-- portfolio-time -->

# Cost by Quadrant {#sec-cost_by_quadrant}

The annual run cost is concentrated in the two quadrants that deserve investment. The
eliminate quadrant costs little in licence fees but still consumes support time, which the
table does not measure.

<!-- portfolio-cost -->

# Recommendations {#sec-recommendations}

1. **Invest** in the CRM suite, the billing engine and the data warehouse: fund the upgrade
   path for the two transactional systems and keep the warehouse on the target data platform.
2. **Migrate** the pricing engine to the rating service of the target architecture in the first
   half of 2027, and retire the route planner in favour of the transport management module.
3. **Tolerate** the contact centre and the document archive until their contracts end in 2028,
   and review them again in the next assessment.
4. **Eliminate** the timesheet tool and the fax gateway within two quarters. Move the remaining
   users to the workforce module and the electronic document exchange.

# Roadmap Link {#sec-roadmap_link}

The invest and migrate decisions become work packages in the architecture roadmap: the
customer platform upgrade in 2027-Q1 and the rating service migration in 2027-Q2. The
elimination work is small enough to run as a single decommissioning package in 2026-Q4, after
the last fax contract expires.
