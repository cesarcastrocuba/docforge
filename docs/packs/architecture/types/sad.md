# Software Architecture Document (`sad`)

SADs describe the high-level architecture, views, quality attributes, and strategic decisions of a system.

## Frontmatter Fields

```yaml
---
title: "Retail Platform Architecture Specification"
doc_type: "sad"
system: "Fictional Retail Platform"     # System name
version: "1.0.0"                         # Architecture baseline version
status: "approved"                       # Document status
owner: "Architecture Board"              # Document owner
language: "en"                           # en | es
date: "2026-11-22"
document_control:
  version: "1.0.0"
  status: "Approved"
  owner: "Architecture Board"
  reviewers:
    - "Security Team"
    - "Infrastructure Lead"
  approvers:
    - "VP of Engineering"
  history:
    - version: "1.0.0"
      date: "2026-11-22"
      author: "Lead Architect"
      changes: "Initial architectural baseline"
---
```

## Sections (arc42 9.1, in this order)

The SAD follows the [arc42 template](https://arc42.org), version 9.1 (October 2026).
The twelve arc42 sections are required and must appear in arc42's order
(`section_order: strict`), so the section numbers in the PDF and Word match arc42's.
The annex covers what ISO/IEC/IEEE 42010:2022 adds to arc42.

1. **Introduction and Goals** (`{#sec-introduction_and_goals}`)
   - Requirements Overview (`{#sec-requirements_overview}`)
   - Quality Goals (`{#sec-quality_goals}`): three to five, by priority, with ISO/IEC 25010:2023 characteristics
   - Stakeholders (`{#sec-stakeholders}`): role, contact, expectations and **concerns** (ISO/IEC/IEEE 42010)
2. **Architecture Constraints** (`{#sec-architecture_constraints}`)
3. **Context and Scope** (`{#sec-context_and_scope}`)
   - Business Context (`{#sec-business_context}`): the **system context** as a `c4-context` diagram, plus partners' inputs and outputs
   - Technical Context (`{#sec-technical_context}`): channels, protocols and what each carries
4. **Solution Strategy** (`{#sec-solution_strategy}`)
5. **Building Block View** (`{#sec-building_block_view}`)
   - Whitebox Overall System, level 1 (`{#sec-building_blocks_level_1}`): a `c4-container` diagram and the black-box table
   - Level 2 (`{#sec-building_blocks_level_2}`): `c4-component` diagrams of the blocks that need it
6. **Runtime View** (`{#sec-runtime_view}`): one subsection per scenario, for instance with a `sequence` diagram
7. **Deployment View** (`{#sec-deployment_view}`): infrastructure levels 1 and 2 with a `deployment` diagram and the mapping of building blocks to nodes
8. **Cross-cutting Concepts** (`{#sec-cross_cutting_concepts}`)
9. **Architecture Decisions** (`{#sec-architecture_decisions}`): `<!-- adr-index -->` expands to the ADR table
10. **Quality Requirements** (`{#sec-quality_requirements}`)
    - Quality Requirements Overview (`{#sec-quality_requirements_overview}`)
    - Quality Scenarios (`{#sec-quality_scenarios}`): source, stimulus, environment, response and measure
11. **Risks and Technical Debts** (`{#sec-risks_and_technical_debt}`)
12. **Glossary** (`{#sec-glossary}`): a `glossary:` file in the frontmatter appends its table to this section
- **Annexes** (`# Annexes {#sec-annexes}`), lettered A, B…
  - Viewpoints and Correspondences (ISO/IEC/IEEE 42010) (`{#ann-viewpoints}`): the viewpoint behind each view, the concerns and stakeholders it serves, its model kinds, and the correspondence rules between views

## Validation Gates

- `section_missing` (error) and `section_order` (error): the twelve arc42 sections, in order.
- `sad_view_missing` (error): Context and Scope (section 3) must contain a `c4-context` diagram, and the Building Block View (section 5) a `c4-container` diagram.
- `sad_view_uncaptioned` (warning): a diagram without a caption id (e.g. `id: fig-...`).
- `adr_reference_unknown` (error): Citations of the form `ADR-NNNN` in text must reference an existing ADR.

---
