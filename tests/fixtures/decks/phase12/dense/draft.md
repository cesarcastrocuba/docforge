---
title: "Parcel tracking: a denser review"
subtitle: "The same programme, one sheet per part, for the printout and the room"
author: "Tracking Platform Team"
doc_type: "presentation"
language: "en"
template: "modern"
date: "2026-11-29"
topic: "Parcel tracking programme review, dense"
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
# Parcel tracking: a denser review
The same programme, one sheet per part, for the printout and the room

Note:
Open on the two audiences: the room needs the story, the printout needs the detail.

---

<!-- layout: section -->
# 1 · Where the scans start
Two grids of questions and the part of the contract that will not change

Steps: 1-3

Note:
Set the baseline before the options.

---

<!-- layout: cards -->
Kicker: 1 · Today
# The depot side of the pipeline

## Scan ingest
- Which depot sends which batch, and when does it arrive?
- What shape is a barcode when the handheld uploads it?
- Who fixes a scan that the ingest rejects at the edge?
- **Assume:** every depot keeps its current upload window and retries a failed batch on the next shift

## Route matcher
- Which route owns a scan when two depots read the same parcel?
- Where does route state live between the first and the last van?
- How does the matcher flag a scan that lands on the wrong route?
- **Assume:** route plans arrive before the first van leaves and are not edited while the parcel is moving

## Notifier
- Which carrier carries the message for each service level?
- What happens when a gateway refuses a burst or a single message?
- Where is a duplicate message caught before it reaches the customer?
- **Assume:** carrier rate limits and the allowlisted egress addresses stay as they are for the quarter

---

<!-- layout: cards -->
Kicker: 1 · Today
# The customer and the audit side

## Delivery windows
- When is a window promised: at the scan or at the route decision?
- How much notice does the customer need before the van leaves?
- What wording do we use when a window can no longer be met?
- **Assume:** the promised window stays at least one hour ahead of the delivery attempt

## Audit stream
- Which events must the audit stream keep for a later dispute?
- How long does the audit copy live beside the live stream?
- Who is allowed to replay an audit event into the live topics?
- **Assume:** the audit stream keeps every message and is never the source of a customer notification

## Support desk
- What does the desk see when a scan is late or missing?
- How does the desk tell a late batch from a rejected scan?
- Which fix can the desk apply without waking an engineer?
- **Assume:** the desk keeps its current escalation path and only reads the pipeline, never writes to it

---

<!-- layout: two-column -->
Kicker: 1 · Out of scope
# What this move will not change

<!-- column -->
- The depot upload schedule and handheld firmware
- The stream topics, partitions and consumer groups
- The carrier contracts and the allowlisted egress addresses
- The audit retention period agreed with legal

<!-- column -->
- The customer message wording and service levels
- The support desk runbook and escalation path
- The route planning tool and its release cadence
- The peak-season freeze dates agreed with the depots

Note:
Every item here is a boundary for the move, not a wish list.

---

<!-- layout: section -->
# 2 · Choosing the route between carriers
A decision table, six parcel archetypes and the deployment that carries them

Steps: 4, 5

Note:
The decision is about operational load; the archetypes are how we test it.

---

<!-- layout: comparison -->
Kicker: 2 · Decision
# The managed container platform keeps the stream contract

| Criterion | Managed containers | Self-run cluster | Verdict |
| :--- | :--- | :--- | :--- |
| Stream consumers | Native consumer groups with the same offsets and rebalance behaviour | Native, but the team owns patching and broker upgrades | Proposed |
| Image and chart reuse | Existing images and charts run unchanged with the same health probes | Existing images run, but the deployment wrappers need rewriting | Partial |
| Operational load | Platform patches and scales; five engineers stay on product work | Team owns upgrades, certificates, capacity and on-call | High |
| Peak-season risk {.highlight} | Freeze is a deployment setting, not a cluster change | Any patch lands on the critical path during the freeze | Higher |

---

<!-- layout: cards -->
Kicker: 2 · Archetypes
<!-- condensed: beside -->
# Six parcel shapes drive the replay data

## Same-day
- Collected and delivered today
- Two scans, one customer message

## Next-day
- One overnight hop at the hub
- Window promised before load

## Returns
- Scan arrives out of order
- Message must never repeat

## Bulk drop
- One van, many parcels at once
- Gateway rate limit is the risk

## International
- Two carriers, two gateways
- Window crosses a day boundary

## Fragile
- Extra handling scan at the hub
- Route may change after the first scan

---

<!-- layout: content -->
Kicker: 2 · Deployment
# Only the workers move; the stream and the gateways stay

```diagram
type: deployment
id: dense-deploy
title: "Tracking pipeline during the move"
style: cloud
legend: none
nodes:
  - {id: new, label: "New runtime", technology: "Managed containers", contains: [ingest, matcher]}
  - {id: shared, label: "Shared services", technology: "Unchanged", contains: [stream]}
elements:
  - {id: ingest, kind: container, label: "Scan ingest", technology: "Container"}
  - {id: matcher, kind: container, label: "Route matcher", technology: "Container"}
  - {id: stream, kind: queue, label: "Tracking stream", technology: "Same topics"}
  - {id: depots, kind: system, external: true, label: "Depot scanners"}
relations:
  - {from: depots, to: ingest, label: "Batches"}
  - {from: ingest, to: stream, label: "Scan events"}
  - {from: matcher, to: stream, label: "Route events"}
```

---

<!-- layout: section -->
# 3 · Moving the workers, then retiring the old runtime
Six gated phases over twelve weeks, with the risks and governance under them

Steps: 6, 7

Note:
The gates are the argument for the schedule, not decoration.

---

<!-- layout: timeline -->
Kicker: 3 · Twelve weeks
# Six gated phases from the first replay to retirement

- Map | W1–2 | gate G1: inventory, spikes, long-lead requests
- Model | W2–4 | gate G2: replay harness, dashboards
- Build | W4–6 | gate G3: pipelines, images, observability
- Prove | W6–8 | gate G4: last peak replayed against both runtimes
- Move | W8–10 | gate G5: one depot per wave, rollback rehearsed
- Retire | W10–12 | gate G6: old runtime removed, savings measured

---

<!-- layout: cards -->
Kicker: 3 · Control
# Cutover, risks and governance sit under the timeline

## Cutover
- One depot first, then a wave of five
- Rollback keeps the same consumer group and offsets
- Old runtime scaled to zero after a clean week
- Runbook rehearsed and signed off before the freeze

## Risks
- Peak freeze blocks late changes
- Gateway address change takes three weeks
- A missed batch looks like a lost scan
- Replay compute competes with the live stream

## Governance
- Weekly gate review with the team
- Depot manager signs off each wave
- Savings reported after retirement
- Audit retention confirmed with legal

---

<!-- layout: closing -->
# One draft, one sheet per part, one review
Questions and next steps

Note:
Close on the two audiences and the gates that protect both.
