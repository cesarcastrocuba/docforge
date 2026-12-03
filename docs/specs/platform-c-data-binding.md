# Platform C: data-bound documents (variables, tables and charts from data files)

Part of the "DocForge as a generic deterministic document toolkit" plan. Wave 1 runs
three tasks in parallel in separate worktrees:
- A: API layer and `--json` (touches `cli/`).
- B: provenance manifest (touches `publish/`).
- C, this task: data binding.

Keep your edits to a new `data.py`, the Markdown preprocessing step used before
rendering (find where diagram blocks and chart comments are expanded), the frontmatter
model, validation and tests. Copy this file to `docs/specs/platform-c-data-binding.md`.

## Goal

Reports, proposals, budgets and decks take their numbers from data files instead of
hand-copied text. The result stays deterministic and every value is checkable.

## 1. Declaring data

Frontmatter key `data`, a mapping from a name to a file relative to the draft:

```yaml
data:
  costs: data/costs.csv       # list of rows (dicts), header row required
  project: data/project.yaml  # any YAML/JSON value
```

Allowed formats are `.csv` (UTF-8, comma; a `;` delimiter is sniffed), `.yaml`/`.yml` and
`.json`. A path that leaves the project root is an error. CSV numbers stay strings
unless used by a numeric filter or a chart.

## 2. Variables

- `{{ project.client }}` and `{{ costs | sum("amount") | money("EUR") }}` in the body.
- Substitution only runs when the draft declares `data`.
- It is skipped inside fenced code blocks, inline code and diagram/chart blocks.
- Use Jinja2's `SandboxedEnvironment` with `StrictUndefined`, expressions only: `{% %}` statements are an error (`data_statement`), so a draft stays a document, not a program.
- Filters:
  - `number(decimals=0)`: locale-aware separators from the document `language` (`es`: `1.234,56`; `en`: `1,234.56`);
  - `money(currency)`: number with 2 decimals and the currency symbol or code in the language's convention;
  - `percent(decimals=0)`;
  - `date(format)`;
  - `sum(column)`, `count`, `min(column)`, `max(column)`;
  - `where(column, value)`;
  - `first`.

## 3. Tables

- Write `<!-- table: costs columns="item,amount" headers="Item,Amount" align="left,right" -->` on its own line. It expands to a Markdown table before rendering, so every renderer (DOCX, PDF, PPTX tables, TXT) gets a normal table.
- `columns` defaults to all columns, in file order. `headers` defaults to the column names.
- Numeric formatting: `format="amount:money(EUR)"`, a comma-separated list of `column:filter`.
- `total="amount"` adds a bold total row.

## 4. Charts

Presentation chart comments (`<!-- chart: bar|column|line|pie -->`) gain
`data=costs x=item y=amount[,amount2]` as an alternative to inline data. Find how
charts parse their data today, and keep the inline form working.

## 5. Validation (`validate` and `build`)

All errors give the draft line and the data file:
- `data_missing`: the file does not exist;
- `data_parse`: the file cannot be parsed;
- `data_undefined`: an unknown name or key;
- `data_statement`: a `{% %}` statement;
- `data_column`: an unknown column;
- `data_type`: a numeric filter on non-numeric text.

The build state (`.build.json` freshness used by `status`) includes the data files'
hashes, so changing `costs.csv` marks the build stale. Expose
`data_files(draft_path, frontmatter) -> list[Path]` in `data.py`. Platform B's
`collect_inputs` will call it after both merge.

## Docs

- README section "Data-bound documents", with a small budget example (CSV and draft snippet) and the filter list.
- A fictitious example under `examples/data-report/`, or the repo's equivalent examples location.

## Tests

`tests/test_data_binding.py`:
- every format loads;
- variable substitution, and that code blocks are left untouched;
- each filter, including `es`/`en` number formats;
- table expansion with columns, headers, align, format and total, in DOCX and PDF HTML;
- chart from data in PPTX;
- every validation code, with line numbers;
- a draft without `data` is unchanged byte for byte (no Jinja pass);
- changing a data file makes the build stale.

The full `uv run pytest -q` must pass.

## Report

Write `report-platform-c.md` in the worktree root (not committed). It must cover:
- files changed;
- decisions and deviations;
- evidence: build the example and look at the DOCX/PDF;
- the final `uv run pytest -q` line.

Do not commit or push.
