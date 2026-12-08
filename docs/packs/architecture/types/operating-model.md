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

| Section | Required | Content |
| --- | --- | --- |
| Strategy and value proposition | yes | What is offered to whom, and the strategic choices |
| Operating model type | yes | `<!-- operating-model-type -->`: the two-by-two with the chosen model |
| Operating Model Canvas | yes | `<!-- operating-model-canvas -->`: the value proposition and the six areas |
| Current operating model | no | How the work is done today |
| Target operating model | yes | How the work will be done |
| Changes and transition | yes | `<!-- operating-model-changes -->` and the order of the transition |
| Governance | no | Who owns the model and how it is reviewed |

## Checks

| Code | Level | When |
| --- | --- | --- |
| `om_value_proposition_missing` | warning | No `value_proposition` |
| `om_type_missing` | warning | No operating model type, and no integration and standardization |
| `om_data`, `om_elements_missing` | error | `data.elements` is unreadable or empty |
| `om_area_invalid` | error | The area is not one of the six POLISM areas |
| `om_name_missing` | error | An element has no name |
| `om_state_missing` | error | An element has neither a current nor a target state |
| `om_change_unowned` | warning | An element changes but has no owner |
| `om_duplicate` | warning | The same element appears twice in one area |
| `om_area_empty` | warning | An area of the canvas has no element |
| `om_no_change` | warning | Nothing changes between the current and the target model |

An `operating_model` that contradicts `integration` or `standardization` is a frontmatter error.

## Usage

```bash
uv run docforge new retail --type operating-model --lang en
uv run docforge build workspace/operating-model/retail/
uv run docforge validate workspace/operating-model/retail/
```

A fictitious, buildable example lives in
[`examples/architecture/operating-model/`](../../../../examples/architecture/operating-model/draft.md).
