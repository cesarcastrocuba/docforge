# Production Readiness Review (`readiness`)

The `readiness` document type records a production readiness review (PRR): the
checklist a service must pass before it launches, the evidence behind each answer,
the open items and the decision of the review panel.

## Standards

The checklist is structured on the **six pillars of the AWS Well-Architected
Framework** (operational excellence, security, reliability, performance efficiency,
cost optimization and sustainability; framework guidance updated November 2024).
Those pillars are used inside the **production readiness review** that Google SRE
describes in *Site Reliability Engineering* (O'Reilly, 2016), chapter 32, "The
Evolving SRE Engagement Model", section "Production Readiness Review": a review
with a summary and decision, a service description, the review method, results by
area, open items with owners and a sign-off. (Launch coordination, the companion
practice, is chapter 27 and appendix E of the same book.)

DocForge keeps the vocabulary of both sources. Every checklist item names one AWS
pillar, the question, the evidence seen, an owner and a due date; the service, the
two dates, the reviewers and the decision come from the Google SRE review
practice. The four status values (`met`, `partial`, `not-met`, `n/a`) and the
three risk levels (`high`, `medium`, `low`) are DocForge's review vocabulary, not
part of the AWS Well-Architected Framework.

## Frontmatter

```yaml
---
title: "Production Readiness Review: Order Intake Service 2.0"
doc_type: "readiness"
service: "Order Intake Service 2.0"
review_date: "2026-11-18"
launch_date: "2026-12-02"                # optional
decision: "go-with-conditions"           # go | go-with-conditions | no-go | pending
reviewers:
  - "Lead Architect"
  - "Site Reliability Lead"
language: "en"                           # en | es
data:
  checklist: "data/checklist.csv"
document_control:                        # cover, document control, TOC and numbered captions
  version: "1.0.0"
  status: "Reviewed"
  owner: "Order Platform Team"
  history:
    - {version: "1.0.0", date: "2026-11-19", author: "Order Platform Team", changes: "Review of release 2.0"}
---
```

Required fields are `title`, `service`, `review_date` and `decision`. The fields
model defaults `decision` to `pending`, so a draft that omits it is still valid at
the model level; the profile requires the key, so every draft states its verdict
explicitly. The document is a long document by default: cover page, document
control, table of contents, numbered captions and a list of tables. The Word cover
lists the service, both dates, the decision and the reviewers.

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Summary and Decision | yes | Service, review scope, the decision and the conditions attached to it. |
| 2 | Scope and Service Description | yes | What launches, for whom, with which dependencies, and what this review leaves out. |
| 3 | Review Method | yes | Reviewers, sources consulted, tests run, and how each AWS Well-Architected pillar was scored. |
| 4 | Results by Pillar | yes | One part per AWS Well-Architected pillar; the table is generated from `data.checklist` at the `readiness-summary` marker. |
| 5 | Open Items and Conditions | yes | Partial and not-met items, by risk, with owner and due date; the `readiness-open-items` marker. |
| 6 | Sign-off | yes | Who accepts the decision, under which conditions, and when it is reviewed again. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

The review is a narrative, not a fixed sequence of clauses, so the profile uses
`section_order: loose`: the six sections are required, and the panel may move the
middle sections when the service needs another order. Section numbering and the
table of contents follow whatever order the draft uses.

## Generated content

### Checklist and generated tables

The checklist lives in the file declared by `data.checklist` (CSV, YAML or JSON):

```csv
id,pillar,question,status,risk,evidence,owner,due
REL-01,reliability,Does the service have a tested recovery objective?,met,high,"Failover test 2026-10-28","Site Reliability",
PERF-02,performance-efficiency,Are all queries reviewed for indexes?,not-met,medium,"Two queries lack an index","Order Platform Team",2026-11-29
```

- `pillar`: one of the six pillars. The canonical values are
  `operational-excellence`, `security`, `reliability`,
  `performance-efficiency`, `cost-optimization`, `sustainability`. Case, hyphens
  or spaces and the British spelling *optimisation* do not matter, and the Spanish
  names of the pillars are accepted as well.
- `status`: `met`, `partial`, `not-met` or `n/a`.
- `risk`: `high`, `medium` or `low`. It is required on a `partial` or `not-met`
  item; a `met` or `n/a` item may leave it empty.

Two markers become deterministic Markdown tables before rendering:

- `<!-- readiness-summary -->` is the per-pillar table: pillar, items, met,
  partial, not met and percent met, with a total row. All six pillars are listed,
  so a pillar nobody checked shows zero items, and a pillar with no applicable
  item prints an em dash instead of a meaningless `0.0 %`. Only `met`, `partial`
  and `not-met` rows count: an `n/a` item, or one whose status is not recognised,
  is left out of every column, which keeps each row consistent.
- `<!-- readiness-open-items -->` lists every `partial` and `not-met` item, worst
  risk first and in file order within the same risk, with its status, owner and
  due date. With no open items the marker becomes a short note saying so.

Counts use the data-binding number rules and the percentage uses `percent` with
one decimal, so a Spanish draft prints `66,7%` with a comma as the decimal
separator.

With no `data.checklist`, both markers become a short note naming the expected
columns instead of an empty table.

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `readiness_go_with_blockers` | error | `decision: go` while a high-risk item is `not-met` |
| `readiness_unknown_pillar` | error | A pillar is not one of the six |
| `readiness_status_invalid` | error | A status is empty or not `met`, `partial`, `not-met` or `n/a` |
| `readiness_risk_invalid` | error | A risk is non-empty and not `high`, `medium` or `low` |
| `readiness_risk_missing` | warning | A `partial` or `not-met` item has no risk |
| `readiness_condition_without_owner` | warning | A partial or not-met item has no owner or no due date |
| `readiness_met_without_evidence` | warning | An item is `met` with no evidence |
| `readiness_data` | error | The checklist file cannot be read or parsed |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type readiness   # scaffold workspace/readiness/<slug>/
uv run docforge build workspace/readiness/<slug>/       # Word and PDF
uv run docforge validate workspace/readiness/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/readiness/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/readiness/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
