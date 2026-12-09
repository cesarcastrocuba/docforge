# Threat Model (`threat-model`)

The `threat-model` document type records a structured threat model: the system and
its assets, a data-flow diagram, the threats found on each element and the
mitigations that reduce them. It is the security review artefact that a design or
a release is checked against.

## Standards

The type applies **STRIDE per element** from the Microsoft Security Development
Lifecycle ([STRIDE threat model](https://learn.microsoft.com/en-us/azure/security/develop/threat-modeling-tool-threats))
to the elements of a data-flow diagram. It follows the four questions of the
**OWASP Threat Modeling process** ([OWASP](https://owasp.org/www-community/Threat_Modeling_Process)):
what are we working on, what can go wrong, what are we going to do about it, and
did we do a good job. Risk is rated with the likelihood × impact matrix of the
**OWASP Risk Rating Methodology**
([OWASP Risk Rating](https://owasp.org/www-community/OWASP_Risk_Rating_Methodology)).

The model keeps the standard vocabulary: every threat names one data-flow element,
one STRIDE category and a likelihood and impact level.

## Frontmatter

```yaml
---
title: "Threat Model: Fictional Order Service"
doc_type: "threat-model"
system: "Fictional Order Service"
version: "1.2.0"
language: "en"                 # en | es
data:
  threats: "data/threats.csv"
document_control:              # cover, document control, TOC and numbered captions
  version: "1.2.0"
  status: "Reviewed"
  owner: "Security Engineering"
  history:
    - {version: "1.2.0", date: "2026-11-20", author: "Security Engineering", changes: "Initial model"}
---
```

Required fields are `title`, `system` and `version`. The document is a long
document by default: cover page, document control, table of contents, numbered
captions, list of figures and list of tables.

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Scope and Assets | yes | What is modelled and which assets it protects. |
| 2 | Data-Flow Diagram | yes | A dataflow diagram with elements, trust boundaries and flows. |
| 3 | Trust Boundaries | no | Boundaries where the trust level changes. |
| 4 | Threats | yes | STRIDE table generated from data.threats with computed risk. |
| 5 | Mitigations | no | Controls that reduce each threat. |
| 6 | Residual Risk | yes | Likelihood x impact matrix and the risk left after mitigation. |
| 7 | Assumptions | no | Model assumptions and missing data. |
| 8 | Validation | no | How the model was reviewed and when it will be repeated. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

The data-flow diagram section must contain at least one `dataflow` diagram block.
The diagram's element ids are the vocabulary the threat rows refer to:

```diagram
type: dataflow
id: fig-dfd
orientation: portrait
title: Order processing data flow
elements:
  - {id: customer, kind: external, label: Customer, at: [0, 2]}
  - {id: web, kind: process, label: 1. Checkout, at: [0, 1]}
  - {id: orders, kind: process, label: 2. Place order, at: [1, 1]}
boundaries:
  - {id: platform, label: Orders platform, contains: [web, orders]}
relations:
  - {from: customer, to: web, label: order request}
  - {from: web, to: orders, label: validated cart}
```

On a slide, `min_text: 9` reports `diagram_text_below_minimum` when the data
flow prints smaller than 9 pt, so you know to split it or shorten its labels.

## Generated content

### Generated threats and matrix

The threats come from the file named by `data.threats` (CSV, YAML or JSON). The
CSV header is:

```csv
id,element,stride,title,likelihood,impact,mitigation,status,residual
```

- `element`: an element id of a `dataflow` diagram in the same draft;
- `stride`: `S`, `T`, `R`, `I`, `D` or `E`;
- `likelihood`, `impact`, `residual`: `low`, `medium` or `high`.

Two markers are replaced by deterministic Markdown tables before rendering:

- `<!-- threat-table -->` becomes the threat table. It shows the computed risk
  and is sorted by risk (high first) and then by id, with a numbered caption.
- `<!-- risk-matrix -->` becomes a 3 × 3 matrix: likelihood on the rows (high to
  low) and impact on the columns (low to high), with the threat ids in each cell.

The computed risk follows the OWASP likelihood × impact product on a three-point
scale: products 1–2 are low, 3–4 are medium and 6–9 are high. With no
`data.threats`, each marker becomes a short "no threats recorded" note instead of
an empty table.

The example is [`examples/architecture/threat-model/draft.md`](../../../../examples/architecture/threat-model/draft.md).

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `threat_dfd_missing` | error | The draft has no `dataflow` diagram |
| `threat_element_unknown` | error | A threat's `element` is not an element id of a data-flow diagram |
| `threat_stride_invalid` | error | `stride` is not one of `S T R I D E` |
| `threat_unmitigated` | warning | A high risk has no mitigation |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type threat-model   # scaffold workspace/threat-model/<slug>/
uv run docforge build workspace/threat-model/<slug>/       # Word and PDF
uv run docforge validate workspace/threat-model/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/threat-model/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/threat-model/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
