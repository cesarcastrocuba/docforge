# Diagrams phase 10b: fewer crossings, compact deployment layout, page fit

Part of [phase 10](diagrams-phase10-cloud-icons.md). Branch `diagrams-10b-placement`, from
`diagrams-10`. Runs in parallel with 10a (labels) and 10c (icon packs): stay out of label
placement in `layout.py`, deployment scene building and anything under icons. Your files are
mainly `autolayout.py`, `deployment._arrange` / `deployment_positions`, `page.py` and the
PDF/DOCX page handling for diagrams.

## Problems to fix (all reproduced by the fixtures)

Fixtures: `tests/fixtures/diagrams/phase10/` (`context-auto.md`, `container-auto.md`,
`deployment.md`). Render with `uv run docforge diagram <fixture> -o <dir>`.

1. **Crossings in `layout: auto`.** `context-auto.md` puts "Order platform" top-left and
   "Regional shops" top-right, so four relations cross between rows one and two; a person
   ("Order clerk") lands in the middle of the top row. `container-auto.md` crosses
   "Boundary events" and "Partner events" in the middle, and the "Order platform" boundary
   holds its three containers in one column while their partners sit far away.
2. **Empty space in deployment diagrams.** In `deployment.md` the "Target cloud" node is
   stacked above "Current cloud" with a large empty band between them and the right half of
   the first row unused; the figure is taller than it needs to be, and its key and caption
   fall off the page.
3. **Page fit.** A tall diagram should not push its key and caption onto the next page, and
   a heading must not be left alone at the bottom of a page with its figure on the next.

## Requirements

### Crossing minimisation (C4 auto layout)
- For `layout: auto` (and for diagrams with no `at:` at all), generate a small, bounded set
  of candidate placements: the current layered placement, barycentre and median orderings
  per rank (a few sweeps down and up), and the transposed direction when `direction` is not
  set explicitly by the author. Score each by: relation crossings (weight 10), lines passing
  through a box (weight 20), total edge length (weight 1 per grid step), area (small weight).
  Keep the best; ties break deterministically by the candidate's generation order.
- People go in the first rank when they only initiate relations (C4 convention: actors on
  top); the system in scope sits central to its neighbours.
- Members of one boundary stay contiguous, and a boundary's members are ordered to face the
  elements they talk to.
- Manual `at:` always wins; a diagram that mixes manual and automatic placement keeps the
  current error.
- Bounded cost: the whole search must stay under 200 ms for 30 elements on this machine
  (add a test with a generous bound).
- `docforge diagram --print-layout` prints the chosen placement, so authors can freeze it.

### Compact deployment layout
- Top-level nodes and free elements are packed by rows that fill the available width
  (portrait text width by default) before starting a new row, ordered so related nodes are
  adjacent (same scoring as above, applied to the node blocks).
- Vertical gaps between blocks are the regular gap plus room for relation labels that run in
  that gap, not more.

### Page fit
- PDF: the figure, its key and its caption stay together (`break-inside: avoid` on the
  figure block); a heading directly before a diagram stays with it (`break-after: avoid` on
  that heading, or wrap heading and figure together).
- `orientation: auto` keeps choosing landscape when that prints the smallest text larger;
  in addition, when the drawing is taller than the portrait text height, scale it down to
  fit unless that drops the smallest text below the existing minimum, in which case report
  a warning naming the diagram.
- DOCX: keep the heading with the next paragraph and the figure paragraph with its caption
  (`keep_with_next`).

## Acceptance

- `context-auto.md`: no crossings, the person in the top rank. `container-auto.md`: at most
  one crossing, boundary members contiguous. `deployment.md`: no empty band, the key and the
  caption on the same page as the figure. Attach before/after PNGs in the report.
- A regression table in the report for every diagram in `examples/` and the existing test
  goldens: crossings, box hits and area before and after. No diagram may get worse; goldens
  that change are listed with the reason.
- Tests for the scoring, determinism (same input, same bytes), the performance bound, people
  on top, boundary contiguity, deployment packing, keep-together in PDF and DOCX.
- Run only `tests/test_diagram*`, `tests/test_autolayout*` (or the files you touch) while
  iterating; the full suite once at the end, alone (about 50 minutes; never two at once).

## Report

Write `REPORT.md` in the worktree root: what changed, files, tests, the regression table,
before/after PNGs, anything left.
