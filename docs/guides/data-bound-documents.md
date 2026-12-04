# Data-bound documents

Reports, proposals, budgets and decks can read their numbers from local data
files instead of hand-copied text. Declare each file under `data` in the draft
frontmatter:

```yaml
---
title: "Cloud migration budget"
doc_type: generic
language: es
data:
  costs: data/costs.csv
  project: data/project.yaml
---
```

Paths are relative to the draft and must stay inside the project root. CSV
(UTF-8, comma or sniffed semicolon), Excel workbooks (`.xlsx`, `.xlsm`), YAML
and JSON are supported. A CSV file needs a header row; its values stay strings
until a numeric filter or a chart uses them.

A workbook names its sheet after `#`, as in `costs: data/costs.xlsx#Year 1`;
without one the first sheet is read. The first row holds the column names.
Cells are read as written: numbers are not rounded, whole dates become ISO
dates, and a formula is read as the value saved with it. A formula with no
saved value (a workbook written by a script and never opened) stops with the
cell that holds it. Reading workbooks needs the `xlsx` extra
(`uv sync --extra xlsx`). The architecture types with generated tables (TCO,
roadmap, risk register, tech-eval and the rest) take a sheet wherever they take
a CSV.

`docforge data check <folder>` shows, before a build, each declared file, its
sheet, rows and columns, and reports as errors the data problems the type
finds (a missing column, a value that is not a number) and any column the type
never reads and the draft does not show, by name.

Variables use a sandboxed Jinja environment with `StrictUndefined`:

```markdown
# Budget for {{ project.client }}

Total: {{ costs | sum("amount") | money("EUR") }}
```

Only expressions are allowed. `{% ... %}` statements fail with `data_statement`;
variables are skipped inside fenced code, inline code and diagram/chart blocks.
Available filters:

- `number(decimals=0)`, `money(currency)`, `percent(decimals=0)`, `date(format)`;
- `sum(column)`, `count`, `min(column)`, `max(column)`;
- `where(column, value)`, `first`.

Number and money formatting follow the document language (`es`: `1.234,56`;
`en`: `1,234.56`). `money("EUR")` renders `1.234,56 €` in Spanish and
`€1,234.56` in English.

Tables expand before rendering, so DOCX, PDF, PPTX and TXT receive a normal
Markdown table:

```markdown
<!-- table: costs columns="item,amount" headers="Item,Amount" align="left,right" format="amount:money(EUR)" total="amount" -->
```

`columns` defaults to every column in file order, `headers` to the column names,
and `align` accepts `left`, `right` and `center`. `format` applies filters per
column; `total` adds a bold total row.

Presentation charts accept a data source as an alternative to an inline table:

```markdown
<!-- chart: bar data=costs x=item y=amount -->
```

The first column supplies categories and the remaining `y` columns supply data
series. The inline `<!-- chart: bar -->` plus Markdown table form keeps working.

Data errors name the draft line and the data file: `data_missing`, `data_parse`,
`data_undefined`, `data_statement`, `data_column` and `data_type`. The build
record includes the data files' hashes, so changing one marks the build stale in
`validate` and `status`.

A fictitious, buildable budget lives in
[`examples/data-report/`](../../examples/data-report).
