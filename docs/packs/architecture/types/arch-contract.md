# Architecture Contract and Statement of Architecture Work (`arch-contract`)

The `arch-contract` document type governs architecture engagements and commitments. It provides templates, frontmatter validation, and sign-off generation for two key governance deliverables: the Statement of Architecture Work and the Architecture Contract.

## Standard

The type follows the **TOGAF Standard, 10th Edition** (The Open Group, 2022), Architecture Governance deliverables:

1. **Statement of Architecture Work**: Defined in Phase A and updated across ADM phases. It serves as the project charter and agreement between the architecture organisation and the sponsoring enterprise, detailing the request, scope, vision link, approach, deliverables, acceptance criteria, and approvals.
2. **Architecture Contract**: Defined in Phase G (Implementation Governance) and Architecture Governance. It forms a formal agreement between development/implementation partners and the enterprise architecture board to ensure conformance to architecture specifications, standards, and metrics.

## Frontmatter

```yaml
---
title: "Statement of Architecture Work: Omnichannel Core"
doc_type: "arch-contract"
kind: "statement-of-work"                        # statement-of-work | contract (required)
initiative: "Omnichannel Core Platform"          # Initiative name (required)
parties:                                         # List of parties to the agreement (required)
  - "Global Architecture Board"
  - "Retail Business Unit"
version: "1.0.0"
status: "draft"                                  # draft | agreed | signed | closed
signatories:                                     # List of signatories
  - name: "Elena Gomez"
    role: "Lead Architect"
    date: null
  - name: "Carlos Perez"
    role: "VP Retail Systems"
    date: null
language: "en"
date: "2026-11-22"
---
```

## Generated Marker

The marker `<!-- contract-signatures -->` is placed in the approvals or sign-off section. During preprocessing, it is replaced with an approvals table displaying each signatory's name, role, signature date, and status (`Signed` / `Firmado` or `Pending` / `Pendiente`), with caption id `tbl-contract-signatures`.

## Sections

The required sections are tailored to the document `kind`:

### Statement of Architecture Work (`kind: statement-of-work`)

1. Request and Background (`# Request and Background {#sec-request_and_background}`)
2. Scope (`# Scope {#sec-scope}`)
3. Architecture Vision Reference (`# Architecture Vision Reference {#sec-architecture_vision_reference}`)
4. Roles and Responsibilities (`# Roles and Responsibilities {#sec-roles_and_responsibilities}`)
5. Approach (`# Approach {#sec-approach}`)
6. Plan and Deliverables (`# Plan and Deliverables {#sec-plan_and_deliverables}`)
7. Acceptance Criteria (`# Acceptance Criteria {#sec-acceptance_criteria}`)
8. Risks (`# Risks {#sec-risks}`)
9. Approvals (`# Approvals {#sec-approvals}`, contains `<!-- contract-signatures -->`)

### Architecture Contract (`kind: contract`)

Scaffold it with `docforge new <slug> --type arch-contract --kind contract`; without `--kind` the scaffold is the Statement of Architecture Work.

1. Parties (`# Parties {#sec-parties}`)
2. Scope (`# Scope {#sec-scope}`)
3. Architecture and Principles to Comply With (`# Architecture and Principles to Comply With {#sec-architecture_and_principles}`)
4. Deliverables (`# Deliverables {#sec-deliverables}`)
5. Conformance Requirements (`# Conformance Requirements {#sec-conformance_requirements}`)
6. Measures (`# Measures {#sec-measures}`)
7. Governance and Dispensations (`# Governance and Dispensations {#sec-governance_and_dispensations}`)
8. Change Process (`# Change Process {#sec-change_process}`)
9. Sign-off (`# Sign-off {#sec-sign_off}`, contains `<!-- contract-signatures -->`)

Spanish equivalents (`Solicitud y Antecedentes`, `Alcance`, `Criterios de Aceptación`, etc.) are fully supported.

## Validation Gates

| Rule | Level | Description |
| :--- | :--- | :--- |
| `contract_missing_section` | error | A required section for the declared `kind` (`statement-of-work` or `contract`) is missing. |
| `contract_signed_without_signatures` | error | Status is `signed` but no signatories are recorded, or a signatory lacks a signature date. |
| `contract_acceptance_empty` | warning | The acceptance criteria section (for `statement-of-work`) or conformance requirements section (for `contract`) contains no body content. |
