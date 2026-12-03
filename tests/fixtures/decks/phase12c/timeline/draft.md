---
title: "Parcel tracking: grouped phases and a unit chart"
subtitle: "One timetable with sub-phases, and a cutover told in squares"
author: "Tracking Platform Team"
doc_type: "presentation"
language: "en"
template: "modern"
date: "2026-11-29"
topic: "Parcel tracking platform plan"
variants: [full, condensed]
---

<!-- layout: title -->
Kicker: Platform review · tracking
# Parcel tracking: grouped phases and a unit chart
One timetable with sub-phases, and a cutover told in squares

Note:
Open with the two things this part adds: the build phase carries its own segments, and the pod shift reads as squares.

---

<!-- layout: section -->
# 1 · The plan in one timetable
Assess, plan and build, then an optimise phase without an end date

Note:
The last phase is open on purpose: the optimisation starts after the cutover and has no fixed end.

---

<!-- layout: timeline -->
Kicker: 1 · Timetable
# Assess, plan and build, then optimise past the axis

- Assess | W1–3 | gate G1: depot list, scan samples, peak calendar
- Plan | W3–5 | gate G2: replay harness, route tables, rollback drill
- Build | W5–12 | gate G3
  - Dev | W5–7: three workers on the managed runtime
  - Test | W7–9 | gate G4: replay of two peak days
  - Prod | W9–11: one depot first, then a wave of five
  - Hypercare | W11–12: on-call split and the retry watch
- Optimize | W13+ | gate G5: cost per scan, retry rate

Note:
Build is one lane split into four segments that share their boundary weeks; optimise has no end date, so its bar runs to the edge of the axis.

---

<!-- layout: content -->
Kicker: 1 · Cutover
# The pod shift, one square at a time

- Two clouds run in parallel until the last pod moves
- The canary step keeps a rollback path open
- Hypercare ends when the retry rate holds for a week

```diagram
type: units
id: pod-shift
title: "Pods per cloud at each cutover step"
unit: "one pod"
note: "illustrative"
steps: ["0 start", "1 canary", "2 half", "3 most", "4 done"]
series:
  - {label: "Azure", counts: [4, 3, 2, 1, 0]}
  - {label: "GCP", counts: [0, 1, 2, 3, 4]}
```

Note:
Each square is one pod. Count the squares, not the axis: four pods move one step at a time.

---

<!-- layout: closing -->
# Grouped phases and a unit chart, from one draft
Questions and next steps
