# Diagrams phase 18: lines drawn like by hand, measured quality, stable views

Branch `diagrams-18`, from `main` after phase 17. Status: **proposed**.

## Why

After phases 16 and 17, the tool places, fits and keeps views consistent. What still separates
it from a careful hand-drawn view:

- many parallel lines leaving one box;
- two lines for one two-way conversation;
- gaps chosen by preset rather than by the room;
- quality judged only by eye;
- the same element jumping around between the today and the target views.

All examples below use invented content.

Delivery is split into two units:

- **18a** is R1–R3 (lines and space);
- **18b** is R4–R6 (report and stability).

## Requirements

### R1 Line bundles

- New diagram field `bundles: auto | none`, default `none`. With `auto`, three or more
  relations leaving one side of one box toward the same direction share a trunk. The trunk
  starts at one attach point and splits at a junction dot near the targets, and each branch
  keeps its own arrowhead and pill.
- The same applies to lines arriving at one side.
- The bundle may not cross a box or a header, or the lines stay separate.
- Relation `bundle: false` opts one line out.
- As implemented:
  - The trunk splits halfway to the nearest far end, and always at least 16 pt before it,
    which leaves room for an arrowhead.
  - When every line of a bundle carries the same technology, a single pill names them all,
    on the branch that runs straight on from the trunk. Otherwise each branch keeps its own
    pill.
  - Fan-outs are bundled before fan-ins, and a line joins at most one bundle.
- Repro: a "Gateway" box linked to five services in one row below. One trunk splits into five
  branches, with no crossing.

### R2 Two-way pairs as one line

- New diagram field `merge_reverse: true`. Two relations a → b and b → a with the same line
  kind become one line. Their pills are joined ("443 / 8443") when the technologies differ.
- As implemented, the line is a single-headed arrow from the side that starts the exchange.
  Its label reads "<request> / reply: <reply>" and its pill "HTTPS 443 / reply WSS 8443"
  (or "HTTPS 443 + reply"). The Azure Well-Architected diagram guidance asks to avoid
  double-headed arrows and to annotate one arrow with request and response notes instead.
- Step badges stay on the line, in step order.

### R3 Automatic spacing

- `spacing: auto` sets each gap between grid tracks from what crosses it:
  - the pills on the lines that cross the gap;
  - the nesting depth of the frames on both sides;
  - the `length:` of its relations (phase 16 R6).

  The spare room of the region is then spread over the gaps, as `fit: region` does.
- Test: the phase 15 transition fixture with `spacing: auto` prints at the same or a larger
  smallest text than with `compact`, and every pill fits.

### R4 Quality report

- `docforge diagram --report <file>` prints, per diagram block and per region (slide, panel,
  page):
  - smallest text;
  - crossing pairs;
  - bends: total and maximum per line;
  - total line length;
  - pills hidden or shortened;
  - whitespace balance (the ratio of the widest to the narrowest gap);
  - the phase 16 steps taken.
- `--json` prints the same as JSON, for CI and comparisons. With `--baseline <json>`, it shows
  the deltas.

### R5 Stable layout across views

- Views of one model (phase 17) share placement: an element present in two views keeps the
  same relative row and column order, and a zone keeps its side.
- When the placement of a later view would break that, the earlier view's order wins, unless
  it costs more than 2 extra crossing pairs.
- The order is computed once per model per document, so a view's result does not depend on
  which views come before it.
- Repro: the phase 17 today and transition views. Every element present in both keeps its
  side and order.

- As implemented, the shared order is the placement of the model's transition view with the
  same level, `include`, `exclude` and `focus`, since that view holds every state. A view
  whose own placement breaks that order is re-placed with the shared order pinned (empty
  tracks removed). It keeps its own placement when the shared order costs more than 2 on the
  placement cost (crossings, plus 2 per line through a box). In the Riverside repro, today
  keeps the transition order at levels 1–3. The target views keep their own, because the
  hub's removal leaves the shared order costing 4–10 more.

### R6 Fidelity checks between views

- For two views of the same model, `check_diagram` reports a warning
  `infra_view_inconsistent` in two cases:
  - a relation drawn in both views with opposite directions, which happens with view-level
    overrides;
  - an element whose label differs between them.
- For hand-written blocks with `compare_with: <block id>`, the same check runs on elements
  matched by id.
- Notes on the implementation:
  - The "New ·", "Retired ·" and "Moving ·" prefixes, summary boxes and migration lines are
    left out of the comparison.
  - A line drawn as `bidirectional` in either block never counts as reversed.
  - A `compare_with` naming no block id in the document is itself a warning.

## Constraints

- Default diagrams render byte-identically (same proof as phase 15).
- `--report` does not change any output.
- Invented content only, in fixtures under `tests/fixtures/diagrams/phase18/`.
- Routing time stays under the phase 14 targets, with bundles on.

## Acceptance

- R1–R2: the repros render as described in SVG, PPTX and DOCX.
- R3: the spacing test passes.
- R4: the report prints for every phase 13–18 fixture, and `--json` validates against a
  schema in `docs/`.
- R5–R6: the repro views are stable, and an inconsistency fixture warns.
- Previews reviewed by eye. Byte-identity shows 0 differences. The full suite passes.
