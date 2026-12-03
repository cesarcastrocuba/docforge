# Platform J: nine more architecture document types

Wave 4. Copy to `docs/specs/platform-j-architecture-types.md`.

The `architecture` pack (`src/docforge/packs/architecture/`) has `adr` and `sad`. This wave adds
nine types that cover the life of an architecture decision before and after the ADR:
propose, evaluate, cost, specify, secure, review, plan, govern and map.

Each type follows a published standard. Use the standard's vocabulary and structure, cite it
in the type's docs, and do not invent fields the standard does not have without saying why.

## Read first

- `docs/packs.md`: pack anatomy, including the new `preprocess.py` hook (PR #50).
- `docs/packs/architecture.md` and the existing `adr`/`sad` code: `fields.py`, `checks.py`,
  `preprocess.py`, `profiles/`, `scaffolds/`, `templates/`.
- `docs/long-documents.md`: cover, document control, TOC, lists, captions, cross-references,
  glossary, annexes, `sections:` with `sections_check`.
- The README sections "Data-bound documents" (`data:` frontmatter, Jinja expressions only, no
  `{% %}` statements) and "Sources and citations".
- The diagrams section of the README, and `src/docforge/diagrams/` for diagram types.

## Rules for every type (all units)

1. **No core edits**, except unit J4, which may add one diagram type. If you need a core edit,
   stop and explain it in the report.
2. **File isolation**, so five units can work in parallel and merge cleanly:
   - code for type `<t>` in `src/docforge/packs/architecture/<t_snake>.py`: its pydantic
     fields model, its check function, its preprocessors and helpers;
   - a profile in `profiles/<t>.yaml`, a scaffold in `scaffolds/<t>.md`, templates in
     `templates/<t>/` (start from `sad/modern.html` or `adr/modern.html`);
   - shared files get **one-line additions only**: the `doc_types` list in `pack.yaml`, the
     `FIELDS` dict in `fields.py`, a branch in the `check` dispatcher in `checks.py`, and the
     `PREPROCESSORS` list in `preprocess.py`;
   - docs in `docs/packs/architecture-<t>.md`, plus one bullet linking it in the doc-type list
     at the top of `docs/packs/architecture.md`;
   - tests in `tests/test_architecture_<t_snake>.py`;
   - a fictitious example in `examples/architecture/<t>/`.
3. **Profiles:** es and en section titles and hints, `sections_check: true`, and long-document
   settings from H rather than custom code (cover, document control, TOC, numbered captions).
4. **Generated content:** tables computed from data (scores, totals, indexes) are produced by
   a preprocessor that replaces a marker such as `<!-- tco-summary -->` with a Markdown table.
   It must be deterministic. Numbers are formatted with the data-binding helpers in
   `docforge/data.py` (`number`, `money`, `percent`) so es and en format correctly.
5. **Checks:** check codes are prefixed with the type (`tco_total_mismatch`). Errors block
   publishing, so use them only for real defects. Everything else is a warning.
6. **Scaffold:** `docforge new <slug> --type <t>` writes a skeleton that validates with no
   errors (empty-section warnings are fine), in es and en.
7. **Fictitious data only** in examples and tests: invented companies, people and numbers.
8. **Byte-identical:** existing doc types must render exactly as before
   (`tests/test_packs.py::test_rebuilding_a_fixture_matches_the_baseline` must stay green).

## The types

### `rfc`: design proposal (unit J1)

- **Standard:** the engineering RFC / design-doc practice (IETF RFC structure, Python PEP 1
  lifecycle), with RFC 2119 / RFC 8174 requirement keywords.
- **Fields:** `rfc_id` (int, next free number like ADR ids, folder `workspace/rfc/NNNN-<slug>/`),
  `status` (`draft | review | accepted | rejected | withdrawn | superseded`), `authors`,
  `reviewers`, `created`, `review_until` (date), `resulting_adr` (ADR id), `supersedes`.
- **Sections:** summary (required), motivation (required), proposal / detailed design
  (required), alternatives considered (required), drawbacks and risks, migration and rollout,
  security and privacy, open questions, decision record, references.
- **Checks:**
  - `rfc_accepted_without_adr` (error): `status: accepted` without `resulting_adr`;
  - `rfc_adr_unknown` (error): `resulting_adr` is not an existing ADR (reuse
    `get_known_adr_ids`);
  - `rfc_review_closed` (warning): `status: review` and `review_until` is in the past;
  - `rfc_keywords_lowercase` (warning): "must", "should", "may" used in lowercase in the
    detailed design, where RFC 8174 says only uppercase keywords carry requirement meaning.
    Only a warning; list the lines.

### `tech-eval`: technology evaluation (unit J1)

- **Standard:** weighted-sum multi-criteria decision analysis (weighted decision matrix), with
  criteria grouped by the ISO/IEC 25010:2023 product quality characteristics plus cost and
  vendor/community criteria.
- **Fields:** `question` (what is being decided), `options` (list of option names), `scale`
  (default `1-5`), `recommendation` (an option name), `data.scores` pointing to a CSV/YAML
  matrix of `criterion, group, weight, <one column per option>`.
- **Sections:** context and question (required), options (required), criteria and weights
  (required), scoring matrix (required, marker `<!-- tech-eval-matrix -->`), sensitivity
  analysis, recommendation (required), risks, references.
- **Generated:** the matrix table with each option's weighted total and rank; the winning
  total in bold.
- **Checks:**
  - `tech_eval_weights_total` (error): weights do not sum to 100 (or to 1.0);
  - `tech_eval_score_missing` (error): an option has no score for a criterion;
  - `tech_eval_score_range` (error): a score is outside the declared scale;
  - `tech_eval_unknown_option` (error): `recommendation` is not in `options`;
  - `tech_eval_not_top` (warning): the recommendation is not the highest total and the
    recommendation section does not explain why (contains no mention of the top option).
- **Optional link:** `related_adr` (ADR id) checked like `rfc_adr_unknown`.

### `tco`: total cost of ownership and business case (unit J2)

- **Standard:** TCO cost categories (capex vs opex, direct vs indirect) as in the FinOps
  Foundation framework, standard NPV and ROI formulas, ISO 4217 currency codes.
- **Fields:** `currency` (ISO 4217, required), `horizon_years` (1-10, required),
  `discount_rate` (percent, optional), `scenarios` (names, e.g. `baseline`, `target`),
  `data.costs` pointing to a CSV of `scenario, category, item, year, amount, kind`
  (`kind`: `capex | opex`), optional `data.benefits` with `scenario, item, year, amount`.
- **Sections:** executive summary (required), scope and assumptions (required), cost model
  (required), scenarios compared (required, marker `<!-- tco-summary -->`), benefits and
  ROI, sensitivity and risks, recommendation (required), annexes.
- **Generated:** per scenario and year: capex, opex, total; cumulative totals; with
  `discount_rate`, NPV; with benefits, ROI and payback year. Money formatted with `money`.
- **Checks:**
  - `tco_currency_invalid` (error): not a three-letter ISO 4217 code;
  - `tco_year_out_of_horizon` (error): a row's year is outside `1..horizon_years`;
  - `tco_unknown_scenario` (error): a row's scenario is not declared;
  - `tco_assumptions_missing` (warning): the assumptions section is empty.

### `roadmap`: architecture roadmap and transition plan (unit J2)

- **Standard:** TOGAF ADM phases E and F (opportunities and solutions, migration planning):
  baseline, target and transition architectures, work packages, and ArchiMate plateaus.
- **Fields:** `baseline` and `target` (short names), `horizon` (`YYYY-Qn` to `YYYY-Qn`),
  `data.work_packages`: `id, name, plateau, start, end, depends_on, owner` (quarters as
  `YYYY-Qn`).
- **Sections:** context and drivers (required), baseline architecture (required), target
  architecture (required), gap analysis (required), transition plateaus, work packages
  (required, marker `<!-- roadmap-plan -->`), dependencies and risks, governance, references.
- **Generated:** the work-package table sorted by start, and a quarter timeline table
  (one column per quarter, a filled cell per active quarter) that renders in DOCX and PDF.
- **Checks:**
  - `roadmap_dependency_unknown` (error): `depends_on` names a missing work package;
  - `roadmap_dependency_cycle` (error): dependencies form a cycle;
  - `roadmap_dependency_order` (error): a package starts before a dependency ends;
  - `roadmap_outside_horizon` (warning): a package falls outside `horizon`.

### `arch-review`: architecture review or assessment (unit J3)

- **Standard:** SEI ATAM (quality-attribute utility tree, scenarios, risks, sensitivity points,
  trade-offs) and ISO/IEC/IEEE 42010 for what was reviewed, with ISO/IEC 25010 as the
  quality vocabulary.
- **Fields:** `system`, `review_date`, `reviewers`, `scope`, `method` (`atam | lightweight |
  well-architected`), `data.findings`: `id, title, severity, quality_attribute, status,
  owner, due, recommendation` (`severity`: `critical | high | medium | low`; `status`:
  `open | accepted | mitigated | closed`).
- **Sections:** executive summary (required), scope and method (required), business drivers,
  quality attribute utility tree, scenarios analysed, findings (required, markers
  `<!-- review-findings -->` and `<!-- review-summary -->`), risks and non-risks, sensitivity
  points and trade-offs, recommendations (required), action plan, annexes.
- **Generated:** the findings table sorted by severity; a summary of count per severity and
  status.
- **Checks:**
  - `review_finding_incomplete` (error): a finding lacks severity or recommendation;
  - `review_finding_unowned` (warning): a critical or high finding has no owner or due date;
  - `review_severity_invalid` (error): severity or status outside the lists.

### `threat-model`: threat model (unit J3)

- **Standard:** STRIDE per element on a data-flow diagram (Microsoft SDL), following the
  OWASP Threat Modeling process (what are we working on, what can go wrong, what are we going
  to do about it, did we do a good job); risk rating with a likelihood × impact matrix (OWASP
  Risk Rating Methodology levels).
- **Fields:** `system`, `version`, `data.threats`: `id, element, stride, title, likelihood,
  impact, mitigation, status, residual` (`stride`: one of `S T R I D E`; levels `low | medium
  | high`).
- **Sections:** scope and assets (required), data-flow diagram (required: at least one
  `dataflow` diagram block), trust boundaries, threats (required, marker
  `<!-- threat-table -->`), mitigations, residual risk (required, marker
  `<!-- risk-matrix -->`), assumptions, validation.
- **Generated:** the threat table with computed risk level; a 3×3 likelihood × impact matrix
  with threat ids in each cell.
- **Checks:**
  - `threat_dfd_missing` (error): no dataflow diagram;
  - `threat_element_unknown` (error): a threat's `element` is not an element id of a dataflow
    diagram in the draft;
  - `threat_unmitigated` (warning): a high risk without mitigation;
  - `threat_stride_invalid` (error).

### `capability-map`: business capability map (unit J4)

- **Standard:** business capability modelling as in the BIZBOK Guide and TOGAF (capability
  levels L1 to L3), drawn with ArchiMate-style nesting, with a heat map of maturity (CMMI
  levels 1 to 5) or strategic importance.
- **Diagram (core, allowed for this unit only):** a new diagram type `capability-map` in
  `src/docforge/diagrams/`, following how `swimlane` and `dataflow` were added (model,
  validation, layout, SVG, DOCX and PPTX output, legend, theme tokens, tests, README section).
  Nested boxes: L1 columns or rows containing L2 boxes containing L3 boxes, automatic layout,
  each box coloured by a `heat` value with a legend. No manual coordinates needed.
- **Doc type fields:** `scope`, `heat` (`maturity | importance | investment`),
  `data.capabilities`: `id, name, level, parent, heat, owner, applications`.
- **Sections:** purpose and scope (required), capability map (required: one
  `capability-map` diagram, which may be generated from data by the preprocessor from marker
  `<!-- capability-map -->`), capability definitions (generated table), heat map analysis,
  application mapping, recommendations.
- **Checks:**
  - `capability_parent_unknown` (error);
  - `capability_level_invalid` (error): level not 1-3, or a child not one level below its
    parent;
  - `capability_heat_range` (error): heat outside 1-5.

### `interface-spec`: interface or integration specification (unit J5)

- **Standard:** an Interface Control Document as in ISO/IEC/IEEE 29148 (interface
  requirements), with contracts referenced in OpenAPI 3.1 (synchronous) or AsyncAPI 3.0
  (events), errors as RFC 9457 problem details, and Semantic Versioning 2.0.0.
- **Fields:** `interface_id`, `version` (semver, required), `provider`, `consumers`,
  `style` (`rest | event | grpc | file | other`), `contract` (path to an OpenAPI or AsyncAPI
  file inside the project, optional), `sla` (`availability`, `latency_p95_ms`,
  `throughput`).
- **Sections:** overview and parties (required), interaction diagram (a `sequence` diagram
  recommended), operations or messages (required, marker `<!-- interface-operations -->`
  generated from `contract` when given), data model, errors (required), security
  (required), non-functional requirements and SLA (required), versioning and deprecation,
  change log.
- **Generated:** from an OpenAPI file: a table of method, path, summary, success and error
  codes; from AsyncAPI: channel, operation, message. Parse with `yaml`/`json`; add no new
  dependency.
- **Checks:**
  - `interface_version_invalid` (error): not semver;
  - `interface_contract_missing` (error): `contract` path does not exist or is outside the
    project;
  - `interface_contract_invalid` (error): not OpenAPI 3.x or AsyncAPI 3.x;
  - `interface_sla_missing` (warning): no `sla`.

### `principles`: architecture principles and standards (unit J5)

- **Standard:** the TOGAF architecture principle template: name, statement, rationale,
  implications; principles grouped by domain (business, data, application, technology).
- **Fields:** `scope`, `owner`, `data.principles` (optional) with `id, name, domain,
  statement, rationale, implications, status`.
- **Sections:** purpose and scope (required), principles (required: one H2 per principle with
  the four H3 headings, or generated from data at marker `<!-- principles -->`), standards
  and guidelines, exceptions and waivers process, governance and review.
- **Checks:**
  - `principle_incomplete` (error): a principle lacks statement, rationale or implications;
  - `principle_duplicate` (error): two principles with the same id or name;
  - `principle_domain_invalid` (warning): domain outside the four TOGAF domains.

## Work units

| Unit | Agent | Types | Worktree / branch |
| --- | --- | --- | --- |
| J1 | agy | `rfc`, `tech-eval` | `platform-j1-decide` |
| J2 | opencode (p3) | `tco`, `roadmap` | `platform-j2-plan` |
| J3 | ocg | `arch-review`, `threat-model` | `platform-j3-assure` |
| J4 | codex | `capability-map` and its diagram type | `platform-j4-capability` |
| J5 | opencode (new) | `interface-spec`, `principles` | `platform-j5-specify` |

## Tests (each unit)

For each type: discovery and fields; the scaffold validates in es and en; every check code,
both firing and not firing; each preprocessor's output, including es and en number
formatting; the example builds to DOCX and PDF with no errors. The full suite stays green:
`uv run --extra dev pytest -q`.

## Report (each unit)

Write `report-platform-<unit>.md` in the worktree root (not committed):
- the files;
- the standard each type follows and where the docs cite it;
- any core gap found;
- preview PNG paths: each type's first page, and a page showing each generated table or
  diagram;
- the final pytest line.

Do not commit or push.
