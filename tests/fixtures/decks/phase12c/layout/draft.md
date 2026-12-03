---
title: "Parcel tracking: the decision sheet"
subtitle: "One table, five archetypes and the move that proves the route"
author: "Tracking Platform Team"
doc_type: "presentation"
language: "en"
template: "modern"
date: "2026-11-29"
topic: "Parcel tracking platform review"
variants: [full, condensed]
---

<!-- layout: title -->
Kicker: Platform review · tracking
# Parcel tracking: the decision sheet
One table, five archetypes and the move that proves the route

Note:
Open on the sheet: the decision, the parcel shapes it must serve, and the move.

---

<!-- layout: section -->
# 1 · Choosing the route
Which archetypes the route must serve, and the move that proves it

Note:
The table picks the platform; the archetypes say what the route carries.

---

<!-- layout: comparison -->
Kicker: 1 · Options
# The managed container platform changes the least

| Criterion | Managed containers | Self-run cluster |
| :--- | :--- | :--- |
| Stream consumers | Native | Native |
| Image reuse | Full | Full |
| Operational load | Low | High |
| Verdict {.highlight} | Proposed | Fallback |

---

<!-- layout: cards -->
Kicker: 1 · Archetypes
<!-- condensed: below -->
<!-- cards: columns=5 -->
# Five parcel shapes drive the test data

## Same-day
- Collected today
- One message

## Next-day
- One overnight hop
- Route changes at the hub

## Returns
- Out-of-order scan
- Message must not repeat

## Bulk drop
- One van, many parcels
- Gateway rate limit matters

## Overseas
- Two carriers
- Window crosses midnight

**Frameworks:** every shape runs on the same scan contract and the same replay harness.

---

<!-- layout: content -->
Kicker: 1 · Deployment
# Only the workers move
<!-- condensed: beside width=45% -->

```diagram
type: deployment
id: phase12c-layout-deploy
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

<!-- layout: section -->
# 2 · Proving the cutover
The pod shift, step by step, with the rules under the figure

Note:
The chart is the whole argument; the bullets are the rules that stay true.

---

<!-- layout: content -->
Kicker: 2 · Cutover
# The shift walks the same steps at every depot

```diagram
type: c4-context
id: phase12c-layout-cutover
title: "Cutover steps"
legend: none
elements:
  - {id: canary, kind: system, label: "Canary depot"}
  - {id: wave, kind: system, label: "First wave"}
  - {id: rest, kind: system, label: "Remaining depots"}
relations:
  - {from: canary, to: wave, label: "Next"}
  - {from: wave, to: rest, label: "Last"}
```

- One depot first, then a wave
- Rollback keeps the same offsets
- Old runtime scaled to zero after a week
