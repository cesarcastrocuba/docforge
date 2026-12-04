# Total Cost of Ownership and Business Case (`tco`)

The `tco` document type is the business case that justifies an architecture
investment before the decision is recorded in an ADR. It compares two or more
scenarios over a fixed horizon and generates every total from the draft's data
files, so the prose never carries a hand-copied figure.

## Standard

The type follows three published sources:

- **TCO cost categories** from the [FinOps Foundation Framework](https://www.finops.org/framework/):
  capital expenditure (CAPEX) and operating expenditure (OPEX), classified by
  whether the cost is direct or indirect.
- The standard **net present value** and **return on investment** formulas:
  `NPV = Σ total_t / (1 + r)^t` and `ROI = (benefits − costs) / costs × 100`,
  with the payback year as the first year whose cumulative benefits cover the
  cumulative costs.
- **ISO 4217** currency codes, so every amount names its currency once.

The document does not invent a scoring model: costs, benefits and the discount
rate are declared, and the generated tables apply these formulas.

## Frontmatter

```yaml
---
title: "Total Cost of Ownership: Fulfilment Platform"
doc_type: "tco"
currency: "EUR"            # ISO 4217 code (required)
horizon_years: 5           # 1 to 10 (required)
discount_rate: 7.5         # annual percent, optional; enables NPV
scenarios:                 # names compared, in this order
  - "Baseline"
  - "Target"
language: "en"
date: "2026-11-22"
data:
  costs: "data/costs.csv"      # required for the generated tables
  benefits: "data/benefits.csv"  # optional; enables ROI and payback
---
```

`currency` and `horizon_years` are required. `horizon_years` outside 1 to 10 is
a frontmatter error, not a check. Scenario names are matched without regard to
case, so `Target` in the frontmatter matches `target` in the data file.

## Data files

`data.costs` is a CSV, YAML or JSON list of rows with these columns:

| Column | Meaning |
| :--- | :--- |
| `scenario` | A declared scenario name |
| `category` | The FinOps category, for example `Infrastructure` |
| `item` | The line item |
| `year` | `1` to `horizon_years` |
| `amount` | The amount in `currency` |
| `kind` | `capex` or `opex` |

`data.benefits`, when present, uses `scenario, item, year, amount`.

A `kind` outside `capex` and `opex` is counted as OPEX and reported as the
warning `tco_kind_invalid`, so a typo cannot silently leave a line out.

## Sections

The profile declares the sections in order and checks the required ones:

1. Executive Summary (required)
2. Scope and Assumptions (required)
3. Cost Model (required)
4. Scenarios Compared (required, contains `<!-- tco-summary -->`)
5. Benefits and ROI
6. Sensitivity and Risks
7. Recommendation (required)
8. Annexes

`<!-- tco-summary -->` is replaced, before rendering and validation, with:

- a **scenario comparison** table: total cost, NPV when `discount_rate` is set,
  total benefits, ROI and payback year when `data.benefits` exists;
- one **annual cost profile** per scenario: CAPEX, OPEX, total and cumulative
  total for every year of the horizon, with a bold total row.

Money uses the same layout as the data-binding `money` filter, so Spanish prints
`1.234,56 €` and English `€1,234.56`. A declared scenario with no cost rows is
omitted from the tables instead of producing an empty one; with no cost data at
all the marker becomes a short note.

The tables carry caption ids (`tbl-tco-comparison`, `tbl-tco-1`, ...) and appear
in the list of tables. The profile uses the long-document settings from the core:
cover, document control, TOC, numbered captions and section numbering.

## Checks

| Code | Level | When |
| :--- | :--- | :--- |
| `tco_currency_invalid` | error | `currency` is not a three-letter ISO 4217 code |
| `tco_year_out_of_horizon` | error | A cost or benefit row's year is outside `1..horizon_years` |
| `tco_unknown_scenario` | error | A row names a scenario that `scenarios` does not declare |
| `tco_assumptions_missing` | warning | The scope and assumptions section has no visible text |
| `tco_kind_invalid` | warning | A cost row's `kind` is not `capex` or `opex` |
| `tco_data` | error | A declared data file cannot be read as a list of rows |

Errors are reserved for defects that would make the totals wrong. `validate`
also reports stale builds, so rebuild after editing either data file: both are
tracked as build inputs.

## Example

[`examples/architecture/tco/`](../../../../examples/architecture/tco/draft.md) is a
fictitious five-year business case with two scenarios, a 7.5% discount rate and
a benefits file. Build and validate it with:

```bash
uv run docforge build examples/architecture/tco/
uv run docforge validate examples/architecture/tco/
```

## Scaffold

```bash
uv run docforge new warehouse-platform --type tco --lang en
```

`docforge new` writes `workspace/tco/warehouse-platform/draft.md` with every
section, the `tco-summary` marker and the model settings (EUR, five years, 8%).
It validates with warnings for the empty sections until the data file and the
prose are added.
