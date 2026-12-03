---
title: "Parcel tracking platform: moving the event pipeline"
subtitle: "How the tracking team moves its workers without losing a scan"
author: "Tracking Platform Team"
doc_type: "presentation"
language: "en"
template: "modern"
date: "2026-11-29"
topic: "Parcel tracking event pipeline move"
---

<!-- layout: title -->
Kicker: Platform review · tracking
# Parcel tracking platform: moving the event pipeline
How the tracking team moves its workers without losing a scan

Note:
Open with the goal: same behaviour, new runtime, every step reversible.

---

<!-- layout: section -->
# 1 · Where we start
What the pipeline does today and what must not change

---

<!-- layout: cards -->
Kicker: 1 · Today
# Three workers turn depot scans into customer notifications

## Scan ingest
- Reads handheld scanner batches from every depot
- Normalises barcodes and depot codes into one format
- Publishes one event per scan to the tracking stream
- **Assume:** depots keep their current upload schedule

## Route matcher {.highlight badge="Key decision"}
- Matches each scan to the planned delivery route
- Keeps route state in a compacted stream
- Flags scans that land on the wrong route
- **Assume:** route plans arrive before the first van leaves

## Notifier {.highlight badge=""}
- Sends delivery windows by e-mail and text message
- Retries through the carrier gateway on failure
- Writes every message to the audit stream
- **Assume:** carrier rate limits stay as they are today

---

<!-- layout: cards -->
Kicker: 1 · Constraints
# Six constraints shape every option

## Peak season {.highlight}
- No change between mid-November and early January
- Freeze agreed with the depot managers

## Depots
- Forty depots upload on their own schedule
- Some depots still upload over slow links

## Carriers
- Two carrier gateways allowlist our egress addresses
- Address changes take three weeks to agree

## Customers
- Delivery windows must arrive at least one hour ahead
- Duplicate messages are a complaint

## Team
- Five engineers who also run the live service
- Two-week sprints, trunk-based

## Budget
- Both runtimes paid in parallel for at most one month
- Savings measured after the move

---

<!-- layout: section -->
# 2 · How we move it
Build in isolation, prove it under load, then move one worker at a time

---

<!-- layout: timeline -->
Kicker: 2 · Twelve weeks
# Gated phases from discovery to retirement

- Discover | W1–2 | gate G1: inventory, spikes, long-lead requests
- Build | W2–5 | gate G2: platform, pipelines, observability
- Dev | W4–6 | first move and rollback with the runbook
- Load test | W6–8 | gate G3: replay of last peak against the old runtime
- Production | W8–10 | gate G4: one worker per wave
- Retire | W10–12 | gate G5: old runtime removed

---

<!-- layout: comparison -->
Kicker: 2 · Options
# The managed container platform changes the least for the team

| Criterion | Managed containers | Self-run cluster | Functions |
| :--- | :--- | :--- | :--- |
| Continuous stream consumers | Native | Native | Poor fit |
| Reuse of images and charts | Full | Full | Partial |
| Operational load | Low | High | Lowest |
| Verdict {.highlight} | Proposed | Fallback | Not suitable |

---

<!-- layout: content -->
Kicker: 2 · Load test
# The load test replays last peak against both runtimes

Same replay, same stream, two runtimes: the new one must match the old within the agreed margin.

| Measure | Pass criterion |
| :--- | :--- |
| Scan to notification, p95 | Within 10 % of the old runtime |
| Stream lag at peak | Back to zero within five minutes |
| Duplicate messages | None at the customer |

---

<!-- layout: content -->
Kicker: 2 · Deployment
# Only the workers move; the stream and the gateways stay

```diagram
type: deployment
id: phase11-deploy
title: "Tracking pipeline during the move"
style: cloud
legend: none
nodes:
  - {id: new, label: "New runtime", technology: "Managed containers", contains: [ingest-new, matcher-new, notifier-new]}
  - {id: old, label: "Old runtime", technology: "Scaled to zero after each wave", contains: [ingest-old, matcher-old, notifier-old]}
  - {id: stream-host, label: "Stream service", technology: "Unchanged", contains: [stream]}
  - {id: edge, label: "Network edge", technology: "Same egress addresses", contains: [gateway]}
elements:
  - {id: ingest-new, kind: container, label: "Scan ingest", technology: "Container"}
  - {id: matcher-new, kind: container, label: "Route matcher", technology: "Container"}
  - {id: notifier-new, kind: container, label: "Notifier", technology: "Container"}
  - {id: ingest-old, kind: container, label: "Scan ingest", technology: "Rollback"}
  - {id: matcher-old, kind: container, label: "Route matcher", technology: "Rollback"}
  - {id: notifier-old, kind: container, label: "Notifier", technology: "Rollback"}
  - {id: stream, kind: queue, label: "Tracking stream", technology: "Same topics and groups"}
  - {id: gateway, kind: container, label: "Egress firewall", technology: "Allowlisted addresses"}
  - {id: carriers, kind: system, external: true, label: "Carrier gateways"}
  - {id: depots, kind: system, external: true, label: "Depot scanners"}
relations:
  - {from: depots, to: ingest-new, label: "Scan batches"}
  - {from: ingest-new, to: stream, label: "Scan events"}
  - {from: matcher-new, to: stream, label: "Route events"}
  - {from: notifier-new, to: stream, label: "Consumes"}
  - {from: notifier-new, to: gateway, label: "Messages"}
  - {from: gateway, to: carriers, label: "HTTPS"}
  - {from: matcher-old, to: stream, label: "Same group"}
```

---

<!-- layout: closing -->
# Every worker moves, and every step can be walked back
Questions and next steps

Note:
Close on reversibility: same stream, same groups, same offsets.
