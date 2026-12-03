# Diagrams, step 4a: shared drawing primitives

Phases 4 (C4 component, deployment, sequence) and 5 (swimlanes, data flow) need drawing
features the C4 context/container scene does not have. This step adds them to the
`Scene` and to **all three emitters** (SVG, PowerPoint, Word) before those phases start,
so phases 4 and 5 only add models and layouts. Existing diagrams must render
byte-identically (SVG) and with the same shapes (PPTX, DOCX): every new field has a
default that reproduces today's output.

## Scene additions (`diagrams/layout.py`)

`SceneLine`:

| Field | Default | Meaning |
|---|---|---|
| `dashed` | `False` | Dashed stroke (reply messages, lifelines, data-flow trust lines) |
| `arrow` | `"filled"` keep compatibility with `arrow: bool` (True -> "filled", False -> "none") | `"filled"` triangle, `"open"` (two strokes, async/reply), `"none"` |
| `points` | `()` | Optional intermediate points; when non-empty the line is a polyline `(x1,y1) -> points... -> (x2,y2)` (self messages, elbow routes). The label goes at the middle of the longest segment unless `label_x/label_y` are set |
| `label_x`, `label_y` | `None` | Explicit label centre, overrides the midpoint rule |
| `stroke` | `None` | Explicit colour; `None` uses the relation style |

`SceneBox`: new `shape` field (default derived from `kind` exactly as today):
`rect`, `round` (today's rounded box), `can` (database), `queue` (today's queue),
`ellipse`, `circle` (start/end events; `bold_border` for end), `diamond` (decision),
`store` (data store: open on the right side: top, bottom and left edges only),
`node` (deployment node: rectangle, solid border, 3D-ish not required). Also
`stroke_width: float = 1.0`, `text_color: Optional[str] = None` (`None` keeps the style
lookup) and `fill_opacity` is NOT needed.

`SceneFrame`: new `style` (`"dashed"` default = today; `"solid"` for deployment nodes,
`"lane"` for swimlane bands), `label_position` (`"bottom-left"` default = today,
`"top-left"`, `"left-header"` for lanes: label in a `LANE_HEADER_W = 90` pt header
column on the left, horizontal and wrapped to the column minus 8 pt),
`fill: Optional[str] = None` (lanes alternate a light fill), and `sublabel: Optional[str]`
(technology line for deployment nodes, drawn under the label).

`SceneText` unchanged. Add `SceneLane` only if `SceneFrame(style="lane")` cannot express
a lane cleanly; prefer the frame.

## Variable gutters and nested frames

Boundaries may nest (phase 4 deployment nodes): a boundary's `contains` may name other
boundaries (model change lands in phase 4; this step only prepares the layout). The
layout must give each gap between two grid columns (and rows) enough room for the frames
that end on one side and start on the other: gap = max(GAP_X, 2*4 +
BOUNDARY_PAD * (frames closing left of the gap + frames opening right of it)). Same for
rows with GAP_Y. With no nesting the gaps equal today's constants, so existing output is
unchanged. Implement it now with a helper that takes "frame depth per cell side" so phase 4
just feeds nested boundaries.

## Emitters

SVG (`svg.py`), PowerPoint (`pptx.py`), Word (`docx.py`) all draw every new feature:

- dashed lines: SVG `stroke-dasharray="4 3"`; PPTX `MSO_LINE.DASH`; DOCX
  `a:prstDash val="dash"`.
- open arrow: SVG two strokes (polyline) at the end; PPTX/DOCX `a:tailEnd type="arrow"`;
  `none`: no tailEnd.
- polylines: SVG `<polyline>`; PPTX a freeform (`shapes.build_freeform`) with the arrow
  on its last segment, NOT glued; DOCX one `wps:wsp` with `a:custGeom` path (preferred) or
  consecutive straight connectors. Arrow heads on the last segment.
- shapes: `ellipse`/`circle` (SVG ellipse; PPTX `OVAL`; DOCX `ellipse`), `diamond`
  (SVG polygon; PPTX `DIAMOND`; DOCX `diamond`), `store` (SVG path with three edges;
  PPTX/DOCX: a no-line rectangle for the text plus three straight lines, or a custGeom
  path with an open side), `node` (SVG rect, PPTX/DOCX `rect`).
- frames: solid style, top-left label with optional sublabel, lane style with header
  column and optional fill.
- Glued connectors in PPTX remain only for straight, non-parallel lines between two
  boxes (unchanged rule); polylines are never glued.

## Tests

`tests/test_diagrams_primitives.py`: build `Scene` objects by hand (no model needed) with
each new feature and check, per emitter, the produced markup (SVG elements/attributes,
PPTX shape types and line XML, DOCX `prst`/`custGeom`/`prstDash`/`tailEnd`). Plus a
regression test: the phase 1 fixtures produce byte-identical SVG before and after (store
golden SVGs under `tests/fixtures/diagrams/golden/` generated BEFORE changing the code).
Variable gutters: a hand-made nested-boundary layout keeps every frame inside its gap and
frames never intersect; without nesting the cell positions are unchanged.

## Docs

`docs/specs/diagrams.md`: a section "Scene primitives" listing the new fields. No README
change (no user-facing syntax yet).
