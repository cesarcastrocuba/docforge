---
title: "Parcel tracking: one review, two densities"
subtitle: "A dense sheet per part for print, the expanded deck for the room"
author: "Tracking Platform Team"
doc_type: "presentation"
language: "en"
template: "modern"
date: "2026-11-29"
topic: "Parcel tracking platform review"
variants: [full, condensed]
steps:
  - Clarify the problem
  - Map the scans
  - Name constraints
  - Choose the route
  - Prove the load
  - Move the workers
  - Retire the old runtime
---

<!-- layout: title -->
Kicker: Platform review · tracking
# Parcel tracking: one review, two densities
A dense sheet per part for print, the expanded deck for the room

Note:
Open with the goal: the same story survives print and the room.

---

<!-- layout: cards -->
Kicker: Overview
# Three questions this review answers

## Where does a scan travel?
- From the depot handheld to the customer message
- Through the stream, the matcher and the notifier
- With one event per scan and no silent loss
- **Assume:** the depot upload window stays as it is

## What changes this quarter?
- The workers move to the managed runtime
- The stream and the carrier gateways stay
- Every step keeps a rollback path
- **Assume:** the peak freeze holds until January

## What do we decide today?
- Approve the route for the worker move
- Agree the gates and the cutover order
- Fund the replay harness for the load test
- **Assume:** two engineers stay on the live service

---

<!-- layout: section -->
# 1 · Getting started
What the pipeline does today and what must not change

Steps: 1-3

Note:
Set the baseline before arguing about the move.

---

<!-- layout: cards -->
Kicker: 1 · Today
# Three workers turn depot scans into messages

## Scan ingest
- Which depots send batches, and when?
- What does a barcode look like today?
- Who fixes a rejected scan?
- **Assume:** depots keep their upload schedule

## Route matcher
- Which route owns a scan at the gate?
- Where does route state live between vans?
- How is a wrong-route scan flagged?
- **Assume:** route plans arrive before the first van

## Notifier
- Which carrier carries the message?
- What happens when a gateway refuses?
- Where is a duplicate message caught?
- **Assume:** carrier rate limits do not change

---

<!-- layout: cards -->
Kicker: 1 · Constraints
# Six constraints shape every option

## Peak season
- No change between November and January
- Freeze agreed with depot managers
- Rollback rehearsed before the freeze

## Depots
- Forty depots upload on their own schedule
- Some links are slow and shared
- A missed batch is a lost scan

## Carriers
- Two gateways allowlist our addresses
- An address change takes three weeks
- One gateway refuses batch bursts

## Customers
- Delivery windows arrive an hour ahead
- A duplicate message is a complaint
- A missing message is a support call

## Team
- Five engineers also run the live service
- Two-week sprints, trunk-based
- No new on-call rotation this quarter

## Budget
- Both runtimes paid in parallel for a month
- Savings measured after the move
- Replay compute funded from the platform budget

Note:
Every constraint has an owner; the freeze is the only hard stop.

---

<!-- layout: two-column -->
Kicker: 1 · What must not change
# The contract with the depot and the customer

<!-- column -->
- One event per scan, in order per parcel
- Duplicate scans collapse before a message

<!-- column -->
- A delivery window never arrives early
- The carrier sees the same payload shape

Note:
The contract is the reason the stream and gateways stay put.

---

<!-- layout: section -->
# 2 · Choosing the route
Build in isolation, prove it under load, then move one worker at a time

Steps: 4, 5

Note:
The choice is about operational load, not about fashion.

---

<!-- layout: comparison -->
Kicker: 2 · Options
# The managed container platform changes the least

| Criterion | Managed containers | Self-run cluster |
| :--- | :--- | :--- |
| Stream consumers | Native | Native |
| Image reuse | Full | Full |
| Operational load | Low | High |
| Verdict {.highlight} | Proposed | Fallback |

---

<!-- layout: content -->
Kicker: 2 · Deployment
# Only the workers move
<!-- condensed: beside width=40% -->

```diagram
type: deployment
id: phase12-deploy
title: "Tracking pipeline during the move"
style: cloud
legend: none
elements:
  - {id: ingest, kind: container, label: "Scan ingest", technology: "Container"}
  - {id: depots, kind: system, external: true, label: "Depot scanners"}
relations:
  - {from: depots, to: ingest, label: "Batches"}
```

---

<!-- layout: cards -->
Kicker: 2 · Archetypes
# Five parcel shapes drive the test data

## Same-day
- Collected and delivered today
- Two scans, one message

## Next-day
- One overnight hop
- Route changes at the hub

## Returns
- Scan arrives out of order
- Message must not repeat

## Bulk drop
- One van, many parcels
- Gateway rate limit matters

## International
- Two carriers, two gateways
- Window crosses a day boundary

---

<!-- layout: section -->
# 3 · Moving and retiring
Gated phases from the first replay to the old runtime gone

Steps: 6, 7

Note:
The gates are the argument for the schedule.

---

<!-- layout: timeline -->
Kicker: 3 · Nine weeks
# Gated phases from the first replay to retirement

- Map | W1–2 | gate G1: inventory, spikes, long-lead requests
- Model | W2–5 | gate G2: replay harness, dashboards
- Move | W5–7 | gate G3: one depot, then a wave
- Retire | W7–9 | gate G4: old runner removed

---

<!-- layout: cards -->
Kicker: 3 · Control
# Cutover, risks and governance sit under the timeline

## Cutover
- One depot first, then a wave
- Rollback keeps the same offsets
- Old runtime scaled to zero after a week

## Risks
- Peak freeze blocks late changes
- Gateway address change takes weeks
- A missed batch looks like a lost scan

## Governance
- Weekly gate review with the team
- Depot manager signs off each wave
- Savings reported after retirement

---

<!-- layout: closing -->
# One draft, a sheet per part, a deck for the room
Questions and next steps

Note:
Close on the choice: same content, two densities, one review.

---

<!-- layout: appendix -->
# Appendix
Reference material

---

<!-- layout: content -->
Kicker: A1
# Glossary

| Term | Meaning |
| :--- | :--- |
| Scan | One read of a parcel barcode at a depot |
| Route | The planned path for one parcel |
| Window | The promised delivery time at the customer |

---

<!-- layout: content -->
Kicker: A2
# Workshop notes
<!-- condensed: omit -->

- Keep the depot list short in the room
- Park the carrier contract questions
- Bring the replay figures to the next review
