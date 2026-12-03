# Platform H: long-document core (structure, numbering, lists, cross-references, annexes)

Wave 3. Copy to `docs/specs/platform-h-long-documents.md`.

**Reference implementation:** the user's handbooks-hub. Read it, do not modify it:
- `/home/ubuntu/github/handbooks-hub/tools/src/handbook_toolkit/indexes.py`: caption index roles shared by Word and PDF;
- `glossary_index.py`, `references.py`;
- `docs/reference-validation.md`;
- `profiles/standard/profile.yaml`: required elements and placement.

Reuse its ideas, not its toolchain: DocForge renders with python-docx and WeasyPrint, not Quarto.

## Goal

Proposals, architecture documents and reports get the structure every professional long document has.
Every feature is opt-in per profile or frontmatter. **A draft that uses none of it renders
byte-identically to today.** Prove this with a before/after build of one fixture per existing doc type.

## 1. Cover and document control

- **Today:** proposals have a cover page.
- **Generalise:** the profile setting `cover_page: true` works for any doc type.
- **Document control:** an optional frontmatter `document_control` renders a "Control del documento" / "Document control" block after the cover:

  ```yaml
  document_control:
    version: 1.2
    status: draft | review | approved
    owner: ...
    reviewers: [...]
    history:
      - {version: 1.0, date: 2026-10-01, author: ..., changes: ...}
  ```

  The block is a fields table plus a version-history table.

## 2. Table of contents

- **Today:** proposals have a numbered TOC to level 3 in DOCX and PDF.
- **Generalise:** the TOC is configurable per profile or frontmatter: `toc: true`, `toc_depth: 1..4`.

## 3. Captions, numbering, lists of figures and tables

- **Figure caption:** an image or diagram whose caption has an id, `![Caption](x.png){#fig-context}` or a diagram block with `id: fig-context`, gets "Figura N" / "Figure N" automatically.
- **Table caption:** a table followed by `: Caption {#tbl-costs}`, below the table as in the hub's profile, gets "Tabla N" / "Table N".
- **Numbering:**
  - Per document by default.
  - Per chapter (`3.1`) when `caption_numbering: chapter`. A chapter is an H1, or an H2 when the document has a title page; pick one rule and document it.
  - Annexes restart the numbering with their letter (A.1).
- **Lists:** `list_of_figures: true` and `list_of_tables: true` render "Índice de figuras" / "List of figures" and "Índice de tablas" / "List of tables" after the TOC.
  - DOCX: page numbers, as the existing TOC does.
  - PDF: page numbers, WeasyPrint `target-counter`.

## 4. Cross-references (validated)

- `@fig-context`, `@tbl-costs`, `@sec-scope` (a heading `## Scope {#sec-scope}`) and `@ann-a` render "Figura 2", "Tabla 1", "sección 3.2" and "Anexo A", localized and linked (an internal hyperlink in DOCX and PDF).
- **Validation errors:**
  - `xref_unknown`: an unknown id;
  - `xref_duplicate`: a duplicate id;
  - `caption_missing_id`: only when the profile requires ids;
- **Validation warning:** `figure_unreferenced`, a figure or table never referenced, only when `require_references: true`.
- **No conflict with citations:** `@` ids never clash with F's `[@source]` citations, because cross-references are bare `@prefix-...` with a known prefix (fig, tbl, sec, ann, eq) outside brackets.

## 5. Annexes

- A heading `# Anexos` / `# Annexes` / `# Appendices` (or frontmatter `annexes_from: "Annexes"`) starts the annex part.
- Each H1 after it is "Anexo A — Title" / "Annex A — Title".
- Annexes use their own numbering (A, B, C; sections A.1) and caption numbering, and show in the TOC.

## 6. Glossary

`glossary: path.yaml`, a list of `{term, definition}`, renders a sorted two-column table "Glosario" /
"Glossary" before the annexes. Terms are not auto-linked (the hub's DEC-012).

## 7. Section skeletons and required sections

- **Profile setting:** `sections: [{id, title: {es, en}, required: bool, hint: {es, en}}]`, in order.
- **`docforge new`:** for doc types with `sections`, it writes the skeleton: the headings with `{#sec-id}`, and each hint as an HTML comment.
- **Validation:** `section_missing` (error) when a required section is absent, and `section_empty` (warning) when it has no body text. Headings match by `{#sec-id}`, or by localized title when no id is given.
- **Order:** optional `section_order: strict | loose` (default loose).
- **Proposal profile defaults:** fill in this list, all with es and en titles:
  - cover;
  - TOC;
  - executive summary (required);
  - introduction;
  - context and need (required);
  - scope, in and out (required);
  - proposed solution (required);
  - plan and deliverables (required);
  - team;
  - budget (required);
  - assumptions and risks;
  - conclusions (required);
  - annexes.

  `required` applies only to drafts that opt in with `sections_check: true`. Existing proposals must keep validating as today, with no new errors.

## Tests

`tests/test_long_documents.py`:
- document control;
- TOC depth;
- figure and table numbering, per document and per chapter;
- the lists in DOCX (with page numbers) and in the PDF HTML;
- every cross-reference kind and its errors;
- annex lettering and numbering;
- the glossary;
- skeleton generation;
- `section_missing` and `section_empty`;
- es and en;
- byte-identical drafts that use none of this.

Build one fictitious example, `examples/long-document/`, using all of it, and inspect its DOCX and PDF previews.

The full suite must stay green.

## Report

Write `report-platform-h.md` in the worktree root (not committed). It must cover:
- the files changed;
- the decisions taken (the chapter rule, the PDF page-number technique);
- the preview PNG paths of the example (cover, TOC with the lists, a page with a numbered figure and a cross-reference, an annex);
- the final pytest line.

Do not commit or push.
