# Incident Response Playbook (`ir-playbook`)

An incident response playbook says, for one kind of incident, who does what and in which order:
the trigger, how severity is set and escalated, the roles, the steps by phase, the decisions the
responders must take, how they communicate, what evidence they keep, and how the incident is
closed and reviewed. The steps live in one data file; the table by phase and the table by owner
are generated from it.

## Standards

- [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final), *Incident Response
  Recommendations and Considerations for Cybersecurity Risk Management* (2025), which places
  incident response inside the Respond and Recover functions of the NIST Cybersecurity
  Framework 2.0 and keeps improvement as its own activity.
- ISO/IEC 27035-2:2023, *Information security incident management, Part 2: Guidelines to plan
  and prepare for incident response*.

## Frontmatter

```yaml
---
title: "Incident Response Playbook: Customer Account Takeover"
doc_type: "ir-playbook"
playbook_id: "PB-03"
scenario: "Takeover of a customer account in the online store"
version: "1.1.0"
status: "Approved"
owner: "Incident Response"
review_date: "2027-05-31"
data:
  steps: "data/steps.csv"
---
```

Required fields are `title`, `scenario` and `version`.

## Data file

`data.steps` holds one row per step: `id`, `phase` (`detect`, `analyse`, `contain`,
`eradicate`, `recover`, `communicate` or `learn`), `action`, `owner`, and when they apply
`decision` (the criterion of a decision point), `evidence` (what to preserve) and `time` (the
target time).

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Scope and Trigger | yes | The kind of incident, what starts the playbook and what is out of scope. |
| 2 | Severity and Escalation | yes | How severity is set and when the incident goes up a level, to whom. |
| 3 | Roles and Contacts | yes | Who leads, who acts and how to reach them, by role. |
| 4 | Response Steps | yes | The steps by phase, generated from data.steps. |
| 5 | Decision Points | no | The decisions the playbook forces and the criterion of each. |
| 6 | Communication | yes | Who is told what and when, inside and outside, notifications owed included. |
| 7 | Evidence Handling | no | What is preserved before containment changes it, and the chain of custody. |
| 8 | Recovery and Closure | yes | How service returns, how it is verified and who closes the incident. |
| 9 | Post-Incident Review | no | When the review happens and how the playbook is updated. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

## Generated content

`<!-- playbook-steps -->` becomes the steps in phase order and `<!-- playbook-owners -->` the
steps each owner carries, so every responder can find their part.

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `playbook_steps_missing` | warning | The playbook declares no steps in `data.steps` |
| `playbook_step_id_missing` | error | A step has no `id` |
| `playbook_step_duplicate` | error | Two steps share an `id` |
| `playbook_data` | error | The steps data file cannot be read |
| `playbook_phase_invalid` | error | A step's `phase` is not one of the playbook phases |
| `playbook_action_missing` | error | A step has no `action` |
| `playbook_owner_missing` | error | A step has no `owner` |
| `playbook_phase_missing` | warning | No step covers one of the response phases |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type ir-playbook   # scaffold workspace/ir-playbook/<slug>/
uv run docforge build workspace/ir-playbook/<slug>/       # Word and PDF
uv run docforge validate workspace/ir-playbook/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/ir-playbook/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/ir-playbook/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
