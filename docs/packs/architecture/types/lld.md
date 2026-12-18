# Low-Level Design (`lld`)

The `lld` document type describes one building block of a system in the detail a
developer needs to build it. It is the document that follows the architecture:
where a [SAD](../index.md) settles the structure of the whole system, an
`lld` settles the modules, interfaces, stored state and behaviour inside a single
component.

## Standards

The type follows **IEEE Std 1016-2009**, *IEEE Standard for Information Technology
- Systems Design - Software Design Descriptions*, which fixes a set of design
viewpoints and the front matter around them. Each section hint names the viewpoint
it documents, with the standard's clause: Context (5.2), Composition (5.3),
Logical (5.4) and Dependency (5.5), Interface (5.8), Information (5.6),
Interaction (5.10), State Dynamics (5.11), Algorithm (5.12) and Resource (5.13).

Six sections are not design viewpoints and say so in their hints: Introduction
(the design-description front matter), Design Stakeholders and Concerns (clause
4.3 of the standard, design stakeholders and their concerns, the clause IEEE
1016-2009 aligned with IEEE Std 1471-2000), and Error Handling, Configuration,
Test Approach and Traceability, which DocForge groups here instead of scattering
them across viewpoints.

Two IEEE 1016 viewpoints are deliberately not sections. *Patterns use* (5.7) is
recorded in Logical Structure when a pattern shapes the component. *Structure*
(5.9) records the recursive internal organisation of a design subject in terms of
like elements (ports, connectors, parts), which is what Composition (5.3) and
Logical (5.4) already answer for one component in the C4 notation DocForge
renders; a separate section would repeat them without recording a design decision.

No field was invented outside the standards. The design description front matter
of IEEE 1016 supplies `system`, `component`, `version`, `status` and `owner`, and
the traceability it asks for supplies the requirements matrix. Only `sad` and
`requirements` are DocForge paths, pointing at the SAD the component belongs to
and at the file the matrix is generated from.

## Frontmatter

```yaml
---
title: "Low-Level Design: Order Intake Service"
doc_type: "lld"
system: "Fictional Retail Platform"     # system the component belongs to
component: "Order Intake Service"       # building block designed here
version: "1.3.0"
status: "review"                        # draft | review | approved | superseded
owner: "Order Platform Team"
sad: "../draft.md"                      # optional: the SAD the component belongs to
requirements: "data/requirements.csv"   # optional: traceability file
language: "en"                          # en | es
date: "2026-11-22"
document_control:                       # cover, document control, TOC and numbered captions
  version: "1.3.0"
  status: "In review"
  owner: "Order Platform Team"
  history:
    - {version: "1.0.0", date: "2026-10-02", author: "Order Platform Team", changes: "First design"}
---
```

Required fields are `title`, `system`, `component`, `version` and `status`. The
document is a long document by default: cover page, document control, table of
contents, numbered captions, list of figures and list of tables. The Word cover
lists the system, the component, the version, the status, the owner and the
referenced SAD.

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Introduction | yes | Purpose, scope and references of the design (IEEE 1016-2009 design-description front matter, which is not a design viewpoint). |
| 2 | Design Stakeholders and Concerns | yes | Who reads this design and which concerns each view must answer (IEEE 1016-2009 clause 4.3, aligned with IEEE 1471-2000). |
| 3 | Context | yes | IEEE 1016-2009 Context viewpoint: the component's neighbours, their inputs and outputs. |
| 4 | Composition | yes | IEEE 1016-2009 Composition viewpoint: the component as a white box in a c4-component diagram. |
| 5 | Logical Structure | yes | IEEE 1016-2009 Logical and Dependency viewpoints: modules or classes, their responsibilities and their uses relations. |
| 6 | Interfaces | yes | IEEE 1016-2009 Interface viewpoint: operations, inputs, outputs and errors; link the interface specification when one exists. |
| 7 | Information | yes | IEEE 1016-2009 Information viewpoint: entities, attributes, relations and persistence. |
| 8 | Interaction | yes | IEEE 1016-2009 Interaction viewpoint: one sequence diagram per key scenario. |
| 9 | State Dynamics | yes | IEEE 1016-2009 State Dynamics viewpoint: states, events and transitions in a table. |
| 10 | Algorithms | yes | IEEE 1016-2009 Algorithm viewpoint: non-obvious logic, rules and calculations the code must respect. |
| 11 | Resources | yes | IEEE 1016-2009 Resource viewpoint: limits, capacity, concurrency and consumption of the component. |
| 12 | Error Handling | yes | The failures IEEE 1016-2009 spreads between Interaction and State Dynamics, gathered here with their detection, response and logging. |
| 13 | Configuration | yes | Parameters, defaults and environments of the component; IEEE 1016-2009 gives it no viewpoint of its own. |
| 14 | Test Approach | yes | How each design element is verified; IEEE 1016-2009 leaves it outside the viewpoints and it closes traceability here. |
| 15 | Traceability | yes | Requirements, design element and test in a table generated from the `requirements` file at the `lld-traceability` marker. |

The sections must appear in this order; `validate` checks it.
<!-- /generated -->

The order is the standard's, so the profile sets `section_order: strict`. Every
section is required; a component with nothing to say about a viewpoint states that
it does not apply rather than dropping the section.

The composition diagram is the component as a white box: a `c4-component`
diagram whose boundary is the component and whose elements are its internal
parts. The interaction diagrams show the key scenarios as `sequence` diagrams. See
DiagramForge's [Diagram types](https://cesarcastrocuba.github.io/diagramforge/types.html) for both notations, and
[Diagrams in documents](https://cesarcastrocuba.github.io/diagramforge/in-documents.html) for the block in a draft.

## Generated content

### Generated traceability

The requirements file declared in `requirements` is a CSV, YAML or JSON file with
the columns `id`, `requirement`, `design_element` and `test` (column names are
matched ignoring case, spaces and hyphens, so `Design element` also works):

```csv
id,requirement,design_element,test
R-01,"Every accepted order receives a unique identifier.","Order Ledger","IT-ORDER-ID-DUPLICATE"
```

`<!-- lld-traceability -->` is replaced before rendering by a deterministic table
in file order, with a numbered caption. With no `requirements` file the marker
becomes a short note that names the expected columns. The table is generated, so
the draft never carries a hand-copied matrix that drifts from the source.

The file is read by a preprocessor, so DocForge does not track it as a build
input: rebuild the document after changing it.

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `lld_composition_missing` | error | The composition section has no `c4-component` diagram |
| `lld_interaction_missing` | warning | The interaction section has no `sequence` diagram |
| `lld_requirement_untraced` | warning | A requirement has no design element or no test |
| `adr_reference_unknown` | error | An `ADR-NNNN` citation names an ADR that does not exist |
| `lld_data` | error | The requirements file cannot be read or parsed |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type lld   # scaffold workspace/lld/<slug>/
uv run docforge build workspace/lld/<slug>/       # Word and PDF
uv run docforge validate workspace/lld/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/lld/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/lld/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
