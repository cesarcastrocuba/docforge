# Operating Model (`operating-model`)

An operating model describes how an organization, or one unit of it, delivers its value
proposition: today and in the target state. The document follows the **Operating Model Canvas**
of Andrew Campbell, Mikel Gutierrez and Mark Lancelott. It starts from the value proposition and
covers six areas, remembered as POLISM: **processes**, **organisation**, **locations**,
**information**, **suppliers** and the **management system**. It states the **operating model
type** of Jeanne Ross, Peter Weill and David Robertson, which comes from the levels of business
process integration and standardization the enterprise needs. The canvas elements live in one data
file. The type table, the canvas and the list of changes are generated from it.

## Standards

- Andrew Campbell, Mikel Gutierrez and Mark Lancelott, *Operating Model Canvas* (Van Haren,
  2017): the value proposition and the six POLISM areas, each described as it is now and as it
  should be.
- Jeanne W. Ross, Peter Weill and David C. Robertson, *Enterprise Architecture as Strategy*
  (Harvard Business School Press, 2006). The four operating models are set by process
  integration and standardization:

  | Model | Integration | Standardization |
  | --- | --- | --- |
  | Diversification | Low | Low |
  | Coordination | High | Low |
  | Replication | Low | High |
  | Unification | High | High |

## Frontmatter

```yaml
---
title: "Operating Model: Larkspur Outfitters"
doc_type: "operating-model"
organization: "Larkspur Outfitters"
value_proposition: "Outdoor clothing and equipment that customers can buy, receive and return the way they choose"
horizon: "End of 2028"
operating_model: "unification"
data:
  elements: "data/elements.yaml"
---
```

| Field | Meaning |
| --- | --- |
| `organization` | Enterprise, business unit or function the model describes |
| `value_proposition` | What is offered, to whom: the top of the canvas |
| `horizon` | When the target model should be in place |
| `operating_model` | `diversification`, `coordination`, `replication` or `unification` |
| `integration`, `standardization` | `high` or `low`; they must agree with `operating_model`, or set the type on their own |
| `version`, `status`, `owner` | Version, state and accountable executive |
| `data.elements` | The canvas elements, with the columns below |

| Column | Meaning |
| --- | --- |
| `area` | `processes`, `organisation`, `locations`, `information`, `suppliers` or `management-system` |
| `name` | The element |
| `current`, `target` | How it is today and how it will be; an empty target means it does not change |
| `owner` | Who is accountable for the change |

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Strategy and Value Proposition | yes | What the organization offers to whom, and the strategic choices the operating model must serve. |
| 2 | Operating Model Type | yes | The levels of process integration and standardization the business needs, and the resulting type. |
| 3 | Operating Model Canvas | yes | The value proposition and the six areas: processes, organisation, locations, information, suppliers and management system. |
| 4 | Current Operating Model | no | How the work is done today and where it falls short of the value proposition. |
| 5 | Target Operating Model | yes | How the work will be done, and the design principles behind it. |
| 6 | Changes and Transition | yes | Every element that changes, its owner, and the order of the transition. |
| 7 | Governance | no | Who owns the operating model and how it is reviewed. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `om_value_proposition_missing` | warning | No `value_proposition` |
| `om_type_missing` | warning | No operating model type, and no integration and standardization |
| `om_area_invalid` | error | The area is not one of the six POLISM areas |
| `om_name_missing` | error | An element has no name |
| `om_state_missing` | error | An element has neither a current nor a target state |
| `om_change_unowned` | warning | An element changes but has no owner |
| `om_duplicate` | warning | The same element appears twice in one area |
| `om_area_empty` | warning | An area of the canvas has no element |
| `om_no_change` | warning | Nothing changes between the current and the target model |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type operating-model   # scaffold workspace/operating-model/<slug>/
uv run docforge build workspace/operating-model/<slug>/       # Word and PDF
uv run docforge validate workspace/operating-model/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/operating-model/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/operating-model/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
