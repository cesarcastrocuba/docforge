# Architecture package (`architecture`)

The `architecture` pack provides built-in support for technical architects and engineering teams to author, validate, and publish the key architecture artifacts:

1. **Architecture Decision Records ([`adr`](types/adr.md))**: Records of significant technical decisions following the [MADR 4.0.0](https://adr.github.io/madr/) template: context, decision drivers, considered options, decision outcome with consequences and confirmation, pros and cons, and more information.
2. **Software Architecture Documents ([`sad`](types/sad.md))**: Architecture documentation following the twelve sections of the [arc42 template](https://arc42.org) 9.1, with an ISO/IEC/IEEE 42010 viewpoints annex, formal document control, tables of contents, numbered captions, and native C4, sequence and deployment diagrams.
3. **Architecture Design Proposals ([`rfc`](types/rfc.md))**: Design proposals following IETF RFC structure, PEP 1 lifecycle, and RFC 2119/8174 requirement keywords.
4. **Technology Evaluations ([`tech-eval`](types/tech-eval.md))**: Multi-criteria decision evaluations (MCDA) based on ISO/IEC 25010:2023 product quality characteristics.
5. **Interface Specifications (`interface-spec`)**: ISO/IEC/IEEE 29148 Interface Control Documents with OpenAPI 3.1 or AsyncAPI 3.0 contracts, RFC 9457 problem details, Semantic Versioning 2.0.0 and a generated operations table. See [architecture-interface-spec.md](types/interface-spec.md).
6. **Architecture Principles (`principles`)**: TOGAF architecture principles with name, statement, rationale, implications and status, grouped by domain and generated from a data file when declared. See [architecture-principles.md](types/principles.md).
7. **Architecture Reviews (`arch-review`)**: SEI ATAM reviews with a quality-attribute utility tree, analysed scenarios, findings, risks and trade-offs; see [architecture-arch-review.md](types/arch-review.md).
8. **Threat Models (`threat-model`)**: STRIDE-per-element models over a data-flow diagram with generated threats and a likelihood × impact matrix; see [architecture-threat-model.md](types/threat-model.md).
9. **Business Capability Maps (`capability-map`)**: BIZBOK/TOGAF-aligned L1-L3 capability maps with an ArchiMate-style nested layout, CMMI maturity or strategic heat, and a generated definitions table. See [architecture-capability-map.md](types/capability-map.md).
10. **Total Cost of Ownership (`tco`)**: FinOps-style capex and opex categories over a horizon, with generated scenario tables, NPV, ROI and payback in ISO 4217 currencies. See [architecture-tco.md](types/tco.md).
11. **Architecture Roadmaps (`roadmap`)**: TOGAF ADM phases E and F, with baseline, target and transition plateaus, generated work packages and a quarter timeline. See [architecture-roadmap.md](types/roadmap.md).
12. **Low-Level Designs (`lld`)**: IEEE 1016-2009 design viewpoints for one building block, with a `c4-component` composition diagram, sequence diagrams and a generated requirements traceability matrix. See [architecture-lld.md](types/lld.md).
13. **Production Readiness Reviews (`readiness`)**: the six AWS Well-Architected pillars as the checklist of a Google SRE production readiness review, with a generated per-pillar summary and open-items table. See [architecture-readiness.md](types/readiness.md).
14. **Architecture Vision (`arch-vision`)**: TOGAF Standard 10th Edition ADM Phase A Architecture Vision with power/interest stakeholder management matrix, business goals and drivers, target vision, value proposition and KPIs, and next steps. See [architecture-arch-vision.md](types/arch-vision.md).
15. **Architecture Contract and Statement of Architecture Work (`arch-contract`)**: TOGAF Standard 10th Edition architecture governance deliverables for Statement of Architecture Work and Architecture Contract with signatories, conformance criteria, and acceptance requirements. See [architecture-arch-contract.md](types/arch-contract.md).
16. **Migration Plans (`migration-plan`)**: the AWS 7 Rs per workload and TOGAF ADM phase F, with a generated inventory, a wave schedule and a strategy summary. See [architecture-migration-plan.md](types/migration-plan.md).
17. **Business Continuity and Disaster Recovery Plans (`bcdr`)**: ISO 22301:2019 and the ISO/TS 22317:2021 business impact analysis, with generated impact and exercise tables. See [architecture-bcdr.md](types/bcdr.md).
18. **Application Portfolio Assessments (`app-portfolio`)**: Gartner TIME over business value and technical fit, recorded as the TOGAF Application Portfolio Catalog, with a generated catalog, 2 × 2 matrix and cost per quadrant. See [architecture-app-portfolio.md](types/app-portfolio.md).
19. **Data Architectures (`data-architecture`)**: DAMA-DMBOK 2nd Edition (revised 2024) knowledge areas, with a generated entity catalog, per-domain ownership, a `dataflow` lineage diagram, classifications and retention. See [architecture-data-architecture.md](types/data-architecture.md).
20. **Incident Postmortems (`postmortem`)**: Google SRE (2016) chapter 15 and appendix D "Example Postmortem" with the 2018 Workbook on action items, in a blameless record with generated metrics, timeline and action tables. See [architecture-postmortem.md](types/postmortem.md).
21. **Reference Architectures (`reference-arch`)**: TOGAF Standard 10th Edition Architecture Building Blocks (ABBs) and Solution Building Blocks (SBBs), in the Architecture and Solutions Continuums, with C4 overview diagram and generated ABB, SBB, and coverage tables. See [architecture-reference-arch.md](types/reference-arch.md).
22. **Risk Registers (`risk-register`)**: ISO 31000:2018, with the RAID grouping on top, likelihood × impact scoring, generated heat matrix, register, RAID log and summary, and five kinds of entry including technical debt. See [architecture-risk-register.md](types/risk-register.md).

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

1. **Define**: `arch-vision`, `reference-arch`, then `principles`, `capability-map` and `app-portfolio`.
2. **Design**: `sad`, then `adr`, `lld`, `interface-spec`, `data-architecture` and `threat-model`.
3. **Decide**: `rfc`, `tech-eval` and `tco`.
4. **Deliver**: `migration-plan`, `roadmap` and `arch-contract`.
5. **Validate**: `arch-review`, `readiness` and `bcdr`.
6. **Operate**: `postmortem` after each incident, following validate.

`risk-register` runs through every phase: it is opened in define and kept current to operate.

## Document types by phase

The twenty-two types grouped by the phase of an initiative where they are usually written, as in the lifecycle above. Any type can be written at any time.

### Define

Where the organization is going, what it already has and the rules every decision follows.

| Type | Document | Standards |
| --- | --- | --- |
| [`arch-vision`](types/arch-vision.md) | Architecture Vision | TOGAF Standard, 10th Edition, ADM Phase A: Architecture Vision |
| [`reference-arch`](types/reference-arch.md) | Reference Architecture | TOGAF Standard, 10th Edition, building blocks and the Enterprise Continuum; C4 model |
| [`principles`](types/principles.md) | Architecture Principles and Standards | TOGAF Standard, 10th Edition, architecture principles |
| [`capability-map`](types/capability-map.md) | Business Capability Map | BIZBOK Guide (Business Architecture Guild); TOGAF Standard, 10th Edition |
| [`app-portfolio`](types/app-portfolio.md) | Application Portfolio Assessment | Gartner TIME model; TOGAF Standard, 10th Edition, Application Portfolio Catalog |

### Design

How one solution is built and why, at the level a team can implement and secure.

| Type | Document | Standards |
| --- | --- | --- |
| [`sad`](types/sad.md) | Software Architecture Document | arc42 9.1; C4 model; ISO/IEC/IEEE 42010:2022 (viewpoints annex) |
| [`adr`](types/adr.md) | Architecture Decision Record | MADR 4.0.0 |
| [`lld`](types/lld.md) | Low-Level Design | IEEE Std 1016-2009 |
| [`interface-spec`](types/interface-spec.md) | Interface Specification | ISO/IEC/IEEE 29148; OpenAPI 3.1; AsyncAPI 3.0; RFC 9457 |
| [`data-architecture`](types/data-architecture.md) | Data Architecture | DAMA-DMBOK, 2nd edition (revised 2024) |
| [`threat-model`](types/threat-model.md) | Threat Model | STRIDE per element; OWASP Threat Modeling Process |

### Decide

Proposals, comparisons and costs that settle an open choice.

| Type | Document | Standards |
| --- | --- | --- |
| [`rfc`](types/rfc.md) | Architecture Request for Comments (RFC) | IETF RFC structure; PEP 1 proposal lifecycle; RFC 2119; RFC 8174 |
| [`tech-eval`](types/tech-eval.md) | Architecture Technology Evaluation | Multi-criteria decision analysis (MCDA); ISO/IEC 25010:2023 |
| [`tco`](types/tco.md) | Total Cost of Ownership and Business Case | FinOps Framework cost categories |

### Deliver

How to get from today to the target, and the agreement that governs delivery.

| Type | Document | Standards |
| --- | --- | --- |
| [`migration-plan`](types/migration-plan.md) | Migration Plan | AWS 7 Rs migration strategies; TOGAF Standard, 10th Edition, ADM phase F |
| [`roadmap`](types/roadmap.md) | Architecture Roadmap and Transition Plan | TOGAF Standard, 10th Edition, ADM phases E and F |
| [`arch-contract`](types/arch-contract.md) | Architecture Contract and Statement of Work | TOGAF Standard, 10th Edition, architecture governance |

### Validate

Whether the design is sound and the system is ready to run and to recover.

| Type | Document | Standards |
| --- | --- | --- |
| [`arch-review`](types/arch-review.md) | Architecture Review | SEI Architecture Tradeoff Analysis Method (ATAM); ISO/IEC/IEEE 42010:2022; ISO/IEC 25010:2023 |
| [`readiness`](types/readiness.md) | Production Readiness Review | AWS Well-Architected Framework; Google SRE production readiness review |
| [`bcdr`](types/bcdr.md) | Business Continuity and Disaster Recovery Plan | ISO 22301:2019; ISO/TS 22317:2021 |

### Operate

What the team learns from each incident.

| Type | Document | Standards |
| --- | --- | --- |
| [`postmortem`](types/postmortem.md) | Incident Postmortem | Google SRE book, chapter 15 and appendix D; The Site Reliability Workbook, chapter 10 |

### Across every phase

Opened in Define and kept current until Operate.

| Type | Document | Standards |
| --- | --- | --- |
| [`risk-register`](types/risk-register.md) | Risk Register | ISO 31000:2018 |

## Depth review

`docforge validate` checks that a document is well formed. `docforge lint`
also asks what an architecture review board would ask, and warns when the
answer is missing. The warnings never block a build or a publish.

| Rule | Type | What it asks for |
| --- | --- | --- |
| `depth_thin` | ADR, SAD, RFC, tech-eval, threat model, interface spec, readiness and other prose-led types | Enough text, in prose and hand-written tables, to explain why, for whom and with what evidence; code and diagram blocks are not counted |
| `depth_adr_options` | ADR | At least three considered options |
| `depth_adr_drivers`, `depth_adr_pros_cons` | ADR | The drivers that rank the options, and pros and cons for each |
| `depth_adr_consequences`, `depth_adr_confirmation` | ADR | A cost or downside among the consequences, and how compliance is checked |
| `depth_sad_sections` | SAD | Each arc42 section with at least 60 words |
| `depth_sad_scenarios`, `depth_sad_failure`, `depth_sad_risk_owner` | SAD | Quality scenarios with stimulus and response measure, a failure path in the runtime view, an owner per risk |
| `depth_rfc_alternatives`, `depth_rfc_section` | RFC | Three alternatives, and sections on rollout, security and unresolved questions |
| `depth_threat_*` | Threat model | Trust boundaries, residual risk, assumptions and out-of-scope |
| `depth_interface_gap` | Interface spec | Errors, idempotency, timeouts and retries, versioning, rate limits, authentication |
| `depth_readiness_*` | Readiness | A go/no-go rule and a rollback |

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
