# AI System Impact Assessment (`ai-impact-assessment`)

An impact assessment asks what an AI system does to individuals, groups and society, benefits and
harms alike, whether or not the organisation is damaged. It is written before the decision to use
the system, when the design can still change, and it ends with a decision that has a name,
conditions and an end date.

## Standards

- [ISO/IEC 42005:2025](https://www.iso.org/standard/42005), *Artificial intelligence (AI): AI
  system impact assessment*. The sections follow clause 6: system information, data, model,
  deployment environment, interested parties, impacts, failures and misuse, and measures.
- [AI Act, Regulation (EU) 2024/1689](https://eur-lex.europa.eu/eli/reg/2024/1689/oj),
  Article 27: the fundamental rights impact assessment. It applies from 2 December 2027 to
  deployers of high-risk systems that are governed by public law or provide public services, and
  to those that use such systems for credit scoring or for life and health insurance pricing.
  `fria: voluntary` is for everybody else who finds its questions useful.

The Commission published a draft template for this assessment on 16 November 2026, with comments
open until 15 January 2027. The type follows the text of the article and not the draft.

## Frontmatter

```yaml
---
title: "AI Impact Assessment: Ordering Applications for Social Housing"
doc_type: "ai-impact-assessment"
system: "Application ordering for social housing"
assessment_id: "AIIA-004"
owner: "Head of the housing office"
role: "deployer"            # provider, deployer or both
risk_class: "High-risk"
period: "Twelve months from 1 March 2027"
frequency: "Every working day, about 40 applications a day"
fria: "required"            # required, voluntary or not-applicable
decision: "conditional"     # pending, approved, conditional or rejected
decided_by: "City board for digital services"
valid_until: "2027-12-15"
data:
  parties: "data/parties.csv"
  impacts: "data/impacts.csv"
  measures: "data/measures.csv"
---
```

Required fields are `title`, `system` and `owner`.

## Data files

- `data.parties`: `id`, `group`, `relation` (`user`, `subject`, `indirect`, `excluded` or
  `society`), `size`, `vulnerable` (yes or no) and `contest` (how the group can object).
- `data.impacts`: `id`, `party` (one or more party ids), `category` (`opportunity`, `fairness`,
  `autonomy`, `privacy`, `health-safety`, `dignity` or `society`), `effect` (`benefit` or
  `harm`), `impact`, `severity` (`slight`, `noticeable`, `serious` or `severe`), `likelihood`
  (`rare`, `possible`, `likely` or `frequent`), `reversible`, `evidence`, `measures` (measure ids)
  and `residual` (the severity that remains, for a harm).
- `data.measures`: `id`, `measure`, `kind` (`avoid`, `technical`, `organisational`, `oversight` or
  `information`), `owner`, `status` (`planned`, `in-place` or `tested`), `due` and `evidence`.

Severity is judged from the position of the person: a noticeable harm costs effort or a little
money, a serious one an opportunity, and a severe one income, health or rights.

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Summary and Decision | yes | On one page: the use, the harms and benefits that matter, the decision, who took it and its conditions. |
| 2 | System and Intended Use | yes | What the system does, in which process, its intended and unintended uses, and the alternatives, no AI included. |
| 3 | Data and Model | yes | Where the data and the model come from, what is known about their quality and what the provider disclosed. |
| 4 | Deployment Environment | yes | Where, in which languages, how often and for how long it is used, and what constrains it. |
| 5 | Affected Parties | yes | Who uses the system, whom it is about and whom it leaves out, and what these people said. |
| 6 | Benefits and Harms | yes | The impacts on people and society with severity, likelihood and evidence, generated from data.impacts. |
| 7 | Failures and Foreseeable Misuse | yes | How the system fails and how it could be used for something it was not assessed for. |
| 8 | Human Oversight | yes | Who oversees, with what time, information and authority, and how it is measured that they do. |
| 9 | Measures, Governance and Complaints | yes | The measures with owner and test, and what is done when a risk materialises, complaints included. |
| 10 | Fundamental Rights | no | Whether Article 27 of the AI Act applies and where the document answers each of its points. |
| 11 | Residual Impact and Approval | yes | Which harm remains, in one sentence, who accepts it, until when and on which conditions. |
| 12 | Monitoring and Review | yes | The measure of each assumption of the approval, the value that stops the use and the next review. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

## Generated content

| Marker | Becomes |
| --- | --- |
| `<!-- affected-parties -->` | The parties, their relation to the system and how they can object |
| `<!-- impact-summary -->` | Benefits and harms counted by category, with the worst harm before and after the measures |
| `<!-- impact-matrix -->` | The harms by severity and likelihood, before the measures |
| `<!-- impact-table -->` | Every impact with its evidence, the worst harms first |
| `<!-- impact-measures -->` | The measures, the impacts each one treats, its owner and its evidence |
| `<!-- fria-map -->` | The points (a) to (f) of Article 27(1) and the section that answers each |

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `impact_data` | error | A data file cannot be read |
| `impact_rows_missing` | warning | No parties or no impacts are declared |
| `impact_party_id_missing` | error | A party has no id |
| `impact_party_duplicate` | error | A party id repeats |
| `impact_id_missing` | error | An impact has no id |
| `impact_duplicate` | error | An impact id repeats |
| `impact_measure_id_missing` | error | A measure has no id |
| `impact_measure_duplicate` | error | A measure id repeats |
| `impact_relation_invalid` | error | A party's relation is unknown |
| `impact_party_unassessed` | warning | A party is declared and no impact names it |
| `impact_category_invalid` | error | An impact's category is unknown |
| `impact_effect_invalid` | error | An impact is neither a benefit nor a harm |
| `impact_severity_invalid` | error | An impact's severity is unknown |
| `impact_likelihood_invalid` | error | An impact's likelihood is unknown |
| `impact_party_missing` | error | An impact names no party |
| `impact_party_unknown` | error | An impact names a party that is not declared |
| `impact_measure_unknown` | error | An impact names a measure that is not declared |
| `impact_evidence_missing` | warning | An impact has no evidence |
| `impact_one_sided` | warning | The impacts hold no benefit or no harm |
| `impact_harm_untreated` | error | A serious or severe harm has no measure |
| `impact_attention_only` | warning | Every measure of a serious or severe harm depends on oversight or information |
| `impact_residual_invalid` | error | A harm does not say what remains after its measures |
| `impact_residual_higher` | error | A harm is worse after its measures than before |
| `impact_measure_kind_invalid` | error | A measure's kind is unknown |
| `impact_measure_status_invalid` | error | A measure's status is unknown |
| `impact_measure_owner_missing` | error | A measure has no owner |
| `impact_test_unproven` | error | A measure is called tested and names no result |
| `impact_measure_due_missing` | warning | A planned measure has no due date |
| `impact_decider_missing` | error | The use is approved and `decided_by` is empty |
| `impact_severe_accepted` | error | The use is approved and a harm stays severe |
| `impact_validity_missing` | error | The use is approved without `valid_until` |
| `impact_validity_past` | error | `valid_until` is not after the document date |
| `impact_validity_long` | warning | The approval lasts more than about a year |
| `impact_fria_incomplete` | error | `fria` is required and `period` or `frequency` is empty |
| `impact_fria_unmapped` | warning | `fria` is required and the draft has no `<!-- fria-map -->` |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type ai-impact-assessment   # scaffold workspace/ai-impact-assessment/<slug>/
uv run docforge build workspace/ai-impact-assessment/<slug>/       # Word and PDF
uv run docforge validate workspace/ai-impact-assessment/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/ai-impact-assessment/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/ai-impact-assessment/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
