# Low-Level Design (`lld`)

The `lld` document type describes one building block of a system in the detail a
developer needs to build it. It is the document that follows the architecture:
where a [SAD](../index.md) settles the structure of the whole system, an
`lld` settles the modules, interfaces, stored state and behaviour inside a single
component.

## Standard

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

## Sections (IEEE 1016-2009, in this order)

The order is the standard's, so the profile sets `section_order: strict`. Every
section is required; a component with nothing to say about a viewpoint states that
it does not apply rather than dropping the section.

| Section | Id | Viewpoint |
| --- | --- | --- |
| Introduction (Purpose, Scope, References) | `introduction` | design-description front matter |
| Design Stakeholders and Concerns | `stakeholders` | clause 4.3, design stakeholders and concerns |
| Context | `context` | Context (5.2) |
| Composition | `composition` | Composition (5.3), with a `c4-component` diagram |
| Logical Structure | `logical_structure` | Logical (5.4) and Dependency (5.5) |
| Interfaces | `interfaces` | Interface (5.8) |
| Information | `information` | Information (5.6) |
| Interaction | `interaction` | Interaction (5.10), with a `sequence` diagram per key scenario |
| State Dynamics | `state_dynamics` | State Dynamics (5.11) |
| Algorithms | `algorithms` | Algorithm (5.12) |
| Resources | `resources` | Resource (5.13) |
| Error Handling | `error_handling` | no separate viewpoint |
| Configuration | `configuration` | no separate viewpoint |
| Test Approach | `test_approach` | no separate viewpoint |
| Traceability | `traceability` | no separate viewpoint |

The composition diagram is the component as a white box: a `c4-component`
diagram whose boundary is the component and whose elements are its internal
parts. The interaction diagrams show the key scenarios as `sequence` diagrams. See
the [diagrams](../../../diagrams/index.md) section of the README for both notations.

## Generated traceability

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

| Code | Level | When |
| --- | --- | --- |
| `lld_composition_missing` | error | The composition section has no `c4-component` diagram |
| `lld_interaction_missing` | warning | The interaction section has no `sequence` diagram |
| `lld_requirement_untraced` | warning | A requirement has no design element or no test |
| `adr_reference_unknown` | error | An `ADR-NNNN` citation names an ADR that does not exist |
| `lld_data` | error | The requirements file cannot be read or parsed |

Errors block publishing. A missing `sequence` diagram and an incomplete
traceability row are warnings because a design can be published while those are
being completed; the missing composition diagram is an error because without it
the document does not describe the component at all. The ADR check is the same one
the SAD uses: it looks for ADRs beside the draft, in `workspace/adr/` and in
`examples/architecture/adr/`.

## Commands

```bash
uv run docforge new order-intake-lld --type lld --lang en
uv run docforge build workspace/lld/order-intake-lld/
uv run docforge validate workspace/lld/order-intake-lld/
```

The example is [`examples/architecture/lld/draft.md`](../../../../examples/architecture/lld/draft.md).

See [long documents](../../../guides/long-documents.md) for cover, document control, TOC,
captions, cross-references and annexes.
