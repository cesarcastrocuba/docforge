# Decks phase 11: a deck generator that holds up next to a hand-built deck

Branch `decks-11`, from `main` after PR #75. Status: **implemented**.

## Why

A real 31-slide case deck was rebuilt with `docforge deck` and compared with the same deck
built by a hand-written python-pptx script. The content carried over completely, the tables,
timeline, chart and diagrams worked, but seven gaps made the DocForge deck look plainer or
forced workarounds. This phase closes them. The case itself stays outside the repository;
`tests/fixtures/decks/phase11/` reproduces every gap with invented content (a parcel-tracking
platform, the same domain as the phase 10f diagram fixtures).

## Requirements

### R1 Cards fill the slide

Today the card grid is sized to its text and sits in the top half of the body region, with
small text and a large empty area below (3 cards with 4 bullets each leave about 55 % of the
body empty).

- The grid spans the whole body region height: rows share the available height (equally, or
  in proportion to content when that fits better), and the card frames reach the bottom of
  the region within 0.25 in.
- Body and heading text grow with the room available, from the current size up to a cap
  (body at most 1.5 × the token body size, heading at most 1.4 × the token heading size for
  cards), choosing the largest size at which every card still fits. Text stays top-aligned
  in its card under the heading.
- The overflow check (`deck_text_overflow`) and the renderer use the same measurement, so a
  deck that validates never clips.

### R2 Highlight badge is configurable

`{.highlight}` always draws a "Recommended" badge (Spanish "Recomendado"), which is wrong for
a highlighted card that is not a recommendation.

- `{.highlight}` keeps today's behaviour (backward compatible).
- `{.highlight badge="Key decision"}` draws that text instead.
- `{.highlight badge=""}` highlights the card without a badge.
- Any other attribute keeps failing with the existing clear syntax error, which now lists
  `badge="..."` as supported.
- Document the syntax where `{.highlight}` is documented.

### R3 Diagrams fit a slide

On slides, diagrams laid out for a page come out at 3–7 pt text, and a `deployment` diagram
without `orientation: landscape` fails the build with a crossing error, because it is laid
out for a portrait page width.

- A diagram on a slide is laid out for the slide body region: the available width and the
  target aspect ratio come from the region, not from the page. `orientation` is ignored on
  slides (a slide is always landscape) and never needs to be written.
- Layouts that wrap (deployment root rows, cloud cells, auto C4) wrap to match the region's
  aspect ratio, so a diagram that can be wide is wide rather than tall.
- `deck_diagram_small` stays a warning but names the measured size, the slide, and the
  concrete fix (fewer elements, or split into two slides). Threshold unchanged.
- Acceptance: the phase 11 fixture deck's deployment diagram, written without
  `orientation`, builds, and its smallest text on the slide is at least 1.5 × what the
  current page layout gives (measure both in the test).

### R4 Title and section slides with presence

Title and section slides are plain text on white: the title slide leaves the right half
empty, and on a section slide the subtitle sits above the heading.

- Section slide: the heading first, the subtitle under it; a leading section number written
  as `1 ·`, `2 ·`, `Part 2:`… is drawn as a large accent numeral beside or above the
  heading, with the rest as the heading; an accent band or rule from the brand tokens.
- Title slide: an accent panel or band (brand tokens) that balances the layout, the kicker,
  title, subtitle, author and date placed on a clear grid; the closing slide matches it.
- Everything comes from `current_tokens()` and the base template, so a brand override
  restyles it; no hard-coded colours.

### R5 Timeline phase cards are readable

In the timeline's phase cards (under the bars), the text is tiny and the cards leave space
unused.

- Phase cards use the remaining body height, and their text grows like R1, at least to the
  token body size × 0.9 when it fits.

### R6 A previous deck can be material

`docforge deck --from old.pptx` fails: there is no `.pptx` extractor, so the evidence checks
cannot use a previous deck as a source.

- Built-in `.pptx` extractor: for each slide, `## Slide N: <title>`, then the text of every
  text frame (grouped shapes included) in reading order, tables as Markdown tables, and the
  speaker notes under `Notes:`. Deterministic output.
- `docforge deck --from x.pptx` and `docforge ingest` accept it; the deck evidence checks read
  the resulting Markdown like any other material.
- Tests build a small `.pptx` with python-pptx in the test; no binary fixture is committed.

### R7 No silently dropped content

A `content` slide with a table and bullets renders only the table; the bullets vanish without
a warning. The same happens with a chart or a diagram and bullets.

- A short lead (paragraph or up to 3 bullets) before a table, chart or diagram renders above
  it, and the table, chart or diagram takes the remaining height.
- More text than that is a validation error `deck_content_dropped` naming the slide and
  what would not fit, with the fix (move the text to notes or to another slide).
- Never drop content silently: any combination the renderer cannot draw is an error.

## Split

| Unit | Agent | Requirements | Main files |
| --- | --- | --- | --- |
| 11a layout | OpenCode, worktree `decks-11a` | R1, R2, R4, R5 | `renderers/pptx_renderer.py` (cards, timeline, title/section/closing), `deck.py` (badge attribute), `validate/deck.py` (card measurement), base template if needed |
| 11b content | agy, worktree `decks-11b` | R3, R6, R7 | `renderers/pptx_renderer.py` `_render_content` only, `diagrams/` (slide region layout), `ingest/extractors.py`, `validate/deck.py` (diagram and dropped-content checks) |

Both touch `pptx_renderer.py` and `validate/deck.py` in different functions; keep edits
inside your functions and add helpers next to them, so the merge stays mechanical.

## Fixtures and acceptance

`tests/fixtures/decks/phase11/draft.md` is a parcel-tracking deck with: a title slide with
kicker, author and date; two numbered section slides; a 3-card and a 6-card slide with long
bullets; a highlighted card with a custom badge and one with no badge; a timeline with six
phases; a comparison table; a content slide with a lead and a table; one with too much text
and a table (must fail R7 in a separate test copy); a deployment diagram without
`orientation`; a closing slide.

- Every requirement has a test that fails before the change.
- Build the fixture deck before and after; review the PNG previews (`docforge validate`
  writes them) side by side.
- Each agent runs only its own tests while iterating; the full suite runs once on the
  integrated branch.
