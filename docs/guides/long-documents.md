# Long documents

Proposals, architecture documents and reports can use the structure of a
professional long document: a cover, document control, a table of contents,
lists of figures and tables, numbered captions, validated cross-references,
a glossary, annexes and section skeletons.

Every feature is opt-in. Turn it on in a profile (`profiles/<type>.yaml` or a
pack profile) or in the draft frontmatter. A draft that uses none of it renders
exactly as before. Both DOCX and PDF support all of it, in Spanish and English.

The full example is [`examples/long-document/`](../../examples/long-document/draft.md).

## Settings

| Setting | Values | Effect |
| --- | --- | --- |
| `cover_page` | `true` / `false` | Cover page, for any doc type |
| `document_control` | mapping (see below) | "Control del documento" / "Document control" block after the cover |
| `table_of_contents` | `true` / `false` | Table of contents with page numbers |
| `toc_depth` | `1`–`4` (default `3`) | Deepest heading level in the TOC |
| `section_numbering` | `true` / `false` | Numbers headings `1.`, `1.1.`, `1.1.1.` |
| `list_of_figures` | `true` / `false` | "Índice de figuras" / "List of figures" after the TOC |
| `list_of_tables` | `true` / `false` | "Índice de tablas" / "List of tables" after the TOC |
| `caption_numbering` | unset or `chapter` | Figure and table numbers per document (`3`) or per chapter (`2.3`) |
| `require_caption_ids` | `true` / `false` | Every figure and table caption needs an id |
| `require_references` | `true` / `false` | Warn about figures and tables nobody references |
| `glossary` | path to a YAML file | Sorted two-column glossary before the annexes |
| `annexes_from` | heading text | Heading that starts the annexes, when it is not one of the defaults |
| `sections_check` | `true` / `false` | Check the profile's required sections (see below) |
| `section_order` | `loose` (default) / `strict` | Also check that sections follow the profile order |

```yaml
---
title: "Distributed Data Platform"
doc_type: "proposal"
language: "en"
cover_page: true
table_of_contents: true
toc_depth: 3
list_of_figures: true
list_of_tables: true
caption_numbering: "chapter"
require_caption_ids: true
require_references: true
glossary: "glossary.yaml"
sections_check: true
---
```

## Document control

```yaml
document_control:
  version: "1.2"
  status: "review"
  owner: "Jane Doe"
  reviewers: ["John Smith"]
  approvers: ["Ana Ruiz"]
  history:
    - {version: "1.0", date: "2026-10-01", author: "Jane Doe", changes: "First draft"}
    - {version: "1.2", date: "2026-11-20", author: "Jane Doe", changes: "Diagrams and annexes"}
```

It renders as a fields table followed by a version-history table.

## Captions and numbering

- **Figure:** an image with an id, `![System context](images/context.png){#fig-context}`,
  or a diagram block with `id: fig-context`, becomes "Figura N" / "Figure N".
- **Table:** a caption line under the table, `: Monthly costs {#tbl-costs}`,
  becomes "Tabla N" / "Table N".
- **Per chapter:** with `caption_numbering: chapter`, a chapter is a level-1
  heading (`#`), and numbers restart in each one (`2.1`, `2.2`, `3.1`).
- **Annexes:** numbering restarts with the annex letter (`A.1`).

## Cross-references

Write a bare reference to an id with a known prefix:

| Reference | Target | Renders as |
| --- | --- | --- |
| `@fig-context` | figure caption id | "Figura 2" / "Figure 2" |
| `@tbl-costs` | table caption id | "Tabla 1" / "Table 1" |
| `@sec-scope` | heading `## Scope {#sec-scope}` | "Sección 3.2" / "Section 3.2" |
| `@ann-security` | annex heading id | "Anexo A" / "Annex A" |

References are internal links in DOCX and PDF. They never clash with citations
from the sources registry, which use brackets: `[@source-id]`.

The Markdown export (`build --formats md`) is read on GitHub, which does not
know Pandoc captions. There a table caption moves above its table as
`**Table N.** Caption`, with an anchor for its id, and `@tbl-...` becomes a
link to it. Tables are numbered through the whole document in that export, even
with `caption_numbering: chapter`. The HTML page and the plain text resolve
references to diagrams, tables and sections in the same way, with the same numbers.
In the same export `@fig-...` and `@sec-...` become links to the figure and
the section (each gets an anchor), and a deck's speaker notes fold under a
"Speaker notes" summary.

## Tables in PDF and Word

DocForge sets the column widths of a table whose text has to wrap: each column gets at least its
longest word, and the rest goes where the text is. In the same outputs:

- A table with eight or more columns that leaves too little room for its text goes on a landscape
  page of its own, together with its heading and a short introduction. A short one stays in place,
  in slightly smaller type if its words need it. A two-column document has no landscape tables.
- A long table may continue on the next page, with its header repeated. A row is never split.
- The table of contents and the lists of figures and tables follow each other on the same page
  when they fit. `list_of_figures: false` or `list_of_tables: false` in the draft leaves out a list
  that its document type prints.

A document type whose pages were approved as they are can keep its tables as they were: with
`table_layout: template` in its profile, a table takes the widths and page breaks of its template
in PDF, and of Word in Word (`DOC-DEC-003`). The default is `table_layout: fitted`.

## Annexes

A level-1 heading `# Anexos`, `# Annexes`, `# Appendices` or `# Apéndices`
starts the annex part. Use `annexes_from` for another heading. Each level-1
heading after it becomes "Anexo A — Title" / "Annex A — Title", with sections
`A.1`, its own caption numbering, and an entry in the TOC.

## Glossary

`glossary: glossary.yaml` points to a list of terms:

```yaml
- term: "Kafka"
  definition: "Distributed event streaming platform."
- term: "MQTT"
  definition: "Messaging protocol for sensors and connected devices."
```

The list may also sit under a `terms:` or `glossary:` key. The terms are sorted
into a two-column table. When the draft has its own `{#sec-glossary}` section,
the table is added at the end of it; otherwise a "Glosario" / "Glossary" section
is created before the annexes. Terms in the text are not linked automatically.

## Section skeletons

A profile can declare its sections in order:

```yaml
sections:
  - id: scope
    title: {es: "Alcance", en: "Scope"}
    required: true
    hint: {es: "Qué incluye y qué no.", en: "What is in and out of scope."}
```

- `docforge new <slug> --type <doc_type>` writes the skeleton: each heading with
  `{#sec-<id>}` and its hint as an HTML comment.
- Headings match by `{#sec-<id>}`, or by the localized title when there is no id.
- The `proposal` profile ships cover, TOC, executive summary, introduction,
  context and need, scope, proposed solution, plan and deliverables, team,
  budget, assumptions and risks, conclusions and annexes. The `sad` profile of
  the [architecture pack](../packs/architecture/index.md) follows the twelve arc42 sections.

## Validation codes

| Code | Level | When |
| --- | --- | --- |
| `xref_unknown` | error | A reference points to an id that does not exist |
| `xref_duplicate` | error | Two elements share an id |
| `caption_missing_id` | error | A caption has no id and `require_caption_ids` is on |
| `figure_unreferenced` | warning | A figure or table is never referenced and `require_references` is on |
| `section_missing` | error | A required section is absent and `sections_check` is on |
| `section_empty` | warning | A section has no body text and `sections_check` is on |
| `section_order` | error | Sections are out of order, with `sections_check` on and `section_order: strict` |

```bash
uv run docforge build examples/long-document/
uv run docforge validate examples/long-document/
```
