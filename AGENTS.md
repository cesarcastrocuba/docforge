# Universal Agent Guidelines for DocForge

Welcome to **DocForge** (`docforge`). This repository provides an end-to-end, deterministic document pipeline designed specifically for coding agents (**Antigravity / AGY, Claude Code, OpenCode, and Codex**).

## Core Principles

1. **Zero LLM Token Ingestion**: Never paste raw PDFs or binary documents into agent context windows. Run `uv run docforge ingest` to convert incoming files in `resources/<domain>/raw/` into clean, deterministic Markdown under `resources/<domain>/normalized/`. The hand-written `resources/<domain>/profile.md` is the working summary of those sources; `ingest` warns when its `sources` map no longer matches the manifest.
2. **Markdown as Intermediate Representation (IR)**: AI agents draft, iterate, and customize resumes and cover letters in standard Markdown with YAML frontmatter under `workspace/<domain>/<job-offer-slug>/draft.md`. Each offer has its own `workspace/<domain>/<job-offer-slug>/offer.md`.
3. **Deterministic Compilers & Strict QA**:
   - `uv run docforge build <workspace_dir>` compiles Markdown into ATS-compliant `.docx` and styled `.pdf`.
   - `uv run docforge validate <workspace_dir>` checks for unresolved placeholders (`{{...}}`, `[TODO]`), empty content, page overflow limits in PDF and DOCX, and fails if an artifact is missing or older than its draft or template (tracked in `.build.json`).
   - `uv run docforge publish <workspace_dir>` creates an immutable release tag (`v1`, `v2`, ...) under `published/<domain>/<job-offer-slug>/`. The domain comes from `doc_type` (override with `-d`), files get a final name such as `Jane_Doe_CV_Acme_Cloud_Services.pdf`, and content identical to the latest version is rejected unless `--force` is given.
4. **One-Step Applications**: `uv run docforge new` scaffolds the CV and cover letter together, `uv run docforge release` builds, validates and publishes both or neither, and `uv run docforge status` reports the latest release and whether the build is stale.

All commands discover the project root by walking up from the current directory, so they behave the same from the root or any subdirectory. Explicit `--templates` and `--dir` options still take priority.

## Sensitive Data and Tests

- Never write national identifiers, social security numbers, birth dates, home addresses, bank or card numbers into any tracked file. The pre-commit hook (`git config core.hooksPath .githooks`) and CI run `scripts/pii_scan.py` to block them.
- Tests use the fictitious applications in `tests/fixtures/applications/`. Never make a test read `workspace/`, `published/` or `resources/`.
- Changes reach `main` only through a pull request whose CI passes.

## Code Layout

- The CLI is the pack `src/docforge/cli/`. `common.py` holds the Typer app, the console and the shared helpers. Each command lives in the module for its area (`environment`, `authoring`, `documents`, `releases`, `applications`) and is registered in `cli/__init__.py`, which fixes the order shown by `docforge --help`. Pack commands name the core command they follow, so that order stays stable.
- Domain knowledge lives in `src/docforge/packs/<name>/`: document types, frontmatter fields, profiles, templates, scaffolds and optional commands and checks. The core stays generic; see `docs/concepts/packages.md` and `docs/packs/authoring.md`.
- A name that starts with `_` is private to its module. When another module needs it, give it a public name in the module that owns it, or move it to a shared module such as `renderers/base.py`. Tests may still exercise a module's private helpers directly.

## Source Reading Policy

When tailoring a document, read only:

1. `resources/curriculum/profile.md` (the curated, hand-written profile).
2. The offer file for that application: `workspace/<domain>/<job-offer-slug>/offer.md`.

Do **not** load every file under `resources/<domain>/normalized/` into the agent context. Those files are the deterministic ingestion cache, not the drafting source. Consult the raw originals in `resources/<domain>/raw/` only when a specific fact needed for the draft is missing from the profile or the offer.

An application has one offer. `workspace/curriculum/<job-offer-slug>/offer.md` also serves the cover letter, so there is no need to copy it.

## Writing Rules

These rules apply to every CV and cover letter. Never add data the profile does not support.

1. **Facts before adjectives.** Prefer what happened, with its scale and outcome, over how good it was.
2. **Evidence is enforced.** `validate` and `publish` fail on any figure, month and year, company, technology or contact detail in a draft that is not in `profile.md`. If it is true, add it to the profile with the user's confirmation. Never move an item out of "Por confirmar" or "Limits" without it. A term from "Limits" may appear only in a sentence that denies it. Use `evidence_allow` in the frontmatter only for wording that is not a claim, such as a translated job title; each use is shown as a warning.
3. **Ask for what only the user knows.** Before drafting a cover letter, ask for one real episode and why this company. Never invent them or fill them in from the offer.
4. **Do not rewrite from scratch.** Start each new version from the latest draft and change only what the offer or the user requires.
5. **Style is reviewed, not scored.** Run `uv run docforge lint <workspace_dir>`, which only warns. It uses `resources/voice.md` when available. Do not add an AI detector or chase a score.
6. **Keep the evidence check on.** Never disable it for CVs or cover letters in a project profile, or change a draft's `doc_type` to avoid it.
7. **The user has the last word.** End every document by asking the user to read it aloud and make their corrections.

## Quick Command Reference

```bash
# Diagnostic check
uv run docforge doctor

# Ingest new or modified raw files (warns if profile.md drifts from the manifest)
uv run docforge ingest --domain curriculum

# Re-extract every source even when its hash is unchanged
uv run docforge ingest --domain curriculum --force

# Convert any supported file to Markdown (no project needed)
uv run docforge convert notes.pdf
uv run docforge convert notes.pdf -o notes.md --force

# Review writing habits (warnings only)
uv run docforge lint workspace/curriculum/acme-cloud/

# Measure your own texts, written without AI, into resources/voice.md
uv run docforge voice notes.docx letter.pdf --lang es

# Create both drafts for one offer from resources/contact.yaml
# (copy resources/contact.example.yaml to resources/contact.yaml first)
uv run docforge new acme-cloud --company "Acme Cloud Services" --role "Principal Architect" --lang en
# English is the default language; pass --lang es for a Spanish draft.

# Scaffold any other pack document type (proposal, adr, sad, generic, ...)
uv run docforge new payments-platform --type sad --lang en
uv run docforge new use-postgresql --type adr --lang en   # writes workspace/adr/NNNN-use-postgresql/

# Build DOCX and PDF artifacts
uv run docforge build workspace/curriculum/<job-offer-slug>/

# Render diagram blocks in a draft to SVG, or validate them only with --check;
# --print-layout prints each diagram with its automatic layout and orientation
uv run docforge diagram workspace/curriculum/<job-offer-slug>/draft.md
uv run docforge diagram diagrams/payments.yaml --print-layout

# Sync an optional icon pack into the cache (never committed); list and inspect
uv run docforge icons sync azure --accept-terms
uv run docforge icons list azure --search kubernetes
uv run docforge icons show azure/aks
```

Diagram YAML follows the [C4 model notation](https://c4model.com/diagrams/notation):
`legend: auto|none` draws the key, `kind` types a boundary (and nested boundaries
are allowed in `c4-container`/`c4-component`), `shape` picks a container icon
(`web-browser`, `mobile-app`, `folder`, `bucket`, `terminal`), `icon: <pack>/<name>`
names a vendor icon and `icons:` pins a release per pack, and the notation
warnings `diagram_vague_label`, `diagram_missing_description` and
`diagram_missing_technology` are reported but never fail a build. `style: classic`
(the default) keeps the filled boxes; `style: outline` draws white shapes with a
coloured outline, and `diagram_style: outline` in the draft front matter applies
it to every diagram unless a diagram sets its own `style`.

```bash
# Validate draft & build quality (page bounds, zero placeholders, PNG previews)
uv run docforge validate workspace/curriculum/<job-offer-slug>/

# Check PDF and DOCX readability for ATS parsers (also enforced by validate and publish)
uv run docforge ats-check workspace/curriculum/<job-offer-slug>/

# Publish immutable version
uv run docforge publish workspace/curriculum/<job-offer-slug>/ --notes "Tailored for Acme Corp Senior Architect"

# Build, validate and publish the CV and cover letter together (all or nothing)
uv run docforge release <job-offer-slug> --notes "Tailored release"

# Show the latest published version and whether each build is stale
uv run docforge status

# Compare offer requirements with CV wording and verified profile sections (no score)
uv run docforge match <job-offer-slug>

# Record an application event; without options, show the slug's history
uv run docforge track <job-offer-slug> --sent v6 --to "Acme recruiting" --status interview
uv run docforge track <job-offer-slug>

# Read-only diff of published drafts (omit --domain to compare both domains)
uv run docforge diff <job-offer-slug> v5 v6 --domain curriculum

# Optional plain text for application forms; the default remains docx,pdf
uv run docforge build workspace/curriculum/<job-offer-slug>/ -f docx,pdf,txt

# Deterministic interview questions and profile-line citations; --force to replace
uv run docforge prep <job-offer-slug>

# Run automated test suite
uv run pytest -v
```

## Contact Details

`docforge new` reads `resources/contact.yaml` and fails with an actionable message if it is missing or incomplete. Required fields: `name`, `email`, `phone`. Optional fields: `location`, `linkedin`, `github`. A fictional template lives in `resources/contact.example.yaml`; copy it to `resources/contact.yaml` and replace the values.

## Frontmatter Schema (`draft.md`)

```yaml
---
title: "Jane Doe"
subtitle: "Staff Solutions Architect & Cloud Specialist"
author: "Jane Doe" # optional; DOCX and PDF metadata. Defaults to title in CVs and letters, contact.name otherwise
doc_type: "curriculum" # any available profile: curriculum, cover_letter, generic, or a project profile
language: "es" # or "en"
template: "modern" # resolves to templates/<doc_type>/modern.html or the pack template
target_company: "Acme Cloud Services"
target_role: "Principal Architect"
max_pages: 2 # optional validation limit
output_name: "Jane_Doe_CV" # optional published file name, without extension
contact:
  email: "jane.doe@example.com"
  phone: "+34 600 000 000"
  location: "Madrid, Spain (Remote)"
  linkedin: "linkedin.com/in/janedoe"
  github: "github.com/janedoe"
version_notes: "Initial tailored draft"
---

## Resumen Profesional
...
```

Unknown frontmatter fields and templates that do not exist are errors.

## Document Profiles

`doc_type` is a profile name, not a closed enum. Built-in profiles live in
`src/docforge/packs/<name>/profiles/`: `curriculum`, `cover_letter`, `generic`, `proposal`,
`presentation`, the architecture types: `adr`, `sad`, `rfc`, `tech-eval`, `tco`, `roadmap`, `arch-review`, `interface-spec`, `principles`, `capability-map`, `lld`, `readiness`, `migration-plan`, `bcdr`, `arch-vision`, `arch-contract`, `app-portfolio`, `data-architecture`, `postmortem`, `reference-arch`, `risk-register`, `domain-model`, `quality-scenarios`, `gap-analysis`, `value-stream`, `tech-debt-register`, `tech-standards`, `business-case`, `api-guidelines` and `operating-model`, and the security types: `threat-model`, `control-matrix`, `security-requirements`, `detection-spec`, `ir-playbook`, `exercise-plan`, `incident-report`, `disclosure-policy`, the AI types `ai-impact-assessment` and `agent-mandate`, and the learning types `flashcards`, `quiz`, `study-guide`, `briefing`, `executive-summary` and `infographic` (see [docs/packs/authoring.md](docs/packs/authoring.md),
[docs/packs/architecture/index.md](docs/packs/architecture/index.md) [docs/packs/security/index.md](docs/packs/security/index.md), [docs/packs/ai/index.md](docs/packs/ai/index.md) and [docs/packs/learning/index.md](docs/packs/learning/index.md)). Add
`profiles/<type>.yaml` at the project root to add a type or override a built-in;
project data is deep-merged over the built-in profile of the same name (or over
`generic` for a new type). Profiles are validated with a pydantic model that
forbids unknown fields, and a bad profile names the file and field.

A profile declares:

- `required_frontmatter`: fields that must be present in every draft of that type.
- `docx.styles` and `docx.themes`: the DOCX block styles and named themes. The
  bundled themes are `modern`, `executive`, and `two-column` (for proposals).
- `docx.base_docx` (or `base_docx`): optional path to a custom base `.docx` template
  (within the pack or relative to project root). `DocxRenderer` opens this file
  and preserves its page setup, logos, headers, and footers.
- `base_pptx`: optional path to a base PowerPoint template for presentations.
- `default_formats`: list of formats compiled by default (`[docx, pdf]` or `[pptx, pdf]`).
- `default_template`: used when the draft omits `template`.
- `closing`: closing lines by language, for profiles with `signature: true`.
- `checks`: which optional gates run (`ats`, `evidence`, `lint`, `language`, `proposal`, `deck`).
  `generic` disables all; CVs and letters enable application checks; proposals enable `proposal`; presentations enable `deck`.
- Output and layout flags: `letter`, `signature`, `recipient`,
  `keep_role_date_with_next`, `author_from_title`, `tagged_pdf`,
  `ats_sections_and_jobs`, `display_title`, `file_label`, `contact_keys`,
  `ats_contact_keys`, `required_contacts`, `cover_page`, `table_of_contents`,
  and `section_numbering`.

### Commercial Proposals (`proposal`)

Proposals generate professional, branded documents in Word and PDF:

- **Required Frontmatter**: `client`, `reference`, `date` (`YYYY-MM-DD`), and `valid_until` (`YYYY-MM-DD`).
- **Layout & Structure**: Cover page with metadata, pre-populated Table of Contents (real TOC field in DOCX, `target-counter` in PDF), automated section numbering (`1.`, `1.1.`, `1.1.1.`), and styled tables with page-repeating headers (`tblHeader`). The cached DOCX TOC entries carry real page numbers measured from a temporary LibreOffice conversion; if `soffice` is unavailable or fails, the field is left for Word to update and the build warns.
- **Two-Column Theme**: Setting `template: two-column` generates a 2-column body while maintaining the cover page and table of contents in a single column in both PDF and DOCX. CVs and cover letters strictly reject `two-column`.
- **Images**: Local images referenced relative to the draft are embedded in DOCX and PDF. Remote URLs and references outside the project root are strictly rejected.
- **Financial Validation**: Table rows marked `Total` / `TOTAL` / `Importe total` are checked against column sums across both European (`1.200,50 €`) and English (`$1,200.50`) formats. Total amounts cited in prose must match the table total. Indeterminate numbers emit warnings without blocking validation.
- **Custom Template**: The packaged base lives only in `src/docforge/packs/proposal/templates/proposal/base.docx`. Override it with your own `templates/proposal/base.docx` in the project, or set `docx.base_docx: path/to/template.docx` in `profiles/proposal.yaml`. The same applies to `src/docforge/packs/presentation/templates/presentation/base.pptx` and `base_pptx`. The reproducible generator lives at `scripts/generate_proposal_template.py`.
- **Publication**: Releases are published to `published/proposal/<slug>/vN/` with the profile label and client in the file name.

### Presentations (`presentation`)

Presentations compile Markdown drafts into PowerPoint (`.pptx`) and PDF:

- **Scaffolding (`docforge deck`)**:
  ```bash
  uv run docforge deck <slug> --topic "..." [--from file1.pdf --from file2.docx] [--ocr] [--ocr-lang spa+eng] [--structured] [--lang es] [--slides N]
  ```
  Requires `--topic`, `--from`, or both. Converted materials are saved under `material/` with a manifest (`manifest.json` tracks sha256, character count, and whether `--ocr`, `--ocr-lang`, or `--structured` extraction options were used). A `brief.md` file summarizes the topic, requirements, and sources. `draft.md` contains a valid skeleton with `[TODO]` markers. If scanned materials lack a text layer, `docforge deck` suggests `--ocr`. Existing files are never overwritten.
- **Slide Authoring**:
  - Slides are separated by `---`.
  - Layout per slide: `<!-- layout: title|section|content|two-column|image|closing -->` (default: `content`).
  - Speaker notes follow a `Note:` line.
  - Two-column slides divide content with a `<!-- column -->` line; without one, the text is split in half.
  - `Source:` lines appear at the foot of the slide. Lists can nest by indenting two spaces; `**bold**`, `*italic*`, `` `code` `` and `[text](url)` work inline.
  - A slide must not lose content: a table goes alone on its slide, a slide has at most one image, and `title`, `section`, `closing` and `two-column` take text only. Anything else fails validation.
  - One idea per slide; titles state the conclusion; detailed narrative goes into speaker notes.
  - **Tables & Column Formatting**: Markdown table alignment (`:---`, `:---:`, `---:`) is preserved per cell. Column widths are distributed proportionally to cell content (with minimum and maximum bounds) rather than equal widths. Numeric columns without explicit alignment default to right alignment.
  - **Native PowerPoint Charts**: Preceding a Markdown table with `<!-- chart: bar|column|line|pie -->` renders it as a native PowerPoint chart (`CategoryChartData`). The first column specifies categories, and subsequent columns specify data series. English (`$1,200.50`) and European (`1.200,50 €`) number formats are supported. `pie` charts strictly require a single series. Charts are compiled deterministically with normalized timestamps.
- **Evidence & Fact Integrity**:
  - When `material/` is provided, every figure and date must appear in `material/` or `brief.md`. Missing facts fail validation. Proper names absent from material emit warnings.
  - When authoring from a topic only without material, figures emit a warning unless the slide cites its source with a `Source:` line.
- **Quality Gates (`deck` check)**:
  - Fails on unresolved placeholders, unknown layouts, missing/remote/out-of-project images, content the layout cannot show, or text that overflows the real box and theme font of the template. Overflow is measured with Pillow using the font resolved from the template theme with `fc-match`; when the font cannot be resolved, it falls back to estimated widths and warns once.
  - Warns on slides with excessive bullets (>6) or words (>60), or when the slide count diverges significantly from requested.
  - Generates PNG previews per slide using LibreOffice and `pdftoppm`.
- **Publication**: Publishes immutable releases to `published/presentation/<slug>/vN/` containing `.pptx` and `.pdf`.

### OCR and Structured PDF Extraction

- `docforge convert <file> --ocr [--ocr-lang spa+eng]` and `docforge ingest --ocr`: rasterizes pages without a text layer using `pdftoppm` and extracts text with Tesseract. Pages with existing text preserve their text layer untouched.
- `docforge convert <file> --structured` and `docforge ingest --structured`: parses PDF XML structure from `pdftohtml -xml` to generate Markdown with headings (by font size hierarchy) and tables (by column alignment). Indeterminate sections remain plain text.
- Without flags, ingestion and conversion behave identically to previous versions, byte-for-byte.

Minimal custom profile (`profiles/custom_report.yaml`):

```yaml
required_frontmatter: [title, target_company]
default_template: modern
checks:
  ats: false
  evidence: false
  lint: false
  language: false
  proposal: false
```

Omitted fields inherit from the built-in profile with the same name, or from
`generic` for a new type, so `docx.styles` and `docx.themes` only need to be
declared when they differ.

The bundled `packs/generic/templates/generic/modern.html` renders arbitrary Markdown. A custom
type without its own template falls back to the generic template with the same
name. `docforge convert <file> [-o output.md] [--force]` turns PDF, DOCX, DOC,
TXT or Markdown into Markdown without needing a project; it refuses to overwrite
unless `--force` is given.

Long-document features (cover, document control, TOC depth, lists of figures and
tables, caption numbering, `@fig-`/`@tbl-`/`@sec-`/`@ann-` cross-references,
glossary, annexes and required sections) are opt-in per profile or frontmatter;
see [docs/guides/long-documents.md](docs/guides/long-documents.md). Fix every `xref_unknown`,
`xref_duplicate` and `section_missing` error that `validate` reports.

## Plugins

Renderers and extractors can be supplied by installed packages through entry
points, in the groups `docforge.renderers` and `docforge.extractors`. Only
installed packages are loaded: never project files or YAML. A plugin that fails
to load produces a warning and never breaks the CLI. A plugin cannot replace a
built-in format or extension; the built-in wins and a collision warning is shown.
`docforge doctor` lists the loaded plugins and any plugin warnings.

## Application Utilities

`match` uses `find_offer` and lexical term/number matching. It reports covered CV
wording, profile-backed omissions and absent requirements without a score.
**Limits** and **Por confirmar** never provide profile evidence; Limits terms are
marked **NOT CLAIMABLE**. Negated statements do not count as coverage. This does
not replace `validate` or infer semantic equivalence between paraphrases.

`track` appends history in `published/applications.yaml`; it does not send anything.
Recording requires `--sent`, `--to` and `--status`. The version must already exist
in `published/curriculum/<slug>/` or `published/cover_letter/<slug>/`. `--date`
accepts `YYYY-MM-DD` and defaults to today; `--notes` is optional. `status` shows
the latest appended sent version and state. `diff` is read-only and requires both
requested versions in each selected domain.

TXT is optional and tracked with source and content hashes. `publish`/`release`
copy it under the final name only when fresh, omitting stale or modified exports.
Rebuild with `-f docx,pdf,txt` to refresh it. Workspace TXT files are ignored;
`offer.md` remains versioned.

Language consistency is warning-only for CVs and letters. English/Spanish prose
detection requires at least 50 words and a strong stopword signal; short texts
are not guessed. Mixed standard headings and unambiguous month names also warn.

DOCX `modern` and `executive` use explicit `BlockStyle` variants while retaining
the same text, real headings/lists and deterministic output. Custom HTML themes
need a corresponding DOCX variant; HTML CSS is not imported into Word.

`prep` quotes numeric/named claims and supporting verified profile lines, with
fixed question templates. Unsupported claims remain flagged; no facts are added.
It writes only `interview-prep.md` and never overwrites without `--force`.

## Build Input Freshness

Every format's `.build.json` entry snapshots local draft images, profile base
DOCX/PPTX templates and project profile YAML paths in `input_sha256`, relative to
the project root. Changed, deleted or newly added optional profile inputs require
rebuilding; diagnostics name the input. External packaged bases may use relative
parent paths. Legacy records without this field are not made stale merely by
its absence. The same check gates status, validation, publishing and release.

## Sentence-Initial Evidence

Capitalized clause-initial words become name candidates when absent from the
language's local Hunspell lexicon or capitalized mid-clause elsewhere in the
same draft. Names already supported by the profile remain accepted. Missing
Hunspell dictionaries/libraries produce warnings for these additional checks;
existing technical/name checks retain their error severity. The DevContainer
installs English and Spanish dictionaries. No network lookup is performed.

## Match Synonyms

`match` loads packaged phrase groups from `src/docforge/synonyms.yaml` and appends
project groups from `resources/synonyms.yaml` (`groups: [[phrase, equivalent]]`).
Overlapping groups merge; complete multiword phrases match ignoring case/accents.
The CLI shows which phrase equivalence covered a requirement. Pydantic rejects
unknown fields and invalid groups after safe YAML loading. This feature is
restricted to `match`; never use these groups to bypass evidence validation or
to promote content from Limits or Por confirmar into verified profile facts.
