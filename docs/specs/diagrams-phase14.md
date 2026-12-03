# Diagrams phase 14: dense grid diagrams that fit a slide

Branch `diagrams-14`, from `main` after PR #80 (phase 13). Status: **implemented**.

## Why

Phase 13 let authors place diagrams in the direction of the flow on a grid. Redrawing a
real case with it (a deployment view with three nested networks, a transition view across two
clouds, and three more diagrams) showed seven gaps. Each one forced the author either to
change the diagram's structure to suit the tool, or to accept a defect the tool did not
report. All examples below use invented content.

## Requirements

### R1 A straight line may enter a frame through its header

An element directly above an element in the first column of another frame (an endpoint above
the broker it reaches) must get a straight vertical line. Today the router rejects the straight
drop because it crosses the lower frame's header label, and it draws a detour (out to the side,
down, into the side of the target), also with `span: [1, 2]` on the target.

- When the only obstacle of a straight (or one-bend) route is the header of a frame that the
  line enters to reach its target (or leaves from its source), move the header label clear of
  the line instead. Shift it right past the line plus a gap; if it doesn't fit, put it on the
  other side of the line, or else let the line pass through a gap in the header. Do not detour.
- The header still never overlaps a box. It reports `diagram_label_overlap` only when no
  placement fits.

Repro:

```yaml
type: deployment
title: Library lending
style: cloud
layout: grid
relation_labels: hidden
nodes:
  - {id: branch, label: Branch network, contains: [kiosk]}
  - {id: catalogue, label: Catalogue service, technology: Central region, contains: [index]}
elements:
  - {id: kiosk, kind: container, label: Lending kiosk, at: [0, 0], size: small}
  - {id: index, kind: queue, label: Loan events, at: [1, 0], size: small}
relations:
  - {from: kiosk, to: index, label: Publishes loans, technology: Kafka}
```

### R2 A frame's technology is never dropped silently

With `relation_labels: hidden`, a frame header is one compact line, "Label · technology".
When that line is wider than the frame, the technology disappears without a warning, even for
short texts (a "Hub · Central sorting site" frame around one small box).

- If the one-line header does not fit, wrap it to two lines: the label, then the technology.
- If two lines still don't fit (a very narrow frame), grow the frame to the header's width,
  as long as it does not overlap a neighbour.
- Otherwise, report a `diagram_frame_header_truncated` warning naming the frame. Never drop
  text without a diagnostic.

Repro: nodes `North depot · Sorting hall retired next spring` around one small box, and
`Hub · Central sorting site` around one small box, side by side, labels hidden.

### R3 A small box grows to hold its text, or reports it

A `size: small` element whose label and technology wrap to two lines each draws its text past
the box, over the frame border below and the frame header above, with no warning.

- A small box's height grows, and its row with it, so that icon, label and technology fit at
  the normal text size. Its width stays the same: `size` sets the width class.
- `check_diagram` reports `diagram_text_overflow` for any box whose drawn text still exceeds
  it, in every style (classic, outline, cloud). This applies to compact boxes too.
- An external system's `description:` is drawn in deployment diagrams as well (cloud style:
  under the label, like `technology`). Today it is dropped.

Repro: `size: small` container "Three tracking services", technology "Managed Kubernetes,
same images", `icon: k8s/pod`, inside a frame; an external system "Shops" with
`description: Allowlist the new IPs`.

### R4 Compact nested frame headers

Each nesting level adds a header band of about 30 pt above the first row. With three nested
frames (site > network > subnet), a four-row deployment is height-limited on a 16:9 slide:
6.7 pt where the width has room.

- In diagrams that use the phase 13 features (hidden labels, `size` or `span`), a nested
  frame's header is drawn inside its own top padding. Its band height is the header text
  height plus a 4 pt gap, and the nesting pad is 8 pt.
- Diagram field `frames: compact | normal` (default `compact` when phase 13 features are used,
  `normal` otherwise) lets an author choose. Default diagrams stay byte-identical.
- Target: the repro below gains at least 20 % height on a content slide (864 × 356.4 pt).
  Report the before and after smallest text.

Repro: nodes `Library site` > `Branch LAN` > `Desk subnet` (four small boxes on three rows),
plus `Regional archive` below with one small database. Labels hidden.

### R5 The step key never overlaps a frame on the slide

In the PPTX (and the PDF from it), the numbered step key under a cloud deployment diagram can
start at the height of the bottom border of a root frame that does not start in the first
column. A long key line then runs into that frame's dashed border. The SVG leaves a gap.

- PPTX and DOCX place the step key with the same geometry as the SVG: below the lowest frame
  and the lowest box, with a gap.
- Test this in the slide's PPTX geometry: the key rectangle does not intersect any frame.

Repro: a node "Depot network" in columns 1+ with two small boxes; an external system at
[1, 0]; two relations with `step: 1` and `step: 2`, step 1 with a long label and technology.
Render it on a content slide of a presentation draft.

### R6 Line kinds stay distinguishable and the key compact

- `check_diagram` warns (`diagram_line_kind_indistinct`) when a line kind is drawn the same as
  the default relation line (same tone and dash), since its key entry explains nothing.
- The line-kind key wraps by measured width, so that it fits the figure's width. A condensed
  sheet's panel measure counts the rows the key actually takes.

### R7 Faster routing, unclipped captions

- One grid deployment diagram with about 20 elements and 20 relations takes 25–60 s to route.
  Profile it and remove the obvious costs: repeated obstacle building, candidates tested
  against every box, repeated defect checks. Target: under 10 s for the phase 13 fixtures
  and the R4 repro on the CI runner. Report the timings before and after.
- The SVG caption is no longer clipped when the scene is narrower than the caption. Wrap the
  caption or widen the canvas.

## Constraints

- Diagrams that use none of the phase 13 or 14 features render byte-identically: SVG, PPTX
  slide XML, DOCX body and `check_diagram` output. Prove it as in phase 13c, comparing with
  `main` on every non-phase-13 fixture and every diagram block in the docs, README and pack
  scaffolds.
- The phase 13 fixtures may change, since their frames get compact headers. Report their sizes.
- Invented content only, in fixtures under `tests/fixtures/diagrams/phase14/`. Each repro
  above becomes a fixture with a test that fails before the fix.

## Acceptance

- The R1 repro draws one straight vertical line. The R2 repro shows both technologies, or a
  warning. The R3 repro fits, or `diagram_text_overflow` is reported. The R4 repro gains at
  least 20 % on the content slide. The R5 repro's slide key does not touch a frame. The R6
  muted kind warns. The R7 timings meet the target.
- Previews of every phase 13 and 14 fixture, on a content slide and as SVG, reviewed by eye.
- The byte-identity proof shows 0 differences. The full suite passes.
