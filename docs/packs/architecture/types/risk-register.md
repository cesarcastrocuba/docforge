# Risk Register (`risk-register`)

The `risk-register` document type keeps the living record of the risks, assumptions,
issues, dependencies and technical debt of one initiative. It follows
**ISO 31000:2018, *Risk management - Guidelines*** (second edition, 2018-02), and it
adds the RAID grouping and the technical debt entries on top of the standard, as
stated below.

## Standards

ISO 31000:2018 defines a risk management process, not a document layout. The type
borrows its vocabulary and its steps, and cites the clause behind each section:

| Clause | What the standard says | Where this type uses it |
| :--- | :--- | :--- |
| 6.2 | Communication and consultation run through the whole process | Monitoring and Review |
| 6.3.2, 6.3.3 | Define the scope and the external and internal context | Context and Scope |
| 6.3.4 | Define the risk criteria | Risk Criteria |
| 6.4.2 | Risk identification | Risks |
| 6.4.3 | Risk analysis | The likelihood x impact score |
| 6.4.4 | Risk evaluation against the criteria | The bands |
| 6.5.2 | Selection of risk treatment options | The `treatment` column |
| 6.5.3 | Preparing and implementing risk treatment plans | Treatment Plan |
| 6.6 | Monitoring and review | Monitoring and Review |
| 6.7 | Recording and reporting | The register itself, its version history and its reports |

The section list follows that process, but ISO 31000:2018 fixes no document order,
so the profile does not enforce a strict order.

### What is not the standard's

Four parts of this type are DocForge's, and the documentation, the profile and the
scaffold say so:

- **RAID.** ISO 31000:2018 has no categories for risks, assumptions, issues and
  dependencies, and it does not treat assumptions, issues or dependencies as sources
  of uncertainty. Clause 6.4.2 lists the *biases, assumptions and beliefs of those
  involved* among the factors to consider in identification, which is not a group of
  entries; the RAID grouping is common project-management practice that this type
  adds. The register keeps the four apart because a delivery team tracks them apart,
  and the generated RAID log lists each of the non-risk kinds in its own table.
- **Technical debt.** ISO 31000:2018 does not name technical debt. Scoring a debt
  item with the same likelihood x impact product as a risk, so that one register
  orders both, is DocForge's choice.
- **The likelihood x impact product.** Clause 6.4.3 asks for the analysis of
  likelihood and consequences; it does not prescribe a product, a matrix or the word
  *impact*. Multiplying the two values into a score is DocForge's choice, and the
  type's data column is called `impact` for short.
- **The bands, the scale and its limit.** The standard asks for risk criteria (clause
  6.3.4) and leaves them to the organisation. The 1 to 5 scale, the three bands and
  their thresholds are DocForge's choice; they are documented below, and a project
  that uses another scale states its own arithmetic.

Only risks and technical debt are scored: the heat matrix, the per-band counts and
the high-risk warnings cover those two kinds alone, so every table agrees with the
register. Assumptions, issues and dependencies keep an owner, a due date and a
status, and a score on one of them is ignored.

The five `treatment` values map onto the seven options of clause 6.5.2, which are not
mutually exclusive:

| Value | Options of ISO 31000:2018, clause 6.5.2 |
| :--- | :--- |
| `avoid` | Avoiding the risk by deciding not to start or continue the activity |
| `reduce` | Removing the risk source, changing the likelihood, and changing the consequences |
| `share` | Sharing the risk, for example through contracts or buying insurance |
| `retain` | Retaining the risk by informed decision |
| `pursue` | Taking or increasing the risk in order to pursue an opportunity |

`reduce` therefore carries three of the standard's options, because a register that
tracks one remedy per entry cannot record them separately.

## Frontmatter

```yaml
---
title: "Risk Register: Fictional Group Billing Platform"
doc_type: "risk-register"
initiative: "Billing Platform"        # required
version: "1.2.0"
status: "active"                      # draft | active | closed
owner: "Solution Architecture Office"
review_date: "2026-12-15"             # overdue items are measured against this date
scale: 5                              # likelihood and impact run from 1 to this value
language: "en"
date: "2026-11-23"
data:
  items: "data/items.csv"             # the register
---
```

`initiative` is required; `status` defaults to `draft` and `scale` to 5. `scale` accepts
3 to 10: the thresholds grow with it, and the matrix widens. Above a scale of 6 the
first header cell shortens to `L \ I` (`P \ I` in Spanish), because Word gives every
table column the same width and the full label no longer fits its column; the caption
spells the two letters out. An unquoted YAML date in `review_date` is accepted, as it
is in the other types.

## Data file

### Register data

`data.items` is a CSV, YAML or JSON list with one row per entry:

| Column | Meaning |
| :--- | :--- |
| `id` | Stable identifier, for example `R-01`; compared without regard to case |
| `kind` | `risk`, `assumption`, `issue`, `dependency` or `debt` |
| `title` | Short name shown in every generated table |
| `description` | What the item is, for the prose and for readers of the file |
| `likelihood` | Integer from 1 to `scale`; required for `risk` and `debt` |
| `impact` | Integer from 1 to `scale`; required for `risk` and `debt` |
| `treatment` | `avoid`, `reduce`, `share`, `retain` or `pursue` |
| `owner` | Person or team accountable for the item |
| `due` | Date in the form `YYYY-MM-DD` |
| `status` | `open`, `in-progress` or `closed` |
| `related` | Optional ids, separated by commas or semicolons: other items, or ADRs as `ADR-0001` |

A decimal comma is accepted in a score, so `3,0` reads as 3. The data file always uses
the English names of the kinds, treatments and statuses; the tables translate them.
A row without an `id` stops the build instead of disappearing from the register, and a
row without a `title` is an error, like a row without a status.

`likelihood` and `impact` are read for risks and technical debt. An assumption, issue
or dependency may carry them, but the matrix, the bands and the warnings do not use
them: those kinds are not scored.

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Context and Scope | yes | Initiative, objectives and the bounds of the register (ISO 31000:2018, 6.3.2 and 6.3.3). |
| 2 | Risk Criteria | yes | Declared scale, bands and risk appetite; only risks and technical debt are scored (ISO 31000:2018, 6.3.4). |
| 3 | Register Summary | yes | Count per kind and per band, open and closed; the table is generated from data.items. |
| 4 | Risks | no | Likelihood × impact matrix and the register ordered by score (6.4.2 to 6.4.4). |
| 5 | Assumptions | no | What is taken as true without proof, and what happens if it does not hold. |
| 6 | Issues | no | Problems that have already materialised and their resolution. |
| 7 | Dependencies | no | Teams, suppliers or external systems the initiative depends on. |
| 8 | Technical Debt | no | Debt scored with the same likelihood × impact product; this is DocForge's choice. |
| 9 | Treatment Plan | yes | Option per item (avoid, reduce, share, retain or pursue), owner, date and effectiveness measure (ISO 31000:2018, 6.5.2 and 6.5.3). |
| 10 | Monitoring and Review | yes | Review cadence, indicators and who reports to whom (ISO 31000:2018, 6.6 and 6.7). |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

A section for a kind with no items is omitted, which is why only the sections that
exist for every register are required. The profile turns on the long-document
structure of [Long documents](../../../guides/long-documents.md) that suits a register: cover
page, document control, table of contents, numbered captions, list of tables and
section numbering. There are no figures, so the list of figures is off.

## Generated content

### Score and bands

Only risks and technical debt carry a score: `likelihood x impact`, from 1 to
`scale^2`. The bands are DocForge's choice, and the thresholds scale with the scale
instead of being copied:

| Band | Threshold | On the default scale of 5 |
| :--- | :--- | :--- |
| High | score >= `3 * scale^2 / 5`, rounded down | 15 or more |
| Medium | score >= `scale^2 / 4`, rounded down | 6 to 14 |
| Low | any lower score | 5 or less |

A risk or debt item without a usable score, for example one with a blank likelihood,
appears as *Not scored* in the per-band table. The arithmetic is in the model
(`band_thresholds`) and repeated in the scaffold, so the document states the rule it
applies.

Four markers are replaced before every renderer and before validation:

- `<!-- risk-matrix -->` becomes the likelihood x impact matrix. The rows are
  likelihood from `scale` down to 1, the columns are impact from 1 to `scale`, and
  each cell holds the ids of the risks and debt items in it, or an em dash; the other
  kinds are not scored and never appear. Markdown and Word cannot shade a cell, so
  the bands live in the Risk Criteria section rather than in colours.
- `<!-- risk-register -->` becomes two tables, both sorted by score descending and
  then by id: **Risks and technical debt by score** (id, title, score, band) and
  **Treatment, ownership and status** (id, treatment, owner, due, status). Two
  tables of four and five columns keep every column wide enough in Word, whose
  table columns all take the same width; a single nine-column table broke labels in
  the middle of a word and squeezed the title to five lines. The two axes behind
  the score are in the heat matrix, which lists the ids of every cell, so the
  register does not repeat them.
- `<!-- raid-log -->` becomes one table per kind that has rows, in RAID order:
  **Recorded assumptions**, **Recorded issues**, **Recorded dependencies** (id,
  title, owner, due, status). The kind is the caption, so the table keeps five
  columns rather than six and Word does not wrap the titles to six lines. Without
  any such row it becomes a short note.
- `<!-- risk-summary -->` becomes two tables of five columns: counts of open,
  in-progress and closed entries per kind, and per band, each with a total row. The
  per-kind table lists all five kinds even at zero; the per-band table counts risks
  and technical debt alone and lists every band, so each total agrees with the
  register.

Counts go through the data-binding `number` filter, so a Spanish draft prints the
same integers with Spanish separators when they grow. Without a data file each
marker becomes its own short note, so a section that holds two markers does not
repeat the same sentence twice.

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `risk_score_range` | error | A likelihood or impact is not an integer from 1 to `scale`, or a risk or debt item has none |
| `risk_unknown_kind` | error | `kind` is not one of the five |
| `risk_duplicate_id` | error | Two items share an id, compared without regard to case |
| `risk_unknown_reference` | error | A `related` id is neither an item nor a known ADR |
| `risk_unknown_treatment` | error | A declared `treatment` is not one of the five options |
| `risk_unknown_status` | error | `status` is missing or not one of the three |
| `risk_title_missing` | error | An item has no title |
| `risk_data` | error | The data file cannot be read as a list of rows |
| `risk_high_without_treatment` | warning | A high, still open risk or debt item has no treatment or no owner |
| `risk_overdue` | warning | An item that is not closed is due before `review_date` |
| `risk_retained_high` | warning | A high risk or debt item that is still open is retained |
| `risk_due_invalid` | warning | `due` cannot be read as a date, so it cannot be checked |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type risk-register   # scaffold workspace/risk-register/<slug>/
uv run docforge build workspace/risk-register/<slug>/       # Word and PDF
uv run docforge validate workspace/risk-register/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/risk-register/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/risk-register/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
