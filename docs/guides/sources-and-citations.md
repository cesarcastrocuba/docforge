# Sources and citations

Every document type can cite a local source registry. Declare the draft registry
in frontmatter, or use the project-level `resources/sources.yaml`; both are merged
and ids must be unique:

```yaml
sources: material/sources.yaml
```

```yaml
- id: gartner-2025-cloud
  title: "Forecast: Public Cloud Services, Worldwide"
  publisher: Gartner
  date: 2025-11-19
  url: https://example.com/report
  file: material/gartner.pdf       # optional local copy, relative to the draft
  facts:                           # optional exact statements this source supports
    - "public cloud spending will reach $723 billion in 2025"
```

A registry may also be a mapping with `sources:` and `retired:`. Retired ids can
also be listed one per line in `retired-ids.txt` beside the registry. Using a
retired id is an error.

Cite a source with Pandoc-like syntax; a locator is optional:

```markdown
Public cloud spending will reach $723 billion in 2025 [@gartner-2025-cloud].
See also [@gartner-2025-cloud, p. 12].
```

Citations render as numbered references `[1]` in order of first use, with a
generated `## References` / `## Referencias` section before `# Annexes` /
`# Anexos` (or at the end). DOCX, PDF and TXT share the section. In presentations,
a slide's citations become its `Source:` line; an existing manual `Source:` keeps
working.

```bash
uv run docforge sources list workspace/generic/report/
uv run docforge sources check workspace/generic/report/
uv run docforge sources list workspace/generic/report/ --json
```

`sources list` shows the merged registry and citation counts. `sources check`
runs only citation and source checks. `validate` also runs them for every profile.

The checks are `citation_unknown`, `citation_retired`, `source_file_missing`,
`source_unused`, `claim_unsupported` and `citation_fact_mismatch`. A sentence with
a figure and no citation is governed by the profile's `evidence_mode`:
`off` (generic and proposal default: a proposal's own prices and quantities are
not claims), `warn` (presentation default) or `strict` (error). Figures produced by data-bound variables and tables are supported by
their data file. A draft with no citations or sources renders byte-identically
to before this feature.
