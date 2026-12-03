# Decks phase 12: condensed and expanded decks from one draft

Branch `decks-12`, from `main` after PR #76. Status: **implemented**.

## Why

A real case deck existed in two forms: a dense hand-built version (a cover, then one sheet per
part, each sheet holding six question boxes, a decision table beside a diagram, or a timeline
with gates, cutover, risks and governance under it) and the DocForge version, where the same
content spreads over 14 main slides, one idea each. The expanded form is better on a screen,
the dense form is better sent ahead or printed. Today an author has to choose. After this
phase one `draft.md` builds both: the expanded deck as now, and a condensed deck where each
part becomes one sheet. The case stays outside the repository;
`tests/fixtures/decks/phase12/` reproduces it with invented content (the parcel-tracking
platform of the phase 11 fixtures).

## Requirements

### R1 A `condensed` variant

- `variants:` accepts `full`, `share`, `condensed` and `condensed-share`. `full` is always
  built, as today. `condensed` writes `draft.condensed.pptx` / `.pdf`; `condensed-share`
  writes `draft.condensed.share.pptx` / `.pdf` (condensed, no speaker notes, no
  `<!-- private -->` slides, cleaned like `share`). Variants not listed have their stale
  files and previews removed, like `share` today.
- Unknown variant names fail with a clear error that lists the four names.
- A deck without the new frontmatter or directives renders exactly as before (the pack byte
  baseline does not change).

### R2 Grouping into sheets

In a condensed variant:

- Every `section` slide opens a group; the slides after it, up to the next `section`,
  `closing` or `appendix` slide, are the group's members. The group renders as one sheet
  instead of the section slide plus its members.
- `title`, `closing`, `appendix` and every slide after the `appendix` divider render as in
  the full deck (appendix numbering unchanged). Slides before the first section that are not
  `title` render unchanged too.
- Per-slide directives (an HTML comment, like `layout`), ignored by the full variant except
  as stated:
  - `<!-- condensed: omit -->`: left out of condensed variants.
  - `<!-- condensed: only -->`: left out of `full` and `share`; included in condensed ones
    (for a band that only makes sense on a sheet).
  - `<!-- condensed: keep -->`: inside a group, stays a standalone slide, rendered after the
    group's sheet.
  - `<!-- condensed: beside -->`: the panel shares a row with the previous panel (see R3).
    Optional `width=NN%` in the same comment (`<!-- condensed: beside width=40% -->`) sets
    this panel's share of the row; the rest goes to the earlier panels in the row.
  - Several keywords can be combined only where they make sense (`beside width=..`);
    contradictory ones (`omit` with `only`, `keep` with `beside`) are a `DeckSyntaxError`
    with the line.
- The sheet's kicker is the section heading's number and name (`1 · Getting started`); the
  sheet's title is the section subtitle when there is one, otherwise the section heading.
- Speaker notes of the section slide and members are joined, in order, into the sheet's
  notes (each member's part prefixed by its slide title on its own line), so the condensed
  deck can still be presented.

### R3 Composing a sheet

Each member becomes a panel, laid out in the sheet's body region (below the title, and below
the step ribbon of R4 when present):

| Member layout | Panel |
| --- | --- |
| `cards` | its card grid, with the slide title as a small panel heading |
| `comparison`, or `content` with a table | the table |
| `content` with a diagram | the diagram, laid out for the panel's region (as in phase 11 R3) |
| `content` with a chart | the chart |
| `timeline` | bars or chevrons and the phase cards |
| `two-column` | two text columns |
| `content` with text only (and its lead) | text |
| `image` | the picture, fitted |

- The slide title becomes the panel heading (one line, bold, accent rule under it), except
  that a member whose `Kicker:` is set uses the kicker as the heading and drops the title.
  `<!-- condensed: no-heading -->` drops it.
- Rows: panels are stacked in source order, one per row, unless `beside` joins a panel to
  the previous row. Rows share the body height in proportion to their measured content
  height at the chosen size; panels in a row share its width by `width=` or, without it,
  equally.
- Text size: one body size per sheet, the largest that lets every panel fit, from the
  full-deck size down to **8 pt**; headings scale with it. Cards, tables, timelines and text
  panels all use that size; the measurement is the same one the renderer and the overflow
  check use (as in phase 11 R1, the validator and renderer must agree).
- Panel frames: a thin border or a light fill from the brand tokens, a fixed gap between
  panels; nothing overlaps and nothing leaves the slide.
- If the content does not fit at 8 pt, `docforge validate` reports a new error
  `deck_condensed_overflow` naming the sheet (its section title), the panel (its slide
  title and line) and the fix: `condensed: omit`, `condensed: keep`, fewer bullets, or a
  different `beside` arrangement. The build still writes the file.
- Diagram panels: `deck_diagram_small` applies to the condensed sheet too, measured at the
  panel region, and names the variant.

### R4 Step ribbon

A deck that follows a method can show where each part sits in it.

- Frontmatter `steps:` is a list of short labels, e.g.
  `steps: ["Clarify the problem", "Identify constraints", ...]` (2 to 9 items; more is a
  syntax error).
- A `section` slide may carry `Steps: 1-3` (a line like `Kicker:`), or `Steps: 4, 5`, naming
  the steps this part covers (1-based; out-of-range or unparsable is a `DeckSyntaxError`).
- When both are present, a ribbon of numbered chevrons (or pills) with the labels is drawn:
  on the full deck's section slide (under the subtitle) and at the top of the condensed sheet
  (under its title). The covered steps use the accent fill, the rest a muted fill; all from
  `current_tokens()`.
- Labels wrap to two lines at most; the ribbon's text is at least 8 pt; the overflow check
  covers it.
- Without `steps:` nothing changes.

### R5 Validation and previews

- `docforge validate` builds and checks every listed variant: overflow, the new condensed
  error, diagram size, and previews named `previews/draft.condensed-NN.png` (and
  `.condensed.share-NN.png`).
- Evidence checks run once on the draft text, as now (the variants hold no new text).
- `docforge diagram --check` and the existing checks behave as before for the full variant.

### R6 Documentation

- README "Presentation layouts and variants" and `docs/packs.md`: the variants, the
  `condensed:` directives, `steps:` / `Steps:`, with a short example draft.
- `CLAUDE.md` presentation workflow: one line saying `variants: [full, condensed]` builds the
  dense version as well.

## Units

### 12a: condensed variant (R1, R2, R3, R5)

`src/docforge/deck.py` (directives, grouping, variant preparation),
`src/docforge/renderers/pptx_renderer.py` (sheet composer and panels; reuse the region-based
renderers that already exist: `_render_cards`, `_render_comparison`, `_render_table`,
`_render_timeline`, `build_scene(region=...)`, `_render_chart`), the new layout as its own
module if it grows (`src/docforge/renderers/deck_condensed.py`), `src/docforge/validate/deck.py`,
`src/docforge/api.py` (variants in build/validate, diagram regions per variant), tests and
the fixture.

### 12b: step ribbon and docs (R4, R6)

A new module `src/docforge/renderers/deck_ribbon.py` with a pure measuring function and a
drawing function, for example

```python
def ribbon_height(steps: Sequence[str], width_emu: int, resolver) -> int: ...
def draw_step_ribbon(pptx_slide, region, steps, active: Set[int], resolver) -> int:
    """Draw at the top of region; return the height used."""
```

the frontmatter field, the `Steps:` parser (one small addition in `deck.py`), the call on the
full section slide, overflow measurement, docs. 12a calls `ribbon_height` /
`draw_step_ribbon` on condensed sheets; until 12b lands, 12a treats the ribbon height as 0.
Keep the touches to shared files (`deck.py`, `pptx_renderer.py`) to a few lines each so the
merge is mechanical.

## Fixture

`tests/fixtures/decks/phase12/draft.md`, invented content only (parcel tracking), with
`variants: [full, condensed]` and `steps:` (seven steps), shaped like the case:

- a title slide and a cards overview slide before the first section;
- part 1: a section with `Steps: 1-3`, two `cards` slides of three cards each (every card
  with three short questions and an "Assume" line), and a two-column slide;
- part 2: a section with `Steps: 4, 5`, a comparison with four rows, a diagram slide marked
  `<!-- condensed: beside width=40% -->`, and a five-card archetypes slide;
- part 3: a section with `Steps: 6, 7`, a timeline with gates, and a cards slide with
  cutover, risks and governance;
- a closing slide, an appendix divider, two appendix slides, one marked `condensed: omit`.

## Acceptance

- The fixture builds both variants; the condensed one has title + overview + 3 sheets +
  closing + appendix divider + 1 appendix slide = 8 slides (tests count them).
- On every condensed sheet no text is below 8 pt, no shape leaves the slide, panels do not
  overlap (tests read the PPTX geometry), and `docforge validate` reports no errors.
- The full variant of a deck without the new syntax is byte-identical to `main`
  (`tests/test_packs.py` baseline unchanged, unless 12b's ribbon is opted in by a fixture).
- Previews of every condensed sheet are reviewed by eye: readable, balanced, no clipping.
- The real case deck (outside the repo) builds a condensed variant of about 9 slides with no
  validation errors.
