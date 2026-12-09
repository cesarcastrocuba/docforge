# Quality Attribute Scenarios (`quality-scenarios`)

A quality attribute scenarios document turns "fast", "available" and "secure" into
requirements a test can check. Each scenario has the six parts of a **quality
attribute scenario**, hangs from an **ISO/IEC 25010:2023** characteristic in an
**ATAM utility tree** with its (importance, difficulty) rating, and can name the
**fitness function** that keeps it true as the system evolves. The scenarios live
in one data file; the utility tree, the scenario tables and the fitness functions
are generated from it.

The profile is long-document aware: cover page, document control, table of
contents, a list of tables, numbered sections and numbered captions come from the
long-document settings in `profiles/quality-scenarios.yaml`.

## Standards

- Len Bass, Paul Clements and Rick Kazman, *Software Architecture in Practice*,
  4th edition (2021), chapter 3: source, stimulus, artifact, environment, response
  and response measure.
- SEI ATAM (Kazman, Klein and Clements, CMU/SEI-2000-TR-004): the utility tree and
  its (importance, difficulty) rating of high, medium or low; elicited in a Quality
  Attribute Workshop (Barbacci et al., CMU/SEI-2003-TR-016).
- [ISO/IEC 25010:2023](https://www.iso.org/standard/78176.html): the nine product
  quality characteristics at the root of the tree.
- Neal Ford, Rebecca Parsons, Patrick Kua and Pramod Sadalage, *Building
  Evolutionary Architectures*, 2nd edition (2022), chapter 2: fitness functions.

Attribute names from ISO/IEC 25010:2011 and common synonyms are mapped to the 2023
model: usability becomes interaction capability, portability and scalability
become flexibility, availability becomes reliability, and modifiability and
testability become maintainability. Ordering the tree by rating, (H,H) first, is
DocForge's choice; ATAM asks only that high-priority scenarios are analysed first.

## Frontmatter

```yaml
---
title: "Quality Scenarios: Larkspur Outfitters Checkout"
doc_type: "quality-scenarios"
system: "Larkspur Outfitters checkout"
version: "1.0.0"
status: "Reviewed"
owner: "Software Architecture Team"
language: "en"
date: "2026-12-08"
data:
  scenarios: "data/scenarios.csv"
---
```

| Field | Meaning |
| --- | --- |
| `system` | System whose quality requirements the scenarios state (required) |
| `version`, `status`, `owner` | Version, state and accountable architect |
| `data.scenarios` | CSV, YAML or spreadsheet with the columns below |

| Column | Meaning |
| --- | --- |
| `id` | Scenario id, such as `QS-01` |
| `attribute` | ISO/IEC 25010:2023 characteristic |
| `refinement` | The branch of the utility tree under the attribute |
| `source`, `stimulus`, `artifact`, `environment`, `response`, `measure` | The six parts |
| `importance`, `difficulty` | `H`, `M` or `L` (also `high`, `medium`, `low`, `alta`, `media`, `baja`) |
| `fitness` | The check that keeps the scenario true (optional) |
| `automated` | `yes` or `no`: whether the fitness function runs without a person |

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Business Drivers | yes | The goals and constraints that make some qualities matter more than others. |
| 2 | Utility Tree | yes | ISO/IEC 25010:2023 characteristics, their refinements and the rated scenarios; generated from data.scenarios. |
| 3 | Quality Attribute Scenarios | yes | The six parts of every scenario: source, stimulus, artifact, environment, response and response measure. |
| 4 | Fitness Functions | no | The automated checks that keep each scenario true and where they run. |
| 5 | Trade-offs and Sensitivity Points | no | Where improving one quality costs another, as ATAM records them. |
| 6 | Review and Ownership | no | Who owns each scenario and when the tree is reviewed. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `qas_data` | error | `data.scenarios` is missing or is not a list of rows |
| `qas_id_missing` | error | A scenario has no id |
| `qas_duplicate` | error | Two scenarios share an id |
| `qas_part_missing` | error | A scenario lacks one of its six parts |
| `qas_measure_unquantified` | warning | The response measure contains no number |
| `qas_attribute_missing` | error | A scenario names no quality attribute |
| `qas_attribute_unknown` | warning | The attribute is not an ISO/IEC 25010:2023 characteristic or a known synonym |
| `qas_refinement_missing` | warning | A scenario has no refinement |
| `qas_rating_missing` | error | Importance or difficulty is empty |
| `qas_rating_invalid` | error | Importance or difficulty is not H, M or L |
| `qas_high_untested` | warning | An (H,H) scenario has no fitness function |
| `qas_automated_invalid` | error | `automated` is not yes or no |
| `qas_automated_without_fitness` | error | A scenario is marked automated but names no fitness function |
| `qas_no_high_priority` | warning | No scenario is rated high importance |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type quality-scenarios   # scaffold workspace/quality-scenarios/<slug>/
uv run docforge build workspace/quality-scenarios/<slug>/       # Word and PDF
uv run docforge validate workspace/quality-scenarios/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/quality-scenarios/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/quality-scenarios/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
