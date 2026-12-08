# Value Stream (`value-stream`)

A value stream document describes how an organization creates one kind of value for one
stakeholder, end to end. It follows the **TOGAF Series Guide on value streams** and the
**BIZBOK Guide**: the value stream has a name, a triggering stakeholder and the value it delivers;
each stage has a description, participating stakeholders, entrance and exit criteria and the value
item it adds; and the business capabilities that enable each stage form the **value stream to
capability cross-mapping**. The stages live in one data file; the diagram, the stage table and the
cross-mapping are generated from it.

This is the business architecture value stream. It is not a Lean value stream map of material
and information flow with cycle times, which is why the type is named `value-stream`.

## Standards

- [TOGAF Series Guide: Value Streams](https://pubs.opengroup.org/togaf-standard/business-architecture/value-streams.html)
  (The Open Group, G178): the value stream and stage elements, and the stage table headings Value
  Stream Stage, Description, Participating Stakeholders, Entrance Criteria, Exit Criteria and
  Value Items.
- Business Architecture Guild, *A Guide to the Business Architecture Body of Knowledge* (BIZBOK
  Guide), section 2.3: value stream mapping and the cross-mapping to capabilities.

BIZBOK draws stages as chevrons. The `value-stream` diagram draws them as boxes joined by arrows,
because the shared diagram scene has no chevron shape; the order and the cross-mapping are what
both guides require.

## Frontmatter

```yaml
---
title: "Value Stream: Acquire Product"
doc_type: "value-stream"
value_stream: "Acquire Product"
stakeholder: "Customer"
value: "Product obtained as promised"
version: "1.0.0"
status: "Reviewed"
owner: "Enterprise Architecture Team"
language: "en"
data:
  stages: "data/stages.yaml"
---
```

| Field | Meaning |
| --- | --- |
| `value_stream` | Name of the value stream, a verb and a noun (required) |
| `stakeholder` | The triggering stakeholder |
| `value` | The value delivered, in the stakeholder's terms |
| `version`, `status`, `owner` | Version, state and accountable architect |
| `data.stages` | CSV, YAML or spreadsheet with the columns below, in stage order |

| Column | Meaning |
| --- | --- |
| `id` | Stage id |
| `name` | Stage name, two or three words |
| `description` | What happens in the stage |
| `stakeholders` | Participating stakeholders (a list, or text separated by commas) |
| `entrance`, `exit` | Entrance and exit criteria |
| `value_item` | The value the stage adds |
| `capabilities` | The business capabilities that enable the stage |

## Sections

| Section | Required | Content |
| --- | --- | --- |
| Value stream overview | yes | Name, description, trigger and value |
| Value stream diagram | yes | `<!-- value-stream-diagram -->` |
| Value stream stages | yes | `<!-- value-stream-stages -->`: the guide's six columns |
| Capability cross-mapping | yes | `<!-- capability-cross-map -->`: capabilities against stages |
| Assessment and opportunities | no | Stages or capabilities that fall short |
| Open questions | no | What is still under discussion |

## Checks

| Code | Level | When |
| --- | --- | --- |
| `vs_data` | error | `data.stages` is missing or is not a list of rows |
| `vs_no_stages` | error | `data.stages` declares no stage |
| `vs_stage_id_missing` | error | A stage has no id |
| `vs_stage_duplicate` | error | Two stages share an id |
| `vs_stage_name_missing` | error | A stage has no name |
| `vs_stage_name_long` | warning | A stage name has more than four words |
| `vs_value_item_missing` | error | A stage adds no value item |
| `vs_entrance_missing`, `vs_exit_missing` | warning | A stage has no entrance or exit criteria |
| `vs_stakeholders_missing` | warning | A stage names no participating stakeholder |
| `vs_stage_unenabled` | warning | A stage maps to no capability |
| `vs_too_many_stages` | warning | The stream has more than eight stages |
| `vs_stakeholder_missing` | warning | No triggering stakeholder |
| `vs_value_missing` | warning | No value for the stakeholder |

## Usage

```bash
uv run docforge new acquire-product --type value-stream --lang en
uv run docforge build workspace/value-stream/acquire-product/
uv run docforge validate workspace/value-stream/acquire-product/
```

A fictitious, buildable example lives in
[`examples/architecture/value-stream/`](../../../../examples/architecture/value-stream/draft.md).
