# Migration Plan (`migration-plan`)

The `migration-plan` document type plans how a set of workloads leaves a baseline
platform for a target one. It records one strategy per workload, groups the work
into waves and generates the inventory, the wave schedule and the strategy
summary from one data file.

## Standards

The type follows two published sources:

- **The AWS 7 Rs** migration strategies, from the AWS Prescriptive Guidance on
  [migration strategies](https://docs.aws.amazon.com/prescriptive-guidance/latest/large-migration-guide/migration-strategies.html):
  retire, retain, rehost, relocate, repurchase, replatform and refactor. They are
  used unchanged and in the order AWS presents them.
- **TOGAF Standard, 10th Edition**, ADM **phase F, Migration Planning**, from
  [The Open Group Architecture Framework](https://www.opengroup.org/togaf). Phase F
  ends with the Implementation and Migration Plan, the transition architectures
  and the architecture roadmap; the plan sequences the work packages into waves.

The document uses the standards' vocabulary (workload, strategy, wave) and adds
no scoring model of its own. The wave number is the only ordering attribute; the
plan does not invent a priority score.

Cutover, rollback, validation and decommissioning are DocForge's sections for
executing the plan; phase F does not prescribe them. The sections that hold phase
F's outputs (strategy, waves, dependencies) are required, and so are the
execution sections that make the plan usable.

Neither standard fixes a mandatory sequence for the sections, so the profile
declares a recommended order with `section_order: loose`.

## Frontmatter

```yaml
---
title: "Migration Plan: Fulfilment Platform"
doc_type: "migration-plan"
program: "Order Platform Cloud Migration"   # required
version: "1.0.0"
status: "Review"
owner: "Enterprise Architecture Office"
start: "2026-01-12"                          # YYYY-MM-DD, optional
end: "2026-12-18"                            # YYYY-MM-DD, optional
language: "en"
date: "2026-11-22"
data:
  workloads: "data/workloads.csv"            # the inventory
---
```

`start` and `end` are ISO dates, quoted or unquoted in YAML, and `end` before
`start` is a frontmatter error, not a check. Dates are normalised to
`YYYY-MM-DD`. `program` is required: a migration plan without a named programme
has no subject.

## Data file

### Workloads

`data.workloads` is a CSV, YAML or JSON list of rows:

| Column | Meaning |
| :--- | :--- |
| `id` | Unique identifier, for example `WL-04` |
| `name` | Short name of the workload |
| `strategy` | One of the AWS 7 Rs |
| `wave` | Positive integer, the wave the workload moves in |
| `depends_on` | One id, or several separated by commas or semicolons |
| `complexity` | `high`, `medium` or `low` |
| `owner` | The accountable team |
| `target` | Where the workload lands |

The strategy is matched without regard to case. The usual ways of writing the
same strategy are accepted (`re-host`, `re-platform`, `re-architect`,
`rehosting`, ...) and normalised to the canonical word, so a hyphen is not a
defect. Anything else is `migration_unknown_strategy`.

Ids are unique without regard to case, and `depends_on` resolves the same way, so
`wl-04` finds `WL-04`. `wave` must be a whole number; a YAML `2.0` is accepted and
`2.5` is `migration_data`.

The plan does not add a status column: a workload that has moved is told by the
wave and the acceptance record, not by a second state machine.

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Context and Scope | yes | Why the migration happens, what the programme covers and what it leaves out. |
| 2 | Baseline | yes | Starting inventory, current costs and constraints. |
| 3 | Target | yes | Target platform, standards and acceptance criteria. |
| 4 | Strategy by Workload | yes | One of the AWS 7 Rs per workload; the tables are generated from data.workloads. |
| 5 | Waves and Schedule | yes | Wave grouping, dates and the entry and exit criteria of each wave. |
| 6 | Dependencies | no | Dependencies between workloads, teams and suppliers. |
| 7 | Cutover | yes | Cutover sequence, window, checks and the trigger to roll back. |
| 8 | Rollback | yes | How each wave is reversed and how long it takes. |
| 9 | Validation and Acceptance | no | Tests, acceptance criteria and who signs off. |
| 10 | Decommissioning | no | What is switched off, when and with what evidence. |
| 11 | Risks | no | Programme risks, impact and mitigation. |
| 12 | Communication | no | Who is informed, when and through which channel. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

The profile declares the sections in order and checks the required ones:

The markers are replaced, before rendering and validation, with:

Counts and shares use the data-binding helpers (`number`, `percent`), so Spanish
prints `16,7%` where English prints `16.7%`. The inventory order does not depend
on the order of the rows in the file.

The tables carry caption ids (`tbl-migration-inventory`, `tbl-migration-strategies`,
`tbl-migration-waves`) and appear in the list of tables. The profile uses the
long-document settings from the core: cover, document control, TOC, numbered
captions and section numbering.

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `migration_unknown_strategy` | error | `strategy` is not one of the 7 Rs |
| `migration_unknown_dependency` | error | `depends_on` names an id that no workload declares |
| `migration_dependency_order` | error | A workload depends on one in a later wave |
| `migration_dependency_cycle` | error | A workload depends on itself, or the dependencies form a cycle |
| `migration_rollback_empty` | warning | The rollback section has no visible text |
| `migration_data` | error | A row is malformed: no id, a repeated id, a wave that is not a positive integer, or not a list of rows |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type migration-plan   # scaffold workspace/migration-plan/<slug>/
uv run docforge build workspace/migration-plan/<slug>/       # Word and PDF
uv run docforge validate workspace/migration-plan/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/migration-plan/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/migration-plan/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
