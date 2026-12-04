# Architecture Vision (`arch-vision`)

The `arch-vision` document type articulates the high-level architecture vision, business goals and drivers, constraints, baseline summary, target vision, value proposition and KPIs, and next steps for a transformation initiative. It also generates a stakeholder power/interest management matrix from a declared data file.

## Standard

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

## Stakeholder Data

When declared under `data.stakeholders` (CSV or YAML), the file supplies:

| Column / Field | Description |
| :--- | :--- |
| `name` | Role, group or individual stakeholder |
| `power` | Level of power/influence (`high` or `low`, Spanish `alto`/`bajo`) |
| `interest` | Level of stakeholder interest (`high` or `low`, Spanish `alto`/`bajo`) |
| `concerns` | Core concerns, expectations, or requirements |

## Generated Marker

The draft includes `<!-- vision-stakeholder-map -->` inside the **Stakeholders and Concerns** section. During preprocessing, this marker is replaced with a table grouping all stakeholders across the four quadrants, sorted by quadrant and stakeholder name, with caption id `tbl-stakeholder-map`.

## Sections (Strict Order)

Following TOGAF ADM Phase A, the profile requires eleven sections in strict order:

1. **Problem and Opportunity** (`# Problem and Opportunity {#sec-problem_and_opportunity}`, required)
2. **Business Goals and Drivers** (`# Business Goals and Drivers {#sec-business_goals_and_drivers}`, required)
3. **Scope** (`# Scope {#sec-scope}`, required)
4. **Stakeholders and Concerns** (`# Stakeholders and Concerns {#sec-stakeholders_and_concerns}`, required, contains `<!-- vision-stakeholder-map -->`)
5. **Constraints** (`# Constraints {#sec-constraints}`, required)
6. **Principles That Apply** (`# Principles That Apply {#sec-principles_that_apply}`, required)
7. **Baseline Architecture Summary** (`# Baseline Architecture Summary {#sec-baseline_architecture}`, required)
8. **Target Architecture Vision** (`# Target Architecture Vision {#sec-target_vision}`, required)
9. **Value Proposition and KPIs** (`# Value Proposition and KPIs {#sec-value_proposition_and_kpis}`, required)
10. **Risks and Mitigations** (`# Risks and Mitigations {#sec-risks}`, required)
11. **Next Steps** (`# Next Steps {#sec-next_steps}`, required)

Spanish drafts use the corresponding Spanish headings (`Problema y Oportunidad`, `Objetivos de Negocio y Motores`, etc.).

## Validation Gates

| Rule | Level | Description |
| :--- | :--- | :--- |
| `vision_stakeholder_invalid` | error | A stakeholder row has a `power` or `interest` value other than `high` or `low` (or Spanish `alto`/`bajo`). |
| `vision_kpi_without_target` | warning | A KPI table row in the Value Proposition and KPIs section lacks a target value or the table has no target column. |
| `section_order` | error | Sections appear out of the strict TOGAF ADM Phase A order. |
