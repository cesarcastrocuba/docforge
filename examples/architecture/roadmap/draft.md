---
title: "Architecture Roadmap: Orchard Lane Fulfilment Platform"
subtitle: "From a single data centre to a composable commerce platform"
doc_type: "roadmap"
baseline: "Monolith in the Leeds data centre"
target: "Composable commerce platform"
horizon: "2026-Q1 to 2027-Q4"
language: "en"
date: "2026-11-22"
data:
  work_packages: "data/work_packages.csv"
document_control:
  version: "1.0.0"
  status: "Review"
  owner: "Enterprise Architecture Office"
  reviewers:
    - "Platform Engineering Lead"
    - "Delivery Director"
  approvers:
    - "Chief Information Officer"
  history:
    - version: "1.0.0"
      date: "2026-11-22"
      author: "Enterprise Architecture Office"
      changes: "Transition plan across four plateaus"
contact:
  name: "Orchard Lane Retail Group"
  email: "architecture@example.com"
  location: "Leeds, United Kingdom"
---

# Context and Drivers {#sec-context_and_drivers}

Orchard Lane's fulfilment platform carries every order, carrier label and stock movement of
the group. It runs as a single deployable application in the Leeds data centre, with a
disaster recovery site that has never carried production traffic.

Four drivers force the move to a target architecture:

- **Hardware end of life.** The server refresh falls due in 2026 and would lock the group into
  the current design for another five years.
- **Carrier onboarding time.** A new carrier takes eleven weeks, because routing rules and
  label formats live in the same release as the order service.
- **Peak load.** Flash sales saturate the single database; the platform cannot scale a part of
  the workload on its own.
- **Cost transparency.** Data centre costs are allocated as one block, so product teams cannot
  see what their workloads cost.

<!-- standards -->

# Baseline Architecture {#sec-baseline_architecture}

The baseline is a three-tier monolith: a web front end, an order application and a relational
database, all in the Leeds data centre. The disaster recovery site is warm-standby with a
four-hour recovery objective that has never been tested under load.

The main limitations are the shared release train, a single write database and the absence of
per-team cost attribution.

# Target Architecture {#sec-target_architecture}

The target is a composable platform on managed cloud services, organised around four
domains: catalogue, order, checkout and fulfilment. Each domain owns its data store and
publishes an event contract. A shared landing zone provides identity, network, logging and
cost allocation.

The target removes the hardware refresh, lets a domain release without the others and gives
each product team a cost line.

# Gap Analysis {#sec-gap_analysis}

| Capability | Baseline | Target | Gap |
| :--- | :--- | :--- | :--- |
| Domain ownership | One release train | Four independent domains | Split the order service first |
| Data platform | Single write database | Managed stores per domain | Build the data foundation |
| Carrier integration | Compiled into the monolith | Configuration and adapters | Extract the adapter layer |
| Observability | Host metrics only | Traces, metrics and SLOs | Roll out the SLO baseline |
| Cost allocation | One data centre block | Tagged workload cost | Introduce FinOps reporting |

: Capability gaps between baseline and target {#tbl-roadmap-gaps}

# Transition Plateaus {#sec-transition_plateaus}

The migration crosses four stable states. Each plateau is a state the group can stop at and
still operate.

## P0 Baseline {#sec-plateau-p0}

The current monolith, unchanged. No new capability is delivered here; the plateau records the
starting point and the exit criteria for discovery.

## P1 Data Plateau {#sec-plateau-p1}

The landing zone and the data platform are live. The monolith still serves every request,
but order events are replicated to the new platform for reconciliation.

## P2 Order Plateau {#sec-plateau-p2}

Order and catalogue are extracted and released independently. The monolith keeps checkout and
carrier integration.

## P3 Checkout Plateau {#sec-plateau-p3}

Checkout and carrier adapters run on the new platform behind the same public contract. The
monolith serves read traffic only.

## P4 Target Plateau {#sec-plateau-p4}

The legacy application is decommissioned and the data centre contract ends. FinOps reporting
covers every domain.

# Work Packages {#sec-work_packages}

The tables below are generated from `data/work_packages.csv`. The first table lists the work
packages in start order; the second marks the quarters in which each package is active.

<!-- roadmap-plan -->

# Dependencies and Risks {#sec-dependencies_and_risks}

Every package starts when its dependencies have finished, except for the parallel catalogue
and order work, which shares the data platform as a common predecessor.

- **Vendor dependency:** the data platform contract must be signed before 2026-Q2.
- **Skills risk:** only two engineers know the carrier adapter format. Pair them with the
  checkout team from the first sprint.
- **Freeze windows:** no checkout change in the four weeks before the winter peak.
- **Data risk:** reconciliation between the monolith and the new order store must reach zero
  differences before checkout moves.

# Governance {#sec-governance}

The architecture board reviews each plateau exit against four criteria: the capability is in
production, its SLOs are met for four weeks, the cost line is reported, and the legacy
component it replaces has a dated decommissioning plan.

The board meets every second Tuesday. A work package that misses its exit criteria does not
block the others; it stays open and its dependent packages wait.

# References {#sec-references}

- TOGAF Architecture Development Method, phases E and F.
- The group's technology strategy for 2026 to 2028.
- The total cost of ownership business case for the same platform, which this roadmap
  implements.
