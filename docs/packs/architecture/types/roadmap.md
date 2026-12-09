# Architecture Roadmap and Transition Plan (`roadmap`)

The `roadmap` document type plans the move from a baseline architecture to a
target one. It records the transition plateaus and the work packages between
them, and generates the plan and a quarter-by-quarter timeline from one data
file.

## Standards

The type follows **TOGAF ADM phases E and F**, from
[The Open Group Architecture Framework](https://www.opengroup.org/togaf):

- **Phase E, Opportunities and Solutions**, groups the work into work packages
  that deliver the target architecture.
- **Phase F, Migration Planning**, sequences those packages, assigns owners and
  dates, and records the transition architectures.

The plateaus follow the **ArchiMate** notion of a plateau: a stable state of the
architecture that the organisation can stop at and still operate. The document
uses the standard's vocabulary (baseline, target, transition architecture,
plateau, work package) and does not add a maturity score or a RAG status of its
own.

## Frontmatter

```yaml
---
title: "Architecture Roadmap: Fulfilment Platform"
doc_type: "roadmap"
baseline: "Monolith in the Leeds data centre"   # short name (required)
target: "Composable commerce platform"           # short name (required)
horizon: "2026-Q1 to 2027-Q4"                    # required
language: "en"
date: "2026-11-22"
data:
  work_packages: "data/work_packages.csv"        # the plan
---
```

`horizon` reads `YYYY-Qn to YYYY-Qn` and is normalised to that form; a reversed
or malformed horizon is a frontmatter error.

## Data file

### Work packages

`data.work_packages` is a CSV, YAML or JSON list of rows:

| Column | Meaning |
| :--- | :--- |
| `id` | Unique identifier, for example `WP-04` |
| `name` | Short name of the package |
| `plateau` | The transition plateau it belongs to |
| `start`, `end` | Quarters as `YYYY-Qn`, both included |
| `depends_on` | One id, or several separated by commas or semicolons |
| `owner` | The accountable team |

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Context and Drivers | yes | Business goals and drivers that require the change. |
| 2 | Baseline Architecture | yes | Current state: systems, capabilities and limitations. |
| 3 | Target Architecture | yes | Target state and the capabilities it enables. |
| 4 | Gap Analysis | yes | Gaps between the baseline and the target. |
| 5 | Transition Plateaus | no | Stable intermediate states along the migration. |
| 6 | Work Packages | yes | Work packages, dependencies and the quarterly timeline. |
| 7 | Dependencies and Risks | no | External dependencies and risks of the plan. |
| 8 | Governance | no | Decision, tracking and exit criteria for each plateau. |
| 9 | References | no | Related documents, standards and decisions. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

The profile declares the sections in order and checks the required ones:

`<!-- roadmap-plan -->` is replaced, before rendering and validation, with two
tables:

Quarter labels use a no-break space instead of the dash inside table cells
(`2026 Q1`), so a date never wraps between the year and the quarter. Data files
keep the standard `YYYY-Qn` form.

The tables carry caption ids (`tbl-roadmap-packages`, `tbl-roadmap-timeline`)
and appear in the list of tables. The profile uses the long-document settings
from the core: cover, document control, TOC, numbered captions and section
numbering.

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `roadmap_dependency_unknown` | error | `depends_on` names an id that no package declares |
| `roadmap_dependency_cycle` | error | The dependencies form a cycle |
| `roadmap_dependency_order` | error | A package starts before one of its dependencies ends |
| `roadmap_outside_horizon` | warning | A package falls outside `horizon` |
| `roadmap_duplicate_id` | error | Two packages share an id, so dependencies are ambiguous |
| `roadmap_data` | error | A row is malformed: a bad quarter, an end before its start, or not a list of rows |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type roadmap   # scaffold workspace/roadmap/<slug>/
uv run docforge build workspace/roadmap/<slug>/       # Word and PDF
uv run docforge validate workspace/roadmap/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/roadmap/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/roadmap/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
