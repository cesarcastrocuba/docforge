# Platform N (phase 20): import and export

Branch `platform-n`, from `main`. Status: **proposed**.

## Why

DocForge builds DOCX, PDF, PPTX and TXT from its own Markdown drafts, and it imports diagrams
from Mermaid and D2. Two paths are missing.

**Out.** A draft cannot leave DocForge as text that other tools read:

- Markdown for a repository or a wiki;
- Quarto for a website or a book;
- a standalone HTML page to share.

Diagrams leave only as SVG or as Office shapes.

**In.** Existing material cannot become a DocForge draft:

- an ADR already written in Markdown;
- a Quarto chapter;
- a Word document;
- a draw.io or PlantUML diagram;
- the figures of a TCO kept in a spreadsheet.

Today `ingest` extracts text from PDF, DOCX, PPTX, TXT and Markdown, but only to feed the CV
profile, not to start a draft.

DocForge stays independent. These are general formats, not an integration with a publishing
system. The per-family example repositories and the docs hub (phase 21) are built on top of
them.

All examples use invented content, in fixtures under `tests/fixtures/exchange/`.

Delivery is split into two units:

- **20a** covers export (R1–R6);
- **20b** covers import (R7–R13);
- **20c** covers raster diagram recognition (R14–R16), the least certain part. It ships only if
  it meets its accuracy floor.

## Use cases

| # | Who | Wants | Requirement |
| --- | --- | --- | --- |
| E1 | An architect | to keep an ADR in the team repository, where GitHub renders it | R1 `md` |
| E2 | A writer | to build a site or a book with Quarto | R2 `qmd` |
| E3 | A consultant | to send one self-contained page that opens in any browser | R3 `html` |
| E4 | A reviewer | to retouch a deployment diagram by hand | R5 `drawio` |
| E5 | An author | to paste a diagram into a wiki that renders Mermaid | R6 `mermaid` |
| E6 | A web page or chat | needs a raster image of a set size, or one vector figure | R4 `png`, `pdf` |
| I1 | An architect | to bring an existing Markdown ADR under DocForge checks | R7 `md` |
| I2 | A writer | to turn a Quarto chapter into a draft | R7 `qmd` |
| I3 | A team | to convert a Word SAD into an editable draft | R8 `docx` |
| I4 | A team | to move an HTML page from a wiki export into a draft | R8 `html` |
| I5 | A reviewer | to bring a draw.io or PlantUML diagram in as DocForge YAML | R9, R10 |
| I6 | A finance lead | to fill a TCO or a risk register from a spreadsheet | R11 `csv`, `xlsx` |
| I7 | A presenter | to turn an existing PowerPoint deck into a deck draft | R8 `pptx` |
| I8 | An author | to get back the source of a diagram image exported by DocForge or draw.io | R13 |
| I9 | An author | to rebuild a simple box-and-arrow SVG or vector PDF as a DocForge diagram | R13 |
| I10 | An author | to get a first DocForge draft of a diagram that exists only as a PNG or a screenshot | R14 |

Import works for every document type DocForge builds: the 22 architecture types, CV, cover
letter, proposal and deck. `--type` names the target, and its required sections drive the
placeholders of R7.

## 20a Export

### R1 Markdown (`md`)

- `docforge build <folder> --formats md` writes `draft.md` into `published/`, with a
  `draft_files/` folder beside it.
- The body is CommonMark plus GitHub tables. The front matter keeps title, author, date and
  `lang`; fields only DocForge reads are dropped.
- Each diagram block becomes `draft_files/diagram-N.svg` and an image line
  `![<caption>](draft_files/diagram-N.svg)`. The image's alt text is the diagram's `alt:`, or
  the generated description.
- `--diagrams svg | mermaid | both` picks how diagrams appear. `svg` is the default.
  - `mermaid` writes a fenced ```` ```mermaid ```` block (R6) that GitHub and GitLab draw
    natively. Layout, icons, pills and the key are lost; the build prints the R6 info.
  - `both` writes the SVG image and, under it, the Mermaid source in a
    `<details><summary>Mermaid source</summary>` block. Readers then see the faithful figure
    and can edit the source on GitHub.
- Generated content is written out as plain Markdown:
  - the ADR index and the other expansion markers;
  - data-driven tables;
  - charts, as SVG.
- DocForge layout hints and comments are dropped. A deck becomes one file with one `##` section
  per slide; its speaker notes go under each slide as a blockquote, unless `--no-notes` is
  given.
- The file passes markdownlint with the default rules, except line length.

### R2 Quarto (`qmd`)

- `--formats qmd` writes `draft.qmd` and the same `draft_files/` folder.
- A figure is written as
  `![<caption>](draft_files/diagram-N.svg){#fig-<id> fig-alt="<alt text>"}`. Its id is the
  diagram `id`, or `diagram-N` when it has none. A `@fig-<id>` reference in the draft is kept.
- Admonitions become Quarto callouts (`::: {.callout-note}`, `tip`, `warning`, `important`).
- The YAML header carries `title`, `author`, `date` and `lang`.
- Acceptance: `quarto render draft.qmd --to html` succeeds on every fixture where Quarto is
  installed. The test is skipped elsewhere.

### R3 HTML (`html`)

- `--formats html` writes one `draft.html` with the diagrams inline as SVG and the brand CSS
  inline. It loads nothing from outside.
- It reuses the HTML that the PDF renderer already builds (`markdown_to_html` and the Jinja
  template). It adds:
  - screen styles;
  - light and dark themes;
  - a table of contents above three headings.
- A deck becomes one page with a section per slide.
- Accessibility:
  - `lang` is set on the page;
  - headings are in order;
  - each SVG has `role="img"`, `<title>` and `<desc>`;
  - text contrast is at least 4.5:1 in both themes.
- No generator metadata or comments name the tool, as for the documents that are sent.

### R4 Diagram images

`docforge diagram <file> --to svg | png | pdf | drawio | mermaid`, for one YAML file or every
block of a draft. `svg` stays the default.

- `png` takes `--width <px>` (default 1600, at most 4000) and draws on a white background. It
  uses the existing preview path (WeasyPrint and Poppler).
- `pdf` writes one vector page sized to the figure.

### R5 draw.io export

- One draw.io page per diagram:
  - each box is a vertex with the scene's geometry, fill, stroke, text and font size;
  - each frame is a container whose members are its children;
  - each line is an edge with its waypoints, arrowheads and label or pill.
- A vendor icon uses draw.io's own shape for the same product (`mxgraph.aws4.*`,
  `mxgraph.azure.*`, `mxgraph.gcp2.*`) when one exists, and the SVG as an embedded image
  otherwise. The mapping is a new optional `drawio` key in each pack's `index.yaml`.
- Acceptance: draw.io opens every fixture, and its own SVG export shows every element and line.

### R6 Mermaid export (lossy)

- C4 diagrams become `C4Context`, `C4Container` and `C4Component`. Deployment diagrams become
  `flowchart LR` with `subgraph` frames. Sequence diagrams become `sequenceDiagram`.
- The file starts with a `%%` comment saying that layout, icons and styles are not kept.
- An info `diagram_export_lossy` lists what was dropped.

## 20b Import

### R7 Markdown and Quarto (`md`, `qmd`)

- `docforge import <file> --type <type> [--to <folder>]` writes a DocForge folder:
  - a `draft.md`, with front matter for the chosen type or profile;
  - a `draft_files/` folder with the images it found.
- Markdown is mapped to DocForge Markdown:
  - headings, lists, tables, code and links are kept;
  - images are copied;
  - footnotes and citations become DocForge sources where the type supports them.
- Quarto:
  - callouts become DocForge admonitions;
  - `{#fig-…}` figures keep their id and `fig-alt`;
  - Quarto-only syntax (shortcodes, executable code cells) is kept as a fenced block, and an
    info `import_unsupported` names it.
- With `--type`, the draft is checked against that type's required sections. Missing sections
  are added as headings with a placeholder, which `validate` then reports as errors to fill.
  Nothing is invented.

### R8 Word and HTML (`docx`, `html`)

- DOCX:
  - styles map to structure: headings by outline level, then lists, tables and images;
  - comments and tracked changes are dropped, with an info that counts them.
- HTML:
  - the main content is taken (`<main>`, or `<article>`, or the body);
  - navigation, scripts and styles are dropped;
  - images are downloaded only from the same folder. No network access.
- PPTX becomes a deck draft:
  - one slide section per slide, with its title;
  - text frames become bullets, tables become tables, and pictures are copied;
  - speaker notes become `Note:` lines;
  - the layout comment is guessed from the slide layout name (`title`, `section`, `content`,
    `two-column`, `image`, `closing`).
  A DocForge-built diagram on a slide is read back through R13; any other drawing is kept as
  an image.
- All three formats reuse the extractors `ingest` already has (`ingest/extractors.py`), with
  structure added where today they return flat text.

### R9 draw.io diagrams

`docforge diagram import file.drawio [--type deployment|c4-container|…]` turns one page into
diagram YAML:

- vertices become elements;
- containers become frames;
- edges become relations, with their labels;
- geometry becomes `at:` cells, by snapping the vertex centres to a grid.

Icons import as follows:

- a known `mxgraph.aws4.*`, `mxgraph.azure.*` or `mxgraph.gcp2.*` shape becomes `icon:`, using
  the reverse of the R5 mapping;
- any other shape becomes the closest kind, with an info.

R5 and R9 round trip: an export followed by an import gives the same elements, frames and
relations, and the same `at:` cells.

### R10 PlantUML

- C4-PlantUML (`Person`, `System`, `Container`, `Rel`, `System_Boundary`) and
  `@startuml … sequence` files become C4 and sequence diagram YAML.
- Other PlantUML diagram types are an error naming the type.

### R11 Spreadsheets (`csv`, `xlsx`)

- The architecture types with generated tables (TCO, roadmap, risk register, tech-eval and so
  on) can name a sheet instead of a YAML data file. Example:
  `data: costs.xlsx#Year 1`, or `data: risks.csv`.
- The first row holds the column names. They map to the type's data contract, and an unknown
  or missing column is a validation error that names it.
- Values are read as written: a formula is read as its last computed value, and no number is
  invented or rounded.
- `docforge data check <folder>` reports the mapping before a build.

### R12 Provenance

- Every import records its source file, format and date in the draft's provenance (platform B),
  so `validate` can show which parts came from where.

### R13 Diagram images back to diagrams

How faithfully an image comes back depends on where it came from. The import says which case
applied.

| Source | Result |
| --- | --- |
| An SVG or PNG exported by DocForge | **Exact.** From this phase on, every exported SVG carries the diagram YAML in `<metadata>`, and every PNG carries it in an `iTXt` chunk. `docforge diagram import` reads it back unchanged. |
| An SVG or PNG exported by draw.io with its diagram embedded | **Exact.** The embedded `mxfile` is read through R9. |
| Any other SVG or vector PDF | **Approximate.** Rectangles, rounded rectangles, ellipses and cylinders become elements, with their text as labels. Lines and paths that end on two shapes become relations, and enclosing rectangles with a label become frames. Positions snap to `at:` cells. Each unmapped shape is listed in an info `import_unmapped`, and the result is marked `layout: grid` for review. |
| A raster image (PNG, JPG) without an embedded source | **Not converted in 20b.** The import stops with a message: the image can go into a document as is (`![…](image.png)`), be redrawn by hand or with an assistant, or go through 20c when its extra is installed. |

- The assisted redraw is a documented workflow, not an automatic import:
  1. a person or an AI assistant writes the YAML from the image;
  2. `docforge diagram --check` and the PNG preview are compared with the original, side by
     side, with `docforge diagram compare <yaml> <image>`.
- Embedding the YAML in exports changes every exported SVG. The byte-identity proof therefore
  covers DOCX, PPTX and PDF, plus SVG with its `<metadata>` element removed. `--no-source`
  leaves the metadata out, for documents that must not carry their source.

## 20c Raster diagram recognition

### R14 Recognition

`docforge diagram import image.png --recognise [--type deployment|c4-container|…]` builds a
**draft** diagram from a raster image with no embedded source.

- **Text:** Tesseract, which `ingest` already uses for scanned PDFs, reads each text block with
  its box and confidence.
- **Shapes:** OpenCV finds:
  - rectangles and rounded rectangles from contours;
  - ellipses and cylinders from their outlines;
  - enclosing rectangles with a label at the top, which become frames;
  - straight and orthogonal lines with the Hough transform, and their arrowheads from the
    small filled triangles at their ends.
- Each text block is assigned to the smallest shape around it, or to the line it sits on.
- Lines that end on two shapes become relations, directed by the arrowhead. A line without a
  clear head becomes a plain relation, with an info.
- Positions snap to `at:` cells, and the result carries `layout: grid`.
- Icons are not identified. A shape that looks like an icon (small, square, not a box) becomes
  an element with `icon: none`, and an info `import_icon_unknown` asks for the right icon.

### R15 Determinism and confidence

- Same image, same tool versions, same settings: the same YAML, byte for byte. Tesseract runs
  with a fixed language, page segmentation mode and engine. No randomness, threads or GPU.
- The import records the Tesseract and OpenCV versions in its provenance (R12).
- Each recognised element and relation carries a confidence comment in the YAML. A text under
  80 % confidence gives an info `import_low_confidence`, naming the element.
- The command never claims an exact result: it always ends with "draft for review", and
  `docforge diagram compare <yaml> <image>` shows the preview next to the original.

### R16 Dependencies and accuracy floor

- An optional extra `docforge[vision]`: `pytesseract` and `opencv-python-headless`. No PyTorch
  and no model downloads. Without the extra, `--recognise` stops with an error that names it.
  The Tesseract binary is listed in `docforge doctor`.
- A test corpus of images generated by DocForge itself, so the right answer is known:
  - **clean:** PNG exports of phase 13–18 fixtures at 1600 px, without icons;
  - **noisy:** the same images scaled down to 800 px, JPEG-compressed, and with a light grey
    background;
  - **with icons:** cloud-style fixtures.
- The measures, over the corpus:
  - elements found (recall) and invented (precision);
  - labels read exactly;
  - relations found with the right direction.
- The floor to ship, on the clean set:
  - 90 % of elements, with at most 5 % invented;
  - 85 % of labels read exactly;
  - 80 % of relations with the right direction.

  The noisy and icon sets are measured and published in the docs, but do not gate the release.
  If the clean set misses the floor, 20c does not ship, and the spec records why.
- The measures are written by a script under `tests/` and reported in the PR, like the phase 15
  byte-identity proof.

## Constraints

- DOCX, PDF, PPTX and TXT outputs stay byte-identical; prove it as in phase 15.
- No network access during a build or an import.
- No new Python dependency for `md`, `qmd`, `html` or CSV.
  - XLSX needs `openpyxl`, which the project does not depend on today. It goes in an optional
    extra (`docforge[xlsx]`), and without it an `.xlsx` data file is an error that names the
    extra to install. CSV needs nothing new.
  - Quarto and draw.io are optional, and the tests that need them are skipped when they are
    missing.
- `docforge doctor` lists each format with the tools it needs.

## Acceptance

- Every use case E1–E6 and I1–I10 has a fixture and a test (I10 only if 20c ships).
- The output checks pass:
  - `md` passes markdownlint;
  - `qmd` renders with Quarto;
  - `html` passes an automated accessibility check.
- The round trips hold:
  - draw.io export then import;
  - `md` export then import, giving the same headings, tables and figures.
- Imported drafts validate, except for the required-section placeholders they declare.
- 20c meets the R16 floor on the clean set, and recognition is byte-for-byte repeatable.
- Previews reviewed by eye. The full suite passes.
