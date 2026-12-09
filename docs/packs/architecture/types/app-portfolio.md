# Application Portfolio Assessment (`app-portfolio`)

The `app-portfolio` document type assesses the application estate of an
organisation and records the result as an application portfolio catalog. It
combines two published models.

## Standards

- The **Gartner TIME model** classifies every application as **Tolerate**,
  **Invest**, **Migrate** or **Eliminate** ([Gartner glossary](https://www.gartner.com/en/information-technology/glossary/time-tolerate-invest-migrate-eliminate)).
  TIME is a portfolio view: it answers what to do with an application, not how
  good its code is.
- The **TOGAF Standard, 10th Edition** (The Open Group) records the inventory as
  the **Application Portfolio Catalog** of the architecture repository, with the
  owning organisation and the capability it supports. An optional `lifecycle`
  column keeps a state when the organisation tracks one; TOGAF's catalog does not
  fix that column, so the type only displays what the data file declares.

The type uses two axes, **business value** and **technical fit**, and its four
TIME decisions. It does not add a fifth quadrant, a numeric index or a RAG status
of its own. Gartner's TIME model names the four decisions but does not prescribe
the two scores: the **1 to 5 scale and the threshold of 3 are DocForge's choice**,
stated here and in the Method section so a reader can challenge them. A project
that measures value and fit on another scale can change the rule in its own
document, but it must state the scale it used.

## Frontmatter

```yaml
---
title: "Application Portfolio Assessment: Fictional Group"
doc_type: "app-portfolio"
organisation: "Fictional Group"        # required
currency: "EUR"                        # required, ISO 4217
version: "1.0.0"
status: "Review"
owner: "Enterprise Architecture Office"
language: "en"
date: "2026-11-22"
data:
  applications: "data/applications.csv"   # the catalog
---
```

`organisation` and `currency` are required. `currency` is validated against the
ISO 4217 code list in the frontmatter model, so a misspelt code stops the build
before any amount is formatted. `date` is the standard document date field.

## Data file

### Application data

`data.applications` is a CSV, YAML or JSON list with one row per application:

| Column | Meaning |
| :--- | :--- |
| `id` | Stable identifier, for example `crm-suite` |
| `name` | Application name shown in the catalog |
| `owner` | Team accountable for the application |
| `capability` | Optional capability id of a capability map |
| `business_value` | Integer from 1 to 5 |
| `technical_fit` | Integer from 1 to 5 |
| `annual_cost` | Annual run cost in `currency`; empty when unknown |
| `users` | Number of active users |
| `lifecycle` | Optional state, for example `planned`, `active`, `retiring` or `retired` |
| `time` | Optional explicit decision: `Invest`, `Migrate`, `Tolerate` or `Eliminate` |

Amounts accept English (`1,234.50`) and European (`1.234,50`) notation, and a
decimal-comma score such as `3,0` is read as 3, so a spreadsheet export does not
need editing. The generated tables are sorted by `id`, so reordering rows in the
data file does not change the document.

## Sections

<!-- generated: sections -->
| # | Section | Required | What goes there |
| --- | --- | --- | --- |
| 1 | Purpose and Scope | yes | Which organisation and period the assessment covers, and what it leaves out. |
| 2 | Method | yes | Business value and technical fit scale, and the rule that derives TIME. |
| 3 | Application Catalog | yes | Tables generated from data.applications: each application's identity and its assessment. |
| 4 | TIME Assessment | yes | 2 × 2 matrix with the applications of each quadrant. |
| 5 | Cost by Quadrant | no | Number of applications and annual cost of each quadrant, with the total. |
| 6 | Recommendations | yes | Proposed decisions per quadrant: invest, migrate, tolerate or eliminate. |
| 7 | Roadmap Link | no | How the decisions fit the architecture roadmap. |

The order is a recommendation; `validate` checks that the required sections are present.
<!-- /generated -->

The profile turns on the long-document structure of
[Long documents](../../../guides/long-documents.md) that suits a catalog: cover page, document
control, table of contents, numbered captions, list of tables and section
numbering. There are no figures, so the list of figures is off.

## Generated content

### TIME from the scores

When a row leaves `time` empty, the quadrant comes from the two scores:

| Business value | Technical fit | TIME |
| :--- | :--- | :--- |
| 3 or more | 3 or more | Invest |
| 3 or more | below 3 | Migrate |
| below 3 | 3 or more | Tolerate |
| below 3 | below 3 | Eliminate |

The 1 to 5 scale and the threshold of 3 are DocForge's choice, not Gartner's:
this table is the definition the document applies, and a project that scores on
another scale must state its own rule.

An explicit `time` is a recorded judgement and wins over the scores. The check
`portfolio_time_disagrees` warns when the two differ, so the assessment never
hides the difference. The rule is repeated in the scaffold's Method section, so
the document states how its own decisions were reached.

Three markers are replaced before every renderer and before validation:

- `<!-- portfolio-catalog -->` becomes two tables, both sorted by `id`.
  **Application catalog** (id, application, owner, capability, lifecycle) records
  who owns the application, which capability it supports and its lifecycle state;
  **Application assessment** (id, business value, technical fit, annual cost,
  users, TIME) records the scores and the decision. Two tables keep every column
  wide enough in Word, whose table columns all take the same width: a single
  nine-column table broke labels in the middle of a word.
- `<!-- portfolio-time -->` becomes the 2 × 2 matrix. The rows are high and low
  business value and the columns strong and weak technical fit; each cell names
  the quadrant and the applications in it, in `id` order. The standard names and
  the Spanish equivalents (`Invertir`, `Migrar`, `Tolerar`, `Eliminar`) are
  shown, while the data file always uses the English names.
- `<!-- portfolio-cost -->` becomes the count and annual cost per quadrant with a
  total row. All four quadrants appear, even at zero, so the totals add up.

Money goes through the data-binding `money` filter and counts through `number`,
so Spanish prints `1.234,56 €` and English `€1,234.56`. Without a data file each
marker becomes a short note that names the expected columns.

## Checks

<!-- generated: checks -->
`validate` runs these checks of the type, besides the core checks every document gets (placeholders, required sections, cross-references and page limits).

| Code | Level | When |
| --- | --- | --- |
| `portfolio_score_range` | error | A business value or technical fit is not an integer from 1 to 5 |
| `portfolio_duplicate_id` | error | Two applications share an id, compared without regard to case |
| `portfolio_time_invalid` | error | An explicit `time` is not one of the four TIME decisions |
| `portfolio_data` | error | The data file cannot be read as a list of rows, or an amount is not a number |
| `portfolio_time_disagrees` | warning | An explicit `time` differs from the quadrant the scores select |
<!-- /generated -->

## Commands

<!-- generated: commands -->
```bash
uv run docforge new <slug> --type app-portfolio   # scaffold workspace/app-portfolio/<slug>/
uv run docforge build workspace/app-portfolio/<slug>/       # Word and PDF
uv run docforge validate workspace/app-portfolio/<slug>/    # structure, checks and evidence
uv run docforge lint workspace/app-portfolio/<slug>/        # depth and style warnings; never blocks
uv run docforge publish workspace/app-portfolio/<slug>/     # an immutable version with checksums
```
<!-- /generated -->
