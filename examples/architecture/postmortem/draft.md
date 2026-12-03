---
title: "Incident Postmortem: Checkout latency during the pricing-cache rollout"
subtitle: "INC-2026-041, Kestrel Payments checkout API, 18 November 2026"
doc_type: "postmortem"
incident_id: "INC-2026-041"
service: "Checkout API"
severity: "sev2"
status: "final"
authors:
  - "Priya Raman"
  - "Tom Alvarez"
  - "Ingrid Solberg"
date: "2026-11-19"
started: "2026-11-18T09:12:00+00:00"
detected: "2026-11-18T09:24:00+00:00"
mitigated: "2026-11-18T10:05:00+00:00"
resolved: "2026-11-18T11:40:00+00:00"
language: "en"
data:
  timeline: "data/timeline.csv"
  actions: "data/actions.csv"
document_control:
  version: "1.0.0"
  status: "Final"
  owner: "Priya Raman"
  reviewers:
    - "Incident Review Team"
    - "Head of Payments Engineering"
  history:
    - version: "0.1.0"
      date: "2026-11-18"
      author: "Priya Raman"
      changes: "First draft written the day of the incident"
    - version: "1.0.0"
      date: "2026-11-19"
      author: "Priya Raman"
      changes: "Review comments from the incident review and the action item owners"
contact:
  name: "Kestrel Payments"
  email: "sre@example.com"
  location: "Manchester, United Kingdom"
---

# Summary {#sec-summary}

On 18 November 2026 the checkout API at Kestrel Payments slowed down for two hours and
twenty-eight minutes, from 09:12 to 11:40 UTC. A pricing-cache release removed the job that
warmed the cache before traffic, so the first requests after the deployment filled an empty
cache and every checkout call waited on the pricing service. The incident was detected twelve
minutes after the deployment and mitigated by rolling the release back.

<!-- postmortem-metrics -->

<!-- standards -->

# Impact {#sec-impact}

Between 09:12 and 10:05 UTC, 18% of checkout requests failed and the p99 latency of the API
rose from 210 ms to 4.8 seconds. About 3,100 orders were retried by the client and 640 were
abandoned; the payment provider charged nothing for the abandoned attempts because the retry
policy reuses the same idempotency key. The revenue impact is an estimate of EUR 46,000 and is
not confirmed by Finance. No card data was exposed and no payment was lost.

The incident ran for two hours and twenty-eight minutes. The on-call engineer acknowledged the
alert at 09:24 and stayed until the close, and the pricing team spent the rest of the day on the
warm-up job.

# Root Causes {#sec-root_causes}

The pricing-cache deployment replaced the container image and the start-up script. The new
script started the cache process but not the warm-up job that had loaded the 40,000 active price
rows in the previous release. When traffic reached the fresh instances, each request missed the
cache and called the pricing service, which was sized for a 90% hit rate.

The checkout client retries a timed-out request three times without jitter. The retries arrived
together and turned a slow cache into a stampede: the pricing service stayed at its concurrency
limit and the cache never caught up.

The deployment checklist had lost the warm-up step two months earlier, when the release moved
from a shell script to a container entrypoint. Nobody noticed because the previous two releases
went out during a low-traffic window and the cache filled gradually.

# Trigger {#sec-trigger}

The trigger was the deployment of pricing-cache 3.4.1, which completed at 09:12 UTC and removed
the warm-up job from the start-up path.

# Resolution {#sec-resolution}

The incident commander approved a rollback at 09:38 and the rollback started on both checkout
clusters at 09:47. The previous image kept its warm cache, so latency returned below 400 ms at
10:05 and the user impact ended.

The team then reproduced the stampede in staging, built a warm-up job that runs before the
service accepts traffic, and deployed it as a canary to eu-west-1 at 11:12. The incident was
closed at 11:40, once the canary had run for twenty-eight minutes without errors. The warm-up
job is rolled out to the remaining regions by AI-02.

# Detection {#sec-detection}

The checkout error-budget burn alert fired at 09:24, twelve minutes after the deployment. The
alert is based on the ratio of failed checkout requests to total requests over five minutes, and
it paged the payments on-call rotation. No customer report arrived before the alert, and the
status page was updated at 09:36, twelve minutes after detection.

# Action Items {#sec-action_items}

The review recorded six action items: one P0, which is done, and five that are open, each with an
owner, a due date and a ticket. The P0 restored the warm-up step to the deployment checklist
before the next release window. The P1 items cover the warm-up job in every region, a latency
alert that fires before the error budget burns, and a cold-start load test. The P2 items add
jitter to the retries and document the rollback in the runbook.

<!-- postmortem-actions -->

# Lessons Learned {#sec-lessons_learned}

The review kept three lists: what the team did well, what failed in the system and the process,
and what could have made the incident worse but did not.

## What went well {#sec-went_well}

- The burn-rate alert fired twelve minutes after the deployment, before any customer reported
  the slowdown.
- The rollback steps in the release notes were accurate: the incident commander approved the
  rollback in seven minutes and the clusters recovered without a second deployment.
- The status page and the support team were updated at 09:36, so the contact centre could answer
  customers with the same facts the engineers had.

## What went wrong {#sec-went_wrong}

- The deployment checklist lost the warm-up step in a refactor and no test noticed, because the
  staging cache is small enough to fill on its own.
- The release had no canary and no cold-start test, so the first canary was the production
  deployment itself.
- The checkout client retries without jitter, which multiplied the load exactly when the cache
  needed less of it.

## Where we got lucky {#sec-got_lucky}

- The incident happened before the lunchtime peak; at peak the same stampede would have reached
  the payment provider's rate limit.
- The retry policy reuses the idempotency key, so the 3,100 retried orders were not charged
  twice.
- The previous image was still in the registry, so the rollback did not need a rebuild.

# Timeline {#sec-timeline}

All times are UTC. The table is generated from the incident timeline and shows each entry's
offset from the start at 09:12.

<!-- postmortem-timeline -->

# Supporting Information {#sec-supporting_information}

- Checkout latency and error-rate dashboards for 18 November 2026, retained for ninety days.
- The deployment log for pricing-cache 3.4.1 and the rollback log for both clusters.
- The incident channel transcript from 09:24 to 11:40 UTC.
- TICKET-4821 to TICKET-4826, the action items of this review.
- The pricing-cache release notes, which hold the rollback steps until AI-05 moves them to the
  service runbook.
