# Platform L: three more architecture document types

Wave 6. The `architecture` pack has nineteen types. This wave adds three that close gaps in
the lifecycle: a living register of risks and technical debt for an initiative, a blameless
incident postmortem, and a reference architecture built from reusable building blocks.

Each type follows a published standard. Use the standard's vocabulary and structure, cite it
in the type's docs with its edition, and do not invent fields the standard does not have
without saying why in the docs. Where DocForge makes a choice the standard does not (a scale,
a threshold), say so in the docs: "DocForge's choice", never "per the standard".

## Read first

- `docs/specs/platform-k-architecture-types.md`: the previous wave. **Its "Rules for every
  type", "Tests" and "Report" sections apply here unchanged**; read them before starting.
- `docs/packs.md`, `docs/packs/architecture.md` (including "Types by Role"), and finished
  types as models:
  - `src/docforge/packs/architecture/threat_model.py`: likelihood × impact matrix;
  - `readiness.py`: checklist data file with status, owner and due date;
  - `bcdr.py`: durations and dates;
  - `app_portfolio.py`: catalog tables split so they fit the page width;
  - `lld.py`: diagrams required in a section.
- `src/docforge/packs/architecture/cover.py` and `tests/test_architecture_covers.py`.

## Lessons from Platform K reviews (avoid these)

- Section matching must accept plain headings (`# Risk Register`) and `{#sec-…}` ids, and match
  whole titles, not substrings. Headings inside fenced code or diagram blocks are not headings.
- Unquoted YAML dates arrive as `date` objects; accept both those and strings.
- Ids are compared case-insensitively; a row missing a required key is an error, never
  dropped silently.
- Accept decimal commas in numbers (`2,5`) as the other types do.
- Spanish documents translate cover values (status, severity) and table headers.
- Tables must fit the page width in PDF and Word: split wide tables or make a column optional.
- The example's prose must agree with its data (counts, names, totals).
- Do not overclaim the standard: cite the edition and only what it actually says.

## The types

### `risk-register`: risk, assumption, issue, dependency and technical debt register (unit L1)

- **Standard:** ISO 31000:2018, Risk management: guidelines. Use its process vocabulary
  (identification, analysis, evaluation, treatment, monitoring and review) and its treatment
  options (clause 6.5.2). The RAID grouping (risks, assumptions, issues, dependencies) is a
  common project-management practice, not part of ISO 31000: say so. Technical debt items use
  the same likelihood × impact scoring; the docs explain that this is DocForge's choice.
- **Fields:** `initiative`, `version`, `status` (`draft | active | closed`), `owner`,
  `review_date`, `data.items`, optional `scale` (default 5: likelihood and impact from 1 to 5).
- **Data:** items CSV or YAML: `id`, `kind` (`risk | assumption | issue | dependency | debt`),
  `title`, `description`, `likelihood` and `impact` (1 to `scale`; required for `risk` and
  `debt`, optional otherwise), `treatment` (`avoid | reduce | share | retain | pursue`; map
  each to the ISO 31000 options in the docs), `owner`, `due` (date), `status`
  (`open | in-progress | closed`), `related` (optional ids: ADRs as `ADR-0001`, other items).
- **Rating:** score = likelihood × impact. Bands, DocForge's choice, documented: high ≥ 15,
  medium 6 to 14, low ≤ 5 on the default scale; scale the thresholds for other scales and
  document how.
- **Sections:** context and scope, risk criteria (scale, bands, appetite), register summary,
  risks, assumptions, issues, dependencies, technical debt, treatment plan, monitoring and
  review. Sections for kinds with no items may be omitted.
- **Generated:**
  - `<!-- risk-matrix -->`: the likelihood × impact heat table with item ids per cell;
  - `<!-- risk-register -->`: risks and debt sorted by score descending, then id;
  - `<!-- raid-log -->`: assumptions, issues and dependencies by kind;
  - `<!-- risk-summary -->`: count per kind and per band, open versus closed.
- **Checks:**
  - errors: `risk_score_range`, `risk_unknown_kind`, `risk_duplicate_id`,
    `risk_unknown_reference` (a `related` id that is neither an item nor a known ADR; reuse
    `get_known_adr_ids`);
  - warnings: `risk_high_without_treatment` (high band, open, no treatment or owner),
    `risk_overdue` (open item whose `due` is before `review_date`), and
    `risk_retained_high` (high band retained; the docs say retaining needs an explicit
    acceptance by the owner).

### `postmortem`: blameless incident postmortem (unit L2)

- **Standard:** Google, *Site Reliability Engineering* (O'Reilly, 2016), chapter 15
  "Postmortem Culture: Learning from Failure" and appendix D "Example Postmortem", with *The
  Site Reliability Workbook* (2018) on postmortem practice. Verify the chapter titles before
  citing them and cite only what the text says.
- **Fields:** `incident_id`, `title`, `service`, `severity` (`sev1 | sev2 | sev3 | sev4`; the
  docs say these levels are DocForge's choice), `status` (`draft | in-review | final`),
  `authors`, `date`, `started`, `detected`, `mitigated`, `resolved` (ISO 8601 date-times with
  offset), `data.timeline`, `data.actions`.
- **Data:**
  - timeline CSV or YAML: `time` (ISO 8601), `event`, `source` (optional, a log, alert or
    chat);
  - actions CSV or YAML: `id`, `action`, `type` (`mitigate | prevent | detect | process`),
    `priority` (`p0 | p1 | p2`), `owner`, `due`, `status` (`open | done`), `ticket`
    (optional).
- **Generated:**
  - `<!-- postmortem-metrics -->`: time to detect (started → detected), time to mitigate
    (detected → mitigated), time to resolve (mitigated → resolved), total duration
    (started → resolved) and impact duration (started → mitigated), localised in en and
    es;
  - `<!-- postmortem-timeline -->`: the timeline in time order with offsets from `started`;
  - `<!-- postmortem-actions -->`: actions by priority, then id.
- **Sections (appendix D order):** summary, impact, root causes, trigger, resolution,
  detection, action items, lessons learned (what went well, what went wrong, where we got
  lucky), timeline, supporting information.
- **Checks:**
  - errors: `postmortem_time_order` (started ≤ detected ≤ mitigated ≤ resolved),
    `postmortem_final_with_open_p0` (status `final` while a p0 action is open),
    `postmortem_duplicate_action`;
  - warnings: `postmortem_timeline_unsorted` (the source data is out of order; the generated
    table is still sorted), `postmortem_action_without_owner` (no owner or due date),
    `postmortem_no_prevent_action` (no action of type `prevent`), `postmortem_lessons_empty`.
- Blameless writing is a docs topic, not a check: the docs and scaffold hints say to name
  roles and systems, not to blame people. Do not try to detect blame in text.

### `reference-arch`: reference architecture (unit L3)

- **Standard:** TOGAF Standard, 10th Edition: architecture building blocks (ABBs) and solution
  building blocks (SBBs), and their place in the Architecture Continuum. Diagrams use C4.
- **Fields:** `name`, `domain` (`business | data | application | technology`, or a list),
  `version`, `status` (`draft | approved | deprecated`), `owner`, `review_date`,
  `data.building_blocks`.
- **Data:** building blocks CSV or YAML: `id`, `name`, `kind` (`abb | sbb`), `domain`,
  `realises` (for an SBB: the ABB ids it realises), `description`, `standard` (optional: a
  product, protocol or specification), `lifecycle` (`emerging | current | containment |
  retired`; say in the docs that this lifecycle is DocForge's choice), `owner`.
- **Sections:** purpose and scope, problem and context (when to use, when not to use),
  principles applied (may reference `principles` documents), architecture overview (a
  `c4-container` or `c4-component` diagram), architecture building blocks, solution building
  blocks, key decisions (ADR references), quality attributes, variations and options,
  constraints, conformance (how a solution shows it follows this reference), governance.
- **Generated:**
  - `<!-- reference-abbs -->`: ABBs by domain;
  - `<!-- reference-sbbs -->`: SBBs with the ABBs they realise, standard and lifecycle;
  - `<!-- reference-coverage -->`: each ABB with its SBBs, flagging ABBs with none.
- **Checks:**
  - errors: `reference_unknown_abb` (an SBB realises an id that is not an ABB),
    `reference_duplicate_id`, `reference_overview_missing` (no C4 diagram in the overview),
    `adr_reference_unknown`;
  - warnings: `reference_abb_unrealised` (an ABB with no current SBB),
    `reference_retired_in_use` (a retired SBB is the only one realising an ABB).

## Work units

| Unit | Agent | Type | Worktree / branch |
| --- | --- | --- | --- |
| L1 | opencode | `risk-register` | `platform-l1-risk` |
| L2 | opencode | `postmortem` | `platform-l2-postmortem` |
| L3 | agy | `reference-arch` | `platform-l3-reference` |

Each unit also adds its type to the "Types by Role" table and lifecycle in
`docs/packs/architecture.md` (one row, one line), to the list of types in README, AGENTS,
CLAUDE and `docs/packs.md`, and to `TYPES` in `tests/test_word_pdf_sizes.py`. Shared files
get one-line additions only, so the units merge cleanly.

Roles: `risk-register` belongs to the solution architect, shared with the architecture board;
`postmortem` to infrastructure, cloud or SRE; `reference-arch` to the enterprise architect,
shared with solution architects. Lifecycle: `risk-register` runs through every phase;
`reference-arch` is used in define; `postmortem` follows validate, in operate.
