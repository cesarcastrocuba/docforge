# Agent Mandate (`agent-mandate`)

A mandate is the written authorisation of an AI agent: what it may do, for whom, within which
limits and until when. The business owner signs it, the technical rights are derived from it, and
it stays short enough to be read, two or three pages.

## Standards

- Infocomm Media Development Authority, Singapore,
  [*Model AI Governance Framework for Agentic AI*](https://www.imda.gov.sg/resources/press-releases-factsheets-and-speeches/factsheets/2026/updated-model-ai-governance-framework-for-agentic-ai),
  version 1.5, May 2026.
- [OWASP Top 10 for Agentic Applications for 2026](https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/),
  OWASP GenAI Security Project.

Neither prescribes the form of a mandate. The sections and the five levels of authority are
DocForge's own, after the levels of automation of Parasuraman, Sheridan and Wickens (2000).

## Frontmatter

```yaml
---
title: "Agent Mandate: Matching Supplier Invoices"
doc_type: "agent-mandate"
agent: "Invoice matching agent"
mandate_id: "AM-003"
task: "Compare each supplier invoice with its order and its delivery note, and release the invoices that match"
principal: "Accounts payable of a fictional distributor"
owner: "Head of accounts payable"
identity: "agent-invoice-matching"
off_switch: "Head of accounts payable, shift lead of accounts payable, IT operations"
fallback: "Employees match the invoices by hand, in the order of their due date"
valid_from: "2027-01-11"
valid_until: "2027-07-10"
approved_by: "Finance director, 14 December 2026"
max_pages: 3
data:
  actions: "data/actions.csv"
  limits: "data/limits.csv"
  effects: "data/effects.csv"
---
```

Required fields are `title`, `agent` and `owner`; `validate` also asks for `identity`,
`off_switch` and `valid_until`.

## Data files

- `data.actions`: `id`, `action`, `system`, `authority`, `reversible` (yes or no) and `approver`
  (who approves the case, or takes it over above the limit).
- `data.limits`: `id`, `actions` (action ids, or `all`), `per` (`case`, `customer`, `hour`, `day`,
  `week`, `month` or `total`), `value`, `unit`, `enforced_by` and `when_reached`.
- `data.effects`: `change`, `read_by` (the people, systems and agents that act on it),
  `consequence`, `measure` and `owner`. Two agents that each stay within their limits can still
  drive each other, and this table is where that shows.

| `authority` | The agent | The person |
| --- | --- | --- |
| `informs` (1) | Finds and shows facts | Decides and acts |
| `recommends` (2) | Proposes one or more options | Chooses and acts |
| `after-approval` (3) | Prepares the complete action | Approves each case |
| `within-limits` (4) | Decides and acts below a limit | Handles the rest and checks samples |
| `alone` (5) | Decides and acts in all cases | Watches results and changes the rules |
| `prohibited` | Must never do it | |

: Levels of authority {#tbl-authority}

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Task and Principal | yes | The task in one sentence, on whose behalf the agent acts and who answers for it. |
| 2 | Permitted Actions | yes | Each action with its level of authority, generated from data.actions. |
| 3 | Limits | yes | Limits per case, customer and period, and the control point that enforces them. |
| 4 | Prohibited Actions | yes | What the agent must never do. |
| 5 | Handover and Approval | yes | Which cases go to a person, with what information, and what happens if nobody answers. |
| 6 | Effects on Others | no | Who reads what the agent changes, other agents included, and the measure that shows it. |
| 7 | Off Switch and Fallback | yes | Who can stop it, what happens to tasks in progress and how the work goes on. |
| 8 | Validity and Withdrawal | yes | Until when it holds and which changes of model, tools or quality end it early. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

## Generated content

| Marker | Becomes |
| --- | --- |
| `<!-- mandate-card -->` | The mandate at a glance, from the frontmatter |
| `<!-- mandate-actions -->` | The permitted actions, ordered by authority |
| `<!-- mandate-limits -->` | The limits, where each is enforced and what happens when it is reached |
| `<!-- mandate-prohibited -->` | The list of prohibited actions |
| `<!-- mandate-effects -->` | What the agent changes and who reads it |

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `mandate_identity_missing` | error | No `identity`: the agent's actions cannot be told apart from a person's |
| `mandate_off_switch_missing` | error | No `off_switch`: nobody knows who may stop it |
| `mandate_fallback_missing` | warning | No `fallback` for the time the agent is stopped |
| `mandate_validity_missing` | error | No `valid_until` |
| `mandate_validity_past` | error | `valid_until` is not after `valid_from` |
| `mandate_validity_long` | warning | The mandate lasts more than about a year |
| `mandate_data` | error | A data file cannot be read |
| `mandate_actions_missing` | warning | No actions are declared |
| `mandate_action_id_missing` | error | An action has no id |
| `mandate_action_missing` | error | An action does not say what the agent does |
| `mandate_action_duplicate` | error | An action id repeats |
| `mandate_authority_invalid` | error | An action's authority is unknown |
| `mandate_approver_missing` | error | An action after approval names no approver |
| `mandate_irreversible_alone` | warning | An action taken without a person is not marked reversible |
| `mandate_limit_missing` | error | An action within limits has no limit |
| `mandate_total_missing` | warning | An action is limited per case only, so many small cases add up |
| `mandate_prohibited_missing` | warning | No action is prohibited |
| `mandate_limit_id_missing` | error | A limit has no id |
| `mandate_limit_duplicate` | error | A limit id repeats |
| `mandate_limit_action_unknown` | error | A limit names no action, or one that is not declared |
| `mandate_limit_scope_invalid` | error | A limit's `per` is unknown |
| `mandate_limit_value_invalid` | error | A limit's value is not a number |
| `mandate_enforcement_missing` | error | A limit does not say where it is enforced |
| `mandate_enforced_by_model` | error | A limit is enforced by the model, the agent or its instructions |
| `mandate_limit_outcome_missing` | warning | A limit does not say what happens when it is reached |
| `mandate_effects_missing` | warning | The agent acts and `data.effects` is empty |
| `mandate_effect_unread` | warning | An effect does not say who reads it |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type agent-mandate   # scaffold workspace/agent-mandate/<slug>/
uv run docforge build workspace/agent-mandate/<slug>/       # Word and PDF
uv run docforge validate workspace/agent-mandate/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/agent-mandate/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/agent-mandate/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
