# Platform K: eight more architecture document types

Wave 5. Copy to `docs/specs/platform-k-architecture-types.md`.

The `architecture` pack has eleven types (`adr`, `sad`, `rfc`, `tech-eval`, `tco`, `roadmap`,
`arch-review`, `threat-model`, `interface-spec`, `principles`, `capability-map`). This wave adds
eight: three for solution architecture (detailed design, production readiness, migration), one
shared by solutions and enterprise (continuity and recovery), and four for enterprise
architecture (vision, contract, application portfolio, data architecture).

Each type follows a published standard. Use the standard's vocabulary and structure, cite it
in the type's docs with its edition, and do not invent fields the standard does not have
without saying why in the docs.

## Read first

- `docs/specs/platform-j-architecture-types.md`: the previous wave. Same rules, same layout.
- `docs/packs.md` and `docs/packs/architecture.md`, and two finished types as models:
  `src/docforge/packs/architecture/tco.py` (data file, preprocessor, checks, cover fields) and
  `threat_model.py` (data file with a diagram).
- `src/docforge/packs/architecture/cover.py`: every fields model declares `COVER_FIELDS`, so the
  Word cover lists the type's fields (see `tests/test_architecture_covers.py`).
- `docs/long-documents.md`, the README sections "Data-bound documents" and "Sources and
  citations", and the diagrams section of the README.

## Rules for every type (all units)

1. **No core edits.** If you need one, stop and explain it in the report.
2. **File isolation** so four units can work in parallel and merge cleanly:
   - code for type `<t>` in `src/docforge/packs/architecture/<t_snake>.py` (fields model with
     `CoverMetaMixin` and `COVER_FIELDS`, check function, preprocessors, helpers);
   - `profiles/<t>.yaml`, `scaffolds/<t>.md`, `templates/<t>/modern.html`. Start the profile
     from `profiles/sad.yaml` and the template from `templates/sad/modern.html`;
   - shared files get **one-line additions only**: `doc_types` in `pack.yaml`, `FIELDS` in
     `fields.py`, one branch in the `check` dispatcher in `checks.py`, `PREPROCESSORS` in
     `preprocess.py`, and the `TYPES` list in `tests/test_word_pdf_sizes.py`;
   - docs in `docs/packs/architecture-<t>.md`, plus one numbered item in the doc-type list at
     the top of `docs/packs/architecture.md`;
   - tests in `tests/test_architecture_<t_snake>.py`;
   - a fictitious example in `examples/architecture/<t>/` (only `draft.md`, data files and
     contracts are committed; build outputs are ignored by `.gitignore`).
3. **Profiles:** en and es section titles and hints, `sections_check: true`,
   `section_order: strict` when the standard fixes the order, and the long-document settings
   (cover, document control, TOC, numbered captions) rather than custom code.
4. **Sizes:** the Word styles in the profile use the sizes of the PDF template, as the existing
   types do: title 26, h1 15, h2 12, body and list 10, tables 9 (or the template's table size).
   `tests/test_word_pdf_sizes.py` checks text and tables.
5. **Brand variables:** templates use only `--df-*` variables that exist
   (`tests/test_architecture_pack.py::test_pack_templates_use_only_defined_brand_variables`).
6. **Generated content:** tables computed from data are produced by a preprocessor that
   replaces a marker such as `<!-- portfolio-catalog -->`. Deterministic output; numbers and
   money through `docforge.data` (`number`, `money`, `percent`) so en and es format correctly.
7. **Checks:** codes are prefixed with the type (`bcdr_rto_exceeds_mtpd`). Errors block
   publishing, so only real defects are errors; everything else is a warning.
8. **Scaffold:** `docforge new <slug> --type <t>` writes a skeleton that validates with no
   errors, in en (the default language) and es. Dates use `today`.
9. **Fictitious data only** in examples and tests.
10. **Byte-identical:** existing types render exactly as before
    (`tests/test_packs.py::test_rebuilding_a_fixture_matches_the_baseline` stays green).

## The types

### `lld`: low-level (detailed) design (unit K1)

- **Standard:** IEEE 1016-2009, Software Design Descriptions. The sections are its design
  viewpoints; cite each viewpoint's name in the section hint.
- **Fields:** `system`, `component` (the building block designed here), `version`, `status`
  (`draft | review | approved | superseded`), `owner`, `sad` (optional path to the SAD the
  component belongs to), `requirements` (optional data file for traceability).
- **Sections (strict order):** introduction (purpose, scope, references), design stakeholders
  and concerns, context (the component's neighbours), composition (`c4-component` diagram),
  logical structure (modules or classes and their responsibilities), interfaces (operations,
  inputs, outputs, errors; may point to an `interface-spec`), information (entities and
  persistence), interaction (`sequence` diagram per key scenario), state dynamics (states and
  transitions table), algorithms, resources (limits, capacity, concurrency), error handling,
  configuration, test approach, traceability.
- **Generated:** `<!-- lld-traceability -->` turns the requirements file (id, requirement,
  design element, test) into a table.
- **Checks:** `lld_composition_missing` (error, no `c4-component` diagram in composition),
  `lld_interaction_missing` (warning, no `sequence` diagram in interaction),
  `lld_requirement_untraced` (warning, a requirement with no design element or no test),
  ADR references must exist (reuse `get_known_adr_ids`, error `adr_reference_unknown`).

### `readiness`: production readiness review (unit K1)

- **Standard:** the AWS Well-Architected Framework's six pillars (operational excellence,
  security, reliability, performance efficiency, cost optimization, sustainability), used as
  the checklist structure of a Google SRE production readiness review (PRR).
- **Fields:** `service`, `review_date`, `launch_date`, `reviewers`, `decision`
  (`go | go-with-conditions | no-go | pending`), `data.checklist`.
- **Data:** checklist CSV or YAML: `id`, `pillar` (one of the six), `question`, `status`
  (`met | partial | not-met | n/a`), `risk` (`high | medium | low`), `evidence`, `owner`, `due`.
- **Sections:** summary and decision, scope and service description, review method, results
  by pillar, open items and conditions, sign-off.
- **Generated:** `<!-- readiness-summary -->` (per pillar: items, met, partial, not met,
  percent met) and `<!-- readiness-open-items -->` (partial and not-met items by risk).
- **Checks:** `readiness_go_with_blockers` (error, decision `go` with a high-risk item not met),
  `readiness_unknown_pillar` (error), `readiness_condition_without_owner` (warning, partial or
  not-met item without owner or due date), `readiness_met_without_evidence` (warning).

### `migration-plan`: migration plan (unit K2)

- **Standard:** the AWS "7 Rs" migration strategies (retire, retain, rehost, relocate,
  repurchase, replatform, refactor), with TOGAF ADM phase F (migration planning) for waves
  and the implementation and migration plan.
- **Fields:** `program`, `version`, `status`, `owner`, `start`, `end`, `data.workloads`.
- **Data:** workloads CSV or YAML: `id`, `name`, `strategy` (one of the 7 Rs), `wave` (int),
  `depends_on` (ids), `complexity` (`high | medium | low`), `owner`, `target`.
- **Sections:** context and scope, baseline, target, strategy by workload, waves and schedule,
  dependencies, cutover, rollback, validation and acceptance, decommissioning, risks,
  communication.
- **Generated:** `<!-- migration-inventory -->`, `<!-- migration-waves -->` (one row per wave
  with its workloads), `<!-- migration-strategy-summary -->` (count per R).
- **Checks:** `migration_unknown_strategy` (error), `migration_unknown_dependency` (error),
  `migration_dependency_order` (error, a workload depends on one in a later wave),
  `migration_rollback_empty` (warning, the rollback section has no content).

### `bcdr`: business continuity and disaster recovery plan (unit K2)

- **Standard:** ISO 22301:2019 (business continuity management systems), with the business
  impact analysis of ISO/TS 22317:2021.
- **Fields:** `organisation` or `system`, `version`, `status`, `owner`, `review_date`,
  `data.services`.
- **Data:** services CSV or YAML: `service`, `tier`, `mtpd` (maximum tolerable period of
  disruption), `rto`, `rpo` (durations like `4h`, `30m`, `2d`), `strategy`
  (`backup-restore | pilot-light | warm-standby | multi-site`), `depends_on`, `last_test`
  (date), `test_result` (`pass | partial | fail`).
- **Sections:** scope and context, business impact analysis, risk assessment, continuity
  strategies, recovery procedures, roles and communication, exercising and testing,
  maintenance and review.
- **Generated:** `<!-- bcdr-bia -->` (service, tier, MTPD, RTO, RPO, strategy) and
  `<!-- bcdr-tests -->` (last test and result per service).
- **Checks:** `bcdr_rto_exceeds_mtpd` (error), `bcdr_unknown_dependency` (error),
  `bcdr_dependency_slower` (warning, a service depends on one with a longer RTO),
  `bcdr_untested` (warning, no test or last test older than 12 months from `review_date`).

### `arch-vision`: architecture vision (unit K3)

- **Standard:** TOGAF Standard, 10th Edition, ADM phase A (Architecture Vision), with the
  power/interest stakeholder map of TOGAF stakeholder management.
- **Fields:** `initiative`, `sponsor` (required), `version`, `status`, `date`,
  `data.stakeholders` (optional).
- **Data:** stakeholders CSV or YAML: `name` (role or group), `power` and `interest`
  (`high | low`), `concerns`.
- **Sections:** problem and opportunity, business goals and drivers, scope, stakeholders and
  concerns, constraints, principles that apply, baseline (summary), target vision, value
  proposition and KPIs, risks, next steps (statement of architecture work).
- **Generated:** `<!-- vision-stakeholder-map -->`, stakeholders grouped in the four quadrants
  (manage closely, keep satisfied, keep informed, monitor).
- **Checks:** `vision_kpi_without_target` (warning, a KPI table row without a target value),
  `vision_stakeholder_invalid` (error, power or interest not `high | low`).

### `arch-contract`: statement of architecture work or architecture contract (unit K3)

- **Standard:** TOGAF Standard, 10th Edition: the Statement of Architecture Work and the
  Architecture Contract deliverables (architecture governance).
- **Fields:** `kind` (`statement-of-work | contract`), `initiative`, `parties` (list), `version`,
  `status` (`draft | agreed | signed | closed`), `signatories` (list of `name`, `role`, `date`).
- **Sections:** for `statement-of-work`: request and background, scope, architecture vision
  reference, roles and responsibilities, approach, plan and deliverables, acceptance criteria,
  risks, approvals. For `contract`: parties, scope, architecture and principles to comply with,
  deliverables, conformance requirements, measures, governance and dispensations, change
  process, sign-off. Use two `sections:` variants selected by `kind` only if the profile
  supports it without core changes; otherwise list the union with the kind-specific sections
  optional, and check the required ones in the type's check function.
- **Generated:** `<!-- contract-signatures -->`, a sign-off table from `signatories`.
- **Checks:** `contract_signed_without_signatures` (error, status `signed` but a signatory
  without date), `contract_missing_section` (error, a section required by `kind` is absent),
  `contract_acceptance_empty` (warning).

### `app-portfolio`: application portfolio assessment (unit K4)

- **Standard:** Gartner TIME model (Tolerate, Invest, Migrate, Eliminate) on business value
  and technical fit, recorded as the TOGAF Application Portfolio Catalog.
- **Fields:** `organisation`, `version`, `status`, `owner`, `date`, `currency` (ISO 4217),
  `data.applications`.
- **Data:** applications CSV or YAML: `id`, `name`, `owner`, `capability` (optional,
  capability-map id), `business_value` and `technical_fit` (1 to 5), `annual_cost`, `users`,
  `time` (optional explicit decision).
- **Rule:** TIME from the scores when not given: value ≥ 3 and fit ≥ 3 Invest; value ≥ 3 and
  fit < 3 Migrate; value < 3 and fit ≥ 3 Tolerate; otherwise Eliminate. Document it.
- **Sections:** purpose and scope, method, catalog, TIME assessment, cost by quadrant,
  recommendations, roadmap link.
- **Generated:** `<!-- portfolio-catalog -->`, `<!-- portfolio-time -->` (a 2 × 2 table with
  the applications in each quadrant), `<!-- portfolio-cost -->` (count and annual cost per
  quadrant, with total).
- **Checks:** `portfolio_score_range` (error), `portfolio_duplicate_id` (error),
  `portfolio_time_disagrees` (warning, explicit `time` differs from the scores' quadrant).

### `data-architecture`: data architecture (unit K4)

- **Standard:** DAMA-DMBOK, 2nd Edition (revised 2024): data governance, architecture,
  modelling, quality, metadata, master and reference data, security, and lifecycle.
- **Fields:** `organisation` or `system`, `version`, `status`, `owner`, `data.entities`.
- **Data:** entities CSV or YAML: `entity`, `domain`, `owner`, `steward`, `classification`
  (`public | internal | confidential | restricted`), `system_of_record`, `retention`,
  `quality_dimensions`.
- **Sections:** scope, data domains and ownership, conceptual model, data flows and lineage (a
  `dataflow` diagram), master and reference data, data quality, metadata, security and
  classification, retention and lifecycle, integration and interoperability.
- **Generated:** `<!-- data-catalog -->` and `<!-- data-ownership -->` (entities per domain
  with owner and steward).
- **Checks:** `data_entity_without_owner` (error), `data_unknown_classification` (error),
  `data_restricted_without_retention` (warning).

## Work units

| Unit | Agent | Types | Worktree / branch |
| --- | --- | --- | --- |
| K1 | opencode | `lld`, `readiness` | `platform-k1-solution` |
| K2 | opencode | `migration-plan`, `bcdr` | `platform-k2-transition` |
| K3 | agy | `arch-vision`, `arch-contract` | `platform-k3-govern` |
| K4 | opencode | `app-portfolio`, `data-architecture` | `platform-k4-portfolio` |

## Tests (each unit)

For each type: discovery and fields; cover fields; the scaffold validates in en and es; every
check code, both firing and not firing; each preprocessor's output, including en and es number
formatting; the example builds to DOCX and PDF with no errors and no warnings from
`docforge diagram --check`. The full suite stays green: `uv run --extra dev pytest -q`, run
without piping it to `tail`, and report its exit code.

## Report (each unit)

Write `report-platform-<unit>.md` in the worktree root (not committed):
- the files;
- the standard each type follows and where the docs cite it;
- any core gap found;
- preview PNG paths: each type's first page, and a page showing each generated table or
  diagram;
- the final pytest line and its exit code.

Do not commit or push.
