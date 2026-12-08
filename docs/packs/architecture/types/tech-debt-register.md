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

| Section | Required | Content |
| --- | --- | --- |
| Context and scope | yes | System, how debt is found, units |
| Debt summary | yes | `<!-- debt-summary -->` and `<!-- debt-quadrant -->` |
| Debt register | yes | `<!-- debt-register -->`, ranked by interest |
| Technical debt items | yes | `<!-- debt-items -->`: one template per item |
| Repayment plan | no | What is repaid when, and the capacity set aside |
| Governance and review | no | Who accepts debt and how often the register is reviewed |

## Checks

| Code | Level | When |
| --- | --- | --- |
| `td_data` | error | `data.items` is missing or is not a list of rows |
| `td_id_missing`, `td_duplicate` | error | An item has no id, or two share one |
| `td_name_missing` | error | An item has no name |
| `td_template_incomplete` | error | Description, consequences or remediation approach is empty |
| `td_assignee_missing` | warning | An open item has no assignee |
| `td_type_missing`, `td_type_unknown` | warning | No type, or not one of the listed types |
| `td_quadrant_invalid` | error | The quadrant is not one of the four |
| `td_reckless_deliberate` | warning | Open debt taken on deliberately and recklessly |
| `td_principal_invalid`, `td_interest_invalid` | error | Not a number of zero or more |
| `td_principal_missing`, `td_interest_missing` | warning | An open item has no estimate |
| `td_status_invalid` | error | The status is not one of the four |
| `td_date_invalid`, `td_date_order` | error | A date is unreadable, or the target is before the date found |
| `td_accepted_untracked` | warning | Accepted debt has no risk or ADR recording the decision |

## Usage

```bash
uv run docforge new checkout --type tech-debt-register --lang en
uv run docforge build workspace/tech-debt-register/checkout/
uv run docforge validate workspace/tech-debt-register/checkout/
```

A fictitious, buildable example lives in
[`examples/architecture/tech-debt-register/`](../../../../examples/architecture/tech-debt-register/draft.md).
