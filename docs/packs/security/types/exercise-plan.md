# Exercise Plan (`exercise-plan`)

An exercise plan prepares one security exercise: why it is run, the objectives the evaluators
judge, the scenario, the participants and their roles, the Master Scenario Events List (MSEL) of
injects, how each objective is evaluated, the ground rules and the after-action review. The
objectives and the injects live in data files; their tables, and which injects test which
objective, are generated.

## Standards

- The [Homeland Security Exercise and Evaluation Program (HSEEP)](https://www.fema.gov/emergency-managers/national-preparedness/exercises/hseep),
  2020 revision: exercise types, objectives, the MSEL, exercise evaluation guides and the
  after-action report with its improvement plan.
- [NIST SP 800-84](https://csrc.nist.gov/pubs/sp/800/84/final), *Guide to Test, Training, and
  Exercise Programs for IT Plans and Capabilities*.

## Frontmatter

```yaml
---
title: "Exercise Plan: Misuse of the Customer Support Assistant"
doc_type: "exercise-plan"
exercise_type: "tabletop"   # seminar | workshop | tabletop | game | drill | functional | full-scale
scenario: "An attacker makes the support assistant issue refunds"
exercise_date: "2026-12-10"
data:
  objectives: "data/objectives.csv"
  injects: "data/injects.csv"
---
```

Required fields are `title`, `exercise_type` and `scenario`. HSEEP calls the first four types
discussion-based and the last three operations-based.

## Data files

`data.objectives` holds `id`, `objective`, `capability` and `criteria` (how it is judged met).
`data.injects` holds `id`, `time` (`HH:MM` or an offset such as `T+40m`), `inject`, `from`,
`to`, `expected_action` and `objectives` (the ids it tests).

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Overview | yes | Why the exercise is run, its type, date and scope. |
| 2 | Objectives and Capabilities | yes | Objectives that can be evaluated, generated from data.objectives. |
| 3 | Scenario | yes | The incident the exercise plays and what participants know at the start. |
| 4 | Participants and Roles | yes | Players, facilitators, controllers, evaluators and observers. |
| 5 | Schedule and Injects | yes | The Master Scenario Events List, generated from data.injects. |
| 6 | Evaluation | yes | How each objective is judged and who records it. |
| 7 | Logistics | no | Place, tools, communication channels and timing. |
| 8 | Safety and Ground Rules | yes | What must not be touched, the stop word and how real incidents are kept apart. |
| 9 | After-Action Review | yes | When the hot wash and the after-action report happen and who owns the improvement plan. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

## Generated content

`<!-- exercise-objectives -->`, `<!-- msel -->` and `<!-- objective-coverage -->` become the
objectives, the MSEL and the injects that test each objective.

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `exercise_objectives_missing` | warning | The plan declares no objectives in `data.objectives` |
| `exercise_objective_id_missing` | error | An objective has no `id` |
| `exercise_objective_duplicate` | error | Two objectives share an `id` |
| `exercise_data` | error | The objectives or injects data file cannot be read |
| `exercise_inject_id_missing` | error | An inject has no `id` |
| `exercise_inject_duplicate` | error | Two injects share an `id` |
| `exercise_inject_text_missing` | error | An inject has no text |
| `exercise_inject_untargeted` | warning | An inject tests no objective |
| `exercise_objective_unknown` | error | An inject names an objective that is not declared |
| `exercise_inject_order` | warning | An inject's time comes before the one above it |
| `exercise_objective_text_missing` | error | An objective has no text |
| `exercise_criteria_missing` | warning | An objective has no evaluation criterion |
| `exercise_objective_untested` | warning | No inject tests an objective |
| `exercise_msel_missing` | warning | An operations-based exercise has no injects (MSEL) |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type exercise-plan   # scaffold workspace/exercise-plan/<slug>/
uv run docforge build workspace/exercise-plan/<slug>/       # Word and PDF
uv run docforge validate workspace/exercise-plan/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/exercise-plan/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/exercise-plan/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
