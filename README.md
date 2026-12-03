# DocForge 📄🔨

> Deterministic-first multi-agent document pipeline for Word (`.docx`), PDF and PowerPoint generation, designed for AI agents (**Antigravity / AGY, Claude Code, OpenCode, and Codex**).

## What it does

| Area | Features | Docs |
| --- | --- | --- |
| Document types | Domain packs: CV and cover letter, proposal, presentation, architecture (22 types: ADR, SAD, RFC, technology evaluation, TCO, roadmap, review, threat model, interface spec, principles, capability map, low-level design, production readiness, migration plan, BC/DR plan, architecture vision, architecture contract, application portfolio, data architecture, incident postmortem, reference architecture, risk register), generic | [Domain packs](docs/packs.md), [Architecture pack](docs/packs/architecture.md) |
| Long documents | Cover, document control, TOC, lists of figures and tables, numbered captions, cross-references, glossary, annexes, required sections | [Long documents](docs/long-documents.md) |
| Content | Diagrams (C4, deployment, sequence, data flow, swimlanes, capability maps, unit charts; Mermaid and D2 import), data-bound tables, sources and citations | [Diagrams](#diagrams), [Data](#data-bound-documents), [Sources](#sources-and-citations) |
| Look | Brand tokens for colours, fonts and logo across DOCX, PDF, PPTX and diagrams, with WCAG contrast checks | [Brand tokens](docs/brand-tokens.md) |
| Quality | `validate`, `lint`, `voice`, `ats-check`, evidence checks against your profile | [ATS checklist](docs/ats-checklist.md) |
| Releases | Immutable versions with `manifest.json`, `verify` rebuilds them byte for byte, `diff`, `status` | [Provenance](#provenance-and-verification) |
| Initiatives | One version for a deck, blueprint, ADRs and a risk register that travel together: shared assumptions, combined PDF, clean copies | [Initiatives](docs/initiatives.md) |
| Automation | Python API, `--json` on commands, MCP server for coding agents | [JSON output](docs/json-output.md), [MCP](docs/mcp.md) |

## Automation

Use the silent Python API or add `--json` to document, application and diagnostic
commands to receive a structured result with stable problem codes:

```bash
uv run docforge validate workspace/generic/example --json
```

See [JSON output and Python API](docs/json-output.md) for payloads and exit codes.

## Brand tokens

Apply one project brand across PDF, Word, PowerPoint and diagrams with
`uv run docforge brand init`. Validate or preview it with `docforge brand check`
and `docforge brand preview --out brand-preview`. See [Brand tokens](docs/brand-tokens.md)
for partial overrides and per-document selection.

## Overview

DocForge turns Markdown drafts with YAML frontmatter into Word, PDF and PowerPoint
documents. The core is generic; each domain (job applications, proposals,
presentations, architecture documents) is a pack. The job-application flow, the
original use case, works like this:
1. **Deterministic Ingestion (0 LLM Tokens)**: Raw PDFs, Word docs, and markdown notes dropped into `resources/<domain>/raw/` are hashed with SHA-256 and converted into clean, normalized Markdown in `resources/<domain>/normalized/`. The hand-written `resources/<domain>/profile.md` is the curated summary used for drafting, and `ingest` warns when its `sources` map drifts from the manifest.
2. **Intermediate Representation (Markdown IR)**: Any coding agent crafts drafts with YAML frontmatter in `workspace/<domain>/<job-offer-slug>/draft.md`, reading only `resources/curriculum/profile.md` and the offer at `workspace/<domain>/<job-offer-slug>/offer.md`. The `normalized/` cache is not loaded wholesale; raw originals are consulted only when a specific fact is missing.
3. **Deterministic Compilers & Strict QA**: Compiles to ATS-compliant Word documents (`.docx`) and print-styled PDFs with page-limit checks, placeholder checks, and PNG snapshot verification.
4. **Immutable Releases**: Auto-increments versions (`v1`, `v2`, ...) in `published/<domain>/<job-offer-slug>/`.
5. **Document Profiles**: `doc_type` selects a YAML profile that defines required frontmatter, DOCX styles/themes, closing text and which quality checks run. Built-ins cover CVs, cover letters and generic Markdown; projects can add or override profiles.
6. **Extensible Renderers and Extractors**: Installed packages can add formats and input types through entry points, with built-ins always taking precedence.

---

## Quickstart

### 1. Requirements & Diagnostics
DocForge works natively with Python 3.11+ and `uv`, or inside a Docker DevContainer.
```bash
# Check dependencies and system binaries
uv run docforge doctor
```

### 2. Ingest Source Documents
Drop your baseline CVs, certificates, or notes into `resources/curriculum/raw/` and run:
```bash
uv run docforge ingest --domain curriculum
```
`resources/curriculum/profile.md` is the hand-written summary you draft from. It carries a `sources` map in its YAML frontmatter; `ingest` warns (without failing) when a source is new, changed, or missing compared with that map. Use `--force` to re-extract every source even when its hash is unchanged. The manifest is left untouched when nothing changed.

`validate` and `publish` fail when a draft states a figure, date, company or technology that is not in the profile. Data listed under "Limits" or "Por confirmar" does not count as evidence. `docforge lint <dir>` reviews style and only warns; `docforge voice <files> --lang es` measures texts you wrote without AI into `resources/voice.md`, which calibrates it.

### 3. Create a Tailored Job Application Draft
Copy `resources/contact.example.yaml` to `resources/contact.yaml` and fill in your details (required: `name`, `email`, `phone`; optional: `location`, `linkedin`, `github`). Then scaffold both documents for an offer:
```bash
uv run docforge new <offer-slug> --company "Acme Corp" --role "Staff Architect" --lang en
```

This creates `workspace/curriculum/<offer-slug>/draft.md` and `workspace/cover_letter/<offer-slug>/draft.md` with complete frontmatter and `[TODO]` markers. It never overwrites an existing draft.

English is the default language: `new`, `deck` and `voice` use `--lang en` unless you pass `--lang es`, and a draft whose frontmatter has no `language:` is treated as English. Every document type has English and Spanish headings and labels; a draft is written in one language.

Each application also has one offer description at `workspace/curriculum/<offer-slug>/offer.md`, which also serves the cover letter. When drafting, read only `resources/curriculum/profile.md` and that offer file. Do not load the whole `normalized/` directory; consult a raw original only when a specific fact is missing. You can also create a draft by hand under `workspace/curriculum/<offer-slug>/draft.md`:
```yaml
---
title: "Jane Doe"
subtitle: "Senior Cloud Architect"
doc_type: "curriculum"
template: "modern"
target_company: "Acme Corp"
target_role: "Staff Architect"
max_pages: 2
contact:
  email: "jane@example.com"
  phone: "+34 600 000 000"
  location: "Madrid, Spain"
---

## Perfil Profesional
...
```

### 4. Build, Validate & Publish
```bash
# Compile to DOCX and PDF
uv run docforge build workspace/curriculum/<offer-slug>/

# Run quality checks (placeholder detection, page counts, PNG snapshots)
uv run docforge validate workspace/curriculum/<offer-slug>/

# Publish immutable version (v1, v2...)
uv run docforge publish workspace/curriculum/<offer-slug>/ --notes "First tailored release"  # domain comes from doc_type; --force republishes unchanged content

# Or build, validate and publish the CV and cover letter together (all or nothing)
uv run docforge release <offer-slug> --notes "Tailored release"

# Show the latest version and stale-build state for every application
uv run docforge status
```

All commands locate the project root by walking up from the current directory, so they give the same result from the root or any subdirectory. Explicit `--templates` and `--dir` options take priority.

#### Sending documents

A built file still knows how it was written. `docforge share` writes a clean copy that you can send to a reviewer:

```bash
# Default destination: <draft dir>/share/, named by the published file stem
uv run docforge share workspace/proposal/payments-platform/

# Keep PowerPoint speaker notes, or choose another folder
uv run docforge share workspace/presentation/order-move/ --keep-notes --out /tmp/order-move

# Publish as usual and include share/ inside the immutable release
uv run docforge publish workspace/proposal/payments-platform/ --share

# Report what one file still reveals, without changing it
uv run docforge share --check published/proposal/payments-platform/v1/Payments_Platform_Proposal.pdf
```

The clean copy removes what a writer template leaves behind:

- **Word and PowerPoint:** the template's `app.xml` application name, company, manager, template path and stale counts are replaced with honest values; empty or default description, keywords, category and subject are dropped. The build replaces the template thumbnail with a first-slide preview when one exists; a share copy removes it.
- **PowerPoint:** speaker notes (the full spoken script) and comments with their authors are removed unless `--keep-notes` keeps the notes.
- **Word:** comments, their authors and custom XML properties are removed. A document with tracked changes is refused: accept or reject them in Word first.
- **PDF:** `Creator` and `Producer` are removed unless the draft sets `application:`, comment annotations are removed, and tool names in XMP are dropped. Bookmarks, links, tagged structure and the page count are kept.

Set the optional frontmatter field `application: "Your Suite"` only when you want your own tool named in the metadata. Without it, DOCX, PPTX and PDF metadata claim no writer at all.

`--check` is a diagnostic gate: it exits non-zero when it finds a tool name in `app.xml`/XMP/`Producer`, speaker notes, comments, a template thumbnail, template dates (1970 or 2013), or a default author such as `python-docx`, `python-pptx`, `Steve Canny` or `Microsoft Office User`. It never modifies the file. `publish --share` writes `share/` inside the release, lists the copies under `"share"` in `release.json`, and includes them in `manifest.json` and `SHA256SUMS.txt`.

One open-and-save in Word or PowerPoint remains the most natural final pass: it refreshes anything the application itself wants to recalculate, without adding a tool name back.

### 5. Compare, Track and Prepare

```bash
# List offer requirements: covered in the CV, profile-only evidence, or absent
uv run docforge match acme-cloud

# Append a sent-version/status event; omit options to read the history
uv run docforge track acme-cloud --sent v6 --to "Acme recruiting" --status interview --date 2026-11-08 --notes "Call arranged"
uv run docforge track acme-cloud

# Read-only unified diff; omit --domain to compare both available documents
uv run docforge diff acme-cloud v5 v6 --domain curriculum

# Optional plain-text export for application forms (defaults remain docx,pdf)
uv run docforge build workspace/curriculum/acme-cloud/ -f docx,pdf,txt

# Generate interview questions and supporting profile-line citations
uv run docforge prep acme-cloud
```

`match` finds the application's `offer.md` with the same lookup used by writing
checks. It lists offer bullets and requirement lines, including their technical
terms, using deterministic lexical comparisons rather than semantic inference or
an ATS score. Numbers must match too. A CV mention means wording coverage, not
independent verification; use `validate` for the evidence gate. Profile evidence
excludes **Limits** and **Por confirmar**; terms in Limits are marked **NOT
CLAIMABLE** even if the CV mentions them. Negated statements do not count as
coverage. A missing profile is reported without failing; a missing offer or CV
is an error. Review compound requirements and paraphrases manually.

`track` appends events to `published/applications.yaml`, a mapping from offer slugs
to ordered lists containing `sent`, `date`, `to`, `status` and optional `notes`.
The version must exist in the CV or cover-letter releases. Dates default to today
and must use a valid `YYYY-MM-DD` value. Status is free text. `status` also shows
the last recorded sent version and application state. These commands record an
event; they do not send documents or contact anyone.

`diff` compares the published `draft.md` files without changing them. Missing
versions are errors; a domain with no releases is skipped when no domain is
selected. `curriculum` and `cover_letter` are the supported domains.

TXT exports contain the same document text with readable headings and real text
bullets, without Markdown formatting. Their source and content hashes are stored
in `.build.json`. `publish` and `release` include a TXT export under the final file
name only when it exists and both hashes match; stale or manually edited exports
are omitted. Rebuild with `-f docx,pdf,txt` to refresh one. Workspace TXT files are
gitignored; `offer.md` remains trackable.

`validate` now warns about likely English/Spanish language mismatches, mixed
standard headings and mixed written month names. Prose detection requires at
least 50 words and a strong stopword signal, so short or technical texts are not
guessed. Language warnings never block publication. Numeric dates and shared
month abbreviations do not identify a language.

The bundled DOCX themes now vary as well as PDF themes: `modern` retains Calibri
and its existing sizes/colors; `executive` uses Liberation Sans, different sizes
and a dark green accent. Both preserve one-column text, Word headings and real
lists. DOCX appearance comes from explicit `BlockStyle` variants, not from an
arbitrary HTML/CSS import. A new custom theme needs its own DOCX variant.

`prep` writes `workspace/curriculum/<slug>/interview-prep.md` from CV claims with
figures or proper names. It quotes supporting profile lines and adds fixed
questions, without an LLM. Unverified/limited claims are flagged as unsupported,
never filled in. It requires a profile and never overwrites the file unless
`--force` is supplied; it does not change the CV or letter.

## Other Document Types

`doc_type` is a profile name, not a closed enum. The built-in profiles are
`curriculum`, `cover_letter`, `generic`, `proposal`, `presentation`, and the twenty-two architecture types:
- `generic` (the default) builds clean DOCX and PDF from arbitrary Markdown without application checks.
- `curriculum` and `cover_letter` run evidence, ATS, style, and language quality gates.
- `proposal` generates commercial proposals with a cover page, pre-populated TOC, automatic section numbering, styled tables with repeating headers, two-column layout (`template: two-column`), and financial validation. Required frontmatter: `client`, `reference`, `date`, and `valid_until`. The DOCX TOC caches real page numbers measured with LibreOffice; without `soffice` it falls back to Word updating the field and reports a warning.
- The [architecture pack](docs/packs/architecture.md) covers the life of an architecture decision, each type following a published standard:
  - `adr` (MADR 4.0.0) and `sad` (arc42 9.1 with an ISO/IEC/IEEE 42010 viewpoints annex, C4 views, index of ADRs);
  - `rfc` (IETF RFC structure, PEP 1 lifecycle, RFC 2119/8174 keywords) and `tech-eval` (weighted decision matrix over ISO/IEC 25010:2023);
  - `tco` (FinOps cost categories, NPV, ROI, payback) and `roadmap` (TOGAF ADM phases E and F, quarter timeline);
  - `arch-review` (SEI ATAM) and `threat-model` (STRIDE over a data-flow diagram, OWASP risk levels);
  - `interface-spec` (ISO/IEC/IEEE 29148 with OpenAPI 3.1 or AsyncAPI 3.0, RFC 9457, SemVer), `principles` (TOGAF principle template) and `capability-map` (BIZBOK/TOGAF L1-L3 with a heat map);
  - `lld` (IEEE 1016-2009 design viewpoints, generated traceability) and `readiness` (production readiness review over the six AWS Well-Architected pillars, after Google SRE);
  - `migration-plan` (AWS 7 Rs per workload, TOGAF ADM phase F waves) and `bcdr` (ISO 22301:2019 with the ISO/TS 22317:2021 business impact analysis);
  - `arch-vision` (TOGAF 10 ADM phase A with a power/interest stakeholder map) and `arch-contract` (TOGAF Statement of Architecture Work or Architecture Contract);
  - `app-portfolio` (Gartner TIME over a TOGAF Application Portfolio Catalog) and `data-architecture` (DAMA-DMBOK 2nd edition, revised 2024);
  - `postmortem` (blameless incident postmortem following Google SRE 2016 chapter 15 and appendix D, with the 2018 Workbook on action items);
  - `reference-arch` (TOGAF Standard 10th Edition ABBs in the Architecture Continuum and SBBs in the Solutions Continuum, C4 overview);
  - `risk-register` (ISO 31000:2018 with the RAID grouping, a likelihood × impact matrix and technical debt).
- `presentation` compiles PowerPoint (`.pptx`) and PDF slides via LibreOffice. Slide layouts include `title`, `section`, `content`, `two-column`, `image`, `closing`, `timeline`, `cards`, `comparison`, and `appendix` (with `<!-- appendix-index -->` and `A1, A2…` footer numbering). Supports optional `Kicker:` lines above slide titles, `variants: [full, share]` (stripping speaker notes and `<!-- private -->` slides into `draft.share.pptx`/`draft.share.pdf`), material evidence checks, overflow detection measured against the real template font via `fc-match` and Pillow, proportional table columns with Markdown alignment, and native PowerPoint charts (`<!-- chart: bar|column|line|pie -->`).

A project can add `profiles/<type>.yaml` to define a new type or override a
built-in. Project data is deep-merged over the built-in profile of the same name
(or over `generic` for a new type). A profile declares required frontmatter,
DOCX styles and themes, optional `docx.base_docx` (or `base_pptx`) template path,
default template, default formats (`default_formats: [pptx, pdf]`), closing text by language, and the `checks` it enables.
Setting `base_docx` or `base_pptx` allows using a corporate template while preserving its
styling and layouts. Profiles are validated with a pydantic model that
forbids unknown fields; an invalid profile or an unknown `doc_type` fails with the
file and field in the message.

### Import an existing document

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

## Domain packs

A domain is a *pack*: its document types, frontmatter fields, profiles, templates,
scaffolds and optional commands. The core stays generic, so a new domain needs no
core edit. Built-in packs live in `src/docforge/packs/`: `curriculum` (CV and cover
letter), `proposal`, `presentation`, `architecture` (twenty-two types) and `generic`. A project adds
`packs/<name>/pack.yaml`; an installed package exposes the folder through the
`docforge.packs` entry-point group. A project pack wins over an installed one, which
wins over the built-in pack with the same document type, and a project
`profiles/<type>.yaml` still deep-merges over the chosen pack profile.

```bash
uv run docforge packs
uv run docforge packs show proposal
uv run docforge packs --json
```

See [docs/packs.md](docs/packs.md) for the pack layout and how to write one.

```bash
# Convert a source file to Markdown; no project or resources/ tree needed
uv run docforge convert notes.pdf
uv run docforge convert notes.pdf -o notes.md --force

# Convert with OCR for scanned pages or structured table extraction
uv run docforge convert scanned.pdf --ocr --ocr-lang "spa+eng"
uv run docforge convert report.pdf --structured

# Scaffold a PowerPoint presentation deck from topic or sources (supports --ocr and --structured)
uv run docforge deck q4-strategy --topic "Cloud Strategy" --from notes.pdf --ocr --slides 6
```

### Presentation layouts and variants

Slides in `presentation` drafts are separated by `---` and styled entirely from the active brand tokens (never hard-coded colours). Add `Kicker: Delivery approach` on any slide to draw a small accent eyebrow line above the title.

- **`timeline`** (`<!-- layout: timeline -->`, up to 6 phases): phases formatted as `- Name | Span | gate (optional): details (optional)`. Numeric spans sharing a unit (`W1–2`, `W4-12`, `M1–3`, `Q1–Q2`) draw overlapping bars on a shared axis. A phase may hold sub-phases as nested bullets (`- Build | W5–12` then `  - Dev | W5–7: three services`): the parent bar splits into labelled segments, side by side, and two sub-phases that share a boundary week split that week in half so neither paints over the other. The phase card lists each sub-phase in bold with its details and gate (`**Test** (gate G4): replay…`). A sub-phase outside its parent's span, in another unit, or overlapping its neighbour is a syntax error. An open-ended last phase (`W13+`, `after W12`, `después de S12`) starts there and has no end: the axis gains one wider trailing column labelled with the span, the bar runs to the axis end on a dashed, muted fill, and it shows its span inside when it fits at 8 pt. Spans with no numbers at all (`later`) still draw evenly spaced chevrons:
  ```markdown
  <!-- layout: timeline -->
  Kicker: Delivery approach
  # Four phases, six gates, twelve weeks
  - Assess | W1–3 | gate G1: inventory, risks
  - Plan | W3–5 | gate G2: landing zone, pipelines
  - Build | W5–12 | gate G3
    - Dev | W5–7: three services live
    - Test | W7–9 | gate G4: load run against the baseline
    - Prod | W9–11: one depot, then a wave
    - Hypercare | W11–12: on-call split
  - Optimize | W13+ | gate G6: cost, egress
  ```
- **`cards`** (`<!-- layout: cards -->`, 2 to 6 cards): each card is a `##` heading with up to four bullets; `{.highlight}` marks the recommended card with an accent border and localized badge (`Recommended` / `Recomendado`). Use `{.highlight badge="Key decision"}` for your own badge text, or `{.highlight badge=""}` to highlight the card with no badge. `<!-- cards: columns=N -->` (1 to 6) fixes the number of columns, so five archetypes can sit on one row instead of the automatic grid; without it nothing changes. A plain paragraph after the last card becomes the slide's footer line, drawn under the grid in body text with a leading `**Label:**` kept bold:
  ```markdown
  <!-- layout: cards -->
  # Three runtime options
  <!-- cards: columns=3 -->
  ## Dedicated VMs
  - Manual OS patching
  ## Managed Kubernetes {.highlight}
  - Declarative GitOps rollouts
  - Queue-driven autoscaling

  **Assumption:** no new on-call rotation this quarter.
  ```
- **`comparison`** (`<!-- layout: comparison -->`): a Markdown table with bold first column and proportional column widths (`calculate_column_widths`), highlighting any data row whose first cell starts with `**` or carries `{.highlight}`:
  ```markdown
  <!-- layout: comparison -->
  # Runtime comparison
  | Criterion | VMs | Managed Kubernetes |
  | :--- | :--- | :--- |
  | **Operational toil** | High | Low |
  | Verdict {.highlight} | Retire | Recommended |
  ```
- **`appendix`** (`<!-- layout: appendix -->`): section divider that starts `A1, A2…` footer numbering on subsequent slides; `<!-- appendix-index -->` renders the numbered list of appendix slides.
- **`steps:` and `Steps:`** (a deck that follows a method): `steps:` is a list of 2 to 9 short labels, and a `section` slide adds a `Steps: 1-3` line (or `Steps: 4, 5`) naming the steps that part covers, counting from 1. The section slide then draws a numbered ribbon of pills under the subtitle, the covered steps in the `accent` token and the rest in `muted`. Labels wrap to two lines at no less than 8 pt, and `docforge validate` reports `deck_text_overflow` when a label cannot fit; a step number outside the list is a syntax error with its line. Without `steps:` nothing changes:
  ```markdown
  ---
  title: "Order service migration"
  doc_type: "presentation"
  steps: ["Clarify the question", "List the constraints", "Shape the options", "Prove the choice"]
  variants: [full, condensed]
  ---

  <!-- layout: section -->
  # 1 · Frame the move
  Steps: 1-2
  What the service does today and what limits the options
  ```

### Deck variants

`variants:` lists what `docforge build` writes (default `[full]`); an unknown name fails and lists the four names:

- `full`: `draft.pptx` / `draft.pdf`, the expanded deck with one idea per slide and `Note:` speaker notes.
- `share`: `draft.share.pptx` / `draft.share.pdf`, the full deck without speaker notes and without slides marked `<!-- private -->`.
- `condensed`: `draft.condensed.pptx` / `draft.condensed.pdf`, where every `section` slide and the members that follow it become one dense sheet, so the same `draft.md` is also the version to print or send ahead.
- `condensed-share`: `draft.condensed.share.pptx` / `draft.condensed.share.pdf`, the condensed deck built like `share`.

`full` is always built; a variant you remove has its stale files and previews deleted. `docforge validate` checks every listed variant — overflow, the condensed fit, diagram size — writes previews named `previews/draft.condensed-NN.png` (and `.condensed.share-NN.png`), and runs the evidence checks once on the draft text, since the variants hold no new text.

In a condensed variant a `section` slide opens a group: the slides after it, up to the next `section`, `closing` or `appendix` slide, become panels of one sheet, and every panel is stacked in source order under the sheet's kicker (`1 · Getting started`) and title. `title`, `closing`, `appendix` and the slides after the `appendix` divider render as in the full deck. Each member keeps its content type: `cards` become a card grid, a comparison or table a table, a diagram a diagram laid out for its panel, a chart a chart, a `timeline` its bars and phase cards, `two-column` two text columns, and `image` the picture fitted to the panel. Text after a table, chart or diagram (a `content` slide's trailing text) is drawn under the figure, in the full deck and in the panel. One body size is chosen per sheet — the largest from the full-deck size down to 8 pt that lets every panel fit, with headings scaling with it — and `docforge validate` reports `deck_condensed_overflow` when even 8 pt does not fit: the sheet, the body size it needs, how much to cut and the biggest panels, or `deck_diagram_small` when a diagram panel falls below the minimum diagram font. Consecutive `cards` slides with the same `Kicker:` merge into one grid on the sheet.

Per-slide directives, written as HTML comments like `layout`, tune the condensed sheets; the full variant ignores them except as noted:

- `<!-- condensed: omit -->`: leave the slide out of the condensed variants.
- `<!-- condensed: only -->`: leave the slide out of `full` and `share`, and include it in the condensed ones (a band that only makes sense on a sheet).
- `<!-- condensed: keep -->`: inside a group, keep the slide standalone, rendered after the group's sheet.
- `<!-- condensed: beside -->`: share a row with the previous panel; `<!-- condensed: beside width=40% -->` fixes this panel's share of the row (10–90 %) and gives the rest to the earlier panels. The fixed shares in one row must add up to less than 100 %, or the earlier panel would have no width and the line is a `DeckSyntaxError`.
- `<!-- condensed: below -->`: stack this panel under the previous one, in the same column of the same row, instead of starting a new row. A row is then a set of columns, each a stack of panels that share the column's height in proportion to their measured need; a single tall panel in another column (a diagram) spans the whole row. On the first panel of a sheet, or combined with `beside` or `width=`, it is a `DeckSyntaxError`.
- `<!-- condensed: no-heading -->`: drop the panel heading a member's title would otherwise become.
- `<!-- condensed: order=N -->`: place the panel at position `N` on the sheet before rows are built (default: source order), so an author can put a panel beside one that comes later without reordering the full deck.

`order=N` and `beside width=…` combine with the other positioning directives; contradictory pairs (`omit` with `only`, `keep` with `beside`, `below` with `beside` or `width=`) are a `DeckSyntaxError` with the line. A group's speaker notes are joined in order, each member's part prefixed by its slide title, so the sheet can still be presented. Appendix slides keep their `A1, A2…` order in every variant; when `condensed: omit` removes one, the ones after it are renumbered, exactly as `share` renumbers around omitted private appendix slides. See [`examples/presentation/architecture-deck/`](examples/presentation/architecture-deck/).

Custom types without their own template fall back to `generic/` with
the same template name.

## Initiative packages

An initiative versions a set of documents together, with one shared assumptions
register and one combined release. It adds no document type: the deck, the SAD and
the ADRs stay where they are.

```bash
# Scaffold a package from existing drafts (order = package order)
uv run docforge initiative new order-move --title "Order service platform move" \
  --from workspace/presentation/order-move --from workspace/sad/order-move \
  --from workspace/adr/0001-keep-the-broker --from workspace/adr/0002-runtime-choice

# Show members, builds, validations and assumptions by status
uv run docforge initiative status order-move

# Build and validate every member in order (--keep-going does not stop at the first failure)
uv run docforge initiative build order-move
uv run docforge initiative validate order-move

# Raise the package version, write it into members and append a changelog entry
uv run docforge initiative bump order-move --minor -m "Assumptions after the review"

# Publish every member plus initiative.json, the assumptions annex and <slug>.pdf;
# --share also writes the clean delivery copies
uv run docforge initiative publish order-move --share
```

The release lands in `published/initiative/<slug>/v<N>/` with a combined PDF
bookmarked per member. See [docs/initiatives.md](docs/initiatives.md) for the
manifest, the assumptions register and the consistency warnings.

## Long documents

Proposals, architecture documents and reports can opt in, per profile or in the
frontmatter, to a cover page, document control, a table of contents to a chosen
depth, lists of figures and tables, figure and table numbering per document or
per chapter, cross-references (`@fig-context`, `@tbl-costs`, `@sec-scope`,
`@ann-security`), a glossary, lettered annexes and required sections that
`docforge new` writes as a skeleton. `validate` reports unknown or duplicate
references and missing sections. A draft that uses none of it renders exactly as
before.

```bash
uv run docforge new payments-platform --type sad --lang en
uv run docforge build examples/long-document/
```

See [docs/long-documents.md](docs/long-documents.md) for every setting and check.

## Data-bound documents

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
[`examples/data-report/`](examples/data-report/).

## Sources and citations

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

## Diagrams

Describe a C4 context, container or component diagram, a deployment diagram or a
sequence diagram as YAML inside a `diagram` fenced block. The same layout is
drawn in every output: inline SVG in PDF and HTML, native shapes with glued
connectors in presentations, and native Word shapes in DOCX.

````markdown
```diagram
type: c4-container
title: Online shop payments platform
elements:
  - id: shopper
    kind: person
    label: Online shopper
    description: Buys goods from the online shop
    at: [0, 1]
  - id: api
    kind: container
    label: Payments API
    technology: Java, Spring Boot
    description: Receives order payments and settles them
    at: [1, 1]
  - id: db
    kind: database
    label: Transactions DB
    technology: Azure SQL
    at: [2, 1]
  - id: merchant
    kind: system
    external: true
    label: Merchant systems
    description: Receives the daily invoices
    at: [1, 3]
boundaries:
  - id: platform
    label: Payments platform
    contains: [api, db]
relations:
  - from: shopper
    to: api
    label: Sends order payments to
    technology: HTTPS
  - from: api
    to: db
    label: Reads and writes
    technology: JDBC
  - from: api
    to: merchant
    label: Sends invoices to
    technology: HTTPS/JSON
```
````

Elements sit on a grid: `at: [row, column]`, zero-based; empty rows and columns
are removed before placing. A normal cell is 160×100 pt with a 70 pt horizontal
gap; `size: small` asks for a compact 104×56 pt box (topics, stores and external
systems) that grows taller when its wrapped label and technology need more room,
`size: wide` for a box about 1.5× normal, and `span: [rows, columns]`
makes one element cover a block of cells. Every column is as wide as the widest
element in it and every row as tall as the tallest, so a column of small topics
does not pay for the width of a service. Every box shows its C4 type under the
label (`[Person]`, `[Software System]`, `[Container: <technology>]`,
`[Component: <technology>]`, `[Database: <technology>]`,
`[Queue: <technology>]`); a technology is omitted from the brackets when it is
not given. Allowed kinds:

| Diagram type | Kinds |
| --- | --- |
| `c4-context` | `person`, `system` |
| `c4-container` | `person`, `system`, `container`, `database`, `queue` |
| `c4-component` | `person`, `system`, `container`, `component`, `database`, `queue` |

Set `external: true` to draw an element in grey. Unknown fields are errors
with a "did you mean" hint. The notation follows the
[C4 model recommendations](https://c4model.com/diagrams/notation): a caption
with the diagram type and scope, a key, typed boundaries, short descriptions,
technologies and specific unidirectional relation labels.

### Legend

Every C4 context, container, component and deployment diagram draws a key under
the drawing and above its caption. The entries come from what the diagram
actually uses: one per element style (`Person`, `Software System`, `External
Software System`, `Container`, `Component`, `Database`, `Queue`, and each
container shape), one per frame style (`Boundary`, `Deployment node`, `Trust
boundary`) and one per line style (`Relationship`, `Asynchronous relation`,
`Bidirectional relationship` for a two-headed relation). Each entry is the real
shape, scaled down, with the same colours.

The key wraps into rows inside the diagram width, adds height below the drawing
and never moves an element. Turn it off, or on for a sequence, swimlane or data
flow diagram, with `legend: none` / `legend: auto`; the default is `auto` for the
C4 and deployment types and `none` for the rest.

`key: bottom | top-left | right` moves the key, like the legend of a hand-drawn
view. `bottom` (the default) keeps it under the drawing. `top-left` draws the
numbered key and the line-kind key as one block above the first row and moves the
drawing down by the block's height. `right` puts the same block beside the
drawing, top aligned, wrapping it to the scene height, so a height-limited figure
does not lose size on a slide; a condensed sheet measures the block the scene
actually draws.

### Hidden labels, technology pills and line kinds

`relation_labels: hidden` keeps every relation label and technology in the
source, for alt text and the DOCX/PPTX description, but draws none of them on the
figure. The gaps between tracks then shrink to the routing minimum (24 pt
horizontal and 16 pt vertical, enough for two parallel lines and their
arrowheads), frame headers become one compact line (wrapped to the label, then
the technology, when it does not fit) and nested frames keep a smaller pad, so
the figure prints larger on the same slide. A `step:` marker
still draws in the cloud style, so an author can keep a few numbered callouts.

`relation_labels: technology` is the hand-drawn convention: the relation label
stays off the figure, and each relation's `technology` ("HTTPS 443", "Kafka
9092") is drawn in a small rounded pill on its line, at the diagram's smallest
text size. The pill sits on the longest straight run and slides along it, then
along the next longest, until it touches no box, frame header or border, step
badge, arrowhead, other pill or other line; the gaps reserve the room it needs,
and a short run grows just enough for the pill to clear the arrowhead (on a
slide the figure may shrink to 90% of its size to place more pills). When a
step badge and its pill do not fit apart, they join into one block ("① MQTT
1883"), the badge first in reading order. As a last resort the pill goes beside
its line, right of a vertical run or above a horizontal one, only where no other
line could be mistaken for its owner. A relation without a
technology draws nothing, `pill: false` draws no pill and `pill: "custom text"`
overrides the text for the pill only. When no spot is free the pill is still
drawn where it collides least and `check_diagram` reports
`diagram_label_overlap` naming the relation. `step:` badges still draw and their
key still lists the labels. The SVG, PowerPoint and Word outputs draw the same
pill at the same position.

A diagram's `lines:` map names the line kinds the figure uses. Each entry has a
`label`, a `tone` role (`accent`, `warning`, `positive`, `critical`, `muted` or
`ink`, with tokens per style in `tokens.json`) and an optional dash: `dashed: true`
(the older spelling) or `dash: solid | dashed | dotted`. `ink` is a near-black
stroke that reads as a hand-drawn pen next to the grey default relation, so an
ink solid kind is never reported as indistinct. A relation draws a kind with
`line: <key>`; an unknown key is an error. The key under the figure lists each
used line kind once, as a short sample in its colour and dash followed by its
label, even when `legend: none` is set.

```yaml
type: deployment
style: cloud
relation_labels: hidden
lines:
  egress: {label: Internet egress via the hub firewall, tone: warning}
  private: {label: Kafka over private link, tone: accent, dashed: true}
relations:
  - {from: firewall, to: registry, label: Reaches the address registry, line: egress}
  - {from: endpoint, to: broker, label: Consumes events from, line: private}
```

With pills, the same figure prints the protocol and port on its lines:

```yaml
type: deployment
style: cloud
relation_labels: technology
lines:
  ingress: {label: Internet ingress from partners, tone: warning, dash: dotted}
  internal: {label: Internal egress through the private link, tone: ink}
relations:
  - {from: endpoint, to: broker, label: Publishes events to, technology: Kafka 9092}
  - {from: endpoint, to: hub, label: Reaches the hub, technology: HTTPS 443, pill: "TLS 1.3"}
```

The parcel-tracking fixtures in `tests/fixtures/diagrams/phase13/` show the whole
shape: `application-grid.yaml` (small topics, wide services, two-row spans) and
`infrastructure-grid.yaml` (nested deployment nodes, small managed services and
two line kinds). Their `-flow.yaml` copies use `arrange: flow` instead of `at`.

### Dense grid diagrams

`frames: compact | normal` chooses how a frame header takes its room. The default
is `compact` once `relation_labels: hidden`, `relation_labels: technology`, `size`
or `span` is used, and `normal` otherwise, so a diagram without those features
keeps its historical geometry. In `compact` the header is drawn inside the frame's own top padding,
so each nesting level costs its text plus a 4 pt gap instead of a separate
header band; three nested nodes therefore leave the first row much more height
on a 16:9 slide. Set `frames: normal` to keep the tall header band.

```yaml
type: deployment
style: cloud
layout: grid
relation_labels: hidden
frames: compact
nodes:
  - {id: site, label: Library site, technology: Main branch, contains: [lan]}
```

- A frame's `technology` is never dropped: when "Label · technology" does not
  fit the compact header it wraps to the label, then the technology, and the
  frame grows with the extra lines. If a word cannot fit even then,
  `diagram_frame_header_truncated` names the frame.
- A `size: small` box keeps its width but grows taller so its icon, label and
  technology fit; `check_diagram` reports `diagram_text_overflow` for any box
  whose drawn text still does not fit, in the classic, outline and cloud
  styles. In the cloud style an element's `description:` is drawn under its
  technology as well, not only in a C4 box.
- A straight relation that would enter a frame through its header moves the
  header clear of the line instead of detouring: right of the line first, then
  left, wrapped to the room that side leaves and always inside the frame's top
  band. Every header the line crosses is cleared. When no side fits, the header
  stays inside its frame and its background is dropped so the line stays visible
  behind the text.
- `frames:` shapes a deployment node's header or a cloud-style frame; a C4
  diagram in the classic or outline style has no header band to compact and
  rejects the field.
- A used line kind drawn exactly like the default relation line (same tone and
  dash in the active style) is reported as `diagram_line_kind_indistinct`,
  because its key entry explains nothing. A long line-kind label wraps inside
  the figure's width rather than widening the drawing or the key.

### The room of the region

`spacing: compact | normal | wide` sets how much air a grid keeps between its
tracks. `wide` multiplies the gaps between tracks and the frame pads by 1.6 and
`compact` tightens them to 0.7 (never below the room two arrowheads need);
`normal` keeps the historical gaps. `row_gaps: {<row>: <pt>}` and
`column_gaps: {<column>: <pt>}` add room before one named row or column, for
example to lengthen the run from a frame down to a row of external systems.

`fit: region | none` decides whether a figure grows its track gaps to use a
slide. It defaults to `region` for a diagram that uses a phase 13 feature (a
compact figure leaves width free on the slide) and to `none` otherwise, so a
historical diagram never moves. A frozen grid is measured against the region
after it is drawn: the empty strips between its columns (or between its rows)
grow, at most to three times the base gap, until the scene's aspect ratio
matches the region's. Only the side with room grows, so no text is ever printed
smaller by it; an automatic layout already wraps to the region and is left
alone.

Two rules keep the figure readable, and apply to any diagram that uses a phase
13 feature (a default diagram keeps its byte-identical output):

- An element directly below a frame's bottom border keeps at least 16 pt clear
  of it, so an arrowhead never touches the border.
- A relation between two elements stacked in adjacent rows of one column keeps
  at least 12 pt of stroke beside its arrowhead, so a short drop reads as a line
  and not as a bare triangle. Only a plain gap grows, and only by the missing
  amount: a gap that already holds a frame's pad or header band is wide for that
  reason, and an automatic flow's row blocks are not a column of stacked boxes.

Every relation of a phase 13+ grid is drawn orthogonally: a short diagonal that
the router used to leave is replaced by an elbow, and a route the checks reject
is reported rather than drawn as a diagonal the checks never see. A frame always
holds every member with the pad it gave it, including after the region fit grows
the strips between tracks; a nested frame stays inside its parent and siblings
never overlap.

A frame may also name whole grid tracks: `columns: [first, last]` and
`rows: [first, last]` widen it over those tracks even where it has no members,
so two frames over the same columns share their left and right edges and a
narrower frame below a wider one can end at the same border. The range must
still contain every member, or the diagram is rejected with the member and the
column it sits in. Root frames that share a row band are drawn with the same top
edge. A frame's header keeps an icon against its text on the other side of a
relation line it moves aside for, wraps to at most two lines (the frame widens
when the region fit leaves room), and every element in one grid column shares its
centre, however deeply its frame is nested, so a relation between two of them is
a straight vertical line.

### Placement, text economy and room

A `layout: grid` diagram may leave out `at`. The tool then places every element
by its role in the flow: inputs on the left, the main line by rank, supports
below the element they serve, and external systems in a bottom row. It then
searches for the order with the fewest crossings. `role: input | main | support
| external` overrides the inferred role. Elements that keep an `at` stay pinned,
and the others are placed around them. `docforge diagram <file> --suggest`
prints the block with the chosen `at` values, and `--write` writes them back
into the file. Only `at:` text is added.

Text economy keeps a figure legible on a slide:

- `pills: port` shows only the port in a technology pill.
- `pills: auto` moves the technology that most lines share into the key
  ("Unlabelled lines: HTTPS 443"). `[auto, port]` does both.
- `port_key: true` adds a key line that names each port.
- `key: auto` tries the key top-left, at the bottom and on the right, and keeps
  the position that prints the largest text.
- `min_text: <pt>` takes the steps an author would take, in order: `spacing:
  compact`, `key: auto`, `pills: port`, `pills: auto`. It stops as soon as the
  smallest text reaches the target, and never overrides a field you set. Each
  step is reported as info `diagram_auto_adjusted`. A target still out of reach
  is a warning `diagram_text_below_minimum`.

A diagram that uses any of these fields also gets a room pass. A pill that
finds no free spot widens the gap its line crosses, by at most 48 pt per track.
A relation's `length: short | medium | long` asks for a straight run of at
least 0, 24 or 56 pt.

`spacing: auto` starts from tight gaps and widens only the gaps that a pill, a
frame or a `length` needs. The region fit then spreads the spare room.

### Lines drawn like by hand

- `bundles: auto` gathers three or more lines that leave one box toward the
  same side into one trunk. The trunk splits at a junction dot, halfway to the
  targets. When every line in the bundle has the same technology, a single pill
  names them all. `bundle: false` on a relation keeps that line out.
- `merge_reverse: true` draws a request and its reply between the same two
  boxes as one single-headed arrow from the side that starts the exchange. The
  label becomes "Asks for a record / reply: Pushes updates" and the pill
  "HTTPS 443 / reply WSS 8443". This follows the Azure Well-Architected advice
  to avoid double-headed arrows and to annotate one arrow with its request and
  response instead.

### One infrastructure model, several views

An `infra-model` block describes an estate once:

- `zones` are sites, clouds, networks and clusters, nested with `contains`;
- `elements` are people, workloads, stores, queues, gateways and outside
  systems;
- `relations` link them.

The block draws nothing. A `deployment` block with `model:` and `view:` draws a
view of it:

```yaml
type: deployment
style: cloud
relation_labels: technology
model: estate.yaml          # a file next to the draft, `file.yaml#id`, or an inline model's id
view: {level: 2}            # 1 sites and clouds, 2 networks and gateways, 3 workloads
```

A view can also take these fields:

- `include` and `exclude` narrow a view to some zones.
- `focus: <id>` keeps one element and its neighbours, and `depth: 2` reaches
  one step further.
- `at: {id: [row, column]}` pins an element.

A zone below the view's level folds into one box, and so does a zone with
nothing shown inside it; give such a zone a `description:` for that box. Hidden elements inside a
shown frame are summed up in a box such as "2 workloads". Lines between hidden
elements are merged by their visible ends, one per pair. The merged line keeps
the first label plus "(+N)" and names at most two technologies, then "+N".
Merged step badges are reported as info `infra_steps_merged`. A pair with lines
both ways keeps one single-headed line per direction, never a double-headed
arrow.

Zones and elements carry `state: new | retired | moved` with `moves_to: <id>`:

- `as_of: today` draws what exists now.
- The default target view draws what will exist, and moves each line onto the
  item it moves to.
- `transition: true` draws both. Each changed item is prefixed with "New ·",
  "Retired ·" or "Moving ·", a retired element gets a dashed outline, and
  dotted accent "Migration" lines link each item to its new place.

Views of one model share one order. A view keeps the row and column order of
the model's transition view, unless that order costs more than two extra
crossings.

These checks cover models and views:

| Rule | Severity | When |
| --- | --- | --- |
| `infra_retired_in_use` | warning | a retired item is still linked to a new one |
| `infra_move_target_missing` | warning | a `moved` item has no `moves_to` |
| `infra_element_unshown` | info | no view in the document shows an element of the model |
| `infra_view_inconsistent` | warning | two views of one model, or a block and the block it names in `compare_with`, give a shared element different labels or draw a shared line in opposite directions |

A level 1 view in the classic style can be too tight for a merged label. Use
`relation_labels: technology` or the cloud style there.

### Quality report

`docforge diagram <file> --report` measures each block and writes nothing. It
reports:

- the smallest text, on its slide region in a deck;
- crossing pairs;
- bends, in total and the most on one line;
- the total line length;
- pills hidden or shortened;
- the whitespace balance (the widest gap between tracks over the narrowest);
- the phase 16 steps taken.

`--json` prints the same data for CI, following
[docs/schemas/diagram-report.schema.json](docs/schemas/diagram-report.schema.json).
`--baseline <saved.json>` shows each metric's change against an earlier report.

### Vendor diagram guidance

DocForge follows the diagram advice of the three cloud vendors:

- [Azure Well-Architected: architecture design diagrams](https://learn.microsoft.com/azure/well-architected/architect-role/design-diagrams)
- [Azure architecture icons](https://learn.microsoft.com/azure/architecture/icons/)
- [AWS architecture icons](https://aws.amazon.com/architecture/icons/)
- [AWS networking conventions](https://aws.github.io/aws-networking-best-practices/community/conventions/)
- [Google Cloud icons](https://cloud.google.com/icons)

Vendor icons are drawn as the vendor ships them, never cropped, flipped,
stretched or recoloured. Inputs such as users start on the left.

These optional fields carry the rest of that advice:

| Field | Effect |
| --- | --- |
| `version: 1.2`, `updated: 2026-12-02`, `author: Platform team` | Printed after the caption: "Container diagram: Orders · v1.2 · updated 2026-12-02 · Platform team". |
| `contrast: aa` | Darkens any text or fill pair under WCAG AA (4.5:1, or 3:1 for large text), keeping the hue. The classic C4 palette prints white on `#438DD5` at 3.5:1 and on `#999999` at 2.9:1. With the field, those boxes and their legend swatches get a deeper shade of the same colour. |
| `alt: <sentence>` | Replaces the generated description in the SVG `<desc>` and the Word alt text. |
| `arrows: open` | Draws open arrowheads instead of filled ones (AWS prefers open). Named line kinds keep their own. |

The checks add these notices. None of them fails a build:

| Rule | Severity | When |
| --- | --- | --- |
| `diagram_icon_product_unnamed` | info | an element with a vendor icon names the product nowhere in its label, technology or description |
| `diagram_context_vendor_icon` | info | a `c4-context` element uses a vendor icon; context diagrams use generic shapes |
| `diagram_bidirectional_arrow` | info | a two-headed arrow whose label does not read as symmetric (replicates, syncs, mirrors, peers) |
| `diagram_public_address` | warning | an IP address or range outside the private and documentation ranges (`192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32`) |
| `diagram_text_small` | info | on a slide, the smallest text prints under 9 pt (12 px); `min_text` silences it |

### Boundaries

A boundary is a dashed frame around the elements it `contains`. Its `kind`
draws a type line under the label: `[Enterprise]`, `[Software System]` or
`[Container]`. The default is `system` in `c4-container`, `container` in
`c4-component` and no line in `c4-context`; set `kind: enterprise` to override
it. A boundary that contains another boundary is the outer scope of a nested
pair, so it defaults to `[Software System]` in both C4 types.

In `c4-container` and `c4-component` a boundary's `contains` may name another
boundary, so an API boundary can sit inside a platform boundary with sibling
containers in the outer frame only. Each nesting level keeps `BOUNDARY_PAD`
(18 pt) of room, and the grid widens the gaps where nested frames need it. A
boundary inside two parents is `diagram_node_parent`, a cycle is
`diagram_node_cycle`, and nesting in a `c4-context` diagram is
`diagram_boundary_nesting`.

```yaml
type: c4-component
boundaries:
  - {id: platform, label: Payments platform, contains: [api, ui]}
  - {id: api, label: Payments API, kind: container, contains: [gateway, pricing]}
```

### Container shapes

A `container` or `component` may set `shape` to draw the C4 icon in all three
outputs, keeping the cell size:

| `shape` | Drawing |
| --- | --- |
| `web-browser` | box with a top bar and three dots |
| `mobile-app` | rounded box with a speaker bar and a home button |
| `folder` | box with a tab on its top-left |
| `bucket` | cylinder whose bottom is narrower than its top |
| `terminal` | box with a small `>_` glyph at the top-left |

```yaml
type: c4-container
elements:
  - {id: web, kind: container, label: Operator UI, technology: React,
     description: Reviews order payments, shape: web-browser, at: [0, 0]}
```

A `component` also draws the UML component icon (two small rectangles over its
left edge) without setting `shape`. The chrome counts against the text height,
so a long description overflows as before (`diagram_text_overflow`).

### Icons

An element, boundary or deployment node may name a vendor icon with
`icon: <pack>/<name>`, for example `azure/aks`, `aws/eks`, `gcp/gke` or
`k8s/pod`. Icons come from optional packs that are never committed; sync the
ones you use into your cache:

```bash
uv run docforge icons sync azure --accept-terms
uv run docforge icons list azure --search kubernetes
```

Pin a release per pack with a diagram-level `icons:` map, such as
`icons: {azure: V25}`. An unknown id is an error with suggestions; a pack that
is not synced is a warning and the diagram draws without that icon. See
[Icons in diagrams](docs/diagram-icons.md) for the terms, the cache layout and
offline use with `--from`.

### Themes

`style: classic` (the default) keeps the filled C4 boxes with white text.
`style: outline` draws white shapes with a coloured 2 pt outline and the text in
that colour, following the newer C4 examples. A draft can set
`diagram_style: outline` in its front matter to apply the theme to every diagram;
a diagram's own `style` wins over it.

```yaml
type: c4-container
style: outline
elements:
  - {id: api, kind: container, label: Payments API, technology: Java, at: [0, 0]}
```

| Kind | Stroke and text |
| --- | --- |
| person | `#2E7D32` |
| software system (internal) | `#1565C0` |
| container, database, queue, container shapes | `#1565C0` |
| component | `#1E88E5` |
| external system, external person | `#B71C1C` |
| deployment node frame | `#424242`, solid |
| boundary frame | `#1565C0`, dashed, label in the same colour |
| relation lines | `#424242`, dashed, arrow filled; a `bidirectional` relation keeps a head at each end |

The fill is white, the outline is 2 pt for elements and 1.25 pt for frames, and
the name, type line and description all take the outline colour. Sequence,
swimlane and data flow diagrams honour the theme too: participants and steps are
outlined, data flow processes stay outlined circles, and a trust boundary stays
red and dashed. A two-headed `bidirectional` relation stays two-headed on its
dashed graphite line, and its legend entry is `Bidirectional relationship`. The
legend draws its swatches with the same style. Shape and border style still
distinguish every kind in black-and-white print.

An unknown `style` value is a `diagram_syntax` problem that names the allowed
values, and an unknown `diagram_style` front-matter value is a front-matter
error with the same message.

### Notation checks

`validate` and `docforge diagram --check` also report three notation warnings,
for C4 and deployment diagrams only. Warnings are printed but never fail a
build or make `validate` invalid:

| Rule | When |
| --- | --- |
| `diagram_vague_label` | a relation label is a generic word such as "Uses", "Calls" or "Connects to" |
| `diagram_missing_description` | a person, system, container or component has no `description` |
| `diagram_missing_technology` | a container, component, database or queue has no `technology`, or a relation between two containers does |

A relation ends on the visible outline of the shape it touches, not on the
rectangle around it: the arrowhead of a line into a database stops on the curve
of its top, one into a circle on the circle, and one into a diamond on its edge.

```bash
# Render every diagram block in a draft to previews/<draft>-diagram-N.svg
uv run docforge diagram workspace/proposal/acme-cloud/draft.md

# Render one diagram YAML file to <stem>.svg
uv run docforge diagram diagrams/payments.yaml -o out/

# Validate without writing anything; exits 1 on an error, 0 on warnings only
uv run docforge diagram workspace/proposal/acme-cloud/draft.md --check
```

`validate` reports diagram problems with their rule name (`diagram_syntax`,
`diagram_kind`, `diagram_duplicate_id`, `diagram_unknown_reference`,
`diagram_overlap`, `diagram_boundary_overlap`, `diagram_boundary_nesting`,
`diagram_self_relation`, `diagram_line_crosses_element`,
`diagram_line_hugs_element`, `diagram_text_overflow`,
`diagram_line_crossings` (an info count for the compact layout),
plus `diagram_node_cycle`, `diagram_node_parent` for deployment nodes and nested
boundaries, and `diagram_fragment` for sequence fragments). Relations between the
same pair of elements are offset so they do not overlap. Style and language
checks ignore the YAML; placeholders inside a diagram are still errors, while the
evidence check reads the diagram's visible labels and technologies. A diagram
wider than three grid columns (660 pt, from `3*CELL_W + 2*GAP_X + 2*MARGIN`) is
wider than a portrait page prints cleanly. It moves to its own landscape page and
only warns `diagram_too_wide` when it is still too wide there; the message names
the columns that fit.

### C4 component

`c4-component` uses the same syntax as `c4-container` and adds the `component`
kind. A component is drawn in a lighter blue (`#85BBF0`) with dark text and a
`[Component: <technology>]` type line. The boundary is usually the container
being decomposed. Grid and automatic layout both work.

```yaml
type: c4-component
title: Components of the payments API
elements:
  - {id: gateway, kind: component, label: HTTP gateway, technology: Spring MVC, description: Routes each request, at: [0, 0]}
  - {id: pricing, kind: component, label: Pricing engine, technology: Java, description: Prices every order payment, at: [0, 1]}
  - {id: db, kind: database, label: Transactions DB, technology: Azure SQL, at: [1, 1]}
boundaries:
  - {id: api, label: Payments API, contains: [gateway, pricing, db]}
relations:
  - {from: gateway, to: pricing, label: Passes each event to, technology: in-process}
  - {from: pricing, to: db, label: Reads and writes, technology: JDBC}
```

### Deployment

A `deployment` diagram describes the physical view. `nodes` replace
`boundaries`: a node may hold elements and other nodes. Each node is a solid
frame whose top-left label carries its technology as
`[Deployment Node: <technology>]`; nested frames keep `BOUNDARY_PAD` of room per
level, and the grid widens the gaps where nested frames need it.

```yaml
type: deployment
title: Production, West Europe
nodes:
  - {id: azure, label: Microsoft Azure, technology: West Europe, contains: [aks, sql]}
  - {id: aks, label: AKS cluster, technology: Kubernetes 1.29, contains: [api]}
  - {id: sql, label: Azure SQL, technology: Business Critical, contains: [db]}
elements:
  - {id: api, kind: container, label: Payments API, technology: Java, description: Receives order payments, at: [0, 0]}
  - {id: db, kind: database, label: Transactions DB, technology: Azure SQL, at: [0, 1]}
relations:
  - {from: api, to: db, label: Reads and writes, technology: JDBC}
```

Allowed element kinds are `container`, `database`, `queue`, `system` and
`person`. Validation reports an unknown id, a node that contains itself directly
or through a cycle (`diagram_node_cycle`), a member in two parents
(`diagram_node_parent`), and a frame that covers a foreign element or intersects
a sibling frame. Members of a node stay together under `layout: auto`; the
placement runs from the innermost node out. `boundaries` is an error for a
deployment diagram, and `nodes` is an error for every other type.

### Sequence

A `sequence` diagram describes the process and scenario views. Participants sit
in one row, each lifeline drops from its box centre, and messages get one row
each (`MESSAGE_GAP = 34` pt). `sync` is a filled arrow, `async` an open arrow and
`reply` a dashed open arrow; `from == to` draws a self message as a small loop
30 pt to the right. Fragments (`loop`, `alt`, `opt`, `par`, `critical`) span the
lifelines of their messages; each draws the UML operator tag (`loop`) in a white
box at the frame's top-left and its guard (`[every order]`) next to it. They nest
but may not partially overlap. A message label sits above its arrow in the
adjacent lifeline gap nearest the sender, so it never breaks an intermediate
lifeline; a self message's label sits to the right of its loop.

```yaml
type: sequence
title: Pricing a order payment
participants:
  - {id: shopper, kind: person, label: Online shopper}
  - {id: api, kind: container, label: Payments API}
  - {id: db, kind: database, label: Transactions DB}
  - {id: merchant, kind: system, label: Merchant, external: true}
messages:
  - {from: shopper, to: api, label: Pays at checkout}
  - {from: api, to: db, label: Store event, technology: JDBC}
  - {from: db, to: api, label: Event id, kind: reply}
  - {from: api, to: api, label: Settle the order}
  - {from: api, to: merchant, label: Send invoice, kind: async}
fragments:
  - {kind: loop, label: every order, first: 2, last: 4}
```

At least two participants and one message are required. An unknown participant
is `diagram_unknown_reference`, a duplicated id `diagram_duplicate_id`, a
message label that wraps to more than two lines `diagram_text_overflow`, and a
fragment index outside `1..messages` or a partial overlap `diagram_fragment`.
`at` is not allowed in a sequence diagram. When more than eight messages are
drawn, the participant boxes repeat at the bottom in the UML style. In
PowerPoint the arrows are **not** glued to the boxes: lifelines are not shapes,
so the connectors keep their scene geometry.

### The 4+1 view model

| 4+1 view | DocForge type |
| --- | --- |
| Logical | `c4-component` (and `c4-container`) |
| Development | `c4-container`, `c4-component` |
| Physical | `deployment` |
| Process | `sequence` |
| Scenarios (+1) | `sequence` |

### In presentations

A `content` slide may hold one diagram block, alone on the slide; the title and
the speaker `Note:` stay. DocForge draws it with native PowerPoint shapes and
connectors glued to the boxes, scaled into the body region and centred; a
relation that shares its pair with another one keeps its offset scene geometry
and is the one case where a connector is not glued, so the pair stays visible as
two lines. The deck check reports `deck_diagram_count` (more than one block),
`deck_diagram_mixed` (a diagram next to text, a table, a chart or an image) and
`deck_diagram_layout` (any layout but `content`), and warns `deck_diagram_small`
when fitting the diagram would print its smallest text below 8 pt.

### In Word

The DOCX draws the same scene as native DrawingML shapes inside one inline group,
so the diagram flows with the text instead of floating over it and its caption
cannot drift away from it. Boxes are rounded rectangles, a database is a `can`,
a person's head is an ellipse, boundaries are dashed frames, and every relation
carries its label on a white text box. The drawing is scaled down to the section's
text width (page width minus margins), never up, keeping its aspect ratio; the
layout has already wrapped the lines, so Word does not re-wrap them.

Word only glues connectors inside a drawing canvas, so the arrows are not glued to
the boxes: they point at the right places, but they do not follow a box moved in
Word. The caption is a centred, italic paragraph under the drawing.

### Page orientation

A diagram wider than the three columns a portrait page prints cleanly gets a page
of its own, turned sideways, instead of being scaled down until its text is
unreadable. The heading that introduces it travels with it, so a heading never
stays alone at the bottom of the page before the diagram; a short sentence (or a
line ending in a colon) between the heading and the diagram goes with them, while
a word or two of section body stays where it is. The first `h1` of a document is
its title and never moves. The paper size comes from the template (A4 or Letter), never from a
constant, and the footer with its page numbers continues.

- PDF: the heading and the figure are set on the template's named
  `diagram-landscape` page, whose size is the template's own paper turned
  sideways, with the same margins and page counters; the flow returns to portrait
  after them.
- Word: a next-page section break before the run of wide figures and another after
  it; the middle section is landscape with the page size swapped, and the section
  after returns to the original portrait settings, columns included.
- Presentations: no change, the slide already fits the diagram.

`auto` (the default) chooses landscape only for a diagram the portrait page would
have to shrink past the three-column measure, and only when the landscape page
prints it larger. A diagram that never raised `diagram_too_wide` stays on a
portrait page. Force one or the other per diagram:

```yaml
type: c4-container
orientation: landscape   # auto, portrait or landscape

elements:
  - {id: a, kind: container, label: API, at: [0, 0]}
```

The same field works for every diagram type. `--print-layout` keeps it, so a
frozen layout still renders the way you saw it.

### Two-way relations

The C4 convention is one arrow per relationship, labelled from the side that
starts it. A two-headed arrow is only for a symmetric relationship where neither
side is the caller, such as replication, synchronisation or a peer exchange:

```yaml
relations:
  - {from: primary, to: replica, label: Replicates to, bidirectional: true}
```

It draws one line with an arrowhead at each end and one label, in all three
outputs. `bidirectional` is available in `c4-context`, `c4-container`,
`c4-component` and `deployment`. In a sequence diagram it is an error (draw the
reply as its own message), in a data flow and in a swimlane too (draw the return
as a second named flow). A two-way relation plus a second relation in the
opposite direction is `diagram_syntax`, because the pair would be drawn twice.
Mermaid `BiRel` and D2 `<->` import as one two-way relation.

### Automatic layout

`at` is optional. When no element has `at`, the diagram uses `layout: auto` and
DocForge places every element with a deterministic layered layout: longest-path
ranks over the relations (a cycle is broken at the relation that closes it, in
YAML order), persons pinned to the first rank, four barycenter sweeps with ties
in YAML order, boundary members kept contiguous inside each rank, external
elements on the far side of the boundary block (right in `TB`, bottom in `LR`),
and empty cells inserted where a straight line would pass through an element of
a middle rank. `direction: TB` (default) or `direction: LR` chooses the flow
axis; it only applies to `auto`.

A bounded repair pass then moves elements involved in a line crossing or a
boundary problem to free cells while that lowers
`1000 * crossings + 1000 * boundary problems + Manhattan relation length in
cells`, so an ordinary C4 diagram comes out without crossings.

`layout: grid` is the default when every element has `at`. Mixing placed and
unplaced elements, `layout: auto` with an `at`, or `layout: grid` without one is
the error `diagram_layout_mixed`.

```yaml
type: c4-container
layout: auto
direction: LR
elements:
  - id: api
    kind: container
    label: Payments API
    technology: Java
    description: Receives order payments
  - id: db
    kind: database
    label: Transactions DB
    technology: Azure SQL
relations:
  - from: api
    to: db
    label: Reads and writes
    technology: JDBC
```

An automatic diagram then goes through the same grid layout and the same
validation as a hand-placed one. If a line still crosses an element or two frames
overlap, the problem tells you to set `at` by hand for those elements. Freeze the
computed coordinates to adjust them:

```bash
# Print the same YAML with the computed at filled in and layout removed
uv run docforge diagram diagrams/payments.yaml --print-layout
```

### Flow arrangement

`arrange: layers` (the default) keeps the layered placement described above.
`arrange: flow` applies the reading convention instead: **inputs on the left (or
at the top), the main components to their right, and whatever they connect to
underneath.** The inputs (external systems and people that only send) take the
first column; the main line follows the flow out of each input, left to right
with `direction: LR` and top to bottom with `direction: TB`; a component that
only serves one main-line element hangs on the next row under it, and a chain
such as a handler followed by its external services stacks in order. In a
deployment diagram the same rule orders the root nodes and, inside each node,
its blocks: the node that holds the inputs goes left, the node with the most
elements beside it, and a node or external reached through one block goes under
that block's column. The placement is deterministic; the tests score it against
the layered placement on the same diagram and reject a result that is worse than
a small margin.

```yaml
type: c4-container
layout: auto
direction: LR
arrange: flow
elements:
  - {id: shops, kind: system, external: true, label: Shops, size: small}
  - {id: source, kind: container, label: Shop source, technology: Kafka, size: small}
  - {id: events, kind: queue, label: Scan events, technology: Kafka, size: small}
  - {id: service, kind: container, label: Event Normaliser, technology: Kotlin, size: wide}
relations:
  - {from: shops, to: source, label: Sends scan events to, technology: Kafka}
  - {from: source, to: events, label: Publishes scan events to, technology: Kafka}
  - {from: events, to: service, label: Consumes scan events from, technology: Kafka}
```

The parcel-tracking fixtures in `tests/fixtures/diagrams/phase13/` show both
arrangements with the same content: `application-grid.yaml` and
`infrastructure-grid.yaml` place every element by hand, and
`application-flow.yaml` and `infrastructure-flow.yaml` ask for `arrange: flow`
with no `at`. `span` needs a grid, so the flow copies keep `size` and leave
`span` to the grid copies.

### Import from Mermaid or D2

```bash
# Write diagram YAML (layout: auto, no at) ready to paste in a draft
uv run docforge diagram import architecture.mmd -o diagrams/payments.yaml
uv run docforge diagram import architecture.d2 --fenced
```

Mermaid C4 (`C4Context`, `C4Container`, `C4Component`) maps `Person`, `System`,
`Container`, `Component` and their `Db`, `Queue` and `_Ext` variants to the
element kinds, boundaries to
`System_Boundary`/`Container_Boundary`/`Enterprise_Boundary`/`Boundary`, and
`Rel*`/`BiRel` to relations (`BiRel` becomes one two-way relation). `C4Deployment` maps
`Deployment_Node(id, "label", "technology") { ... }` blocks, nested as written,
to deployment `nodes`. Mermaid `sequenceDiagram` maps `participant`/`actor`,
`->>` to `sync`, `-)` to `async`, `-->>` to `reply`, and
`loop`/`alt`/`opt`/`par`/`critical` ... `end` to fragments. Mermaid flowcharts
(`flowchart TD|LR`, `graph TD|LR`) map node shapes to kinds (`[(...)]` is a
database, `((...))` a person, everything else a container), edges to relations,
and `subgraph id [Label]` to a boundary. D2 supports `id: Label`,
`id.shape: person|cylinder|queue|rectangle`, `a -> b: label`, `a <- b`,
`a <-> b`, `a -- b`, containers such as `platform: Label { api; db }` with
`platform.api` references, and `direction: right|down`.

The type comes from the Mermaid C4 header or the sequence header; flowcharts and
D2 default to `c4-container` and `--type` overrides it. An edge without a label
becomes the relation label `uses`, because a relation always needs one.
Styling-only statements (`UpdateElementStyle`, `UpdateRelStyle`,
`UpdateLayoutConfig`, D2 `tooltip`) are ignored with a note on stderr. Any other
statement stops the import with `line N: <what is not supported>` and exit code
1, so nothing is silently dropped.

A Mermaid flowchart can also become a swimlane: each `subgraph id [Label]` is a
lane, `((...))` nodes are start or end circles (no incoming flow makes a start,
no outgoing makes an end, both makes an event), `{...}` is a decision and every
other node is a task. Every step must be declared inside a subgraph.

```bash
uv run docforge diagram import order.mmd --type swimlane --fenced
```

### Import from draw.io, PlantUML or an image

```bash
uv run docforge diagram import retouched.drawio -o diagrams/harbour.yaml
uv run docforge diagram import context.puml --fenced
uv run docforge diagram import figure.svg -o diagrams/figure.yaml
```

- **draw.io** (`.drawio`, plain or compressed pages; the first page is read). A
  file written by `docforge diagram --to drawio` keeps each element's,
  frame's and relation's fields as `docforge_*` cell data (draw.io shows them
  under *Edit Data*), so it comes back with the same elements, frames,
  relations and `at` cells after any amount of moving and recolouring in
  draw.io. Any other draw.io file is read from what it draws: containers
  become deployment nodes (or C4 boundaries with `--type`), a
  `[Kind: technology]` line names the kind, a cylinder is a database, an actor
  a person, a dashed shape external, an Azure or AWS shape from draw.io's
  sidebars becomes `icon:`, and shape centres snap to `at:` cells. Unknown
  shapes become containers with a note.
- **PlantUML** (`.puml`, `.plantuml`). C4-PlantUML macros are read like their
  Mermaid C4 twins; `!include`, `LAYOUT_*`, `SHOW_LEGEND()`, tags and other
  styling calls are skipped with a note, and aliases such as `orderApi` become
  ids such as `order-api`. A sequence diagram maps `participant`, `actor` and
  `database` (`participant "Name" as alias`, or `Name as alias`), `->` to
  `sync`, `->>` to `async`, `-->` to `reply`, `B <- A` to A's message to B, and
  `alt`/`opt`/`loop`/`par`/`group` ... `end` to fragments; `else`, notes and
  activation are left out with a note. Other PlantUML diagrams are refused.
- **Images.** Every SVG `docforge diagram` writes carries its YAML in a
  `<metadata>` element, and every PNG in an `iTXt` chunk, so importing them
  gives the YAML back byte for byte. `--no-source` leaves it out, for figures
  that must not carry their source. An SVG or PNG exported by draw.io with its
  diagram included is read through the draw.io import. Any other SVG, or a
  vector PDF, is read **approximately**: boxes, ellipses and cylinders with
  text become elements, boxes holding them frames, lines between two of them
  relations (a pill or text on the line is the label, an arrowhead sets the
  direction), and named icons `icon:`. The result is `layout: grid` and lists
  every shape it could not map as `import_unmapped`; review it.
- A **raster image** without a source is not converted by default. Use it as
  it is (`![...](figure.png)`), redraw it as YAML by hand or with an assistant,
  or read it as a **draft** with `--recognise`. Then check the result against
  the original side by side:

```bash
uv sync --extra vision            # OpenCV; also: apt install tesseract-ocr
uv run docforge diagram import whiteboard.png --recognise -o diagrams/figure.yaml
uv run docforge diagram compare diagrams/figure.yaml whiteboard.png -o compare.png
```

  Recognition reads boxes, cylinders, people, lines with their arrowheads and
  labels (in a pill or written on the line), dashed frames and the C4 key under
  the figure (which it leaves out). It is meant for clean figures drawn with
  boxes, such as C4 diagrams, not photos of whiteboards. Over the DocForge
  fixtures (`tests/recognition_corpus.py`), box figures exported at 1600 px
  give 100 % of the elements, 98 % of the labels and 91 % of the relations;
  the same figures as small JPEGs drop to about 80 %, 60 % and 40 %. Figures
  drawn with icons and no boxes (most deployment diagrams) find about a third
  of their elements and few relations: redraw those by hand. Each
  element and relation gets a `# confidence:` comment. Text read below 80 % is
  reported as `import_low_confidence`, a line with no clear arrowhead as
  `import_no_arrowhead`, and an icon that cannot be named becomes `icon: none`
  with `import_icon_unknown`. The notes name the Tesseract and OpenCV versions:
  the same image and versions give the same YAML. `tests/recognition_corpus.py`
  measures the accuracy over the DocForge fixtures.

### Swimlanes

A `swimlane` shows a process across the roles that own it. Each lane is a band
with a header column; steps sit in columns that follow the flows.

````markdown
```diagram
type: swimlane
title: Payment dispute handling
lanes:
  - {id: customer, label: Customer}
  - {id: support, label: Support}
  - {id: billing, label: Billing}
steps:
  - {id: s, lane: customer, kind: start}
  - {id: open, lane: customer, kind: task, label: Opens a dispute}
  - {id: check, lane: support, kind: task, label: Checks the order payment}
  - {id: valid, lane: support, kind: decision, label: "Valid claim?"}
  - {id: refund, lane: billing, kind: task, label: Issues a refund}
  - {id: close, lane: support, kind: task, label: Closes the case}
  - {id: e, lane: support, kind: end}
flows:
  - {from: s, to: open}
  - {from: open, to: check}
  - {from: check, to: valid}
  - {from: valid, to: refund, label: "yes"}
  - {from: valid, to: close, label: "no"}
  - {from: refund, to: close}
  - {from: close, to: e}
```
````

Kinds are `start` (circle), `end` (circle with a bold border), `task` (rounded
box), `decision` (diamond) and `event` (circle with its label below). A `task`,
`decision` or `event` needs a label. Lanes are horizontal bands in YAML order;
`direction: TB` turns each lane into a vertical band. Columns come from the
longest path over the flows (a cycle is broken at the flow that closes it, in
YAML order); an optional `at: N` on a step pins its column. Two steps in the same
lane and column are `diagram_overlap`. A flow inside one lane is a straight line;
a flow that changes lane is an elbow through the gap between columns. A flow into
a `start` or out of an `end` is `diagram_flow_direction`, and a decision with
fewer than two outgoing flows is `diagram_decision`.

`validate` also reports `diagram_line_crosses_element` when an elbow would pass
through another step, and `diagram_text_overflow` when a lane or step label does
not fit. `--print-layout` fills the computed column into every step.

### Data flow

A `dataflow` uses Yourdon/DeMarco notation: externals are rectangles with a grey
border, processes are blue ellipses that fill the cell height, and stores are open
on the right. Both are sized to their text and centred in the cell, so a store's
edges never run into a boundary label. Dashed red frames are trust boundaries.

````markdown
```diagram
type: dataflow
title: Order payment processing (level 1)
elements:
  - {id: merchant, kind: external, label: Merchant, at: [0, 2]}
  - {id: p1, kind: process, label: 1. Capture event, at: [0, 1]}
  - {id: p2, kind: process, label: 2. Price trip, at: [1, 1]}
  - {id: d1, kind: store, label: D1 Order payments, at: [1, 0]}
boundaries:
  - {id: trust, label: Company network, contains: [p1, p2, d1]}
relations:
  - {from: merchant, to: p1, label: settlement file}
  - {from: p1, to: d1, label: event}
  - {from: d1, to: p2, label: event}
  - {from: p2, to: merchant, label: invoice}
```
````

Elements use the same `at: [row, column]` grid and the same automatic layout as
C4, and every relation needs a label because it carries the data. A flow between
two stores or two externals is `diagram_dataflow_rule`: data must pass through a
process. A process with no input or no output is the same rule. The other checks
(`diagram_overlap`, `diagram_boundary_overlap`, `diagram_line_crosses_element`,
`diagram_text_overflow`) are the C4 ones.

### Capability maps

A `capability-map` draws business capabilities as nested boxes, following the
BIZBOK Guide and TOGAF levels L1 to L3 and the ArchiMate nesting convention.
Level 1 capabilities are columns, level 2 capabilities are boxes inside a
column, and level 3 capabilities sit inside a level 2 box. Every capability
takes one colour of a five-step heat scale (CMMI maturity, strategic importance
or investment) and the key under the map shows the scale.

````markdown
```diagram
type: capability-map
title: "Northwind Retail Group"
heat_scale: maturity
capabilities:
  - {id: customer, name: Customer experience, level: 1, heat: 3}
  - {id: onboarding, name: Customer onboarding, level: 2, parent: customer, heat: 2}
  - {id: identity, name: Identity verification, level: 3, parent: onboarding, heat: 4}
```
````

The layout is automatic and deterministic; there are no `at` coordinates.
`heat` on each capability is 1 to 5, and `heat_scale` is `maturity`,
`importance` or `investment`. A child is exactly one level below its parent.
A capability that cannot be reached from a level 1 root is drawn in its own
column, and `validate` reports the reason. The `capability-map` document type
generates the diagram from `data.capabilities` at `<!-- capability-map -->` and
a definitions table at `<!-- capability-definitions -->`; see
[docs/packs/architecture-capability-map.md](docs/packs/architecture-capability-map.md).

### Unit charts

A `units` chart answers "how many of what at each step" with one small square
per unit: one column per step, one row per series. It suits small integer counts
where the handover between two series is the point, such as pods moving from one
cloud to another during a cutover.

````markdown
```diagram
type: units
id: pod-shift
title: "Pods per cloud at each cutover step"
unit: "one pod"
note: "illustrative"
steps: ["0 start", "1 canary", "2 half", "3 most", "4 done"]
series:
  - {label: "Azure", counts: [4, 3, 2, 1, 0]}
  - {label: "GCP", counts: [0, 1, 2, 3, 4]}
```
````

One row per series, one column per step, and one square per unit in the series
colour. `unit` names what a square stands for and `note` is a caveat; both are
shown in the key under the grid (`= one pod (illustrative)`), which `legend:
none` hides. Up to 8 steps, 4 series and 12 units per cell, with the counts of a
series matching the steps one for one; a cell wraps to at most two rows and every
square takes the same size, chosen from the widest cell. Series take the
categorical roles of the diagram tokens in order (`series1` to `series4`), and
`tone: <role>` picks another named role (`accent`, `positive`, `warning`,
`critical`, `muted`). The layout is automatic, there are no `at` coordinates,
and the chart works in documents, full slides and condensed panels.

## Provenance and verification

Every published release includes a cryptographic provenance manifest (`manifest.json`) next to the published artifacts:

- **Reproducible builds:** DOCX, PPTX, and PDF artifacts are compiled deterministically. ZIP entry timestamps are fixed (`1980-01-01` or `SOURCE_DATE_EPOCH`), ZIP entry order is sorted, and core properties are normalized (`revision = 1`). WeasyPrint metadata dates and font subset timestamps follow `SOURCE_DATE_EPOCH` and draft frontmatter `date`.
- **Release manifest:** `manifest.json` tracks compiler version, git commit, python version, publication timestamp, profile hash, template hashes, every build input hash (`collect_inputs`), and output artifact hashes and byte counts.
- **Self-contained releases:** images, diagram imports and data files (`data:`) that sit beside the draft are copied into the release at the same relative paths and listed in the manifest's inputs, so a release can be rebuilt on its own.
- **Verification (`docforge verify`):** Rebuilds the published `draft.md` in a temporary directory and verifies that generated artifacts match the published artifacts byte-for-byte (or compares text content and page count for PDFs). It reports whether inputs have changed since release and never modifies the immutable `published/` directory. Legacy releases lacking a manifest report `no manifest` with exit code 0.

```bash
# Verify a published release by slug or directory
uv run docforge verify acme-cloud
uv run docforge verify acme-cloud -v v1
uv run docforge verify published/curriculum/acme-cloud/v1
```

## Plugins

Renderers and extractors can be provided by installed packages through the entry
point groups `docforge.renderers` and `docforge.extractors`. Only installed
packages are loaded; project files and YAML never provide executable code. A
plugin that fails to load produces a warning and does not break the CLI. A plugin
cannot silently replace a built-in format or extension: the built-in wins and a
collision warning is shown. `uv run docforge doctor` lists loaded plugins and any
plugin warnings.

---

## Multi-Agent Compatibility

- **AGENTS.md**: Standard operating instructions for Codex, OpenCode, and AGY.
- **CLAUDE.md**: Entry point for Claude Code.
- **.agents/skills/docforge-workflow**: Reusable agent skill for automated document ingestion, tailoring, and publishing.
- **Model Context Protocol (MCP)**: Native tool server (`docforge mcp`) for Claude Code, Codex, OpenCode, and Antigravity over stdio. See [docs/mcp.md](docs/mcp.md).
- **.devcontainer/**: Pre-packaged Docker container with all required system binaries (`poppler-utils`, `libreoffice`, WeasyPrint dependencies, and fonts).

## Continuous Integration

`.github/workflows/ci.yml` runs on every pull request and on pushes to `main`:

- **tests**: installs LibreOffice, Poppler, Tesseract (Spanish and English) and the fonts, then runs `docforge doctor` and `uv run pytest -q`.
- **sensitive-data**: scans the files a pull request changes for national identifiers.

`main` is protected: every change goes through a pull request, and both checks must pass before merging.

The test suite uses fictitious applications in `tests/fixtures/applications/`, so it never reads the real drafts in `workspace/`, `published/` or `resources/`.

## Sensitive Data

`scripts/pii_scan.py` finds Spanish DNI and NIE numbers (checking the control letter), Spanish and US social security numbers, IBANs, payment card numbers, and labelled passport numbers or birth dates, also inside `.docx`, `.pptx` and `.pdf` files. Phone numbers and email addresses are expected in a CV and are not blocked.

```bash
git config core.hooksPath .githooks          # block such values in every commit (once per clone)
python3 scripts/pii_scan.py --all            # check every tracked file
python3 scripts/pii_scan.py --history        # check every version in the Git history
python3 scripts/pii_scan.py --hash VALUE     # hash for .pii-allowlist, which never stores the value
```

## Running Tests
```bash
uv run pytest -v
```

### Freshness of render inputs

Each successful build records `input_sha256` per format in `.build.json` for
local draft images, configured `base_docx`/`base_pptx` templates, and the document
type's project profile (`profiles/<type>.yaml` or `.yml`). Paths are relative to
the project root; packaged base templates outside that root use relative parent
paths. Optional profile paths are recorded as absent so adding an override also
requires a rebuild. No resources are fetched over the network.

`status`, `validate`, `publish`, and `release` use this snapshot: changed or
removed inputs produce `stale_artifact` diagnostics naming the affected file.
A release checks freshness after building both documents. Old build records
without `input_sha256` keep their previous behavior until the next build. This
bookkeeping does not change rendered DOCX/PDF/PPTX content.

### Names at the start of a sentence

The evidence gate also reviews capitalized clause-initial words when they are
not ordinary words in the draft language's local Hunspell dictionary, or are
capitalized elsewhere inside the draft. Existing technical-name rules still
apply. Hunspell's native library handles inflections; no Python dependency or
network lookup is involved. The DevContainer includes `hunspell-en-us` and
`hunspell-es`. On other hosts these dictionaries and the Hunspell shared library
are optional: unavailable dictionary support produces warnings for the additional
initial-name checks, while existing evidence errors remain errors. A dictionary
is a lexical hint, not a guarantee that every ambiguous brand name is recognized.

### Phrase synonyms in offer matching

`match` recognizes the packaged groups in `src/docforge/synonyms.yaml`, including
CI/CD, English/Spanish solution architecture and microservices terminology, and
Azure DevOps aliases. An equivalent phrase can cover a requirement through the
CV or verified profile sections. Output names the phrases used with
`Matched synonym: <present phrase> ↔ <requirement phrase>`. Other missing skills,
negated claims and numeric requirements are still checked.

Extend these groups in `resources/synonyms.yaml`:

```yaml
groups:
  - [CI/CD, automated delivery]
  - [service integration, integración de servicios]
```

Overlapping groups merge transitively; multiword phrases match complete tokens,
ignoring case and accents. Each group needs at least two distinct non-empty
strings. YAML is loaded with `yaml.safe_load` and validated with pydantic; unknown
fields, non-string aliases and malformed groups produce a clear file/field error.
These equivalences affect **only `match`**. They do not add profile evidence,
change a CV, or relax the evidence gate; Limits and unconfirmed sections remain
excluded from backing claims. Review broad equivalences before adding them.
