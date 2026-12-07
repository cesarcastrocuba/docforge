# Import and convert

Bring an existing Markdown, Quarto, Word or PowerPoint file into DocForge as a draft, or convert a file such as a PDF to Markdown to reuse its text.

## Import an existing document

```bash
uv run docforge import decision.md --type adr
uv run docforge import chapter.qmd --type generic --to workspace/generic/operations
uv run docforge import architecture.docx --type sad
uv run docforge import review.pptx --type presentation
```

`docforge import <file> --type <type>` writes a draft folder (by default
`workspace/<type>/<file name>/`) with the type's front matter, the source's
title, and its images copied into `draft_files/`:

- Markdown keeps headings, lists, tables, code and links. Footnotes become a
  numbered *Notes* section; no source registry entry is invented from them.
- Quarto callouts become blockquotes headed by their type (`> **Warning:**`),
  `{#fig-…}` figures keep their id and their `fig-alt` as a comment, and
  Quarto-only syntax (shortcodes, executable cells) is kept as a code block
  with an `import_unsupported` note. Nothing is executed.
- Word (`.docx`) keeps headings by outline level, the *Title* paragraph as
  the title, bullet and numbered lists, tables, images, links, bold and
  italic. Tracked changes are read as accepted, and they and the comments are
  counted in a note (`import_tracked_changes`, `import_comments`); neither
  reaches the draft.
- HTML takes the page's `<main>`, else `<article>`, else the body, and drops
  navigation, scripts and styles. Images are copied only from the page's own
  folder.
- PowerPoint (`.pptx`, with `--type presentation`) becomes a deck draft: one
  slide each, with its title, bullets, tables, pictures and speaker notes as
  `Note:`, and a layout comment guessed from the slide layout's name
  (`title`, `section`, `content`, `two-column`, `image`, `closing`).
- Remote images are not downloaded (`import_remote_image`).
- A required section of the type that the source lacks is added as a heading
  with `[TODO: <what goes there>]`, which `validate` reports until someone
  fills it. Nothing is invented.

`provenance.yaml` beside the draft records the source file, its format,
SHA-256 and import date, the sections that came from it and those added.
`validate` shows it as `import_provenance`, and a release lists it among its
inputs.

## Convert a file to Markdown

```bash
# Convert a source file to Markdown; no project or resources/ tree needed
uv run docforge convert notes.pdf
uv run docforge convert notes.pdf -o notes.md --force

# Convert with OCR for scanned pages or structured table extraction
uv run docforge convert scanned.pdf --ocr --ocr-lang "spa+eng"
uv run docforge convert report.pdf --structured

```
