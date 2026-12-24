# Write your own pack

A pack is the unit of domain knowledge. The core (IR, renderers, diagrams, data,
brand, evidence, provenance, publishing, API) stays generic; each domain declares
its document types, frontmatter fields, profiles, templates, scaffolds and
optional commands and validation checks. A new domain, including a third-party
one, plugs in without a core edit.

## Anatomy

```
packs/<name>/
  pack.yaml                   # name, version, description, doc types, resources
  profiles/<doc_type>.yaml    # one validated profile per document type
  templates/<doc_type>/...    # HTML templates and optional base.docx / base.pptx
  scaffolds/<doc_type>.md     # what `docforge new` writes, as a Jinja template
  fields.py                   # optional: pydantic model of the extra frontmatter
  commands.py                 # optional: register Typer commands
  checks.py                   # optional: extra validation checks
  preprocess.py               # optional: Markdown transforms before rendering
  hooks.py                    # optional: data columns, record numbers, new-draft defaults
```

What the core reads from `pack.yaml` beyond the fields below, and the functions
`hooks.py` may define, is the pack API: see [pack-api.md](pack-api.md). The core
never imports or names a concrete pack; `tests/test_pack_boundary.py` enforces it.

The built-in packs live in `src/docforge/packs/`: `curriculum` owns `curriculum`
and `cover_letter`, `proposal` owns `proposal`, `presentation` owns `presentation`,
`architecture` owns `adr`, `sad`, `rfc`, `tech-eval`, `tco`, `roadmap`, `arch-review`, `interface-spec`, `principles`, `capability-map`, `lld`, `readiness`, `migration-plan`, `bcdr`, `arch-vision`, `arch-contract`, `app-portfolio`, `data-architecture`, `postmortem`, `reference-arch`, `risk-register`, `domain-model`, `quality-scenarios`, `gap-analysis`, `value-stream`, `tech-debt-register`, `tech-standards`, `business-case`, `api-guidelines` and `operating-model` (see [packs/architecture.md](architecture/index.md)),
`security` owns `threat-model`, `control-matrix`, `security-requirements`, `detection-spec`, `ir-playbook`, `exercise-plan`, `incident-report` and `disclosure-policy` (see [the security pack](security/index.md)),
`ai` owns `ai-impact-assessment` and `agent-mandate` (see [the AI pack](ai/index.md))
and `generic` owns `generic`. Long-document features such as numbered captions and
required sections are pack-independent; see [long-documents.md](../guides/long-documents.md).

### `pack.yaml`

```yaml
name: proposal
version: 1.0.0
description: Commercial and technical proposals
doc_types: [proposal]
default_doc_type: proposal
resources: resources/proposal
```

`application: true` marks the pack whose document types form one application (a CV
and a letter). `docforge new`, `docforge release`, `track` and `diff` use it, so
they no longer carry a hard-coded list of domains.

### `fields.py`

`DocumentFrontmatter` keeps only the generic fields. A domain adds its own with a
pydantic model named `FIELDS`:

```python
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class ProposalFields(BaseModel):
    model_config = ConfigDict(extra="forbid")
    client: Optional[str] = Field(None)
    reference: Optional[str] = Field(None)
    valid_until: Optional[str] = Field(None)


FIELDS = ProposalFields
```

The draft is validated against the generic model merged with the fields of its
document type. A field moved to a pack is therefore accepted for that type and
rejected, with an unknown-field error, for another. `date` stays generic because
provenance uses it. A document type declared only by a project
`profiles/<type>.yaml` has no pack and accepts the generic fields only.

### `templates/`

A project `templates/` folder is still the override location and is checked first.
A file missing there falls back to the document type's pack, and a type whose pack
ships no template folder borrows the `generic` pack's templates. Keep the
`base.docx` or `base.pptx` a profile points at inside its pack
(`templates/<doc_type>/base.docx`); a project copy still wins.

### `scaffolds/`

The scaffold is the whole Markdown draft, with Jinja placeholders. The renderer
provides `contact`, `contact_fields` (the contact mapping without the person's
name), `company`, `role`, `language` and `spanish`, plus two filters:

```markdown
---
{{ {
  "title": contact.name,
  "doc_type": "memo",
  "language": language
} | yaml_dump -}}
---

# {{ "Nota" if spanish else "Memo" }}: {{ company }}
```

`yaml_dump` keeps frontmatter byte-identical to the rest of DocForge;
`json` quotes a value the way YAML double quotes do. Only packs with
`application: true` are scaffolded by `docforge new`; the presentation pack's
`scaffolds/presentation.md` is used by `docforge deck`.

`docforge new <slug> --type <doc_type>` creates one draft. For the application
types it renders that pack scaffold; for a long-document type such as `proposal`
it writes one heading per `sections` entry of the profile. Frontmatter keys the
doc type does not accept (for example `target_company` on a proposal) are never
written, because the pack fields decide what the draft may declare.

### `commands.py`

Commands are declared as `PackCommand` values with the core command they follow,
so `docforge --help` keeps a stable order:

```python
from docforge.packs import PackCommand


def commands():
    from mypack.cli import audit

    return [PackCommand("audit", audit, after="status")]
```

A command without `after` is listed after the core commands. A pack cannot
register a command name another pack already uses.

### `checks.py`

Extra validation runs after the profile gates. `checks` returns callables that
receive `ir`, `output_dir`, `root`, `report` and `generate_previews`:

```python
def check(*, ir, output_dir, root, report, generate_previews=True):
    if not ir.profile.checks.proposal:
        return
    from docforge.validate.proposal import ProposalValidator

    ProposalValidator().check(ir, root, report)


CHECKS = [check]
```

A check decides from the profile flags whether it applies; the core no longer
knows that a proposal or a deck exists.

### Cover fields in Word

The PDF cover comes from the pack's HTML template, so it can show any field. The
Word cover is built by the core renderer. A fields model can expose a
`cover_meta` property: a mapping of localized label to value, which the Word
cover lists after the title.

```python
class ReviewFields(BaseModel):
    method: str = "atam"
    language: str = "en"

    @property
    def cover_meta(self) -> dict[str, str]:
        label = "Método" if self.language.startswith("es") else "Method"
        return {label: self.method.upper()}
```

### `preprocess.py`

A pack can rewrite the draft body before every renderer and `validate` see it,
for example to expand a marker into a generated table. `PREPROCESSORS` lists
callables that run in order, after data binding:

```python
def expand_index(*, markdown, frontmatter, draft_path, root=None):
    if frontmatter.doc_type != "sad":
        return markdown
    return markdown.replace("<!-- adr-index -->", build_table(draft_path, root))


PREPROCESSORS = [expand_index]
```

Each callable must return the new Markdown string; anything else fails the
build with the pack and function named. Keep preprocessors deterministic: read
only files inside the project. Files a preprocessor reads are not recorded as
build inputs, so `docforge status` does not mark a build stale when only they
change.

## Presentation pack (`presentation`)

The built-in `presentation` pack compiles Markdown slide decks into `.pptx` and
`.pdf` using the template's theme fonts and semantic brand tokens (`heading`,
`accent`, `text`, `muted`, `surface`, `stripe`, `border`, `canvas`, `on_solid`).

Extra frontmatter fields (`src/docforge/packs/presentation/fields.py`):

- `slides`: optional target slide count checked by `validate`.
- `topic`: optional presentation topic recorded from `docforge deck`.
- `variants`: list of `'full'`, `'share'`, `'condensed'` and `'condensed-share'`
  (default `['full']`; an unknown name fails and lists the four). `'share'` adds
  `draft.share.pptx` and `draft.share.pdf` with speaker notes (`Note:`) and
  `<!-- private -->` slides removed. `'condensed'` adds
  `draft.condensed.pptx` and `draft.condensed.pdf`, where each `section` slide
  and its members become one sheet; `'condensed-share'` adds
  `draft.condensed.share.pptx` and `.pdf`, built like `share`. `full` is always
  written, and a variant that is removed loses its stale files and previews.
  `docforge validate` checks every listed variant.
- `steps`: 2 to 9 short labels naming the method the deck follows (default none).
  A `section` slide adds a `Steps: 1-3` (or `Steps: 4, 5`) line and draws a
  numbered ribbon under its subtitle, the covered steps in the `accent` token
  and the rest in `muted`. Labels wrap to two lines at 8 pt or more and the
  ribbon joins the overflow check; a step outside the list is a `DeckSyntaxError`
  with its line. Without `steps:` the deck renders exactly as before.

Slide layouts (`<!-- layout: <name> -->`) and directives:

- `title`, `section`, `content`, `two-column` (`<!-- column -->`), `image`,
  `closing`: core presentation layouts.
- `Kicker: <text>`: optional eyebrow line on any slide, rendered small and bold
  in the `accent` token colour above the slide title.
- `Steps: 1-3` or `Steps: 4, 5` (`Pasos:` is accepted too): on a `section`
  slide, names the steps of the `steps:` list this part covers (1-based) and
  draws their ribbon under the subtitle.
- `timeline`: 1 to 6 phases written as
  `- Name | Span | gate (optional): details (optional)`. Numeric spans sharing
  one unit (`W1–2`, `W4-12`, `M1–3`, `Q1–Q2`, or Spanish `S1–2`, `T1–T2`) draw
  overlapping horizontal bars on a shared axis; spans with no numbers at all
  (`later`) draw evenly spaced chevrons with gate markers and detail cards.
  Nested bullets under a phase are its sub-phases, each
  `Name | Span [| gate]: details` inside the parent's span: the parent bar draws
  one labelled segment per sub-phase, side by side, and two sub-phases that share
  a boundary week split it in half so neither segment paints over the other. The
  phase card lists each sub-phase in bold with its details and gate
  (`**Test** (gate G4): replay…`). A sub-phase outside its parent, in another
  unit, without a numeric span or overlapping its neighbour is a
  `DeckSyntaxError` with its line. An open-ended last phase (`W13+`, `after W12`,
  `después de S12`) starts there and has no end: the axis gains one wider
  trailing column labelled with the span and the bar runs to the axis end on a
  dashed, muted fill, showing its span inside when it fits at 8 pt. Only the last
  phase may be open-ended, and it needs a numeric axis.
- `cards`: 2 to 6 cards in a grid (`## Card title` with up to 4 bullets each).
  Adding `{.highlight}` to a `##` heading (`## Managed Kubernetes {.highlight}`)
  applies an `accent` border and localized badge (`Recommended` / `Recomendado`).
  Use `{.highlight badge="Key decision"}` to draw your own badge text, or
  `{.highlight badge=""}` to highlight the card without any badge.
  `<!-- cards: columns=N -->` (1 to 6) fixes the grid's column count, so five
  cards can share one row; without it the automatic grid is unchanged. A plain
  paragraph after the last card is the slide's footer line, drawn under the
  grid in body text with a leading `**Label:**` kept bold.
- `comparison`: a Markdown table whose first column is rendered bold, columns
  are sized proportionally via `calculate_column_widths`, and rows starting with
  `**` or marked `{.highlight}` receive an accent highlight fill.
- `appendix`: section divider starting `A1, A2…` footer numbering on subsequent
  slides; `<!-- appendix-index -->` lists the appendix slides (`A1  Title`, …)
  and renumbers automatically in the `share` variant when private appendix
  slides are omitted.

Condensed sheets (`variants` with `condensed` or `condensed-share`) compose each
`section` slide and the slides that follow it, up to the next `section`,
`closing` or `appendix` slide, into one sheet whose kicker is the section number
and name and whose title is the section subtitle. A member becomes a panel in
the sheet body: `cards` a card grid, `comparison` or a table the table, a
diagram the diagram laid out for the panel, a chart the chart, `timeline` its
bars and phase cards, `two-column` two text columns, `image` the fitted picture.
Rows keep source order unless a panel joins the previous row, and one body size
per sheet is the largest from the full-deck size down to 8 pt that lets every
panel fit (headings scale with it). Text after a table, chart or diagram on a
`content` slide is drawn under the figure, in the full deck and in the panel.
`docforge validate` reports
`deck_condensed_overflow`, naming the sheet, the panel and its line, when even
8 pt does not fit, and `deck_diagram_small` for a diagram panel below the
minimum font. Per-slide HTML-comment directives tune the sheets and are ignored
by `full` except where noted:

- `<!-- condensed: omit -->`: left out of the condensed variants.
- `<!-- condensed: only -->`: left out of `full` and `share`, included in the
  condensed ones.
- `<!-- condensed: keep -->`: stays a standalone slide after the group's sheet.
- `<!-- condensed: beside -->`, `<!-- condensed: beside width=40% -->`: shares a
  row with the previous panel, optionally with a fixed share of its width
  (10–90 %); the fixed shares in a row must add up to less than 100 % or the
  line is a `DeckSyntaxError`.
- `<!-- condensed: below -->`: stacks under the previous panel, in the same
  column of the same row, instead of starting a new row. A row becomes columns,
  each a stack of panels that share the column height in proportion to their
  measured need; a single tall panel in another column spans the row. On the
  first panel of a sheet, or with `beside` or `width=`, it is a
  `DeckSyntaxError`.
- `<!-- condensed: no-heading -->`: drops the panel heading.
- `<!-- condensed: order=N -->`: places the panel at position `N` on the sheet
  before rows are built (default: source order), so it can sit beside a panel
  that comes later in the full deck.

`order=N` and `beside width=…` may combine; `omit` with `only`, `keep` with `beside`
and `below` with `beside` or `width=` are a `DeckSyntaxError` with the line. The group's speaker notes are joined in
order, each member's part prefixed by its slide title. Appendix slides keep
their `A1, A2…` order; an omitted appendix slide renumbers the ones after it,
as the `share` variant does for omitted private appendix slides.

## Discovery order

1. The project's `packs/<name>/` folder.
2. Installed packages in the `docforge.packs` entry-point group.
3. The built-in packs in `src/docforge/packs/`.

For a document type declared by more than one source, the higher source wins.
Declaring the same document type twice *inside one source* is an error that names
both packs. A project `profiles/<type>.yaml` still deep-merges over the chosen
pack profile, and can still add a document type on its own.

## Writing a project pack

Create `packs/memo/` with a manifest, a complete profile (copy
`src/docforge/packs/generic/profiles/generic.yaml` as a starting point), a
template and, if you want `docforge new` to scaffold it, `application: true` plus
`scaffolds/memo.md`. Then:

```bash
uv run docforge packs
uv run docforge packs show memo
uv run docforge build workspace/memo/first/
```

The example in `tests/fixtures/packs/example_pack/` is a minimal pack with the
`memo` document type; the test suite copies it into a project `packs/` folder and
builds a DOCX and a PDF from it.

## Distributing a pack

Ship the pack folder in an installed package and expose its directory:

```toml
[project.entry-points."docforge.packs"]
memo = "memo_pack:pack_directory"
```

```python
# memo_pack/__init__.py
from pathlib import Path


def pack_directory() -> Path:
    return Path(__file__).resolve().parent / "pack"
```

The callable may return the pack directory or a `docforge.packs.Pack`. Packs load
in the order described above, so an installed pack can add a domain but a project
pack can still shadow it.

## Byte-identical output

`tests/fixtures/packs/` keeps one fictitious draft per built-in document type and
`baseline.json` with the hashes of the DOCX, PDF and PPTX files built from them
before the packs existed. `tests/test_packs.py` rebuilds every fixture and compares
the hashes. Regenerate the baseline only when the output is meant to change:

```bash
uv run python scripts/generate_pack_baseline.py
```

Presentations converted to PDF by LibreOffice carry the wall clock of the
conversion in `/CreationDate`, plus a derived file identifier and checksum. The
baseline script zeroes only those trailer fields at equal length before hashing;
everything else in the PDF still has to match.
