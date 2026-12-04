# Architecture Review (`arch-review`)

The `arch-review` document type records an architecture review or assessment: what
was reviewed, which quality attributes matter, what the reviewers found and what
they recommend. It is the evidence the architecture board keeps between the
architecture description and the next decision record.

## Standard

The type follows the **SEI Architecture Tradeoff Analysis Method (ATAM)**
([SEI ATAM](https://www.sei.cmu.edu/library/atam-method-for-architecture-evaluation/)),
which contributes the quality-attribute utility tree, the analysed scenarios,
risks and non-risks, sensitivity points, trade-offs and findings. It states what
was reviewed against **ISO/IEC/IEEE 42010:2022**, *Software, systems and
enterprise — Architecture description*, and names quality attributes with the
product quality model of **ISO/IEC 25010:2023**, *Systems and software Quality
Requirements and Evaluation (SQuaRE) — Product quality model*.

The profile keeps the ATAM vocabulary instead of inventing new fields. `method`
is one of `atam`, `lightweight` or `well-architected`; the generated summary counts
severities and statuses, which ATAM reports as the review's findings register.

## Frontmatter

```yaml
---
title: "Architecture Review: Fictional Ledger Platform"
doc_type: "arch-review"
system: "Fictional Ledger Platform"
review_date: "2026-11-18"
reviewers:
  - "Priya Raman (Lead Reviewer)"
  - "Marcus Vale (Security Engineering)"
scope: "Payments ledger, settlement services and reporting interfaces"
method: "atam"                 # atam | lightweight | well-architected
language: "en"                 # en | es
data:
  findings: "data/findings.csv"
document_control:              # cover, document control, TOC and numbered captions
  version: "1.0.0"
  status: "Reviewed"
  owner: "Architecture Review Board"
  history:
    - {version: "1.0.0", date: "2026-11-18", author: "Priya Raman", changes: "Initial review"}
---
```

Required fields are `title`, `system`, `review_date` and `method`. `reviewers` and
`scope` are optional; `method` is validated by the pack fields model. The review
is a long document by default: cover page, document control, table of contents,
numbered captions and list of tables are enabled by the profile.

## Sections

| Section | Id | Required | ATAM purpose |
| --- | --- | --- | --- |
| Executive Summary | `executive_summary` | yes | Verdict and headline findings |
| Scope and Method | `scope_and_method` | yes | What was reviewed against 42010, and how |
| Business Drivers | `business_drivers` | no | Goals and constraints that shape the architecture (step 2) |
| Architectural Approaches | `architectural_approaches` | no | Patterns and tactics in use and the attribute each serves (step 4) |
| Quality Attribute Utility Tree | `quality_attribute_utility_tree` | no | Generated utility tree, scenarios ranked H/M/L (step 5) |
| Scenarios Analysed | `scenarios_analysed` | no | Stimulus, response and measure |
| Findings | `findings` | yes | Generated findings table and summary |
| Risks and Non-Risks | `risks_and_non_risks` | no | Architectural risks and accepted decisions |
| Risk Themes | `risk_themes` | no | Risks grouped into themes, each tied to the business driver it threatens |
| Sensitivity Points and Trade-offs | `sensitivity_points_and_trade_offs` | no | Where quality attributes trade against each other |
| Recommendations | `recommendations` | yes | Recommended actions in priority order |
| Action Plan | `action_plan` | no | Owner, due date and status per action |
| Annexes | `annexes` | no | Evidence and supporting material |

`docforge new <slug> --type arch-review` writes every heading with its `{#sec-<id>}`
anchor and the section hint as an HTML comment.

## Generated findings

The findings come from the file named by `data.findings` (CSV, YAML or JSON). The
CSV header is:

```csv
id,title,severity,quality_attribute,status,owner,due,recommendation
```

- `severity`: `critical`, `high`, `medium` or `low`;
- `status`: `open`, `accepted`, `mitigated` or `closed`;
- `quality_attribute`: the ISO/IEC 25010 characteristic, for example `Reliability`
  or `Performance efficiency`.

Two markers are replaced by deterministic Markdown tables before rendering:

- `<!-- review-findings -->` becomes the findings table, sorted by severity
  (critical first) and then by id, with a numbered caption.
- `<!-- review-summary -->` becomes a severity × status count table with a total
  row and each severity's share.

Counts and shares use the data-binding helpers in `docforge/data.py`, so Spanish
writes `33,3%` and English writes `33.3%`. With no `data.findings`, each marker
becomes a short "no findings recorded" note instead of an empty table.

## Generated utility tree

The utility tree comes from the file named by `data.utility_tree`. The CSV
header is:

```csv
id,attribute,refinement,scenario,importance,difficulty
```

- `attribute`: the ISO/IEC 25010 characteristic;
- `refinement`: what the attribute means for this system;
- `importance` and `difficulty`: `H`, `M` or `L` (`high`, `medium`, `low` are
  accepted), the two rankings ATAM gives every scenario.

`<!-- utility-tree -->` becomes the tree as a table: attributes and refinements
keep the file order, scenarios inside a refinement run from (H, H) to (L, L),
and a repeated attribute or refinement is left blank. A finding may add a
`scenario` column naming the utility tree id it comes from.

The example is [`examples/architecture/arch-review/draft.md`](../../../../examples/architecture/arch-review/draft.md).

## Checks

| Code | Level | When |
| --- | --- | --- |
| `review_finding_incomplete` | error | A finding has no severity or no recommendation |
| `review_severity_invalid` | error | `severity` or `status` is outside the allowed list |
| `review_finding_unowned` | warning | A critical or high finding has no owner or due date |
| `review_utility_tree_missing` | warning | `method: atam` without `data.utility_tree` |
| `review_utility_incomplete` | error | A scenario has no id, attribute, refinement or scenario, or repeats an id |
| `review_utility_priority_invalid` | error | `importance` or `difficulty` is not H, M or L |
| `review_scenario_unknown` | warning | A finding cites a scenario the utility tree does not list |

Errors block publishing; the ownership gap is a warning because the review can
still be published while an action is being assigned.

## Commands

```bash
uv run docforge new ledger-review --type arch-review --lang en
uv run docforge build workspace/arch-review/ledger-review/
uv run docforge validate workspace/arch-review/ledger-review/
```

See [long documents](../../../guides/long-documents.md) for cover, TOC, captions, cross-references
and annexes, and the [data-bound documents](../../../guides/data-bound-documents.md)
section of the README for data files and filters.
