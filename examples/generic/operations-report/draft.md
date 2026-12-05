---
title: "Quarterly operations report"
subtitle: "Online ordering, third quarter"
doc_type: generic
template: modern
language: en
date: "2026-10-05"
version_notes: "Sample: invented service and figures."
---

# Summary

The ordering service of Example Bakeries met its availability target in the
third quarter. Response time improved after the stock cache went live in
August. One incident on 14 September delayed the evening baking list by
forty minutes; its follow-up actions are listed below.

| Measure | Target | Q2 | Q3 |
| --- | ---: | ---: | ---: |
| Availability | 99.5 % | 99.6 % | 99.8 % |
| Orders | — | 41,200 | 47,900 |
| p95 response time | 800 ms | 910 ms | 620 ms |
| Lost orders | 0 | 3 | 0 |

# What changed

- **Stock cache.** Stock per pickup slot is cached for thirty seconds, which
  removed most of the database reads at the morning peak.
- **Reminders.** Text-message reminders now go out two hours before pickup
  instead of the evening before; late pickups fell.

> [!TIP] Reading the figures
> Q2 and Q3 are whole quarters; the target column is the objective agreed with
> the bakeries for the year.

# Incident on 14 September

The evening job that sends the baking lists waited on a locked table for forty
minutes. Shops received their lists at 20:40 instead of 20:00.

> [!WARNING]
> The job had no time limit, so nobody was alerted until a shop called. A job
> that sends something a person waits for needs a deadline and an alert.

| Action | Owner | Due |
| --- | --- | --- |
| Add a 10-minute time limit and an alert to the evening job | Platform team | 30 September (done) |
| Move the stock report query off the order table | Platform team | 31 October |

# Next quarter

1. Finish moving the stock report query.
2. Add the Christmas pickup slots, which double the morning orders.
3. Review the alert thresholds after the first busy week.
