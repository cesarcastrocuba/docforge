# Detection Specification (`detection-spec`)

A detection specification documents one detection the way an alerting and detection strategy
does: what it looks for, which ATT&CK techniques it covers, how it works, what it cannot see,
what looks the same but is benign, how it was proven, how urgent its alerts are and what the
analyst does first. A Sigma rule may sit in the draft as a `yaml` block, and the validation
cases live in a data file.

## Standards

- Palantir's [Alerting and Detection Strategy (ADS) framework](https://github.com/palantir/alerting-detection-strategy-framework):
  goal, categorization, strategy abstract, technical context, blind spots and assumptions,
  false positives, validation, priority and response.
- [MITRE ATT&CK](https://attack.mitre.org/) technique ids, such as `T1110.003`, in `attack`.
- The [Sigma rule specification](https://github.com/SigmaHQ/sigma-specification) for `status`
  and `level`, and for the rule block in the draft.

## Frontmatter

```yaml
---
title: "Detection Specification: Password Spraying Against Customer Accounts"
doc_type: "detection-spec"
detection_id: "DET-0042"
status: "test"              # experimental | test | stable | deprecated | unsupported
level: "high"               # informational | low | medium | high | critical
attack: ["T1110.003"]
data_sources: ["Identity provider sign-in logs"]
owner: "Detection Engineering"
data:
  cases: "data/cases.csv"
---
```

Required fields are `title` and `detection_id`.

## Data file

`data.cases` holds one row per validation case: `id`, `description`, `expected` (`alert` or
`no-alert`), `result` (`pass`, `fail` or `not-run`) and `date`.

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Goal | yes | The behaviour the detection looks for, in one or two sentences. |
| 2 | Categorization | yes | The ATT&CK tactics and techniques it covers. |
| 3 | Strategy Abstract | yes | How it works: data, logic and thresholds, in plain words. |
| 4 | Technical Context | yes | What a responder needs to understand the alert, the rule itself included. |
| 5 | Blind Spots and Assumptions | yes | What the detection cannot see and what it assumes. |
| 6 | False Positives | yes | The benign activity that looks the same, and how to tell it apart. |
| 7 | Validation | yes | How the detection is proven, generated from data.cases. |
| 8 | Priority | yes | The alert's priority and why. |
| 9 | Response | yes | What the analyst does first, and the playbook it hands over to. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

## Generated content

`<!-- detection-summary -->` becomes a table of the detection's facts from the frontmatter and
`<!-- validation-cases -->` the table of cases.

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `detection_attack_missing` | warning | `attack` names no ATT&CK technique |
| `detection_attack_invalid` | error | An `attack` entry is not an ATT&CK technique id such as T1110.004 |
| `detection_sigma_invalid` | error | The `sigma` block is not a valid Sigma rule (missing `title`, `logsource` or `detection.condition`) |
| `detection_case_id_missing` | error | A validation case has no `id` |
| `detection_case_duplicate` | error | Two validation cases share an `id` |
| `detection_data` | error | The cases data file cannot be read |
| `detection_expected_invalid` | error | A case's `expected` is not `alert` or `no-alert` |
| `detection_result_invalid` | error | A case's `result` is not `pass`, `fail` or `not-run` |
| `detection_case_failed` | warning | A validation case fails |
| `detection_stable_unproven` | warning | The detection is `stable` but a case has not passed |
| `detection_true_positive_missing` | warning | No case expects an alert |
| `detection_benign_missing` | warning | No case expects silence |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type detection-spec   # scaffold workspace/detection-spec/<slug>/
uv run docforge build workspace/detection-spec/<slug>/       # Word and PDF
uv run docforge validate workspace/detection-spec/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/detection-spec/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/detection-spec/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
