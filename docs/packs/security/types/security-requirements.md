# Security Requirements (`security-requirements`)

A security requirements document lists what one application must meet, traced to the OWASP
Application Security Verification Standard, with a target level and, for every requirement, its
status, how it is verified and the evidence. The requirements live in one data file; the
summary by ASVS chapter, the full table and the gaps at the target level are generated.

## Standards

- [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/)
  5.0.0: requirement ids `V<chapter>.<section>.<requirement>`, such as `V6.2.1`, and levels 1
  to 3. The document carries the id and the team's own wording, never the standard's text.

## Frontmatter

```yaml
---
title: "Security Requirements: Customer Accounts and Orders"
doc_type: "security-requirements"
system: "Online store"
target_level: 2              # 1 | 2 | 3
asvs_version: "5.0.0"
data:
  requirements: "data/requirements.csv"
---
```

Required fields are `title`, `system` and `target_level`.

## Data file

`data.requirements` holds `id`, `asvs`, `requirement`, `level`, `status` (`met`, `partial`,
`not-met` or `not-applicable`), `verification` (`test`, `review`, `analysis` or `inspection`),
`evidence` and `owner`.

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Scope | yes | The application, its users and the data it handles. |
| 2 | Target Level | yes | The ASVS level the application must meet and why. |
| 3 | Requirements | yes | Every requirement, its status and its evidence, generated from data.requirements. |
| 4 | Gaps and Plan | yes | The requirements not met at the target level, with owners and dates. |
| 5 | Verification | yes | How the requirements are verified: tests, reviews and tools. |
| 6 | Exceptions | no | Accepted exceptions, who accepted them and until when. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

## Generated content

`<!-- requirements-summary -->` counts the requirements by ASVS chapter and status,
`<!-- requirements-table -->` lists them all and `<!-- requirements-gaps -->` the ones partly
met or not met at or below the target level.

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `requirement_rows_missing` | warning | No requirements in `data.requirements` |
| `requirement_id_missing` | error | A requirement has no `id` |
| `requirement_duplicate` | error | Two requirements share an `id` |
| `requirement_data` | error | The requirements data file cannot be read |
| `requirement_asvs_invalid` | error | `asvs` is not an ASVS id such as V6.2.1 |
| `requirement_level_invalid` | error | `level` is not 1, 2 or 3 |
| `requirement_text_missing` | error | A requirement has no text |
| `requirement_status_invalid` | error | `status` is not one of the statuses |
| `requirement_status_missing` | warning | A requirement at or below the target level has no status |
| `requirement_verification_invalid` | error | `verification` is not one of the verification methods |
| `requirement_evidence_missing` | warning | A met requirement names no evidence |
| `requirement_na_unjustified` | warning | A not-applicable requirement does not say why |
| `requirement_gap_unowned` | warning | A gap at the target level has no owner |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type security-requirements   # scaffold workspace/security-requirements/<slug>/
uv run docforge build workspace/security-requirements/<slug>/       # Word and PDF
uv run docforge validate workspace/security-requirements/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/security-requirements/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/security-requirements/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
