# Architecture Pack (`architecture`)

The `architecture` pack provides built-in support for technical architects and engineering teams to author, validate, and publish the key architecture artifacts:

1. **Architecture Decision Records (`adr`)**: Records of significant technical decisions following the [MADR 4.0.0](https://adr.github.io/madr/) template: context, decision drivers, considered options, decision outcome with consequences and confirmation, pros and cons, and more information.
2. **Software Architecture Documents (`sad`)**: Architecture documentation following the twelve sections of the [arc42 template](https://arc42.org) 9.1, with an ISO/IEC/IEEE 42010 viewpoints annex, formal document control, tables of contents, numbered captions, and native C4, sequence and deployment diagrams.
3. **Architecture Design Proposals ([`rfc`](architecture-rfc.md))**: Design proposals following IETF RFC structure, PEP 1 lifecycle, and RFC 2119/8174 requirement keywords.
4. **Technology Evaluations ([`tech-eval`](architecture-tech-eval.md))**: Multi-criteria decision evaluations (MCDA) based on ISO/IEC 25010:2023 product quality characteristics.
5. **Interface Specifications (`interface-spec`)**: ISO/IEC/IEEE 29148 Interface Control Documents with OpenAPI 3.1 or AsyncAPI 3.0 contracts, RFC 9457 problem details, Semantic Versioning 2.0.0 and a generated operations table. See [architecture-interface-spec.md](architecture-interface-spec.md).
6. **Architecture Principles (`principles`)**: TOGAF architecture principles with name, statement, rationale, implications and status, grouped by domain and generated from a data file when declared. See [architecture-principles.md](architecture-principles.md).
7. **Architecture Reviews (`arch-review`)**: SEI ATAM reviews with a quality-attribute utility tree, analysed scenarios, findings, risks and trade-offs; see [architecture-arch-review.md](architecture-arch-review.md).
8. **Threat Models (`threat-model`)**: STRIDE-per-element models over a data-flow diagram with generated threats and a likelihood × impact matrix; see [architecture-threat-model.md](architecture-threat-model.md).
9. **Business Capability Maps (`capability-map`)**: BIZBOK/TOGAF-aligned L1-L3 capability maps with an ArchiMate-style nested layout, CMMI maturity or strategic heat, and a generated definitions table. See [architecture-capability-map.md](architecture-capability-map.md).
10. **Total Cost of Ownership (`tco`)**: FinOps-style capex and opex categories over a horizon, with generated scenario tables, NPV, ROI and payback in ISO 4217 currencies. See [architecture-tco.md](architecture-tco.md).
11. **Architecture Roadmaps (`roadmap`)**: TOGAF ADM phases E and F, with baseline, target and transition plateaus, generated work packages and a quarter timeline. See [architecture-roadmap.md](architecture-roadmap.md).
12. **Low-Level Designs (`lld`)**: IEEE 1016-2009 design viewpoints for one building block, with a `c4-component` composition diagram, sequence diagrams and a generated requirements traceability matrix. See [architecture-lld.md](architecture-lld.md).
13. **Production Readiness Reviews (`readiness`)**: the six AWS Well-Architected pillars as the checklist of a Google SRE production readiness review, with a generated per-pillar summary and open-items table. See [architecture-readiness.md](architecture-readiness.md).
14. **Architecture Vision (`arch-vision`)**: TOGAF Standard 10th Edition ADM Phase A Architecture Vision with power/interest stakeholder management matrix, business goals and drivers, target vision, value proposition and KPIs, and next steps. See [architecture-arch-vision.md](architecture-arch-vision.md).
15. **Architecture Contract and Statement of Architecture Work (`arch-contract`)**: TOGAF Standard 10th Edition architecture governance deliverables for Statement of Architecture Work and Architecture Contract with signatories, conformance criteria, and acceptance requirements. See [architecture-arch-contract.md](architecture-arch-contract.md).
16. **Migration Plans (`migration-plan`)**: the AWS 7 Rs per workload and TOGAF ADM phase F, with a generated inventory, a wave schedule and a strategy summary. See [architecture-migration-plan.md](architecture-migration-plan.md).
17. **Business Continuity and Disaster Recovery Plans (`bcdr`)**: ISO 22301:2019 and the ISO/TS 22317:2021 business impact analysis, with generated impact and exercise tables. See [architecture-bcdr.md](architecture-bcdr.md).
18. **Application Portfolio Assessments (`app-portfolio`)**: Gartner TIME over business value and technical fit, recorded as the TOGAF Application Portfolio Catalog, with a generated catalog, 2 × 2 matrix and cost per quadrant. See [architecture-app-portfolio.md](architecture-app-portfolio.md).
19. **Data Architectures (`data-architecture`)**: DAMA-DMBOK 2nd Edition (revised 2024) knowledge areas, with a generated entity catalog, per-domain ownership, a `dataflow` lineage diagram, classifications and retention. See [architecture-data-architecture.md](architecture-data-architecture.md).
20. **Incident Postmortems (`postmortem`)**: Google SRE (2016) chapter 15 and appendix D "Example Postmortem" with the 2018 Workbook on action items, in a blameless record with generated metrics, timeline and action tables. See [architecture-postmortem.md](architecture-postmortem.md).
21. **Reference Architectures (`reference-arch`)**: TOGAF Standard 10th Edition Architecture Building Blocks (ABBs) and Solution Building Blocks (SBBs), in the Architecture and Solutions Continuums, with C4 overview diagram and generated ABB, SBB, and coverage tables. See [architecture-reference-arch.md](architecture-reference-arch.md).
22. **Risk Registers (`risk-register`)**: ISO 31000:2018, with the RAID grouping on top, likelihood × impact scoring, generated heat matrix, register, RAID log and summary, and five kinds of entry including technical debt. See [architecture-risk-register.md](architecture-risk-register.md).

## Types by Role

DocForge does not tie a type to a role: anyone can scaffold any type. The table groups the types by the role that usually writes them, as a guide.

| Role | Type | Document | Standard | Purpose |
| --- | --- | --- | --- | --- |
| Enterprise architect | `arch-vision` | Architecture Vision | TOGAF 10, ADM phase A | Scope, stakeholders on a power/interest grid, goals and KPIs of an initiative |
| | `principles` | Architecture Principles | TOGAF architecture principles | The rules that guide every decision |
| | `capability-map` | Business Capability Map | BIZBOK, TOGAF | What the business can do, and how mature or strategic each capability is |
| | `app-portfolio` | Application Portfolio Assessment | Gartner TIME, TOGAF Application Portfolio Catalog | Which applications to tolerate, invest in, migrate or eliminate |
| | `roadmap` | Architecture Roadmap | TOGAF ADM phases E and F | Work packages over time, from baseline to target |
| | `arch-contract` | Statement of Architecture Work, Architecture Contract | TOGAF 10 architecture governance | The formal agreement on scope, conformance and acceptance |
| | `reference-arch` | Reference Architecture | TOGAF 10 (ABBs and SBBs), C4 | Reusable building blocks across domains and solutions |
| Solution architect | `sad` | Software Architecture Document | arc42 9.1, C4, ISO/IEC/IEEE 42010 annex | The full picture of one system |
| | `tech-eval` | Technology Evaluation | MCDA over ISO/IEC 25010:2023 | Weighted comparison of options |
| | `tco` | Total Cost of Ownership | FinOps cost categories | Cost of each scenario over a horizon, with NPV, ROI and payback |
| | `migration-plan` | Migration Plan | AWS 7 Rs, TOGAF ADM phase F | Strategy per workload, waves and rollback |
| | `rfc` | Architecture Design Proposal | IETF RFC structure, PEP 1 lifecycle, RFC 2119/8174 | A proposed change, open for comments before the decision |
| | `risk-register` | Risk Register | ISO 31000:2018 | Risks, assumptions, issues, dependencies and technical debt, scored, treated and reviewed |
| Software or application architect | `adr` | Architecture Decision Record | MADR 4.0.0 | One decision, its options and its consequences |
| | `lld` | Low-Level Design | IEEE 1016-2009 | Components, internal interfaces, data and algorithms of one building block |
| | `interface-spec` | Interface Specification | ISO/IEC/IEEE 29148, OpenAPI 3.1 or AsyncAPI 3.0 | Operations, messages, errors and versioning of an interface |
| Data architect | `data-architecture` | Data Architecture | DAMA-DMBOK 2nd ed. (revised 2024) | Entities, ownership, lineage, classification and retention |
| Security architect | `threat-model` | Threat Model | STRIDE per element | Threats on a data-flow diagram, their risk and mitigations |
| Infrastructure, cloud or SRE | `readiness` | Production Readiness Review | AWS Well-Architected (six pillars), Google SRE PRR | Whether a system is ready for production |
| | `bcdr` | Business Continuity and Disaster Recovery Plan | ISO 22301:2019, ISO/TS 22317:2021 | Business impact analysis, RTO and RPO, recovery strategies |
| | `postmortem` | Incident Postmortem | Google SRE 2016 ch. 15 and appendix D, SRE Workbook 2018 | A blameless record of an incident, its timeline and its action items |
| Architecture board | `arch-review` | Architecture Review | SEI ATAM | Utility tree, scenarios, risks and trade-offs, and a verdict |

### Stating the standards in the document

Each type's profile lists the standards in the table above under `standards:`, with a link
where one is public. `<!-- standards -->` in a draft becomes one sentence that names them and
says that following them is alignment, not a certification:

> This document follows [MADR 4.0.0](https://adr.github.io/madr/). It is aligned with their
> structure and vocabulary; it is not a certification of conformance.

Every scaffold puts the marker at the end of its first section. `validate` warns with
`standards_not_stated` when a draft of a type with standards leaves it out, and a site built
with `docforge site build` shows the same list on each document's page. A project profile can
override `standards:` like any other profile field.

### Types shared by several roles

- `adr` and `rfc`: any architect writes them.
- `threat-model` and `readiness`: solution architects usually write them together with security or SRE.
- `arch-contract`: enterprise architecture and the delivery team sign it together.
- `reference-arch`: enterprise architect, shared with solution architects.
- `risk-register`: the solution architect owns it and the architecture board reviews it.

### Typical lifecycle of an initiative

1. **Define**: `arch-vision`, `reference-arch`, then `principles` and `capability-map`.
2. **Design**: `sad`, then `adr`, `lld`, `interface-spec`, `data-architecture` and `threat-model`.
3. **Decide**: `tech-eval` and `tco`.
4. **Deliver**: `migration-plan` and `roadmap`.
5. **Validate**: `arch-review`, `readiness` and `bcdr`.
6. **Operate**: `postmortem` after each incident, following validate.

`risk-register` runs through every phase: it is opened in define and kept current to operate.

## Document Types

### 1. Architecture Decision Record (`adr`)

ADRs record significant architectural choices made throughout a project's lifecycle.
They follow [MADR 4.0.0](https://adr.github.io/madr/), the current release of
Markdown Architectural Decision Records, with DocForge's `snake_case` frontmatter keys.

#### Frontmatter Fields

```yaml
---
title: "Adopt PostgreSQL for Relational Storage"
doc_type: "adr"
adr_id: 1                                # Integer identifier (required)
status: "accepted"                       # proposed | accepted | rejected | deprecated | superseded (required)
date: "2026-11-22"                       # When the decision was last updated, YYYY-MM-DD (required)
decision_makers:                         # MADR decision-makers: everyone involved in the decision
  - "Jane Doe (Lead Architect)"
consulted:                               # Opinions sought, two-way communication
  - "John Smith (Security Lead)"
informed:                                # Kept up to date, one-way communication
  - "Platform Teams"
tags:                                    # Classification tags
  - "database"
supersedes: 2                            # Optional ID(s) of superseded ADR(s)
superseded_by: null                      # Optional ID(s) of superseding ADR(s); MADR's "superseded by ADR-NNNN"
language: "en"                           # en | es
---
```

`deciders`, the MADR 3 name, is still accepted as an alias of `decision_makers`.
The PDF header and the top of the Word document list the number, status, date, the
three groups of people and any superseding links.

#### Sections (MADR 4.0.0, in this order)

- **Context and Problem Statement** (`# Context and Problem Statement {#sec-context}`, required)
- **Decision Drivers** (`# Decision Drivers {#sec-decision_drivers}`, optional)
- **Considered Options** (`# Considered Options {#sec-considered_options}`, required): a list of option titles
- **Decision Outcome** (`# Decision Outcome {#sec-decision_outcome}`, required): `Chosen option: "<title>", because <justification>.`
  - Consequences (`### Consequences {#sec-consequences}`, optional): `Good, because …` / `Bad, because …`
  - Confirmation (`### Confirmation {#sec-confirmation}`, optional): how compliance is checked, e.g. a review or an architecture test
- **Pros and Cons of the Options** (`# Pros and Cons of the Options {#sec-pros_and_cons}`, optional): one `###` per option with `Good`, `Neutral` and `Bad, because …` items
- **More Information** (`# More Information {#sec-more_information}`, optional): evidence, team agreement, when to revisit, related decisions

Spanish drafts use the same structure with `Opción elegida: "<título>", porque …` and
`Bueno`, `Neutral`, `Malo, porque …`. The section order is checked (`section_order`).

#### Validation Gates

- `adr_superseded_link` (error): If `status: superseded`, `superseded_by` must be specified.
- `adr_option_chosen` (error): The text of the Decision Outcome, before its subsections, must name one of the options listed under Considered Options (list items, or one subheading per option in older records).
- `section_order` (error): The MADR sections appear in the order above.

---

### 2. Software Architecture Document (`sad`)

SADs describe the high-level architecture, views, quality attributes, and strategic decisions of a system.

#### Frontmatter Fields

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

#### Sections (arc42 9.1, in this order)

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

#### Validation Gates

- `section_missing` (error) and `section_order` (error): the twelve arc42 sections, in order.
- `sad_view_missing` (error): Context and Scope (section 3) must contain a `c4-context` diagram, and the Building Block View (section 5) a `c4-container` diagram.
- `sad_view_uncaptioned` (warning): a diagram without a caption id (e.g. `id: fig-...`).
- `adr_reference_unknown` (error): Citations of the form `ADR-NNNN` in text must reference an existing ADR.

---

## End-to-End Walkthrough

### 1. Scaffold an ADR

```bash
uv run docforge new postgres-persistence --type adr --lang en
```
This inspects `workspace/adr/` for existing records, picks the next free ID (e.g. `0001`), and writes:
`workspace/adr/0001-postgres-persistence/draft.md`.

### 2. Scaffold a SAD

```bash
uv run docforge new retail-platform --type sad --company "Retail Platform" --lang en
```
This generates `workspace/sad/retail-platform/draft.md` pre-populated with:
- Formal document control metadata
- All 13 canonical sections
- Fictitious, validating C4 context and container diagrams
- An ADR index placeholder `<!-- adr-index -->`. `build` and `validate` replace it with a
  table of the ADRs (id, linked title, status, date) found in an `adr/` folder beside
  the SAD, or else in `workspace/adr/`. Rebuild the SAD after adding or changing an ADR:
  `docforge status` does not track ADR files as inputs of the SAD.

### 3. Build Artifacts

Compile intermediate Markdown into Word DOCX and styled PDF:
```bash
uv run docforge build workspace/adr/0001-postgres-persistence/
uv run docforge build workspace/sad/retail-platform/
```

### 4. Validate Quality Gates

Ensure no unresolved placeholders, broken cross-references, or missing diagrams exist:
```bash
uv run docforge validate workspace/adr/0001-postgres-persistence/
uv run docforge validate workspace/sad/retail-platform/
```

### 5. Publish Release

Create an immutable release tag (`v1`) under `published/`:
```bash
uv run docforge publish workspace/sad/retail-platform/ --notes "Initial architecture baseline"
```
