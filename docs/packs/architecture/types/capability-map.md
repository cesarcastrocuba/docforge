# Business Capability Map (`capability-map`)

`capability-map` documents the business capabilities of an organisation or a
function as a nested map. It follows business capability modelling as described
by the **BIZBOK Guide** (Business Architecture Guild) and **TOGAF** (The Open
Group): a capability is a stable ability of the business, decomposed into levels
L1, L2 and L3. The drawing uses the **ArchiMate** convention of nesting a child
inside its parent. A heat value from 1 to 5 colour-codes every capability; the
scale is **CMMI** maturity (levels 1 to 5), strategic importance or investment.

The type is in the `architecture` pack and writes to
`workspace/capability-map/<slug>/`.

## Standards

<!-- generated: standards -->
The type follows:

- BIZBOK Guide (Business Architecture Guild)
- [TOGAF Standard, 10th Edition](https://www.opengroup.org/togaf)

Following them is alignment with their structure and vocabulary, not a certification.
<!-- /generated -->

## Frontmatter

```yaml
---
title: "Business Capability Map: Northwind Retail Group"
doc_type: "capability-map"
scope: "Northwind Retail Group — omnichannel retail operations"
heat: "maturity"                  # maturity | importance | investment
language: "en"
date: "2026-11-22"
data:
  capabilities: "data/capabilities.csv"
document_control:
  version: "1.0"
  status: "Approved"
  owner: "Enterprise Architecture Office"
  history:
    - version: "1.0"
      date: "2026-11-22"
      author: "Ana Torres"
      changes: "Heat assessment and application mapping"
---
```

`scope` and `heat` are required. `heat` names what the 1 to 5 value measures:
`maturity` uses the CMMI level names, `importance` answers how strategic the
capability is, and `investment` how much funding it should attract. The heat
scale is shown in the key under the map.

## Data file

### Capability data

`data.capabilities` points to a CSV or YAML list with one row per capability:

| Column | Meaning |
| --- | --- |
| `id` | Stable identifier, lower case with hyphens |
| `name` | Capability name shown in the map |
| `level` | `1`, `2` or `3` |
| `parent` | Parent capability id; empty for level 1 |
| `heat` | `1` to `5` on the declared heat scale |
| `owner` | Capability owner |
| `applications` | Applications that support it, separated by `;` or `,` |

```csv
id,name,level,parent,heat,owner,applications
customer-experience,Customer experience,1,,3,Ana Torres,CRM; Contact Centre
customer-insight,Customer insight,2,customer-experience,3,Ana Torres,CRM
customer-segmentation,Customer segmentation,3,customer-insight,3,Ana Torres,CRM
```

Rows keep the order of the file. A child is exactly one level below its parent,
and every capability has at most one parent.

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Purpose and Scope | yes | Which part of the business the map covers, and what it leaves out. |
| 2 | Capability Map | yes | Nested L1-L3 map, generated from the data or drawn by hand. |
| 3 | Capability Definitions | no | What each capability does, who owns it and which applications support it. |
| 4 | Heat Map Analysis | no | Reading the maturity or importance: gaps, strengths and priorities. |
| 5 | Application Mapping | no | Applications that support each capability, and overlaps. |
| 6 | Recommendations | no | Proposed investments and changes, with their rationale. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

The profile turns on the long-document structure from
[Long documents](../../../guides/long-documents.md): cover page, document control, table of contents,
numbered captions, lists of figures and tables, and section numbering.

## Generated content

Two markers are replaced before every renderer and before validation:

- `<!-- capability-map -->` becomes a `capability-map` diagram built from the
  data. The diagram carries `id: fig-capability-map`, so it appears in the list
  of figures and can be referenced with `@fig-capability-map`.
- `<!-- capability-definitions -->` becomes the capability definitions table
  (level, id, name, parent, heat, owner, applications) followed by a per-level
  summary with the capability count and the average heat. Numbers go through the
  data-binding `number` filter, so Spanish writes `3,5` and English `3.5`.

Both expansions are deterministic. Without a data file the markers are left in
place, which lets a draft draw the map by hand.

### The `capability-map` diagram

````markdown
```diagram
type: capability-map
id: fig-capability-map
title: "Northwind Retail Group"
heat_scale: maturity
legend: auto
capabilities:
  - {id: customer, name: Customer experience, level: 1, heat: 3}
  - {id: onboarding, name: Customer onboarding, level: 2, parent: customer, heat: 2}
  - {id: identity, name: Identity verification, level: 3, parent: onboarding, heat: 4}
```
````

Level 1 capabilities become columns, level 2 capabilities are nested boxes inside
a column, and level 3 capabilities are boxes inside a level 2 box. The layout is
automatic and deterministic: there are no `at` coordinates to set. Each box takes
the colour of its heat value, and the key under the map shows all five steps of
the chosen scale. The scale is a single blue hue from light to dark, so it does
not suggest that a high level is bad; steps 1 to 3 use the dark brand blue text
and steps 4 and 5 use white, and every text/fill pair meets WCAG 4.5:1.
`legend: none` hides the key; `heat_scale` accepts `maturity`, `importance` or
`investment`.

On a slide, `min_text: 9` asks for printed text of at least 9 pt: the map then
wraps its level 1 columns into rows (`wrap: N` starts a new row after N
columns) and reports the wrap it chose as `diagram_auto_adjusted`. Set `wrap`
yourself to fix the rows; a target still out of reach is a
`diagram_text_below_minimum` warning.

`validate` reports `diagram_capability_level`, `diagram_capability_heat`,
`diagram_unknown_reference`, `diagram_node_cycle`, `diagram_duplicate_id` and
`diagram_text_overflow` for a malformed drawing. A capability that cannot be
reached from a level 1 root is still drawn in a column of its own instead of
disappearing.

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `capability_parent_unknown` | error | a capability names a parent that is not in the data |
| `capability_level_invalid` | error | a level is not 1, 2 or 3, a child is not one level below its parent, or a level above 1 has no parent |
| `capability_heat_range` | error | a heat value is outside 1 to 5 |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type capability-map   # scaffold workspace/capability-map/<slug>/
uv run docforge build workspace/capability-map/<slug>/       # Word and PDF
uv run docforge validate workspace/capability-map/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/capability-map/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/capability-map/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
