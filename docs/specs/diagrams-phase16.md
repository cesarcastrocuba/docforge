# Diagrams phase 16: the tool places and fits, the author decides meaning

Branch `diagrams-16`, from `main` after PR #83 (phase 15). Status: **proposed**.

## Why

Phase 15 gave authors every control a hand-drawn view needs. Redrawing a real deck with it
still took many manual passes, and each one was a decision the tool could have made:

- choosing `at:` for every element;
- choosing between `spacing: compact | normal | wide`;
- trying the three `key:` positions;
- turning pills off on obvious lines and shortening the others to the port;
- adding `row_gaps` where a pill did not fit.

This phase makes the tool do those passes and report what it did. The author keeps the
decisions that carry meaning: what is an input, what is the main platform, what can go.
All examples below use invented content.

Delivery is split into three units, each with its own review:

- **16a** is R1–R2 (placement);
- **16b** is R3–R5 (text economy);
- **16c** is R6 (line length).

## Requirements

### R1 Suggested placement

- New element field `role: input | main | support | external`, optional. Without it, the role
  is inferred from the relations and `external`, with the same rules as `arrange: flow`
  (phase 13 R5):
  - a person or system that only starts relations is `input`;
  - the longest path from the inputs is `main`;
  - an element hanging off one main element is `support`;
  - `external: true` is `external` unless it only starts relations.
- On a `layout: grid` diagram, any element without `at:` is placed by the tool, around the
  elements that have one. Elements with `at:` never move. Today an element without `at:` on a
  grid is an error. It stops being one.
- Placement follows the flow convention:
  - inputs in the first column (LR) or first row (TB);
  - main elements to their right, in path order;
  - support elements under the main element they hang off;
  - externals reached through one element in the row below that element's frame, in one
    row.
  - A deployment node becomes a block of contiguous cells, and its children are placed
    inside it.
- New option `docforge diagram <file> --suggest` prints each diagram block with an `at:` added
  to every element the tool placed. Nothing else in the block changes: comments, key order
  and flow or block style are kept. With `--write`, it rewrites the blocks in place. The author
  can then pin or move any element. Frames need no `columns:`, since they follow their
  members.
- Repro: a deployment with:
  - a "Clinic staff" person;
  - a "Clinic LAN" node holding "Front desk app";
  - a "Health cloud" node holding "Booking API", "Patient store" and "Reminder worker";
  - externals "SMS gateway" and "Insurer API";
  - no `at:` anywhere.

  Expected:
  - staff at the top left;
  - the LAN next to the cloud;
  - store and worker under the API;
  - both externals in one row under the cloud.

### R2 Fewer crossings by placement

- After R1, the tool reorders the elements it placed inside each row and column (barycentre
  sweeps, both directions, at most 8 passes) and keeps the order with the fewest crossing
  pairs. Ties keep document order. Pinned elements stay put and count as fixed.
- This works at any size. It replaces the bounded router repair of phase 15 R9 for the
  elements the tool places. The router bound (12 relations) stays for pinned layouts.
- Repro: a dense grid with 14 elements and 18 relations, with a hub and two frames, and no
  `at:`. Expected: at most half the crossing pairs of the document-order placement, and no
  line with more than 4 bends. (Implemented: 10 crossing pairs become 5 in document order, 11
  become 4 from a scrambled order. One long hub line needs 4 bends; a bound of 3 cost
  crossings elsewhere.)

### R3 Minimum text size

- New diagram field `min_text: <pt>`, optional, used when the diagram is rendered into a
  region (slide content area, condensed panel, page column).
- When the smallest text would fall below `min_text`, the tool applies these steps in order
  and stops at the first one that reaches the target:
  1. `spacing: compact`;
  2. `key: auto` (R4);
  3. pills shortened to their port (R5);
  4. the common technology moved to the key (R5).

  It never changes an element, frame or line, and never hides a pill the author set as text.
- Each step taken is reported as info `diagram_auto_adjusted`, naming the steps. If the target
  is still not reached, a warning `diagram_text_below_minimum` gives the reached size.
- An explicit author value (`spacing:`, `key:`, `pill:`) is never overridden.
- Test: the phase 15 dense fixture with `min_text: 6` on 864 × 356.4 prints at 6 pt or
  more, or warns.

### R4 Automatic key position

- `key: auto` renders `bottom`, `top-left` and `right`, and keeps the one with the largest
  smallest text in the region. Ties go to `top-left`, then `bottom`.
- Without a region (a plain SVG), `auto` means `bottom`.

### R5 Pill economy

- `pill: port` on a relation, or `pills: port` on the diagram, shows only the port in the pill.
  The port is the last token of the technology when it is a number ("HTTPS 443" → "443").
  Otherwise the full text is kept.
- `pills: auto` on the diagram:
  - When one technology is used by at least 60 % of the relations that have one, the pills
    with that technology are not drawn. The key gets one entry instead: "Unlabelled lines:
    HTTPS 443".
  - The other pills are shown as written.
  - A relation with `pill: "text"` keeps its pill.
- `port_key: true` adds a port key ("443 HTTPS · 9092 Kafka · 22 SSH") built from the
  technologies, so that port-only pills stay readable.

### R6 Room for pills and line length

- Before reporting `diagram_label_overlap` for a pill (phase 15 R1), the tool widens the gap of
  the track the pill's line crosses, by the missing length plus 4 pt, up to 2× the base gap.
  This happens only where the region has spare room in that direction, and the overlap is
  reported only if that fails.
- New relation field `length: short | medium | long`. It sets a minimum length for the line's
  longest segment: 0, 24 or 56 pt. The tool grows the gap between the endpoints' tracks to
  meet it. This replaces hand-tuned `row_gaps` for "longer lines down to the externals".
- Scope: this pass runs only for a grid that uses a phase 16 field (`role`, `min_text`,
  `pills`, `port_key`, `key: auto`, `length`) or that the tool placed. Every other diagram
  keeps its geometry byte for byte. The pill widening is capped at 48 pt per track. After two
  tries on one axis it switches to the other, since a parallel line, not a short run, may be
  what blocks the pill.
- Repro: two frames and a row of three externals, where each relation to an external has
  `length: long` and a pill "HTTPS 443". The pills sit on the lines with no overlap, and no
  `row_gaps` is written.

## Constraints

- Diagrams that use none of the phase 13–16 features render byte-identically: SVG, PPTX slide
  XML, DOCX body and `check_diagram` output. Prove it as in phase 15 against `main`, plus the
  1 000-case generated fuzz.
- The phase 13–15 fixtures render unchanged unless they opt into a phase 16 field.
- Invented content only, in fixtures under `tests/fixtures/diagrams/phase16/`. Each repro
  becomes a fixture with a test that fails before the change.
- Routing and placement together stay under the phase 14 time targets (10 s per fixture).
  `--suggest` on the dense fixture takes under 20 s.

## Acceptance

- R1: the repro places as described, and `--suggest --write` round-trips. Rendering the
  written file gives the same SVG as the unplaced source.
- R2: the dense repro meets the crossing and bend limits.
- R3–R5: the dense fixture reaches `min_text: 6` or warns, and every step taken is reported.
- R6: the repro has no overlap and no hand-written gaps.
- Previews of every phase 16 fixture, on a content slide and as SVG, reviewed by eye.
  Byte-identity shows 0 differences. The full suite passes.
