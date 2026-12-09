# Software Architecture Document (`sad`)

SADs describe the high-level architecture, views, quality attributes, and strategic decisions of a system.

## Standards

<!-- generated: standards -->
The type follows:

- [arc42 9.1](https://arc42.org)
- [C4 model](https://c4model.com)
- ISO/IEC/IEEE 42010:2022 (viewpoints annex)

Following them is alignment with their structure and vocabulary, not a certification.
<!-- /generated -->

## Frontmatter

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

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Introduction and Goals | yes | What the system is and why it exists. |
| 2 | Requirements Overview | no | Summary of functional requirements and links to their documents. |
| 3 | Quality Goals | no | Three to five architecture quality goals, by priority. |
| 4 | Stakeholders | no | Role, contact, expectations and concerns (ISO/IEC/IEEE 42010). |
| 5 | Architecture Constraints | yes | Technical, organisational and regulatory constraints, and conventions. |
| 6 | Context and Scope | yes | Business context with a c4-context diagram, and technical context. |
| 7 | Business Context | no | Communication partners with their inputs and outputs. |
| 8 | Technical Context | no | Channels and protocols, and which inputs and outputs each carries. |
| 9 | Solution Strategy | yes | Fundamental decisions and how they meet the quality goals. |
| 10 | Building Block View | yes | Level 1 with a c4-container diagram; lower levels with c4-component. |
| 11 | Runtime View | yes | Key scenarios, for instance as sequence diagrams. |
| 12 | Deployment View | yes | Infrastructure and the mapping of building blocks to its nodes. |
| 13 | Cross-cutting Concepts | yes | Rules and solutions shared by several building blocks. |
| 14 | Architecture Decisions | yes | ADR index with <!-- adr-index -->. |
| 15 | Quality Requirements | yes | Overview by ISO/IEC 25010 characteristic and measurable quality scenarios. |
| 16 | Risks and Technical Debts | yes | Known risks and debts, by priority, with their measures. |
| 17 | Glossary | yes | Domain and technical terms; a `glossary:` file in the frontmatter adds its table here. |
| 18 | Annexes | no | Annex divider. |
| 19 | Viewpoints and Correspondences (ISO/IEC/IEEE 42010) | no | Each view's viewpoint, the concerns it frames and the correspondence rules. |

The sections must appear in this order; `validate` checks it.
<!-- /generated -->

The SAD follows the [arc42 template](https://arc42.org), version 9.1 (October 2026).
The twelve arc42 sections are required and must appear in arc42's order
(`section_order: strict`), so the section numbers in the PDF and Word match arc42's.
The annex covers what ISO/IEC/IEEE 42010:2022 adds to arc42.

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `section_missing` | error | and `section_order` (error): the twelve arc42 sections, in order. |
| `sad_view_missing` | error | Context and Scope (section 3) must contain a `c4-context` diagram, and the Building Block View (section 5) a `c4-container` diagram. |
| `sad_view_uncaptioned` | warning | a diagram without a caption id (e.g. `id: fig-...`). |
| `adr_reference_unknown` | error | Citations of the form `ADR-NNNN` in text must reference an existing ADR. |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type sad   # scaffold workspace/sad/<slug>/
uv run docforge build workspace/sad/<slug>/       # Word and PDF
uv run docforge validate workspace/sad/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/sad/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/sad/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
