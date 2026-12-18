# Tech stack

DocForge is a Python command-line tool. Building Word and PDF needs only its
Python dependencies; a few system tools add previews, a filled table of contents
and OCR. `uv run docforge doctor` reports what this machine has.

## Language and command line

| Piece | Used for |
| --- | --- |
| Python 3.14+ | The whole tool |
| [uv](https://docs.astral.sh/uv/) | Environment, install and `uv run` |
| Typer and Rich | The `docforge` command line and its output |
| Pydantic, PyYAML, jsonschema | Frontmatter, profiles, pack manifests and data files, validated |

## Documents

| Format | Library | Notes |
| --- | --- | --- |
| Word | python-docx, lxml | Styles, tables, callouts and page background from the design tokens |
| PDF | WeasyPrint | HTML templates rendered with the bundled fonts |
| PowerPoint | python-pptx | Ten layouts on a base template; native charts |
| HTML and Markdown | Markdown, Jinja2 | Templates per type |
| Reading PDF | pypdf | Text and page checks; Poppler when installed |

## Diagrams

DocForge draws diagrams from YAML blocks in the draft with
[DiagramForge](https://github.com/cesarcastrocuba/diagramforge), the platform's
diagram product, which it installs at a released commit. It needs no Graphviz,
Java or browser. Output is SVG, PNG and PDF, and diagrams export to draw.io,
Mermaid and PlantUML. Cloud icon packs (AWS, Azure, Google Cloud, Kubernetes)
are downloaded with `docforge icons sync` (or `diagramforge icons sync`) after
their terms are accepted and are never committed. See [Diagrams in documents](https://cesarcastrocuba.github.io/diagramforge/in-documents.html).

## Shared forges

DocForge pins each of these at a released commit in `pyproject.toml`; the exact
releases are in the stack block of `CONTRIBUTING.md`.

| Package | Used for |
| --- | --- |
| [CoreForge](https://github.com/cesarcastrocuba/coreforge) | Results, build info and checksums, site helpers and the deployed-site check, the repository registry (case-site titles and links), visual evidence for the brand parity check |
| [DesignForge](https://github.com/cesarcastrocuba/designforge) | The handbook look layered over every document, Word fonts, the Quarto theme and site chrome of the DocForge site and case sites |
| [DiagramForge](https://github.com/cesarcastrocuba/diagramforge) | Diagram model, layout and drawing, the document key palette (`tokens/builtin.json`) |

## Optional system tools

| Tool | Adds |
| --- | --- |
| LibreOffice (`soffice`) | Real page numbers in the Word table of contents, the DOCX page-limit check, PDF of a deck |
| Poppler (`pdftoppm`, `pdftotext`, `pdftohtml`) | PNG previews, better PDF text, structured PDF extraction |
| Tesseract | OCR for scanned PDFs and `diagram import --recognise` |
| Hunspell dictionaries | The Career evidence check for names at the start of a sentence |
| Quarto | The DocForge site and the example sites |

Optional Python extras: `mcp` (the MCP server), `xlsx` (spreadsheet data files),
`vision` (diagram import from images).

## Look

One set of design tokens drives every format: colours, type sizes, spacing and
the style of tables, callouts and code. The default platform look comes from the
Handbook design system with Inter and JetBrains Mono (SIL Open Font License),
bundled with DocForge. See [Brand tokens](../guides/brand-tokens.md).

## Sites and delivery

The DocForge site and each example site are built with Quarto and
published on GitHub Pages by GitHub Actions. Tests run with pytest.
