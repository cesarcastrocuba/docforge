# Incident Postmortem (`postmortem`)

The `postmortem` document type records a production incident without blame: what
happened, whom it affected, why, how it was detected and resolved, which actions
follow and what the team learned. It generates the incident metrics, the timeline
and the action tables from the four incident instants and two data files, so the
narrative never carries a hand-copied duration or a stale action list.

## Standard

The type follows two books:

- **Google, *Site Reliability Engineering* (O'Reilly, 2016)**, chapter 15,
  "Postmortem Culture: Learning from Failure", and appendix D, "Example
  Postmortem" ([chapter 15](https://sre.google/sre-book/postmortem-culture/),
  [appendix D](https://sre.google/sre-book/example-postmortem/)). Chapter 15
  supplies the blameless intent: a postmortem identifies the contributing causes
  "without indicting any individual or team", and it is written after any
  significant undesirable event. It also lists the criteria a review applies to
  a draft: key incident data collected, complete impact assessments, a
  sufficiently deep root cause, an appropriate action plan with the bug fixes at
  the right priority, and the outcome shared with the stakeholders. Appendix D
  supplies the section order and the shape of the action items: the action, its
  type, its owner and its tracking bug, with a DONE or TODO mark.
- **Google, *The Site Reliability Workbook* (O'Reilly, 2018)**, chapter 10,
  "Postmortem Culture: Learning from Failure"
  ([chapter 10](https://sre.google/workbook/postmortem-culture/)). The Workbook
  supplies the practice around action items: an owner, a priority and a
  verifiable end state, plus the sharing and review habits that keep a postmortem
  culture alive.

The type does not add a numeric score or a blame analysis. A writer cannot be
checked for tone, so the scaffold and this page state the rule instead: name
roles, services and systems, never people.

### What is the books' and what is DocForge's

| Element | Source |
| :--- | :--- |
| Blameless intent, contributing causes, follow-up actions and the draft review criteria | Chapter 15 |
| Section order (summary, impact, root causes, trigger, resolution, detection, action items, lessons learned, timeline, supporting information) | Appendix D |
| Lessons Learned split into what went well, what went wrong and where we got lucky | Appendix D |
| Action type, owner and tracking bug | Appendix D and Workbook table 10-8 |
| Priority P0, P1 and P2 | Workbook chapter 10 action item tables |
| A verifiable end state for each action | Workbook chapter 10 |
| Severity levels `sev1` to `sev4` | **DocForge's choice.** Neither book defines a severity scale |
| Status lifecycle `draft`, `in-review`, `final` | **DocForge's choice**, from the Workbook's "Status: Final" heading |
| The four instants `started`, `detected`, `mitigated`, `resolved` | **DocForge's choice**, derived from appendix D's OUTAGE BEGINS, pager, OUTAGE MITIGATED and INCIDENT ENDS markers; OUTAGE ENDS is not modelled |
| The metrics and their intervals | **DocForge's choice**, computed from the four instants |
| Action `status` (`open`, `done`) and `due` date | **DocForge's choice.** Appendix D marks DONE or TODO next to the bug; the Workbook has no due date |
| Action types `mitigate`, `prevent`, `detect`, `process` | Appendix D uses mitigate, prevent, process and other; the Workbook also uses detect, repair and investigate. DocForge accepts the four and records a repair or an investigation as `process` |
| ISO 8601 date-times with a UTC offset | **DocForge's choice.** Appendix D writes a single-day screenplay with times only |
| `postmortem_final_with_open_p0` | **DocForge's rule**, motivated by the Workbook's requirement that a user-affecting outage carry a P0 or P1 bug |

## Frontmatter

```yaml
---
title: "Incident Postmortem: Checkout latency during the pricing-cache rollout"
doc_type: "postmortem"
incident_id: "INC-2026-041"          # required
service: "Checkout API"              # required
severity: "sev2"                     # required: sev1 | sev2 | sev3 | sev4
status: "final"                      # draft | in-review | final
authors: ["Priya Raman", "Tom Alvarez"]
date: "2026-11-19"                   # document date, YYYY-MM-DD
started: "2026-11-18T09:12:00+00:00" # required, ISO 8601 with offset
detected: "2026-11-18T09:24:00+00:00"
mitigated: "2026-11-18T10:05:00+00:00"
resolved: "2026-11-18T11:40:00+00:00"
language: "en"
data:
  timeline: "data/timeline.csv"
  actions: "data/actions.csv"
---
```

The four instants are required and must include a UTC offset. A date-time without
an offset is rejected, because the metrics compare instants and a local time would
make the result depend on the reader's zone. An unquoted YAML date-time arrives as
a `datetime`; the type accepts it, and also `Z` in an ISO string. `date` is the
document date and is validated as `YYYY-MM-DD`.

`severity` and `status` accept their usual spellings (`SEV-2`, `in review`,
`complete`) and are normalised. Spanish covers print the labels `Severidad` and
`Estado`, and the status as `Borrador`, `En revisión` or `Final`; the severity
stays a code (`SEV-2`) in both languages, as the Workbook keeps P0 and P1 as
codes.

## Incident instants

The four fields are the markers appendix D uses, with one field each:

| Field | Meaning | Appendix D marker |
| :--- | :--- | :--- |
| `started` | When the incident began | OUTAGE BEGINS |
| `detected` | When monitoring or a person noticed | the pager |
| `mitigated` | When the impact on users stopped | OUTAGE MITIGATED |
| `resolved` | When the incident was closed | INCIDENT ENDS |

Appendix D also has an OUTAGE ENDS marker. It is a separate moment between
mitigation and the close, and this type does not model it: `mitigated` records
when the impact stopped and `resolved` when the incident was closed. `started` is
OUTAGE BEGINS, not INCIDENT BEGINS, which in appendix D is declared later, after
the pager and the investigation have begun.

## Timeline data

`data.timeline` is a CSV, YAML or JSON list with one row per event:

| Column | Meaning |
| :--- | :--- |
| `time` | The instant, ISO 8601 with a UTC offset |
| `event` | What happened, in one sentence |
| `source` | Optional: the log, alert or chat that records it |

Rows may arrive in any order: the table sorts them and the check warns when the
file is out of order. A row without `event`, or with a `time` that is not a
date-time with an offset, is an error rather than a silently dropped row.

## Action data

`data.actions` is a CSV, YAML or JSON list with one row per action item:

| Column | Meaning |
| :--- | :--- |
| `id` | Stable identifier, for example `AI-01` |
| `action` | What to do, with a verifiable end state |
| `type` | `mitigate`, `prevent`, `detect` or `process` |
| `priority` | `p0`, `p1` or `p2` |
| `owner` | One person or team accountable |
| `due` | Due date, `YYYY-MM-DD` |
| `status` | `open` or `done` |
| `ticket` | Optional tracking ticket |

Ids are compared without regard to case. An unknown type, priority or status is an
error, because the table cannot classify the row. Appendix D prints one wide
table; DocForge splits the action list in two so the action text keeps its width
in the PDF and in Word, which gives every column the same width.

## Sections (appendix D order)

Appendix D fixes the order, so the profile uses `section_order: strict`:

1. Summary: what happened and how long it lasted
2. Impact: users, revenue and the team; an estimate says it is one
3. Root causes: the circumstances, not the people (the 5 Whys help)
4. Trigger: the change, load or latent defect that started it
5. Resolution: what stopped the impact and what remains
6. Detection: an alert, a dashboard or a person
7. Action items (contains `<!-- postmortem-actions -->`)
8. Lessons learned: what went well, what went wrong, where we got lucky
9. Timeline (contains `<!-- postmortem-timeline -->`)
10. Supporting information: dashboards, logs, screenshots, chat threads

The Summary also holds `<!-- postmortem-metrics -->`. The markers are replaced,
before rendering and validation, with:

- **Incident metrics**: time to detect (`started` → `detected`), time to
  mitigate (`detected` → `mitigated`), time to resolve (`mitigated` → `resolved`),
  total duration (`started` → `resolved`) and impact duration (`started` →
  `mitigated`). Each row prints its interval, so no two rows cover the same span.
  Durations read `12m` and `2h 28m` in English, `12 min` and `2 h 28 min` in
  Spanish.
- **Incident timeline**: the events in time order with the offset from `started`
  (`+0:12`), the time to the minute, the event and its source. Every row is shown
  on `started`'s clock, so a log written in another offset is converted instead of
  sitting in a different time base. The date appears only when an entry falls on a
  different day from `started`.
- **Action items and action ownership**: the actions by priority and then id, with
  their type, owner, due date, status and ticket. The id travels inside the action
  cell, and its table pairs it with the priority and type. Type, priority and
  status are localised (`P1 · Prevenir`, `Abierta`).

The tables carry caption ids (`tbl-postmortem-metrics`, `tbl-postmortem-timeline`,
`tbl-postmortem-actions`, `tbl-postmortem-action-owners`) and appear in the list
of tables. The profile uses the core long-document settings: cover, document
control, TOC, numbered captions and section numbering.

## Checks

| Code | Level | When |
| :--- | :--- | :--- |
| `postmortem_time_order` | error | The four instants do not read `started` ≤ `detected` ≤ `mitigated` ≤ `resolved` |
| `postmortem_final_with_open_p0` | error | `status` is `final` while a P0 action is not `done` |
| `postmortem_duplicate_action` | error | Two actions share an id, compared without regard to case |
| `postmortem_unknown_action_type` | error | `type` is not `mitigate`, `prevent`, `detect` or `process` |
| `postmortem_unknown_priority` | error | `priority` is not `p0`, `p1` or `p2` |
| `postmortem_unknown_action_status` | error | `status` is not `open` or `done` |
| `postmortem_data` | error | A row is malformed: no event or action id, an unreadable timestamp or due date, or not a list of rows |
| `postmortem_timeline_unsorted` | warning | The timeline rows are out of order; the table still sorts them |
| `postmortem_action_without_owner` | warning | An action has no owner or no due date |
| `postmortem_no_prevent_action` | warning | No action of type `prevent` |
| `postmortem_lessons_empty` | warning | The Lessons Learned section has content before its subheadings but no prose: only headings, comments or images. A section that is wholly empty is already reported by the core `section_empty` warning, and this check stays quiet |

The time-order check accepts equal instants. `postmortem_final_with_open_p0` is
DocForge's rule, not a line from either book: a document marked final while its
highest-priority fix is open claims a closure it does not have. The Workbook's
position that a user-affecting outage must carry a P0 or P1 bug is the reason the
rule exists, not its exact text.

## Blameless writing

Chapter 15 defines a blameless postmortem as one that finds the contributing
causes without indicting an individual or team. The type cannot check prose for
blame, and it does not try: a regex would flag the sentence "the on-call engineer
rolled back the release", which is a fact, while missing a sentence that blames a
team in polite words. The scaffold hint and this page ask the writer to name the
role, the system and the process. A review of the draft, as the Workbook
recommends, is the control that works.

## Example

[`examples/architecture/postmortem/`](../../../../examples/architecture/postmortem/draft.md)
is a fictitious checkout incident: a pricing-cache release that removed the
warm-up step, a burn-rate alert, a rollback and six action items, one of them P0
and done. Build and validate it with:

```bash
uv run docforge build examples/architecture/postmortem/
uv run docforge validate examples/architecture/postmortem/
```

## Scaffold

```bash
uv run docforge new checkout-latency --type postmortem --lang en
uv run docforge new latencia-pago --type postmortem --lang es
```

`docforge new` writes `workspace/postmortem/<slug>/draft.md` with every section,
the three markers and the four instants of today. Until the data files and the
prose are added it validates with warnings (`section_empty`,
`postmortem_no_prevent_action`, `postmortem_lessons_empty`), never with errors.
