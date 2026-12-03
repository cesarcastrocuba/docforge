# Decks phase 12c: condensed sheets as rich as a hand-built one-pager

Branch `decks-12c`, from `decks-12` (PR #77). Status: **implemented**.

## Why

The author compared the condensed variant of the real case deck with the hand-built
original, sheet by sheet. Four things in the original cannot be expressed today:

- sheet 2 has the decision table and a one-row strip of archetypes stacked on the left, and
  the transition diagram on the right, spanning both;
- the archetypes are five boxes on one line, with a single "Frameworks" line under them;
- sheet 3's calendar groups phases: "Deploy · W4–12" holds Dev, Test, Prod and Hypercare as
  segments, and an "Optimize · after W12 · if approved" phase sits after the axis;
- the cutover box shows the pod-by-pod handover as coloured squares (Azure row, GCP row,
  columns "0 start … 4 done"), with the rules as bullets under it.

The case stays outside the repository. Fixtures use invented content (parcel tracking).

## Requirements

### R8 Stacking panels: `below`

- `<!-- condensed: below -->` puts the panel under the previous panel, in the same column of
  the same row, instead of starting a new row. A row thus becomes columns, each a stack of
  one or more panels. `beside` starts a new column in the current row, as today; its
  `width=` is the column's share.
- A column's panels share its height in proportion to their measured need; a single tall
  panel in another column (a diagram) spans the whole row height.
- Example (sheet 2 of the case): decision table; archetypes `below`; diagram
  `beside width=45%` → left column = table over archetypes, right column = diagram.
- `below` on the first panel of a sheet is a `DeckSyntaxError`; `below` with `beside` or
  `width=` too. Renderer and validator share the geometry, as in R3.

### R9 Cards: one row, and a footer line

- `<!-- cards: columns=N -->` (1–6) on a `cards` slide fixes the number of columns, in the
  full deck and in condensed panels (five archetypes on one row). Without it the current
  automatic grid is kept, so existing decks are unchanged.
- A paragraph after the last card (not a bullet, not a `##` heading) becomes the slide's
  footer line, drawn under the grid in body text (one or two lines, measured); a leading
  `**Label:**` is kept bold. Today such text is dropped with a warning.

### R10 Timeline: groups and an open-ended phase

- A phase may hold sub-phases as nested bullets, each `Name | Span [| gate …] [: details]`,
  within the parent's span:

  ```markdown
  - Deploy | W4–12 | gate G4–G6
    - Dev | W4–6: three services on GKE; first cutover
    - Test | W6–8 | gate G4: load run against the baseline
  ```

  The parent lane draws the sub-phases as labelled segments inside the parent bar (the parent
  name stays in the lane label). The phase card is per parent; it lists each sub-phase's
  name in bold followed by its details, and the gates under them. A sub-phase outside its
  parent's span is a `DeckSyntaxError`.
- An open-ended span `W13+` (also `after W12`, `después de S12`) starts there and has no end:
  the axis gains one trailing column labelled with the span, the bar is drawn in a muted or
  dashed style to the axis end, and its card works like any other. Only the last phase may
  be open-ended.
- Applies to full timeline slides and condensed timeline panels; the overflow measurement
  covers the new texts.

### R11 Unit chart diagram: `type: units`

A small diagram type for "how many of what at each step":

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

- One row per series, one column per step; each unit is a small square in the series colour
  (series colours from the diagram theme's categorical roles, in order; optional
  `tone:` per series to pick a role). A key "■ = one pod (illustrative)" under the grid.
- Squares in a cell wrap to at most two rows; sizes adapt to the region; text ≥ 8 pt.
- Validation: counts length must equal steps length, counts are integers ≥ 0, at most 8
  steps, 4 series and 12 units per cell; clear errors with the line.
- Works wherever diagrams work: documents (SVG/DOCX), full slides, condensed panels.

### R12 Content slides: text after the figure

- On a `content` slide, text after the diagram, table or chart block is drawn under the
  figure (a trailing region, measured like the phase 11 lead), in the full deck and in
  condensed panels. Today it is dropped. A slide may have both a lead and trailing text.
- With R11, the cutover box of the case becomes a content slide: unit chart, then bullets.

## Units

- **12c-1 (layout)**: R8, R9, R12. `deck.py` (directives), `renderers/deck_condensed.py`
  (column stacks), `pptx_renderer.py` (cards columns/footer, content trailing region,
  condensed composer), `validate/deck.py`, docs, tests, a fixture.
- **12c-2 (timeline and units)**: R10, R11. `deck.py` timeline parsing, the timeline
  renderers in `pptx_renderer.py` (full and condensed), a new `diagrams/units.py` registered
  like the other types, docs (README, docs/packs.md, docs on diagrams), tests, a fixture.

Keep edits to shared files small and in separate functions so the merge is mechanical.

## Acceptance

- A phase 12c fixture (invented) reproduces the case's sheet 2 and sheet 3 layout: table
  over a one-row five-card strip with a footer line, a diagram beside them spanning the row;
  a grouped timeline with an open-ended last phase; a content slide with a unit chart and
  bullets after it, beside cards. It validates with no errors; no text < 8 pt; nothing
  overlaps or leaves the slide (geometry tests).
- Existing decks render byte-identically (pack baseline).
- Previews reviewed by eye.
