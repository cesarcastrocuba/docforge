---
title: "Parcel tracking: one method, seven steps"
subtitle: "How the tracking team runs a change from question to review"
author: "Parcel Tracking Team"
doc_type: "presentation"
language: "en"
template: "modern"
date: "2026-11-29"
topic: "Parcel tracking method deck"
steps:
  - "Clarify the question"
  - "List the constraints"
  - "Shape the options"
  - "Prove the choice"
  - "Plan the cutover"
  - "Watch the move"
  - "Review what changed"
---

<!-- layout: title -->
Kicker: Method review · parcel tracking
# Parcel tracking: one method, seven steps
How the tracking team runs a change from question to review

Note:
Say early that every part of this deck names the steps it covers.

---

<!-- layout: section -->
# 1 · Frame the move
Steps: 1-3
What a scanning question is, what limits it, and which shapes it could take

---

<!-- layout: cards -->
Kicker: 1 · The question
# Three depots, one question

## Depot A
- 1,200 scans on a peak morning
- Uploads over a shared link
- No local storage for retries

## Depot B
- 900 scans on a peak morning
- Uploads every four minutes
- Keeps one hour of scans

## Depot C
- 400 scans on a peak morning
- Uploads over the public network
- Loses its queue when restarted

---

<!-- layout: content -->
# The question fits in one sentence

- Which depot loses the fewest scans when the tracking worker restarts?
- Measured over one full peak week, per depot.
- The answer has to survive the same test next quarter.

Note:
Keep this slide short: the real discussion belongs to the options.

---

<!-- layout: section -->
# 2 · Choose and prove
Steps: 4, 5
Two options survive the constraints, so one is proven under load

---

<!-- layout: comparison -->
Kicker: 2 · The choice
# Two options survive, and one is cheaper to prove

| Criterion | Keep one worker | Two workers, one queue |
| :--- | :--- | :--- |
| Scans kept on restart | All, after a replay | All, without a replay |
| Peak cost | One runtime | Two runtimes for a month |
| Depot changes | None | None |
| **Verdict** | Slow to prove | Chosen {.highlight} |

---

<!-- layout: timeline -->
Kicker: 2 · The proof
# Four weeks prove the queue under a real peak

- Shadow reads | W1–2 | gate G1: same answers, no writes
- Replay test | W2–3 | gate G2: no scan lost twice
- Peak load | W3–4 | gate G3: one thousand scans a minute
- Verdict | W4 | gate G4: cost and scan loss agreed

---

<!-- layout: section -->
# 3 · Move and watch
Steps: 6, 7
One depot at a time, with a number that says when to stop

---

<!-- layout: cards -->
Kicker: 3 · The move
# Three numbers decide the cutover

## Scan loss
- Stop below one scan in ten thousand
- Measured every fifteen minutes

## Queue delay
- Stop above two minutes at the peak
- Measured per depot

## Support load
- Stop above ten calls a day
- Counted by the depot desk

---

<!-- layout: closing -->
# Questions
The numbers on these slides are invented for the fixture

Note:
Close with the two decisions the review needs.
