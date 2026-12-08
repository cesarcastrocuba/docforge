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

| Section | Required | Content |
| --- | --- | --- |
| Executive summary | yes | The proposal, the preferred option and the decision asked for |
| Strategic case | yes | Case for change and `<!-- spending-objectives -->` |
| Economic case | yes | `<!-- critical-success-factors -->`, `<!-- options-longlist -->`, `<!-- economic-appraisal -->` |
| Commercial case | yes | Procurement, risk allocation, payment and contract |
| Financial case | yes | Funding, budget, accounting and contingency |
| Management case | yes | Governance, plan, benefits, risk, assurance and evaluation |

## Checks

| Code | Level | When |
| --- | --- | --- |
| `bc_data` | error | A data file is missing or is not a list of rows |
| `bc_objectives_missing` | warning | No spending objectives declared |
| `bc_objective_duplicate`, `bc_objective_missing` | error | Duplicate id, or no objective text |
| `bc_objective_unmeasured`, `bc_objective_untimed` | warning | No measure or target, or no date |
| `bc_date_invalid` | error | A date is not `YYYY-MM-DD` |
| `bc_csf_duplicate`, `bc_option_duplicate`, `bc_option_id_missing` | error | Duplicate or missing ids |
| `bc_option_kind_invalid` | error | Unknown option kind |
| `bc_csf_unknown` | error | An option meets an undeclared critical success factor |
| `bc_flag_invalid` | error | `shortlisted` is not yes or no |
| `bc_shortlist_fails_csf` | warning | A shortlisted option, other than the benchmarks, misses a critical success factor |
| `bc_discard_unexplained` | warning | A discarded option has no reason |
| `bc_optimism_invalid` | error | Optimism bias is not a percentage of zero or more |
| `bc_bau_missing`, `bc_do_minimum_missing` | warning | The short list lacks business as usual or a do-minimum option |
| `bc_preferred_count` | error | The short list does not have exactly one preferred way forward |
| `bc_cashflow_unknown`, `bc_cashflow_year_invalid`, `bc_cashflow_invalid` | error | A cash flow names an unknown option, a bad year or a non-number |
| `bc_appraisal_missing` | warning | An outline or full business case has a shortlisted option without cash flows |
| `bc_preferred_not_best` | warning | The preferred option does not have the highest net present social value |

## Usage

```bash
uv run docforge new order-management --type business-case --lang en
uv run docforge build workspace/business-case/order-management/
uv run docforge validate workspace/business-case/order-management/
```

A fictitious, buildable example lives in
[`examples/architecture/business-case/`](../../../../examples/architecture/business-case/draft.md).
