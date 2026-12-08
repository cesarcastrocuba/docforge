# Platform P: software and enterprise architecture types

Wave 7. The `architecture` pack covers solution architecture well; this wave adds the
documents and diagrams that the *Software Architecture Handbook* and the *Enterprise
Architecture Handbook* rely on, so that their worked cases can be written with DocForge.

Each template follows the format its standard or framework defines. Where a standard fixes no
document format, the type uses the published template most practitioners use for it and says so.
The rules of Platform K ("Rules for every type", "Tests", "Report") apply unchanged, with one
addition: the new types share `packs/architecture/tabular.py` (data loading, tables, checks) instead
of copying those helpers.

## Batches

| Batch | Types | Diagrams | Standard or template |
| --- | --- | --- | --- |
| 1 | `domain-model`, `quality-scenarios` | `context-map` | DDD (Evans 2003, Vernon 2013), DDD Crew Bounded Context Canvas v5; SEI six-part scenario, ATAM utility tree, ISO/IEC 25010:2023, fitness functions |
| 2 | `gap-analysis`, `value-stream` | layered view (ArchiMate-style), value stream | TOGAF gap analysis matrix; BIZBOK and TOGAF Series Guide value stream stages |
| 3a | `tech-debt-register`, `tech-standards` | — | SEI technical debt item (Kruchten, Nord and Ozkaya 2019); TOGAF Standards Information Base |
| 3b | `business-case`, Statement of Architecture Work | state machine, class/entity-relationship, module dependencies | HM Treasury Green Book Five Case Model; TOGAF Statement of Architecture Work |
| 4 | `api-guidelines`, `operating-model` | — | RFC 9457, OpenAPI 3.1; Operating Model Canvas (POLISM) |

The Statement of Architecture Work is already one of the two forms of `arch-contract`; batch 3b
decides whether it becomes its own type or a fuller form of that one.

## Batch 1

- `domain-model`: contexts, relationships, terms and aggregates in data files; a context catalog,
  the relationship table, one Bounded Context Canvas per context, the ubiquitous language and the
  aggregates are generated, and `<!-- context-map -->` becomes a `context-map` diagram.
- `quality-scenarios`: one data file of scenarios; the utility tree, the six-part scenario tables
  and the fitness functions are generated.
- `context-map`: a new extended diagram type. Like `dataflow`, it is laid out as a C4 diagram and
  drawn with its own boxes (coloured by subdomain type) and pattern labels.

## Batch 2

- `gap-analysis`: one data file of building blocks with their baseline and target flags. The
  summary, one TOGAF gap matrix per domain (baseline rows plus New, target columns plus
  Eliminated) and the Phase E consolidated gaps, solutions and dependencies are generated. Each
  eliminated block must be marked correctly eliminated or reinstated, and each new one developed
  or procured, as the TOGAF technique asks.
- `value-stream`: one data file of stages with the TOGAF Series Guide stage fields; the value
  stream diagram, the stage table with the guide's headings and the capability cross-mapping are
  generated. It is the business architecture value stream, not a Lean value stream map; the type
  is named `value-stream` for that reason.
- `layered-view`: ArchiMate 3.2 core layers as horizontal bands, typed elements and the eleven
  ArchiMate relationships with their line styles and a key. Boxes are rectangles with the element
  type written in them; the ArchiMate icons are not drawn.
- `value-stream` diagram: stages as boxes in order between the triggering stakeholder and the
  value item, each with its enabling capabilities below it. BIZBOK draws stages as chevrons; the
  shared scene has no chevron shape, so the order is shown with arrows.

## Batch 3a

- `tech-debt-register`: one data file of items. Each item is shown in the technical debt item
  template the SEI publishes from *Managing Technical Debt* (name, description, consequences,
  remediation approach, reporter or assignee), with principal and interest in the unit and
  period the frontmatter names. The register is ranked by interest; the summary totals open debt
  by the debt types of Li, Avgeriou and Liang (2015), and Fowler's quadrant shows how it was
  taken on. Accepted debt links to the risk register or an ADR. It complements the technical debt
  scoring of `risk-register`, which stays for debt treated as a risk.
- `tech-standards`: one data file of standards in the shape of the TOGAF Standards Information
  Base: class (legal and regulatory, industry, organizational), lifecycle stage (proposed, trial,
  active, deprecated, obsolete), domain, owner and review date. The summary, a catalogue per
  domain and the phase-out table are generated; checks cover missing reviews, deprecated
  standards without a replacement and replacements that are themselves retiring.

## Batch 3b

- `business-case`: the HM Treasury Five Case Model, with the executive summary and the five cases
  in their fixed order (`section_order: strict`). Spending objectives, critical success factors,
  the long list of options and the economic appraisal are generated from four data files. The
  appraisal discounts each shortlisted option's cash flows at the Green Book rate of 3.5% (or the
  `discount_rate` set), raises costs by the option's optimism bias, and shows the present values,
  the net present social value and the benefit-cost ratio. The checks follow the guidance: the
  short list holds business as usual, a do-minimum option and exactly one preferred way forward;
  an outline or full business case appraises every shortlisted option.
- Statement of Architecture Work: no new type. `arch-contract` with `kind: statement-of-work`
  already follows the TOGAF contents (request and background, scope, vision, roles and
  deliverables, acceptance criteria, plan and approvals), so a second type would duplicate it.

## Batch 3c

Four diagram types for software design, each in the notation of its standard:

- `class-diagram`: UML 2.5.1 class notation. Name, attribute and operation compartments, an
  optional «stereotype», and the seven relationships (association, directed association,
  aggregation, composition, generalization, realization, dependency) with their line-end
  markers and multiplicities. Own grid layout with straight lines; a line through a third box
  is a warning.
- `er-diagram`: Information Engineering (crow's foot) notation. Entities with `PK` and `FK`
  attributes; minimum and maximum cardinality at each end; non-identifying relationships
  dashed. Same grid layout as the class diagram.
- `state-machine`: UML 2.5.1 behavior state machine. States with entry, do and exit behaviour;
  initial, final and choice pseudostates; transitions labelled `trigger [guard] / effect`;
  self-transitions as loops. Laid out as a C4 diagram. Composite states, regions, history and
  fork or join are not drawn. Checks follow the UML well-formedness rules.
- `module-dependencies`: the module uses relation as a graph, or with `view: dsm` as a
  dependency structure matrix (row depends on column). Cycles are drawn in the alert colour and
  reported; with `layers`, a dependency from a lower to a higher layer is reported.

The Mermaid export writes `classDiagram`, `erDiagram` (without attributes, which Mermaid types)
and `stateDiagram-v2`; the module dependency graph is exported as a flowchart.

## Batch 4

- `api-guidelines`: one data file of rules and an optional registry of problem types. Each rule
  carries a BCP 14 requirement level (RFC 2119, RFC 8174), and the check warns when its statement
  does not use that keyword in capitals. The conformance paragraph is the RFC 8174 boilerplate.
  Errors follow RFC 9457 problem details. The registry asks for absolute type URIs, a title and
  a 4xx or 5xx status. APIs are described in the OpenAPI version named in the frontmatter.
- `operating-model`: the Operating Model Canvas (Campbell, Gutierrez and Lancelott, 2017). It
  starts from the value proposition and covers the six POLISM areas, each element with its
  current and target state and an owner for each change. The operating model type of Ross,
  Weill and Robertson (2006) is set from process integration and standardization, and the
  frontmatter rejects a type that contradicts them.
