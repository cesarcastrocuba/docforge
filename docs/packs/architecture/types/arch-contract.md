# Architecture Contract and Statement of Architecture Work (`arch-contract`)

The `arch-contract` document type governs architecture engagements and commitments. It provides templates, frontmatter validation, and sign-off generation for two key governance deliverables: the Statement of Architecture Work and the Architecture Contract.

## Standards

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

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Request and Background | no | Architecture work request and business background. |
| 2 | Parties | no | Contracting parties, sponsors, and participating organisations. |
| 3 | Scope | no | Boundaries of the work or architecture contract. |
| 4 | Architecture Vision Reference | no | Link to approved architecture vision and strategic goals. |
| 5 | Architecture and Principles to Comply With | no | Baseline, target architecture, and governing principles to comply with. |
| 6 | Roles and Responsibilities | no | Governance structure, RACI matrix, and team responsibilities. |
| 7 | Approach | no | Methodology, ADM phases, and architecture tools applied. |
| 8 | Plan and Deliverables | no | Schedule of work, milestones, and architecture deliverables. |
| 9 | Deliverables | no | Contractually agreed deliverables with specifications. |
| 10 | Acceptance Criteria | no | Verifiable criteria for acceptance of deliverables. |
| 11 | Conformance Requirements | no | Mandatory architecture conformance requirements. |
| 12 | Measures | no | Success metrics, SLAs, and measurement mechanisms. |
| 13 | Governance and Dispensations | no | Governance board, dispensation waiver process, and escalation. |
| 14 | Change Process | no | Change management procedure for contract or scope amendments. |
| 15 | Risks | no | Assumed risks, contingencies, and caveats. |
| 16 | Approvals and Sign-off | no | Signatures and approvals with <!-- contract-signatures -->. |
| 17 | Sign-off | no | Contractual signatures with <!-- contract-signatures -->. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

The required sections are tailored to the document `kind`:

### Statement of Architecture Work (`kind: statement-of-work`)

### Architecture Contract (`kind: contract`)

Scaffold it with `docforge new <slug> --type arch-contract --kind contract`; without `--kind` the scaffold is the Statement of Architecture Work.

Spanish equivalents (`Solicitud y Antecedentes`, `Alcance`, `Criterios de Aceptación`, etc.) are fully supported.

## Generated content

The marker `<!-- contract-signatures -->` is placed in the approvals or sign-off section. During preprocessing, it is replaced with an approvals table displaying each signatory's name, role, signature date, and status (`Signed` / `Firmado` or `Pending` / `Pendiente`), with caption id `tbl-contract-signatures`.

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `contract_missing_section` | error | A required section for the declared `kind` (`statement-of-work` or `contract`) is missing. |
| `contract_signed_without_signatures` | error | Status is `signed` but no signatories are recorded, or a signatory lacks a signature date. |
| `contract_acceptance_empty` | warning | The acceptance criteria section (for `statement-of-work`) or conformance requirements section (for `contract`) contains no body content. |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type arch-contract   # scaffold workspace/arch-contract/<slug>/
uv run docforge build workspace/arch-contract/<slug>/       # Word and PDF
uv run docforge validate workspace/arch-contract/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/arch-contract/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/arch-contract/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
