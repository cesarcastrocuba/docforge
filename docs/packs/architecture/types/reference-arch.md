# Reference Architecture (`reference-arch`)

The `reference-arch` document type defines reusable patterns, Architecture Building Blocks (ABBs), and Solution Building Blocks (SBBs) to guide consistent design across solutions and initiatives.

## Standards

The document type follows the **TOGAF Standard, 10th Edition** (The Open Group):

- **Architecture Building Blocks (ABBs)**: Belong to the **Architecture Continuum**, capturing architectural requirements and defining what functionality is required, independent of vendor or implementation technology.
- **Solution Building Blocks (SBBs)**: Belong to the **Solutions Continuum**, defining how functionality is realised, naming specific products, protocols, software components, or physical technologies. Both continuums form the Enterprise Continuum.
- **The Enterprise Continuum**: Reference architectures exist across all levels of the continuum (Foundation, Common Systems, Industry, and Organization-Specific architectures), providing reusable patterns and building blocks across solutions.
- **Architecture Domains**: `business | data | application | technology` correspond to TOGAF's four classical domains (BDAT).
- **Diagrams**: Architecture overviews use the C4 model notation (`c4-container` or `c4-component`).

### DocForge's Choices

Where DocForge makes choices not fixed by TOGAF:

- **Building block lifecycle**: `emerging | current | containment | retired`. This lifecycle taxonomy is DocForge's choice to track building block viability.
- **Document status**: `draft | approved | deprecated` indicates the governance status of the reference architecture itself.

## Frontmatter

```yaml
---
title: "Reference Architecture: Cloud-Native Event Integration"
doc_type: "reference-arch"
name: "Cloud-Native Event Integration Reference Architecture"
domain: ["application", "technology"]
version: "1.0.0"
status: "approved"
owner: "Enterprise Architecture Board"
review_date: "2026-11-23"
language: "en"
date: "2026-11-23"
data:
  building_blocks: "data/building_blocks.csv"
---
```

### Frontmatter Fields

| Field | Type | Description |
| :--- | :--- | :--- |
| `name` | string | Full name of the reference architecture (required) |
| `domain` | string or list | One or more TOGAF domains: `business`, `data`, `application`, `technology` (required) |
| `version` | string | Version of the reference architecture (default: `1.0.0`) |
| `status` | string | Document status: `draft`, `approved`, or `deprecated` (default: `draft`) |
| `owner` | string | Accountable architect, team, or architecture board |
| `review_date` | date/string | Last review date (`YYYY-MM-DD`) |
| `data.building_blocks` | string | Path to building blocks data file (CSV or YAML) |

## Data file

### Building Blocks Data

`data.building_blocks` records the catalog of ABBs and SBBs in CSV or YAML format.

| Column | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `id` | string | yes | Unique building block identifier (e.g. `ABB-INT-01`, `SBB-KAFKA`) |
| `name` | string | yes | Descriptive title of the building block |
| `kind` | string | yes | `abb` (Architecture Building Block) or `sbb` (Solution Building Block) |
| `domain` | string | yes | `business`, `data`, `application`, or `technology` |
| `realises` | string/list | for SBB | For an SBB: the ABB id(s) it realises (comma-separated or list) |
| `description` | string | yes | Functional scope or technical purpose |
| `standard` | string | no | Product, specification, RFC, or protocol standard (e.g. `OpenAPI 3.1`) |
| `lifecycle` | string | yes | `emerging`, `current`, `containment`, or `retired` (DocForge's choice) |
| `owner` | string | yes | Accountable custodian or domain team |

Building block IDs are compared case-insensitively. A non-empty row missing any required key is a validation error (`reference_data`), never dropped silently.

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Purpose and Scope | yes | Purpose of the reference architecture, domains covered, and out-of-scope boundaries. |
| 2 | Problem and Context | yes | Problem solved, organizational context, and when to use and when not to use this reference architecture. |
| 3 | Principles Applied | yes | Architecture principles applied (may reference TOGAF principles documents). |
| 4 | Architecture Overview | yes | Conceptual structure and relationships between building blocks in a c4-container or c4-component diagram. |
| 5 | Architecture Building Blocks | yes | Architecture building blocks (ABBs) by domain, technology-agnostic (generated with the reference-abbs marker). |
| 6 | Solution Building Blocks | yes | Solution building blocks (SBBs) with the ABBs they realise, standards and lifecycle (generated with the reference-sbbs marker). |
| 7 | Key Decisions | yes | Significant architectural decisions underpinning the reference (ADR-NNNN references). |
| 8 | Quality Attributes | yes | Key non-functional requirements: availability, security, performance, scalability, and observability. |
| 9 | Variations and Options | yes | Alternative patterns, admitted variations, and selection criteria between options. |
| 10 | Constraints | yes | Technical, regulatory, operational, or budgetary limitations applying to implementations. |
| 11 | Conformance | yes | Criteria and mechanisms to verify that a specific solution conforms to this reference architecture. |
| 12 | Governance | yes | Governance process, dispensation exceptions, periodic reviews, and architecture board responsibilities. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

The reference architecture profile establishes twelve canonical sections:

## Generated content

Three preprocessor markers produce deterministic tables from `data.building_blocks`:

1. `<!-- reference-abbs -->`: ABBs grouped by TOGAF domain (business, data, application, technology) and sorted by ID.
2. `<!-- reference-sbbs -->`: SBBs with the ABBs they realise, standard, lifecycle status, and owner.
3. `<!-- reference-coverage -->`: Each ABB mapped to its realising SBBs, explicitly highlighting unrealised ABBs or ABBs realised only by retired components.

In Spanish documents, table headers and lifecycle states are localized (`Emergente`, `Actual`, `Contención`, `Retirado`).

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `reference_unknown_abb` | error | An SBB realises an identifier that is not an ABB in the catalog |
| `reference_duplicate_id` | error | Two building blocks share the same ID (compared case-insensitively) |
| `reference_overview_missing` | error | The Architecture Overview section lacks a `c4-container` or `c4-component` diagram |
| `adr_reference_unknown` | error | Text cites an `ADR-NNNN` that does not exist in known ADR registries |
| `reference_abb_unrealised` | warning | An ABB has no current SBB realising it (either no SBBs, or only emerging/containment) |
| `reference_retired_in_use` | warning | All SBBs realising an ABB have lifecycle status `retired` |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type reference-arch   # scaffold workspace/reference-arch/<slug>/
uv run docforge build workspace/reference-arch/<slug>/       # Word and PDF
uv run docforge validate workspace/reference-arch/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/reference-arch/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/reference-arch/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
