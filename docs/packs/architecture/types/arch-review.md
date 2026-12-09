# Architecture Review (`arch-review`)

The `arch-review` document type records an architecture review or assessment: what
was reviewed, which quality attributes matter, what the reviewers found and what
they recommend. It is the evidence the architecture board keeps between the
architecture description and the next decision record.

## Standards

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

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Executive Summary | yes | Review verdict and headline findings. |
| 2 | Scope and Method | yes | What was reviewed, against which 42010 description and with which ATAM method. |
| 3 | Business Drivers | no | Business goals and constraints that shape the architecture. |
| 4 | Architectural Approaches | no | Patterns and tactics in use and the quality attributes they serve (ATAM step 4). |
| 5 | Quality Attribute Utility Tree | no | ISO/IEC 25010 attributes, refinements and scenarios ranked by importance and difficulty (H, M, L), generated from data.utility_tree. |
| 6 | Scenarios Analysed | no | Quality scenarios with stimulus, response and measure. |
| 7 | Findings | yes | Findings table generated from data.findings and summary by severity. |
| 8 | Risks and Non-Risks | no | Architectural risks and decisions the review considers safe. |
| 9 | Risk Themes | no | Risks grouped into themes and the business driver each theme threatens. |
| 10 | Sensitivity Points and Trade-offs | no | Sensitivity points and trade-offs between quality attributes. |
| 11 | Recommendations | yes | Recommended actions, in priority order. |
| 12 | Action Plan | no | Owner, due date and status for each action. |
| 13 | Annexes | no | Evidence, questionnaires and supporting material. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

`docforge new <slug> --type arch-review` writes every heading with its `{#sec-<id>}`
anchor and the section hint as an HTML comment.

## Generated content

### Generated findings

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

### Generated utility tree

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

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `review_finding_incomplete` | error | A finding has no severity or no recommendation |
| `review_severity_invalid` | error | `severity` or `status` is outside the allowed list |
| `review_finding_unowned` | warning | A critical or high finding has no owner or due date |
| `review_utility_tree_missing` | warning | `method: atam` without `data.utility_tree` |
| `review_utility_incomplete` | error | A scenario has no id, attribute, refinement or scenario, or repeats an id |
| `review_utility_priority_invalid` | error | `importance` or `difficulty` is not H, M or L |
| `review_scenario_unknown` | warning | A finding cites a scenario the utility tree does not list |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type arch-review   # scaffold workspace/arch-review/<slug>/
uv run docforge build workspace/arch-review/<slug>/       # Word and PDF
uv run docforge validate workspace/arch-review/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/arch-review/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/arch-review/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
