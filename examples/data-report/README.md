# Data-bound budget example

This is a fictitious example of a report whose numbers come from local data
files instead of hand-copied text.

```bash
# From the repository root
uv run docforge build examples/data-report/
uv run docforge validate examples/data-report/
```

Files:

- `draft.md` declares `costs` and `project` under `data`.
- `data/costs.csv` is the table source. The header row is required and the
  amount column stays text until a filter uses it.
- `data/project.yaml` supplies scalar values for variables.

The table comment expands to ordinary Markdown before rendering, so the DOCX,
PDF, PPTX and TXT renderers all receive a normal table. Changing either data
file marks the build stale.
