# Technical Debt Register (`tech-debt-register`)

A technical debt register makes debt visible so that it can be ranked and repaid. Each item uses
the **technical debt item template** of Kruchten, Nord and Ozkaya: name, description,
consequences, remediation approach and reporter or assignee. Each item also carries its
**principal** (the effort to repay it now) and its **interest** (the extra effort it costs each
period while it stays). The items live in one data file; the summary, the ranked register,
Fowler's quadrant and one template per item are generated from it.

`risk-register` already scores technical debt that is managed as a risk. Use this type when
debt is managed as a backlog of its own, and link accepted items to the risk register.

## Standards

- Philippe Kruchten, Robert Nord and Ipek Ozkaya, [*Managing Technical Debt: Reducing Friction in
  Software Development*](https://www.sei.cmu.edu/library/managing-technical-debt-reducing-friction-in-software-development)
  (Addison-Wesley, 2019): the technical debt item template as the SEI publishes it, and
  principal and interest.
- Zengyang Li, Paris Avgeriou and Peng Liang, "A systematic mapping study on technical debt and
  its management", *Journal of Systems and Software* 101 (2015): the types of debt
  (requirements, architectural, design, code, test, build, documentation, infrastructure,
  versioning).
- Martin Fowler, [Technical Debt Quadrant](https://martinfowler.com/bliki/TechnicalDebtQuadrant.html)
  (2009): deliberate or inadvertent, prudent or reckless.

Ranking the register by interest, highest first, is DocForge's choice; the book asks that the
debt costing most to keep is repaid first.

## Frontmatter

```yaml
---
title: "Technical Debt Register: Larkspur Outfitters Checkout"
doc_type: "tech-debt-register"
system: "Larkspur Outfitters checkout"
unit: "person-days"
period: "month"
data:
  items: "data/items.yaml"
---
```

| Field | Meaning |
| --- | --- |
| `system` | System or portfolio whose debt the register records |
| `unit`, `period` | Unit of principal and interest (default `person-days`) and the interest period (default `month`) |
| `version`, `status`, `owner` | Version, state and accountable architect |
| `data.items` | CSV, YAML or spreadsheet with the columns below |

| Column | Meaning |
| --- | --- |
| `id`, `name` | Item id and short name |
| `description`, `consequences`, `remediation` | The template fields |
| `reporter`, `assignee` | Who found it and who services it |
| `type` | One of the debt types above |
| `quadrant` | `prudent-deliberate`, `reckless-deliberate`, `prudent-inadvertent` or `reckless-inadvertent` |
| `principal`, `interest` | Numbers in `unit` and `unit` per `period` |
| `status` | `open` (default), `in-progress`, `repaid` or `accepted` |
| `found`, `target` | Dates, `YYYY-MM-DD` |
| `risk`, `adr` | Links to the risk register and to the decision record |

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Context and Scope | yes | The system or portfolio, how debt is found and the unit used for principal and interest. |
| 2 | Debt Summary | yes | Open principal and interest by type of debt, and the quadrant of how it was taken on. |
| 3 | Debt Register | yes | Every item ranked by interest, with its status. |
| 4 | Technical Debt Items | yes | One technical debt item template per item. |
| 5 | Repayment Plan | no | Which items are repaid in which iteration or release, and the share of capacity set aside. |
| 6 | Governance and Review | no | Who accepts new debt, how accepted debt is linked to the risk register, and the review cadence. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `td_data` | error | `data.items` is missing or is not a list of rows |
| `td_name_missing` | error | An item has no name |
| `td_template_incomplete` | error | Description, consequences or remediation approach is empty |
| `td_assignee_missing` | warning | An open item has no assignee |
| `td_quadrant_invalid` | error | The quadrant is not one of the four |
| `td_reckless_deliberate` | warning | Open debt taken on deliberately and recklessly |
| `td_status_invalid` | error | The status is not one of the four |
| `td_accepted_untracked` | warning | Accepted debt has no risk or ADR recording the decision |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type tech-debt-register   # scaffold workspace/tech-debt-register/<slug>/
uv run docforge build workspace/tech-debt-register/<slug>/       # Word and PDF
uv run docforge validate workspace/tech-debt-register/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/tech-debt-register/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/tech-debt-register/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
