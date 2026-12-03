# Diagrams phase 15: diagrams that read like a hand-drawn architecture view

Branch `diagrams-15`, from `main` after PR #82 (phase 14). Status: **implemented**.

## Why

Phases 13 and 14 made grid deployment diagrams fit a slide. Comparing them with hand-drawn
architecture views still shows the same gaps. A hand-drawn view prints the protocol and port on
each line ("https/443", "kafka/9092") and puts its line key at the top left. Its frames line up
with each other, elements in the same column sit on one vertical axis whatever frame holds them,
and there is air between groups. DocForge either can't do these, or does them only with a
defect it doesn't report. All examples below use invented content.

Delivery is split into three units, each with its own review: **15a** is R1–R3 (what reads on the
line), **15b** is R4–R8 (geometry), and **15c** is R9 (crossings).

## Requirements

### R1 Protocol and port pills on lines

- New diagram mode `relation_labels: technology`. Each relation draws only its `technology`
  ("HTTPS 443", "Kafka 9092") in a small rounded pill on the line, in the diagram's smallest
  text size. The relation label is not drawn; with `step:` the step badge still is, and the step
  key still lists the label. A relation without a technology draws no pill.
- The frame headers are compact, as with `hidden` (phase 14 R4). Every phase 13/14 feature
  gated on hidden labels applies to this mode as well.
- A pill sits on the longest straight segment of its line, centred, and moves along that
  segment (then to the next longest) until it touches no box, frame header, step badge, other
  pill or other line. Pills of lines sharing a corridor never stack on each other.
- If no placement is free, the pill is still drawn at the best spot, and `check_diagram` reports
  `diagram_label_overlap` naming the relation. A pill is never silently omitted.
- SVG, PPTX and DOCX draw the same pill at the same position (PPTX/DOCX as a rounded rectangle
  with text, no line through it).
- A relation may set `pill: false` to draw no pill, and `pill: "custom text"` to override the
  technology text for the pill only.

Repro:

```yaml
type: deployment
title: Orchard irrigation
style: cloud
layout: grid
relation_labels: technology
nodes:
  - {id: farm, label: Farm network, contains: [gate, pump, valve]}
elements:
  - {id: office, kind: person, label: Farm office, at: [0, 0], size: small}
  - {id: gate, kind: container, label: Field gateway, at: [0, 1], size: small}
  - {id: pump, kind: container, label: Pump controller, at: [0, 2], size: small}
  - {id: valve, kind: container, label: Valve bank, at: [1, 2], size: small}
  - {id: weather, kind: system, external: true, label: Weather feed, at: [1, 0], size: small}
relations:
  - {from: office, to: gate, label: Operates, technology: HTTPS 443}
  - {from: gate, to: pump, label: Commands, technology: MQTT 8883}
  - {from: gate, to: valve, label: Opens, technology: Modbus 502}
  - {from: gate, to: weather, label: Reads, technology: HTTPS 443}
```

### R2 Key position

- New diagram field `key: bottom | top-left | right`, default `bottom` (today's behaviour,
  byte-identical).
- `top-left` draws the line-kind key, and the step key under it, in a block at the top left of
  the scene, above the first row, like a hand-drawn legend. The diagram moves down by the
  block's height. `right` draws the block to the right of the scene, top aligned; it wraps to
  the scene height.
- PPTX and DOCX place it with the same geometry as the SVG. A condensed panel measures the
  real block.
- On a content slide (864 × 356.4 pt), `right` must not make a height-limited diagram smaller.
  Test: the R5 fixture with `key: right` prints larger than with `bottom`.

### R3 Line kinds as in a hand-drawn key

- `LineKind` gains `tone: ink` (near-black, distinct from the default grey relation line) and
  `dash: solid | dashed | dotted`. The existing `dashed: true` keeps working and means
  `dash: dashed`.
- `ink` solid is not reported by `diagram_line_kind_indistinct`. A kind is still reported when
  its tone and dash render the same as the default line in the active style.
- Repro: four kinds, internet egress (warning, solid), internet ingress (warning, dotted),
  internal egress (ink, solid), internal ingress (ink, dotted). All four are distinguishable
  in classic, outline and cloud, and in PPTX/DOCX.

### R4 Use the room of the region

- New diagram field `spacing: compact | normal | wide`, default `normal` (byte-identical).
  `wide` multiplies the gaps between grid tracks and the frame paddings by about 1.6.
- When a diagram is rendered into a region (slide content area, condensed panel), `fit:
  region` (default for diagrams that use phase 13 features, `none` otherwise) grows the
  gaps between tracks, up to 3× the base gap, until the scene's aspect ratio matches the
  region's or the cap is reached. Text size never goes down because of it.
- Test: a 3 × 3 grid that is height-limited on 864 × 356.4 and has spare width gets wider
  column gaps and the same or a larger smallest text.

### R5 Per-track gaps

- New diagram fields `row_gaps: {<row>: <pt>}` and `column_gaps: {<column>: <pt>}`. They add
  space before the given row or column, for example to lengthen the lines from a frame down to
  a row of external systems.
- Default: an element directly below a frame's bottom border keeps at least 16 pt from it
  (today an arrowhead can touch the border).

### R6 Frames line up

- Root frames that share a grid row band are drawn with the same top edge.
- New node field `columns: [first, last]` (and `rows: [first, last]`) extends a frame to cover
  whole grid tracks, even where it has no members. It must still contain all its members, or
  the diagram is rejected with a clear error. Two frames with the same `columns` have exactly
  the same left and right edges.
- Repro: a frame "North cloud" over columns 1–3 above a frame "South cloud" over columns 1–3,
  each holding two boxes in different columns. Both frames share left and right edges. And a
  "Message hub" frame below a wider "Plant" frame, extended with `columns:` to end at the same
  right edge.

### R7 One column, one axis

- Elements in the same grid column share their centre x, whatever frame nesting holds them.
  The nesting pads are absorbed into the gaps between columns instead of shifting the
  element. The same applies to rows and their centre y where a row holds no frame header.
- So a line between two boxes in the same column, in different nested frames, is a straight
  vertical line. Today it detours out of both frames.
- Repro: frame `north` > `north-net` holds `relay` at [0, 1]; frame `south` > `south-hub` holds
  `gateway` at [1, 1]; relation `relay -> gateway`. One straight vertical line.

### R8 Straight lines through any header

- Phase 14 R1 clears a frame header for a straight line. It must also work for a root frame
  whose header has an icon, and for a line that crosses the bottom border of one frame and the
  header of the next one below it.
- Repro: frame `north` (icon `gcp/cloud`) holds `svc` at [0, 0]; frame `south` (icon
  `azure/region`, label "South cloud · Retained during the move") holds `fw` at [1, 0];
  relation `svc -> fw`. One straight vertical line, with the south header moved right of it.

### R9 Fewer crossings

- The router orders the attach points on each side of a box by the position of the other ends,
  so that lines leaving one side don't cross each other. Where a straight or one-bend route on
  another side of the source avoids a crossing that the chosen route has, it takes it.
- `check_diagram` reports an info `diagram_line_crossings` with the count for diagrams that use
  phase 13 features (no output change for default diagrams).
- Repro: a box `hub` at [1, 1] linked to `alpha` [0, 3] (in a frame), `beta` [1, 3], `gamma`
  [2, 3], and `idp` [0, 4] in another frame. Today the `hub -> idp` line crosses the other
  three. After the change: no crossing.
- Delivered with a bound: the side ordering and the crossing repair run on figures with at most
  12 relations. Removing the bound on dense figures either added a defect or broke the routing
  time target. A later attempt (15d) priced each crossing up to 8× higher in dense figures: the
  dense grid went from 20 to 13 crossing pairs, but one line took 12 bends and the total line
  length grew 10–15 %, which reads worse than the crossings. In a dense figure the author
  removes a crossing by placing elements, not by a detour.

## Constraints

- Diagrams that use none of the phase 13–15 features render byte-identically: SVG, PPTX slide
  XML, DOCX body and `check_diagram` output. Prove it as in phase 14 against `main`, on every
  non-phase-13+ fixture and every diagram block in the docs, README and pack scaffolds, plus the
  1 000-case generated fuzz.
- The phase 13 and 14 fixtures may change where R5–R9 apply. Report their sizes before and after.
- Invented content only, in fixtures under `tests/fixtures/diagrams/phase15/`. Each repro above
  becomes a fixture with a test that fails before the fix.
- Routing time stays under the phase 14 targets.

## Acceptance

- R1: every relation of the repro shows its pill, with no overlap, in SVG, PPTX and DOCX.
- R2: the key is at the top left (and on the right) in all three outputs.
- R3: the four kinds are distinct and no indistinct warning is reported.
- R4/R5: the wide grid gains width and keeps or raises its text size, and the external row sits
  16 pt or more below the frame.
- R6: aligned frames share their edges.
- R7/R8: the repro lines are straight.
- R9: the repro has no crossings.
- Previews of every phase 13, 14 and 15 fixture, on a content slide and as SVG, reviewed by eye.
  Byte-identity shows 0 differences. The full suite passes.
