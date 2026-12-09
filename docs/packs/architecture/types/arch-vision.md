# Architecture Vision (`arch-vision`)

The `arch-vision` document type articulates the high-level architecture vision, business goals and drivers, constraints, baseline summary, target vision, value proposition and KPIs, and next steps for a transformation initiative. It also generates a stakeholder power/interest management matrix from a declared data file.

## Standards

The type strictly follows the **TOGAF Standard, 10th Edition** (The Open Group, 2022), specifically:

- **ADM Phase A: Architecture Vision**, which establishes the architecture project, defines its scope, identifies stakeholders, formulates the architecture vision, and acquires approval to proceed.
- **TOGAF Stakeholder Management**, applying the Mendelow Power/Interest grid to map stakeholders into the four canonical quadrants:
  - **Manage Closely** (High Power, High Interest)
  - **Keep Satisfied** (High Power, Low Interest)
  - **Keep Informed** (Low Power, High Interest)
  - **Monitor** (Low Power, Low Interest)

The document adopts the standard's exact vocabulary without inventing proprietary fields.

## Frontmatter

```yaml
---
title: "Architecture Vision: Global Retail Modernisation"
doc_type: "arch-vision"
initiative: "Global Retail Modernisation"       # Name of the initiative (required)
sponsor: "Elena Gomez (Chief Operating Officer)" # Executive sponsor (required)
version: "1.0.0"                                # Document version
status: "draft"                                 # Document status
language: "en"                                  # en | es
date: "2026-11-22"                              # YYYY-MM-DD
data:
  stakeholders: "data/stakeholders.yaml"        # Optional stakeholder data
---
```

## Data file

### Stakeholder Data

When declared under `data.stakeholders` (CSV or YAML), the file supplies:

| Column / Field | Description |
| :--- | :--- |
| `name` | Role, group or individual stakeholder |
| `power` | Level of power/influence (`high` or `low`, Spanish `alto`/`bajo`) |
| `interest` | Level of stakeholder interest (`high` or `low`, Spanish `alto`/`bajo`) |
| `concerns` | Core concerns, expectations, or requirements |

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Problem and Opportunity | yes | Business context, problem addressed, and strategic opportunity. |
| 2 | Business Goals and Drivers | yes | Strategic goals and business drivers compelling the initiative. |
| 3 | Scope | yes | In-scope and out-of-scope boundaries of the architecture. |
| 4 | Stakeholders and Concerns | yes | Stakeholder map with <!-- vision-stakeholder-map --> and key concerns. |
| 5 | Constraints | yes | Business, financial, time, technical, and regulatory constraints. |
| 6 | Principles That Apply | yes | Governing architecture principles relevant to this initiative. |
| 7 | Baseline Architecture Summary | yes | High-level summary of current state, existing capabilities, and gaps. |
| 8 | Target Architecture Vision | yes | High-level vision of the target state and new capabilities enabled. |
| 9 | Value Proposition and KPIs | yes | Expected business value and key performance indicators with targets. |
| 10 | Risks and Mitigations | yes | Architecture transformation risks, criticality, and mitigations. |
| 11 | Next Steps | yes | Next steps toward the Statement of Architecture Work. |

The sections must appear in this order; `validate` checks it.
<!-- /generated -->

Following TOGAF ADM Phase A, the profile requires eleven sections in strict order:

Spanish drafts use the corresponding Spanish headings (`Problema y Oportunidad`, `Objetivos de Negocio y Motores`, etc.).

## Generated content

The draft includes `<!-- vision-stakeholder-map -->` inside the **Stakeholders and Concerns** section. During preprocessing, this marker is replaced with a table grouping all stakeholders across the four quadrants, sorted by quadrant and stakeholder name, with caption id `tbl-stakeholder-map`.

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `vision_stakeholder_invalid` | error | A stakeholder row has a `power` or `interest` value other than `high` or `low` (or Spanish `alto`/`bajo`). |
| `vision_kpi_without_target` | warning | A KPI table row in the Value Proposition and KPIs section lacks a target value or the table has no target column. |
| `section_order` | error | Sections appear out of the strict TOGAF ADM Phase A order. |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type arch-vision   # scaffold workspace/arch-vision/<slug>/
uv run docforge build workspace/arch-vision/<slug>/       # Word and PDF
uv run docforge validate workspace/arch-vision/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/arch-vision/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/arch-vision/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
