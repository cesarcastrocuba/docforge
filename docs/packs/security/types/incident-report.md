# Security Incident Report (`incident-report`)

A security incident report records one incident for management, auditors and regulators: what
happened, its impact, the timeline, how it was detected and handled, its root cause, the
notifications the law asked for and whether they met their deadlines, and the corrective
actions. It is the formal record; the blameless learning review of an outage is the
architecture package's [`postmortem`](../../architecture/types/postmortem.md).

## Standards

- [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final) for incident handling.
- The [NIS2 Directive (EU) 2022/2555](https://eur-lex.europa.eu/eli/dir/2022/2555/oj), Article
  23(4): for a significant incident, an early warning within 24 hours of becoming aware, an
  incident notification within 72 hours and a final report within one month of the incident
  notification.
- The [GDPR (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj): for a personal data
  breach, the supervisory authority within 72 hours where feasible, with the reasons for any
  delay (Article 33), and the data subjects without undue delay when the risk to them is high
  (Article 34).
- [Commission Implementing Regulation (EU) 2024/2690](https://eur-lex.europa.eu/eli/reg_impl/2024/2690/oj),
  which sets when an incident is significant for some NIS2 entities. The report records the
  decision in `significant`; it does not compute it.

## Frontmatter

```yaml
---
title: "Security Incident Report: Refund Fraud Through the Support Assistant"
doc_type: "incident-report"
incident_id: "INC-2026-031"
severity: "2 (high)"
incident_status: "closed"          # open | contained | closed
detected_at: "2026-10-14T02:10Z"
aware_at: "2026-10-14T02:25Z"      # deadlines run from here
significant: true                  # NIS2
personal_data: true                # GDPR
data:
  timeline: "data/timeline.csv"
  notifications: "data/notifications.csv"
---
```

Required fields are `title`, `incident_id` and `aware_at`. Times are ISO date-times and are
shown in UTC.

## Data files

`data.timeline` holds `time`, `event`, `kind` (`event`, `action` or `milestone`) and `phase`
(`detect`, `respond` or `recover`). `data.notifications` holds `regime`
(`nis2-early-warning`, `nis2-notification`, `nis2-final`, `gdpr-authority`,
`gdpr-data-subjects` or `other`), `recipient`, `sent` and `reference`.

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Summary | yes | What happened, when, and where the incident stands, in a paragraph. |
| 2 | Impact | yes | Who and what was affected: services, data, customers, money. |
| 3 | Timeline | yes | The incident in order, generated from data.timeline. |
| 4 | Detection and Response | yes | How it was detected, contained and eradicated. |
| 5 | Root Cause | yes | Why the incident was possible. |
| 6 | Notifications | yes | What the law asked for and when it was done, generated from data.notifications. |
| 7 | Corrective Actions | yes | What changes, who owns it and by when. |
| 8 | Lessons Learned | no | What went well, what did not, and what the team keeps. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

## Generated content

`<!-- incident-timeline -->` becomes a DiagramForge `incident-timeline` diagram (up to twelve
entries) and the timeline table. `<!-- notification-deadlines -->` becomes the table of
notifications with each deadline computed from `aware_at` and whether it was met.

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `incident_data` | error | The timeline or notifications data file cannot be read |
| `incident_aware_before_detected` | warning | `aware_at` is earlier than `detected_at` |
| `incident_time_invalid` | error | A timeline entry's `time` is not a date-time |
| `incident_time_order` | warning | A timeline entry is earlier than the one before it |
| `incident_event_missing` | error | A timeline entry has no `event` |
| `incident_kind_invalid` | error | A timeline entry's `kind` is unknown |
| `incident_phase_invalid` | error | A timeline entry's `phase` is unknown |
| `incident_regime_invalid` | error | A notification's `regime` is unknown |
| `incident_sent_invalid` | error | A notification's `sent` is not a date-time |
| `incident_notification_late` | warning | A notification was sent after its deadline (NIS2 24 h / 72 h / one month, GDPR 72 h) and gives no reason |
| `incident_aware_missing` | error | Notifications are recorded but `aware_at` is not set |
| `incident_nis2_missing` | warning | A `significant` incident lacks one of the three NIS2 notifications |
| `incident_gdpr_missing` | warning | A `personal_data` breach records no GDPR notification and no reason for none |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type incident-report   # scaffold workspace/incident-report/<slug>/
uv run docforge build workspace/incident-report/<slug>/       # Word and PDF
uv run docforge validate workspace/incident-report/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/incident-report/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/incident-report/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
