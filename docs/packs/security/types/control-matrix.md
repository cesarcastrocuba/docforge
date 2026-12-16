# Control Matrix (`control-matrix`)

A control matrix lists the controls an organisation applies and how far each one is
implemented. With `framework: iso27001-2022` it is the Statement of Applicability of ISO/IEC
27001:2022: every Annex A control, whether it is included and why, whether it is implemented,
and why any is excluded. Each control may also name the NIST CSF 2.0 subcategories it serves,
so one matrix answers both. The document carries the identifiers and the author's own short
names, never the text of either standard.

## Standards

- [ISO/IEC 27001:2022](https://www.iso.org/standard/27001), clause 6.1.3 d) and Annex A: 93
  controls in four themes (organizational A.5.1-A.5.37, people A.6.1-A.6.8, physical
  A.7.1-A.7.14, technological A.8.1-A.8.34).
- The [NIST Cybersecurity Framework 2.0](https://www.nist.gov/cyberframework): subcategory ids
  such as `PR.AA-01` in the `csf` column.

## Frontmatter

```yaml
---
title: "Control Matrix: Online Store and Fulfilment"
doc_type: "control-matrix"
scope: "Online store, order management and fulfilment"
framework: "iso27001-2022"        # iso27001-2022 | other
version: "2.0.0"
owner: "Information Security"
review_date: "2027-06-30"
data:
  controls: "data/controls.csv"
---
```

Required fields are `title` and `scope`. `framework: other` leaves the ids free.

## Data file

`data.controls` holds one row per control: `id`, `name`, `applicable` (yes or no),
`justification` (why it is included or excluded), `implementation` (`implemented`, `partial`,
`planned` or `not-implemented`), `owner`, `evidence`, `csf` and `risks`.

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Scope and Context | yes | The scope of the management system and what the controls protect. |
| 2 | Method | yes | How controls were selected from the risk assessment and who approved them. |
| 3 | Statement of Applicability | yes | Every control, applicable or not, generated from data.controls. |
| 4 | Exclusions | yes | The excluded controls and why each one is excluded. |
| 5 | Implementation Status | yes | How far the controls are implemented, by theme. |
| 6 | Gaps and Treatment | yes | The controls not yet implemented, the plan and the owner. |
| 7 | Approval | no | Who approved the matrix and when it is reviewed. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

## Generated content

`<!-- control-summary -->` counts the controls by theme and implementation,
`<!-- control-matrix -->` is the full Statement of Applicability, `<!-- control-exclusions -->`
lists the excluded controls with their justification, and `<!-- control-coverage -->` draws a
DiagramForge `coverage-matrix` with one column per theme.

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `control_rows_missing` | warning | The matrix declares no controls in `data.controls` |
| `control_id_missing` | error | A control has no `id` |
| `control_duplicate` | error | Two controls share an `id` |
| `control_data` | error | The controls data file cannot be read |
| `control_id_invalid` | error | With `framework: iso27001-2022`, an id is not an Annex A control (A.5.1 to A.8.34) |
| `control_name_missing` | error | A control has no `name` |
| `control_applicable_invalid` | error | `applicable` is not `yes` or `no` |
| `control_exclusion_unjustified` | error | An excluded control has no justification (ISO/IEC 27001 6.1.3 d) |
| `control_implementation_invalid` | error | `implementation` is not one of the implementation states |
| `control_owner_missing` | warning | An applicable control has no `owner` |
| `control_evidence_missing` | warning | An implemented or partial control names no evidence |
| `control_inclusion_unjustified` | warning | An applicable control gives no reason for its inclusion |
| `control_csf_invalid` | error | A `csf` entry is not a CSF 2.0 subcategory such as PR.AA-01 |
| `control_annex_incomplete` | warning | With `framework: iso27001-2022`, the matrix does not list all 93 Annex A controls |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type control-matrix   # scaffold workspace/control-matrix/<slug>/
uv run docforge build workspace/control-matrix/<slug>/       # Word and PDF
uv run docforge validate workspace/control-matrix/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/control-matrix/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/control-matrix/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
