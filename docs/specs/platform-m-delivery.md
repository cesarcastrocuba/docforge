# Platform M: clean delivery, first-class decks and initiative packages

Wave 7. The first real use of DocForge for an architect's deliverables (a cloud migration
case: a deck, an arc42 blueprint and four ADRs) showed where it falls short. The
deck had to be written by hand in python-pptx, the metadata of the files sent had to be
cleaned by hand, and the five documents were loose folders with no shared version. This wave
fixes those three gaps. It adds no document types.

| Unit | What | Branch | Agent |
|---|---|---|---|
| M1 | Clean delivery: `publish --share` and `docforge share` | `platform-m1-share` | opencode |
| M2 | First-class decks: new slide layouts and two variants | `platform-m2-deck` | agy |
| M3 | Initiative packages: one version for a set of documents | `platform-m3-initiative` | opencode |

M1 and M2 run in parallel. M3 starts in parallel on its own module and rebases on M1 before
review, because its publish step calls M1's API (see "Contract between units").

## Read first

- `AGENTS.md` (writing rules, tests, commit style) and `CLAUDE.md`.
- `docs/specs/platform-k-architecture-types.md`: its "Tests" and "Report" sections apply here.
- `src/docforge/publish/manager.py`, `src/docforge/cli/releases.py`, `src/docforge/provenance.py`.
- `src/docforge/renderers/{pptx,docx,pdf}_renderer.py`, especially `_set_metadata`.
- `src/docforge/deck.py`, `src/docforge/packs/presentation/`, the presentation part of
  `README.md` and `tests/test_diagrams_pptx.py`.
- The hand-built python-pptx deck that motivated M2 lives in the user's private workspace;
  the M2 agent is given its path separately. Do not copy its content into tests, examples
  or docs.

## Rules for every unit

- No content from `workspace/`, `resources/` or `published/` goes into the repository: they
  hold the user's private material. Examples and tests use invented, neutral content.
- Deterministic output: same input, same bytes, as the existing renderers (dates come from the
  draft, never from the clock, unless the unit says otherwise).
- English is the default language; Spanish documents translate generated labels, as the other
  packs do.
- Every new CLI option or command supports `--json` like its neighbours (`docs/json-output.md`).
- Docs: update `README.md` and the relevant `docs/` page in the same branch.
- Do not touch files another unit owns (see each unit). Shared registry files (CLI
  registration, README tables) get one-line additions only.

## Contract between units

M1 exposes this API in a new module `src/docforge/delivery.py`; M3 depends only on it:

```python
@dataclass
class ShareReport:
    source: Path
    output: Path
    format: str                 # "docx" | "pptx" | "pdf"
    removed: list[str]          # human-readable list: "speaker notes (12 slides)", "comments (3)", ...
    metadata: dict[str, str]    # the final core metadata written

def share_copy(source: Path, output: Path, *, author: str, title: str,
               date: datetime, language: str | None = None,
               keep_notes: bool = False) -> ShareReport: ...
```

M2 owns the slide rendering; M1 owns `_set_metadata` and the post-processing. M2 must not edit
the `_set_metadata` methods; M1 must not edit slide rendering.

---

## M1: clean delivery (`platform-m1-share`)

**Problem.** A built DOCX still carries python-docx's template `docProps/app.xml`
("Microsoft Macintosh Word", `Pages 1`, `Words 0`, a stale `Company`, `Template Normal.dotm`).
A PPTX carries python-pptx's `app.xml`, possibly its `dc:description` and the template
thumbnail. The PDF says `Producer: WeasyPrint 70.0` (or LibreOffice for decks). Speaker notes,
which often hold a full spoken script, ship inside the PPTX. A reviewer can see all of this.

**1. Fix the default build** (owned files: the three `_set_metadata` methods and a new helper
module `src/docforge/renderers/package_meta.py`):

- DOCX and PPTX: rewrite `docProps/app.xml` with honest values. Do not claim an application
  that did not write the file: write `Application` only when the frontmatter `application`
  field is set, else omit the element. Real
  counts (pages from the PDF build when known, else omit; words, paragraphs, slides, notes,
  hidden slides); no `Company`, no `Manager`, no `Template` path, `TotalTime` 0.
- Remove empty or default `dc:description`, `cp:keywords`, `cp:category`, `dc:subject`
  elements instead of leaving template text. python-pptx ignores `""` for description:
  delete the XML element.
- PPTX: replace `docProps/thumbnail.jpeg` with a thumbnail of the first slide when a rendered
  preview exists, else remove the thumbnail part and its relationship cleanly (the package
  must still open in PowerPoint, LibreOffice and python-pptx).
- PDF: write `Creator` and `Producer` only when the frontmatter `application` field is set
  (both get that value); otherwise remove both keys from the info dictionary and the XMP.
  pypdf writes its own `/Producer` by default: make sure it does not survive. Keep `Title`, `Author`, `Subject` (the subtitle if any), dates from the
  draft. For WeasyPrint, post-process with pypdf after rendering; same for the LibreOffice
  PDF of a deck. Keep the PDF/A or tagging the renderer already writes; do not lose bookmarks
  or links (test both).
- New optional frontmatter field `application:` (string) documented in the README.

**2. Share copies** (owned: `src/docforge/delivery.py`, `src/docforge/cli/releases.py`
additions, a new `src/docforge/cli/share.py` if cleaner):

- `share_copy()` as in the contract. For PPTX it removes speaker notes (notes slides, their
  relationships and the notes master if no slide uses it) unless `keep_notes`, and removes
  comments and comment authors. For DOCX it removes comments, their authors and custom XML
  properties. If the document holds tracked changes (`w:ins`, `w:del`), it refuses with a
  clear error instead of accepting or rejecting them silently.
  For PDF it removes annotations of type Text/Popup and any XMP that names a tool.
- `docforge share <draft-or-dir> [--out DIR] [--keep-notes] [--json]` writes clean copies of
  the built artifacts to `DIR` (default `<draft dir>/share/`), named by `final_output_stem`,
  and prints the `removed` list per file. It refuses when the build is stale
  (`artifact_problems`).
- `docforge publish --share` publishes as today and also writes `share/` inside the release
  with the clean copies; `release.json` lists them under `"share"` and the manifest and
  `SHA256SUMS.txt` include them.
- A `docforge doctor`-style check, `docforge share --check <file>`, reports traces in any
  DOCX/PPTX/PDF without changing it: tool names in app.xml/XMP/Producer, notes, comments,
  template thumbnail, template dates (1970, 2013), default authors ("python-docx",
  "python-pptx", "Steve Canny", "Microsoft Office User").

**Tests** (`tests/test_share.py`): each trace above is detected by `--check` on a fixture and
gone after `share_copy`; notes kept with `--keep-notes`; the copy opens with python-docx,
python-pptx and pypdf; a deck PDF keeps its page count; DOCX with tracked changes is refused;
`publish --share` writes the share files and lists them in `release.json` and the manifest;
deterministic bytes for the same input; `--json` shapes.

**Docs:** README "Publishing" gets a "Sending documents" subsection: what is cleaned, the
`--check` command, and the advice that one open-and-save in Word or PowerPoint is still the
most natural final pass.

---

## M2: first-class decks (`platform-m2-deck`)

**Problem.** The six layouts (`title`, `section`, `content`, `two-column`, `image`,
`closing`) cannot express what an architecture or consulting deck needs. The motivating deck
needed: a phase timeline with gates and sprints, a grid of cards (options, archetypes), a
"kicker" line above the title, a numbered appendix, a comparison table with highlighted
rows, and a version without notes.

Owned files: `src/docforge/deck.py`, the slide rendering part of `pptx_renderer.py`,
`src/docforge/packs/presentation/**`, `tests/test_deck_*.py`.

**New layouts** (`<!-- layout: … -->`), each with Markdown syntax that also reads well as
plain text, and a DOCX/PDF-independent PPTX rendering built from the template's theme colours
and fonts (brand tokens), never hard-coded colours:

1. `timeline`: phases across the slide with week ranges, optional gate markers and an
   optional row of items per phase.
   ```markdown
   <!-- layout: timeline -->
   # Four phases, six gates, twelve weeks
   - Assess | W1–2 | gate G1: inventory, risks
   - Plan | W2–5 | gate G2: landing zone, pipelines
   - Deploy | W4–12 | gates G3–G5: Dev, Test, Prod
   - Optimize | after W12 | gate G6: cost, egress
   ```
   Fields per item: `name | span | gate (optional) : details (optional)`. Overlapping spans
   are allowed and drawn as overlapping bars on a shared week axis when spans are numeric
   (`W1–2`, `W4-12`, `M1–3`, `Q1–Q2`); otherwise phases are evenly spaced chevrons.
2. `cards`: two to six cards in a grid; each card is a `##` heading with up to four bullets.
   An optional `{.highlight}` after a heading marks the recommended card (accent border).
3. `comparison`: a Markdown table where a row starting with `**` or marked `{.highlight}` is
   highlighted; first column bold; columns sized by content (reuse
   `calculate_column_widths`).
4. `kicker`: not a layout but an optional line `Kicker: Delivery approach` on any slide,
   drawn small and in the accent colour above the title.
5. `appendix`: a section divider that starts appendix numbering: slides after it are numbered
   `A1, A2…` in the footer and listed by an optional `<!-- appendix-index -->` slide.

**Variants.** Frontmatter `variants: [full, share]` (default `[full]`).
`docforge build` writes `draft.pptx`/`draft.pdf` (full, with notes) and, when `share` is
listed, `draft.share.pptx`/`draft.share.pdf` without speaker notes and without slides marked
`<!-- private -->`. The share variant calls M1's cleaning when M1 is merged; until then it
only strips notes and private slides. `validate` checks both variants.

**Overflow and previews.** Every new layout reports overflow through the existing
measurement (`fc-match` + Pillow) and appears in `validate` previews. A timeline with more
than six phases, or cards with more than six items, is a validation error with a hint.

**Example.** Add `examples/presentation/architecture-deck/` (invented content: a fictitious
"order service moves from VMs to Kubernetes" case) using every new layout, built in CI.

**Tests** (`tests/test_deck_layouts.py`): parsing of each syntax including malformed input
(clear error with line number), rendering produces the expected shapes and text, theme
colours come from tokens, Spanish labels, appendix numbering, the share variant has no
notes slides and no private slides, overflow errors, deterministic bytes.

**Docs:** README presentation section and `docs/packs.md`: each layout with its syntax.

---

## M3: initiative packages (`platform-m3-initiative`)

**Problem.** A real initiative produces several documents that travel together: a deck, a
SAD, ADRs, a risk register. Today each is versioned and published alone, a shared assumption
lives in several places, and "v0.2 after the meeting" means editing five folders by hand.

Owned files: new package `src/docforge/initiative/`, new `src/docforge/cli/initiative.py`,
one-line registration in the CLI, `tests/test_initiative_*.py`, `docs/initiatives.md`.

**Manifest.** `workspace/initiative/<slug>/initiative.yaml`:

```yaml
title: Order service platform move
version: 0.1.0
status: draft            # draft | review | approved
owner: A. Architect
date: 2026-11-26
members:                 # paths relative to the project root; order = package order
  - path: workspace/presentation/order-move/
    role: deck
  - path: workspace/sad/order-move/
    role: blueprint
  - path: workspace/adr/0001-keep-the-broker/
  - path: workspace/adr/0002-runtime/
assumptions: assumptions.yaml   # optional, relative to the manifest
changelog: CHANGELOG.md         # optional, generated if absent
```

Validate it with a JSON schema in the package (like the other schemas in the repo).

**Assumptions register.** `assumptions.yaml`, a list of:
`id` (`A-01`), `statement`, `status` (`assumed | confirmed | corrected | retired`),
`owner`, `source` (who or what confirmed or corrected it, required unless `assumed`),
`date`, `correction` (required when `corrected`: what is true instead), `affects` (ids of
members' ADRs as `ADR-0003`, or member paths). Unknown `affects` references are errors
(reuse `get_known_adr_ids`).

**Commands** (`docforge initiative …`, all with `--json`):

- `new <slug> --title … [--from <member>…]`: scaffold the folder, manifest and an empty
  assumptions file.
- `status <slug>`: a table of members (type, title, own version or status, build fresh or
  stale, validate result) and assumptions by status.
- `build <slug>` / `validate <slug>`: run build or validate on every member in order, stop at
  the first failure unless `--keep-going`; validate also checks the manifest, the
  assumptions and the consistency rules below.
- `bump <slug> --minor|--major|--patch -m "notes"`: raise the package version, write the
  new version into every member's frontmatter `version` field where the type has one (leave
  others), and append a changelog entry: date, version, notes, assumptions whose status
  changed since the last entry, and members whose draft changed (by hash, recorded in
  `.initiative-state.json` next to the manifest).
- `publish <slug> [--share]`: publish every member (existing `ReleaseManager`), then write
  `published/initiative/<slug>/v<N>/` with `initiative.json` (version, members with their
  release paths and hashes), the changelog, the assumptions register rendered as a short
  PDF/DOCX annex (generic pack), a combined PDF (`<slug>.pdf`: members in order, each
  starting on a new page, with PDF bookmarks per member, built with pypdf) and, with
  `--share`, the M1 clean copies of every member plus a clean combined PDF. Plus manifest and
  `SHA256SUMS.txt` via `provenance.py`.

**Consistency rules (validate).** Errors: a member path that is not a buildable draft; a
duplicate member; an `affects` reference that does not resolve. Warnings: a member whose
frontmatter `version` differs from the package version; a member whose `status` is more
advanced than the package's; an assumption `corrected` but an affected ADR's draft unchanged
since the correction date (by the state file); a stale member build.

**Not in this unit** (write them under "Later" in `docs/initiatives.md`): shared facts
referenced across documents, cross-document contradiction checks, and an MCP surface.

**Tests:** schema errors with clear messages; every command on a fixture initiative built
from invented content (one presentation, one SAD, two ADRs) in a temporary project;
`bump` writes versions and changelog correctly; consistency warnings fire and stay quiet
when they should; `publish` output layout, bookmarks in the combined PDF, `--share` uses
`share_copy`; `--json` shapes.

**Docs:** `docs/initiatives.md` (the workflow: v0.1 before a meeting, assumptions confirmed or
corrected after it, `bump`, `publish --share`) and a README row and command list entry.

---

## Report (every unit)

When done, write `REPORT.md` at the worktree root (not committed) with: what was built, files
touched, test results (`uv run pytest -q` summary line), anything in this spec you could not
do or changed and why, and screenshots or paths of rendered outputs a reviewer should open.
Commit with conventional messages on the unit's branch; do not push and do not open a PR.
