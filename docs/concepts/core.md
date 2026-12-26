# From draft to document

The core is everything that does not depend on the kind of document. Packs
plug into it; the core never names a pack.

| Part | What it does | Commands |
| --- | --- | --- |
| Drafts | Markdown with YAML frontmatter; `doc_type` selects the profile of a type | `new`, `deck`, `import`, `convert` |
| Build | Compiles a draft to Word, PDF, PowerPoint, HTML, Markdown or plain text | `build` |
| Checks | Placeholders, required sections, page limits, cross-references, data files, citations, and the checks a pack adds | `validate`, `lint`, `data`, `sources` |
| Releases | Immutable versions with a manifest that rebuilds them byte for byte | `publish`, `verify`, `diff`, `status`, `share` |
| Diagrams | A layout engine for diagrams written in YAML inside the draft | `diagram` |
| Design | One set of colour, type and spacing tokens for every format | `brand` |
| Automation | Python API, `--json` on commands, and an MCP server for coding agents | `mcp` |
| Repositories | Example repositories, their sites and the catalog that lists them | `init-repo`, `site`, `catalog`, `lock` |

## How a document is made

1. **Sources (optional).** `ingest` turns raw PDFs, Word files and notes into
   normalized Markdown with a SHA-256 manifest, without any language model. The
   Career pack drafts from these; `convert` and `import` do the same for one
   file at a time.
2. **Draft.** A `draft.md` in `workspace/<type>/<slug>/` with YAML frontmatter.
   `doc_type` picks the profile: required fields, sections, templates, default
   formats and the checks that run. `new`, `deck` and `import` write a draft with
   every required field and section, marking what is missing as `[TODO]`.
3. **Build.** Deterministic compilers write DOCX, PDF and PPTX (and HTML,
   Markdown or text on request). Diagram blocks, data tables, captions, cross
   references, glossaries and annexes are expanded during the build.
4. **Check.** `validate` blocks publication on errors: placeholders, missing
   sections, broken references, stale outputs and the checks of the type, such
   as evidence for a CV or an outcome that names an option for an ADR. `lint`
   only warns.
5. **Release.** `publish` writes `published/<type>/<slug>/v<N>/` with the draft,
   its inputs, the outputs and `manifest.json`. `verify` rebuilds a release in
   a temporary folder and compares it, and `share` writes clean copies to send.

## Profiles

A profile is the YAML definition of one document type. Packs ship them in
`profiles/<type>.yaml`; a project can add `profiles/<type>.yaml` to define a new
type or override part of a built-in one. See [Document types](document-types.md).

## Formats

| Format | Writer | Notes |
| --- | --- | --- |
| Word (`.docx`) | python-docx | LibreOffice fills the table of contents with real page numbers when present |
| PDF | WeasyPrint | Embedded fonts; tagged when the profile asks for it (`tagged_pdf`) |
| PowerPoint (`.pptx`) | python-pptx | PDF of a deck through LibreOffice |
| HTML | Jinja2 | Accessible standalone page |
| Excel (`.xlsx`) | XlsxWriter (`xlsx` extra) | A Python API for programs, not a format of a draft: see [Workbooks](../guides/workbooks.md) |
| Markdown, Quarto, text | built in | Diagrams as Mermaid or images |

`uv run docforge doctor` shows which formats this machine can write.
