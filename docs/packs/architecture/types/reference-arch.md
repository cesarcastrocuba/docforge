# Reference Architecture (`reference-arch`)

The `reference-arch` document type defines reusable patterns, Architecture Building Blocks (ABBs), and Solution Building Blocks (SBBs) to guide consistent design across solutions and initiatives.

## Standard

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

## Building Blocks Data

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

The reference architecture profile establishes twelve canonical sections:

| Section | Id | Required | Description |
| :--- | :--- | :--- | :--- |
| Purpose and Scope | `sec-purpose_and_scope` | yes | Scope, objectives, and out-of-scope boundaries |
| Problem and Context | `sec-problem_and_context` | yes | Problem statement, operating context, and when to use / when not to use |
| Principles Applied | `sec-principles_applied` | yes | Guiding architecture principles (can link to `principles` documents) |
| Architecture Overview | `sec-architecture_overview` | yes | Conceptual architecture with a required `c4-container` or `c4-component` diagram |
| Architecture Building Blocks | `sec-architecture_building_blocks` | yes | Technology-neutral ABBs (`<!-- reference-abbs -->`) |
| Solution Building Blocks | `sec-solution_building_blocks` | yes | Specific implementations and coverage (`<!-- reference-sbbs -->`, `<!-- reference-coverage -->`) |
| Key Decisions | `sec-key_decisions` | yes | Significant foundational decisions with ADR references (`ADR-NNNN`) |
| Quality Attributes | `sec-quality_attributes` | yes | NFR requirements (availability, scalability, latency, security) |
| Variations and Options | `sec-variations_and_options` | yes | Allowed deployment profiles and pattern variations |
| Constraints | `sec-constraints` | yes | Regulatory, technical, and organizational constraints |
| Conformance | `sec-conformance` | yes | Criteria for solution compliance and dispensation rules |
| Governance | `sec-governance` | yes | Lifecycle review and architecture board oversight |

## Generated Content

Three preprocessor markers produce deterministic tables from `data.building_blocks`:

1. `<!-- reference-abbs -->`: ABBs grouped by TOGAF domain (business, data, application, technology) and sorted by ID.
2. `<!-- reference-sbbs -->`: SBBs with the ABBs they realise, standard, lifecycle status, and owner.
3. `<!-- reference-coverage -->`: Each ABB mapped to its realising SBBs, explicitly highlighting unrealised ABBs or ABBs realised only by retired components.

In Spanish documents, table headers and lifecycle states are localized (`Emergente`, `Actual`, `Contención`, `Retirado`).

## Validation Checks

| Rule | Severity | Condition |
| :--- | :--- | :--- |
| `reference_unknown_abb` | Error | An SBB realises an identifier that is not an ABB in the catalog |
| `reference_duplicate_id` | Error | Two building blocks share the same ID (compared case-insensitively) |
| `reference_overview_missing` | Error | The Architecture Overview section lacks a `c4-container` or `c4-component` diagram |
| `adr_reference_unknown` | Error | Text cites an `ADR-NNNN` that does not exist in known ADR registries |
| `reference_abb_unrealised` | Warning | An ABB has no current SBB realising it (either no SBBs, or only emerging/containment) |
| `reference_retired_in_use` | Warning | All SBBs realising an ABB have lifecycle status `retired` |

## Example

The fictitious example in [`examples/architecture/reference-arch/`](../../../../examples/architecture/reference-arch/draft.md) demonstrates a Cloud-Native Event Integration Platform Reference Architecture with ABBs across application, technology, and data domains, SBBs realising them, C4 overview diagram, and valid ADR references.

Build and validate it:

```bash
uv run docforge build examples/architecture/reference-arch/
uv run docforge validate examples/architecture/reference-arch/
```

## Scaffold

Scaffold a new reference architecture in English or Spanish:

```bash
uv run docforge new event-integration --type reference-arch --company "Acme Platform" --lang en
uv run docforge new event-integration --type reference-arch --company "Acme Platform" --lang es
```
