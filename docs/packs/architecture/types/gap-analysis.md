# Gap Analysis (`gap-analysis`)

A gap analysis compares the Baseline Architecture with the Target Architecture and lists every
difference the programme must close. It follows the **TOGAF gap analysis technique**: one gap
matrix per architecture domain, with the baseline building blocks down the side and a final row
**New**, the target building blocks across the top and a final column **Eliminated**. Anything
under New or Eliminated is a gap. The gaps are then consolidated with their potential solutions
and dependencies, as in TOGAF Phase E. The building blocks live in one data file; the summary,
the matrices and the consolidated table are generated from it.

The profile is long-document aware: cover page, document control, table of contents, a list of
tables, numbered sections and numbered captions come from `profiles/gap-analysis.yaml`.

## Standards

- *The TOGAF Standard*, 10th Edition (The Open Group, 2022), ADM Techniques, "Gap Analysis";
  chapter 23 of [TOGAF 9.2](https://pubs.opengroup.org/architecture/togaf9-doc/arch/chap23.html).
  A block in both architectures is marked Included; a baseline block missing from the target is
  either correctly eliminated or an accidental omission to reinstate; a target block missing
  from the baseline is developed or procured.
- TOGAF Phase E, "Consolidated Gaps, Solutions, and Dependencies Matrix": number, architecture,
  gap, potential solutions and dependencies.
- TOGAF's potential sources of business-domain gaps: people, process, tools, information,
  measurement, financial and facilities (the `category` column).

One matrix per domain, instead of one for the whole enterprise, keeps each table narrow enough
for a page; a matrix with more than six target columns gets a warning.

## Frontmatter

```yaml
---
title: "Gap Analysis: Larkspur Outfitters Order Management"
doc_type: "gap-analysis"
scope: "Order management, all channels"
baseline_date: "2026-11-30"
target_date: "2028-06-30"
version: "1.0.0"
status: "Reviewed"
owner: "Enterprise Architecture Team"
language: "en"
data:
  blocks: "data/blocks.csv"
---
```

| Field | Meaning |
| --- | --- |
| `scope` | Enterprise, segment or capability the analysis covers |
| `baseline_date`, `target_date` | The dates the two architectures describe |
| `version`, `status`, `owner` | Version, state and accountable architect |
| `data.blocks` | CSV, YAML or spreadsheet with the columns below |

| Column | Meaning |
| --- | --- |
| `id` | Building block id, such as `A-01` |
| `name` | Building block name, shown in the matrices |
| `domain` | `business`, `data`, `application` or `technology` |
| `baseline`, `target` | `yes` or `no`: whether the block is in each architecture |
| `resolution` | `eliminate` or `reinstate` for a baseline-only block; `develop` or `procure` for a target-only block |
| `category` | TOGAF source of gap: `people`, `process`, `tools`, `information`, `measurement`, `financial`, `facilities` (optional) |
| `solution` | Potential solution for the consolidated table |
| `depends_on` | Ids of the blocks this gap depends on |
| `work_package` | The work package that closes the gap (optional) |

## Sections

| Section | Required | Content |
| --- | --- | --- |
| Purpose and scope | yes | Why, which domains, which part of the enterprise |
| Baseline Architecture | yes | The blocks in place today and their sources |
| Target Architecture | yes | The target blocks and what they answer |
| Gap matrices | yes | `<!-- gap-summary -->` and `<!-- gap-matrix -->` |
| Consolidated gaps, solutions and dependencies | yes | `<!-- gap-consolidated -->` |
| Stakeholder concerns and impact | no | Unaddressed concerns and gaps by category |
| Transition and next steps | no | Work packages and transition architectures |

## Checks

| Code | Level | When |
| --- | --- | --- |
| `gap_data` | error | `data.blocks` is missing or is not a list of rows |
| `gap_block_id_missing` | error | A block has no id |
| `gap_block_duplicate` | error | Two blocks share an id |
| `gap_domain_invalid` | error | The domain is not business, data, application or technology |
| `gap_flag_invalid` | error | `baseline` or `target` is not yes or no |
| `gap_block_absent` | error | A block is in neither architecture |
| `gap_resolution_invalid` | error | The resolution is unknown or does not fit the gap (develop for an eliminated block) |
| `gap_elimination_unresolved` | error | An eliminated block is not marked eliminate or reinstate |
| `gap_accidental_omission` | warning | An eliminated block is marked reinstate: put it back in the target |
| `gap_new_unresolved` | error | A new block is not marked develop or procure |
| `gap_resolution_unused` | warning | An included block has a resolution |
| `gap_solution_missing` | warning | A gap has no potential solution |
| `gap_category_unknown` | warning | The category is not one of TOGAF's sources of gaps |
| `gap_dependency_unknown` | error | `depends_on` names an undeclared block |
| `gap_dependency_self` | error | A block depends on itself |
| `gap_matrix_wide` | warning | A domain matrix has more than six target columns |

## Usage

```bash
uv run docforge new order-management --type gap-analysis --lang en
uv run docforge build workspace/gap-analysis/order-management/
uv run docforge validate workspace/gap-analysis/order-management/
```

A fictitious, buildable example lives in
[`examples/architecture/gap-analysis/`](../../../../examples/architecture/gap-analysis/draft.md).
