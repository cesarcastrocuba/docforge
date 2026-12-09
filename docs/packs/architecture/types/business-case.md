# Business Case (`business-case`)

A business case asks for the money to make a change, and shows that the change is needed, gives
value, can be bought, is affordable and can be delivered. It follows the **Five Case Model** of
HM Treasury: an executive summary and then the **strategic**, **economic**, **commercial**,
**financial** and **management** cases, always in that order. The spending objectives, the
critical success factors, the long list of options and the economic appraisal of the short list
are generated from data files; the rest is written.

## Standards

- HM Treasury, [*Guidance on developing business cases*](https://www.gov.uk/government/publications/guidance-on-developing-business-cases/guidance-on-developing-business-cases-for-projects-and-programmes)
  (2026): the five cases, SMART spending objectives, critical success factors, the long list and
  a short list that includes business as usual, a do-minimum option and the preferred way
  forward, and the three stages (strategic outline case, outline business case, full business
  case).
- HM Treasury, [*The Green Book*](https://www.gov.uk/government/publications/the-green-book--2/the-green-book-2026)
  (2026): discounting at the social time preference rate of 3.5%, optimism bias, and net present
  social value.

The appraisal compares absolute present values; business as usual is listed as the benchmark.
Unmonetised costs and benefits, and sensitivity analysis, are written in the economic case.

## Frontmatter

```yaml
---
title: "Business Case: Larkspur Outfitters Order Management"
doc_type: "business-case"
proposal: "Replace the ERP order module and add click and collect"
stage: "obc"
sponsor: "Chief Operating Officer"
currency: "EUR thousand"
discount_rate: 3.5
data:
  objectives: "data/objectives.yaml"
  csfs: "data/csfs.yaml"
  options: "data/options.csv"
  cashflows: "data/cashflows.csv"
---
```

| Field | Meaning |
| --- | --- |
| `proposal` | What the business case asks to fund (required) |
| `stage` | `soc`, `obc` (default) or `fbc` |
| `sponsor` | Senior responsible owner |
| `currency`, `discount_rate` | Currency of the cash flows and the discount rate in percent (default 3.5) |
| `version`, `status`, `owner` | Version, state and author |

| Data file | Columns |
| --- | --- |
| `data.objectives` | `id`, `objective`, `measure`, `target`, `by` |
| `data.csfs` | `id`, `name`, `description` |
| `data.options` | `id`, `name`, `kind` (`bau`, `do-minimum`, `preferred`, `more-ambitious`, `less-ambitious`, `other`), `description`, `meets` (CSF ids), `shortlisted`, `reason`, `optimism_bias` (percent) |
| `data.cashflows` | `option`, `year` (0 is the first year), `costs`, `benefits` |

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Executive Summary | yes | The proposal, the preferred option, its cost and value, and the decision asked for. |
| 2 | Strategic Case | yes | The case for change: strategic fit, existing arrangements, business needs, SMART spending objectives, scope, benefits, risks, constraints and dependencies. |
| 3 | Economic Case | yes | Critical success factors, the long list and short list of options, the appraisal of costs and benefits and the preferred option. |
| 4 | Commercial Case | yes | How the preferred option is sourced: procurement strategy, required outputs, risk allocation, payment and contract. |
| 5 | Financial Case | yes | Whether it is affordable: funding, budget by year, accounting treatment and contingency. |
| 6 | Management Case | yes | Whether it can be delivered: governance, plan, change, benefits realisation, risk management, assurance and evaluation. |

The sections must appear in this order; `validate` checks it.
<!-- /generated -->

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `bc_data` | error | A data file is missing or is not a list of rows |
| `bc_objectives_missing` | warning | No spending objectives declared |
| `bc_date_invalid` | error | A date is not `YYYY-MM-DD` |
| `bc_option_kind_invalid` | error | Unknown option kind |
| `bc_csf_unknown` | error | An option meets an undeclared critical success factor |
| `bc_flag_invalid` | error | `shortlisted` is not yes or no |
| `bc_shortlist_fails_csf` | warning | A shortlisted option, other than the benchmarks, misses a critical success factor |
| `bc_discard_unexplained` | warning | A discarded option has no reason |
| `bc_optimism_invalid` | error | Optimism bias is not a percentage of zero or more |
| `bc_preferred_count` | error | The short list does not have exactly one preferred way forward |
| `bc_appraisal_missing` | warning | An outline or full business case has a shortlisted option without cash flows |
| `bc_preferred_not_best` | warning | The preferred option does not have the highest net present social value |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type business-case   # scaffold workspace/business-case/<slug>/
uv run docforge build workspace/business-case/<slug>/       # Word and PDF
uv run docforge validate workspace/business-case/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/business-case/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/business-case/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
