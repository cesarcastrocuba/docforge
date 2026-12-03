# Diagrams in DocForge: specification

Status: phases 1 (SVG), 2 (PowerPoint), 3 (Word), 4 (C4 component,
deployment and sequence diagrams), 6 (automatic layout and import), 7 (landscape
pages, shape-accurate arrows and two-way relations), 8 (C4 notation: legend,
captions, boundary types and container shapes) and 9 (the `outline` theme)
implemented. Each phase lands as its own pull request.

Phase 5 (swimlanes and data flow) is implemented as well: `swimlane` and
`dataflow` render in SVG, PowerPoint and Word through the shared `Scene`, and a
Mermaid flowchart imports as a swimlane with `--type swimlane`. See
`docs/specs/diagrams-phase5-swimlane-dataflow.md`.

Phase 7 adds `orientation` to every diagram type, clips every line endpoint to the
visible outline of the shape it touches, sizes a data flow store to its text, and
adds `bidirectional` to the relations of the C4 and deployment types. See
`docs/specs/diagrams-phase7-pages-geometry.md`.

Phase 8 adds the C4 notation polish: the key under every C4 and deployment
diagram, a caption with the diagram type and scope, boundary type lines and
nesting, the five container shapes (plus the UML component icon), the relation
technology on its own smaller line, and three notation warnings. See
`docs/specs/diagrams-phase8-c4-notation.md`.

Phase 9 adds a second visual theme, `style: outline`, and the draft-wide
`diagram_style` front-matter key: white shapes with a coloured outline and text,
a blue dashed boundary, a graphite deployment node and dashed graphite
relations. The classic look stays byte-identical. See
`docs/specs/diagrams-phase9-outline-theme.md`.

Phase 10c adds the icon model (`icon:` on an element, boundary or deployment
node and a diagram-level `icons:` pin), the committed pack indexes and
`docforge icons sync|list|status|show`. No vendor icon file is committed; a sync
extracts the indexed files into the user's cache after accepting the vendor
terms. See `docs/specs/diagrams-phase10c-icon-packs.md` and
`docs/diagram-icons.md`.

Phase 10 is implemented: label collision avoidance, crossing
minimisation and page fit first, then official cloud icons (AWS, Azure, Google
Cloud) synced to the user's cache (never committed), icons inside C4 shapes, and
a second look, `style: cloud`, in the manner of the vendors' reference
architectures. See `docs/specs/diagrams-phase10-cloud-icons.md` and its
sub-phase specs 10a to 10e. Phase 10a (label placement, frame-safe routes and
the PNG visual check) is implemented; see
`docs/specs/diagrams-phase10a-labels.md`.

Phase 10f is implemented: fixes found by redrawing a real migration case.
Sibling frames never overlap (`diagram_frame_overlap`), landscape deployment
layouts use the landscape width and place wrapped root rows next to what they
link to, step markers stay clear (`diagram_marker_collision`), cloud lines route
around icons and labels, and both styles run one crossing rule on their own
geometry. See `docs/specs/diagrams-phase10f-real-world.md`.

Phase 10c is implemented: `icon:` on an element, boundary or deployment node, a
diagram-level `icons:` pin, the committed pack indexes and
`docforge icons sync|list|status|show`. It adds no drawing: 10d resolves the same
icons into the renderers. See `docs/diagram-icons.md`.

## Goal

Authors describe architecture diagrams as text inside the Markdown draft. DocForge
lays each diagram out once and draws the same layout in every output:

- **PDF and HTML** (CV, letters, proposals, generic documents): inline SVG.
- **PowerPoint** (presentations): native shapes and connectors glued to the boxes.
- **Word**: native DrawingML shapes, with lines that are not glued.

The same draft always produces the same bytes. No new runtime dependency is needed
for phases 1 to 5.

## Phases

1. **Foundation and C4 context and container diagrams** (done): the fenced block
   syntax, the model, grid layout, the SVG output, PDF integration, validation and
   a `docforge diagram` command.
2. **PowerPoint** (done): native shapes and glued connectors on slides.
3. **Word**: native DrawingML shapes with unglued lines.
4. **C4 component, deployment and sequence diagrams** (done): with them the 4+1
   view model is covered (logical, development, physical, process and scenarios).
5. **Swimlanes and data flow diagrams.**
6. **External tools**: automatic layout and import from Mermaid and D2 (done).
7. **Landscape pages, arrows on the real shape outline and bidirectional
   relations** (separate worktree).
8. **C4 notation** (done): legend, caption with type and scope, boundary types
   and nesting, container shapes, and notation warnings.
9. **Outline theme** (done): `style: classic | outline` per diagram and a
   `diagram_style` draft default; white shapes with a coloured outline in every
   emitter, and a legend that follows the theme.

## Architecture

```
```diagram fenced block (YAML)
        |  parse + validate          src/docforge/diagrams/model.py
        v
Diagram (elements, boundaries, relations)
        |  layout (grid in phase 1)  src/docforge/diagrams/layout.py
        v
Scene (boxes, frames, lines, labels in points)
        |
        +--> SVG       src/docforge/diagrams/svg.py     (phase 1)
        +--> PPTX      src/docforge/diagrams/pptx.py    (phase 2)
        +--> DOCX      src/docforge/diagrams/docx.py    (phase 3)

page geometry (paper, margins, landscape decision)   src/docforge/diagrams/page.py
```

Everything lives in the new package `src/docforge/diagrams/`. The emitters only
draw a `Scene`; they never decide positions. That keeps the three outputs identical.

## 1. Syntax

A diagram is a fenced code block whose info string is `diagram`. Its body is YAML.

````markdown
```diagram
type: c4-container
title: Online shop payments platform
elements:
  - id: shopper
    kind: person
    label: Online shopper
    description: Buys goods from the online shop
    at: [0, 1]
  - id: api
    kind: container
    label: Payments API
    technology: Java, Spring Boot
    description: Receives order payments and settles them
    at: [1, 1]
  - id: db
    kind: database
    label: Transactions DB
    technology: Azure SQL
    at: [2, 1]
  - id: merchant
    kind: system
    external: true
    label: Merchant systems
    at: [1, 3]
boundaries:
  - id: platform
    label: Payments platform
    contains: [api, db]
relations:
  - from: shopper
    to: api
    label: Uses
  - from: api
    to: db
    label: Reads and writes
    technology: JDBC
  - from: api
    to: merchant
    label: Sends invoices to
    technology: HTTPS/JSON
```
````

### Fields

Top level:

| Field | Required | Meaning |
|---|---|---|
| `type` | yes | `c4-context`, `c4-container`, `c4-component`, `deployment` or `sequence` |
| `title` | no | Caption drawn under the diagram |
| `style` | no | `classic` (the default) or `outline`; the draft's `diagram_style` is the fallback |
| `legend` | no | `auto` (the default for C4 and deployment) or `none` |
| `elements` | yes | List of at least one element (C4 and deployment diagrams) |
| `boundaries` | no | Dashed frames around groups of elements |
| `relations` | no | Arrows between elements |
| `orientation` | no | `auto` (default), `portrait` or `landscape` page for the figure |

Phase 4 adds `nodes` for `deployment` and `participants`, `messages` and
`fragments` for `sequence`; see `docs/specs/diagrams-phase4-c4-sequence.md`.

Element:

| Field | Required | Meaning |
|---|---|---|
| `id` | yes | `[a-z][a-z0-9_-]*`, unique in the diagram |
| `kind` | yes | See the allowed kinds below |
| `label` | yes | Name shown in bold |
| `technology` | no | Shown as `[technology]` under the label |
| `description` | no | Shown under the technology |
| `external` | no | `true` draws the element in grey (outside the system in scope) |
| `shape` | no | `web-browser`, `mobile-app`, `folder`, `bucket` or `terminal`; containers and components only |
| `at` | yes | `[row, column]`, zero-based non-negative integers |

Allowed kinds:

| Type | Kinds |
|---|---|
| `c4-context` | `person`, `system` |
| `c4-container` | `person`, `system`, `container`, `database`, `queue` |

Boundary: `id`, `label` (both required), `contains` (required, list of element
ids, at least one), and optional `kind` (`enterprise`, `system`, `container`).
The default kind is `system` in `c4-container`, `container` in `c4-component` and
none in `c4-context`; a boundary that contains another boundary defaults to
`system` in both C4 types. The kind draws a type line under the label. In
`c4-container` and `c4-component`, `contains` may name another boundary, which
nests it.

Relation: `from`, `to` (required, element ids), `label` (required), `technology`
(optional, shown as `[technology]` on its own line at 0.8 of the label size), and
`bidirectional` (default `false`; one line with an arrowhead at each end, only for
a symmetric relationship). `bidirectional` is available in `c4-context`,
`c4-container`, `c4-component` and `deployment`; in a sequence, swimlane or data
flow diagram it is `diagram_syntax`, with a message that says what to draw
instead. A two-way relation plus another relation in the opposite direction is
`diagram_syntax` too.

Unknown fields anywhere are an error (pydantic `extra="forbid"`), with a
"did you mean" hint like the frontmatter errors in `renderers/base.py`.

## 2. Model (`diagrams/model.py`)

Pydantic models `Diagram`, `Element`, `Boundary`, `Relation`. A single entry point:

```python
def parse_diagram(source: str) -> Diagram          # raises DiagramError(message)
def find_diagram_blocks(markdown: str) -> list[DiagramBlock]   # (index, source, line)
```

`DiagramError(ValueError)` carries a user-facing message. `find_diagram_blocks`
finds every ```` ```diagram ```` fence (also `~~~diagram`) in a Markdown body and
reports the line number of the opening fence, for error messages.

## 3. Validation (`diagrams/validate.py`)

`check_diagram(diagram) -> list[DiagramProblem]` where a problem has a `rule`, a
`message` and a `severity` (`error` by default; the notation warnings below are
`warning` and never fail a build; `info` is an observation that never fails
either):

| Rule | When |
|---|---|
| `diagram_syntax` | YAML does not parse, or the model rejects it (unknown field, missing field, wrong type, a `shape` on a kind that cannot have one) |
| `diagram_kind` | A kind is not allowed for the diagram type |
| `diagram_duplicate_id` | Two elements or boundaries share an id |
| `diagram_unknown_reference` | A relation or a boundary names an element that does not exist |
| `diagram_overlap` | Two elements share the same `at` cell |
| `diagram_boundary_overlap` | A boundary frame would cover an element it does not contain, or two unrelated frames intersect |
| `diagram_boundary_nesting` | A `c4-context` boundary names another boundary |
| `diagram_self_relation` | A relation goes from an element to itself |
| `diagram_line_crosses_element` | A relation segment passes through another element's box or person head |
| `diagram_line_hugs_element` | A relation segment runs parallel to, and within 4 pt of, the border of the box it attaches to, so the arrowhead is half hidden |
| `diagram_label_overlap` | warning: a relation label (or its numbered marker) covers another relation label, an element box, a frame label (a boundary label or a deployment node header), or crosses a frame border, after every placement step failed, or a frame header cannot fit its frame; a frame label rectangle that covers a box or a box edge stays an error |
| `diagram_marker_used` | warning: a relation label could not be placed and is drawn as a numbered marker, with its text in the key under the figure |
| `diagram_line_crosses_header` | warning: a relation line runs through a deployment node's header block |
| `diagram_frame_header_truncated` | warning: a compact frame header cannot fit even after the label and technology wrap; the frame could not grow without overlapping a neighbour |
| `diagram_line_kind_indistinct` | warning: a used `lines:` kind is drawn with the same tone and dash as the default relation line, so its key entry explains nothing |
| `diagram_line_crossings` | info: how many pairs of drawn relation lines cross, for a diagram that uses the compact (phase 13/14) layout; it never fails a build |
| `diagram_text_overflow` | error: an element's label, type line or description does not fit the box after wrapping, or a relation label needs more than three lines |
| `diagram_node_cycle` | A deployment node or boundary contains itself, directly or through others |
| `diagram_node_parent` | A member is listed inside two different deployment nodes or boundaries |
| `diagram_fragment` | A fragment index is out of range, or two fragments partially overlap |
| `diagram_vague_label` | warning: a C4 relation label is a generic word ("uses", "calls", "connects to", ...) |
| `diagram_missing_description` | warning: a C4 or deployment person, system, container or component has no `description` |
| `diagram_missing_technology` | warning: a C4 or deployment container, component, database or queue has no `technology`, or a relation between two containers has none (a component-to-component call is in process) |

`DocumentValidator.validate_package` runs these checks for every diagram in the
draft, for every profile, and reports each problem as a `ValidationIssue` with
the problem's severity, the rule above, and a message that starts with
`Diagram N (line L): ` so the author can find it. For non-deck profiles, a scene
wider than the three columns a portrait page prints (660 pt) is too wide: it moves
to its own landscape page (see §6) and, when it is still too wide there, reports
the warning `diagram_too_wide` with the number of columns that fit the page.
`validate` also writes one PNG per diagram to `previews/diagrams/`, named after
the diagram `id` (or its one-based index in the draft), using WeasyPrint and
`pdftoppm`; when either tool is missing it reports `diagram_preview_skipped` and
never fails. Problems that name elements, relations or frames carry their ids in
`ids`, so `--json` consumers can act on them without parsing the message.

## 4. Layout (`diagrams/layout.py`)

Units are points (1/72 inch). The layout is pure arithmetic and deterministic.

- Grid cell: `CELL_W = 160`, `CELL_H = 100`, gutters `GAP_X = 70`, `GAP_Y = 50`.
  A column gap that a horizontal relation crosses widens to hold that label
  between the frames (`LABEL_GAP_CLEARANCE = 8` on each side); deployment
  diagrams ask `element_cells` for this reservation.
- An element box fills its cell: `x = col * (CELL_W + GAP_X) + MARGIN`,
  `y = row * (CELL_H + GAP_Y) + MARGIN`, `MARGIN = 20`. Empty rows and columns are
  removed before placing (so `at: [0, 5]` alone is the same as `[0, 0]`), keeping the
  relative order.
- A person is drawn as a box with a head circle above it: the circle (diameter 28)
  sits inside the cell, the box takes the rest of the cell height.
- Boundary frame: bounding box of its elements, padded by `BOUNDARY_PAD = 18`, with
  its label at the bottom left inside the padding.
- Relation line: straight segment between the two box centres, clipped to the
  visible outline of each shape (rectangle, ellipse, diamond, cylinder with its
  caps, the store's bounds, and the person's body plus head circle). When two boxes are side by side and their vertical ranges overlap, the
  line is horizontal at the middle of the overlap; when they are stacked and their
  horizontal ranges overlap, it is vertical at the middle of that overlap. A person
  box is shorter than its cell, so this keeps a same-row relation straight instead
  of slightly diagonal. Relations between the same pair of elements, in either
  direction, are offset perpendicular to the segment (`-10`/`+10` pt for two,
  `-20`/`0`/`+20` for three), in YAML order. A segment that crosses a third
  element's box (or a person's head cell) is `diagram_line_crosses_element`.
- Relation label: the label and its `[technology]` sit on a white background;
  placement is deterministic and tries, in order: stay on the midpoint of the
  longest straight run that crosses no frame border, slide along that run
  (longest first), move to the other side of the line (half the label height plus
  2 pt), re-wrap narrower (at least 60 pt first, then one narrower pass before a
  marker), and finally replace the text with a numbered marker and list it in the
  key under the figure. A label sits on one straight run, never across a bend,
  and never over another relation's line: a label on a line crossing cannot be
  attributed. Every candidate is checked against every other relation label,
  every element box (a background may touch an edge by at most 0.5 pt), every
  frame header and header band and every frame border, so the block always has a
  real width and height. Markers are numbered in relation order and the key reads
  `1  Order changes (connectors)`. A mostly horizontal line (`|dx| > |dy|`) wraps
  to `GAP_X - 10` points; other lines wrap to 130 points. More than 3 label lines
  is `diagram_text_overflow`.
- A relation line inside nested deployment nodes is re-routed as an orthogonal
  polyline when the straight segment would run through a frame header (or its
  12 pt margin), cut a frame corner or cross a frame border more often than
  nesting requires. The router walks a deterministic visibility grid built from
  the obstacle edges and clearance tracks, so every border is crossed once and at
  a right angle. A routed line keeps 8 pt from every box it does not attach to,
  attaches in the middle 60 % of a side where it can, never attaches at a box
  corner, and never runs inside a frame header band. A straight line between a
  vertically or horizontally aligned pair is preferred; when a header's text
  spans the crossing point the line goes around the header, from the side that
  keeps its attachment in the middle 60 %. A line that is already clean keeps
  its exact straight geometry.
- A frame label wraps to the frame's inner width and its background is clamped
  inside the frame, so a long deployment header never paints over a border. A
  node's header owns the full-width strip above its contents: relation labels
  stay out of it, and a header line that cannot fit its frame at all is
  `diagram_label_overlap` with the frame id.
- Text wrapping uses a fixed width estimate, not a font file, so the layout is the
  same on every machine: average character width `0.55 * font_size`. Label 11 pt
  bold, type line 9 pt, description 9 pt, relation label 8 pt. Each box shows its
  C4 type under the label: `[Person]`, `[Software System]`,
  `[Container: <technology>]`, `[Database: <technology>]` or
  `[Queue: <technology>]`, without the technology when it is not given. A person
  or system with a technology appends it the same way. Inside a box: up to 2
  label lines, 2 type lines (a long technology wraps instead of being dropped),
  3 description lines, and the whole text block must fit
  the box height minus `2 * TEXT_PAD`; beyond that is `diagram_text_overflow`.
  A cylinder reserves its top cap (`2 * min(12, 0.25 * height)`) as well: the
  text block moves below the cap when it would otherwise cross the lower arc (a
  short sequence participant), while a tall box whose text already clears the cap
  keeps its historical centre. The overflow check uses that reduced height.
- Canvas size: the bounding box of everything plus `MARGIN`; caption adds 24 pt.
  `build_scene(diagram, caption=False)` omits the band when the caller draws the
  title itself. The caption itself is `<Type> diagram: <title>`, or just the
  type when there is no title; a title that already opens with the type words is
  not prefixed again.
- A boundary with a `kind` reserves its type line in the bottom pad, so the
  `[Software System]` (or `[Enterprise]`, `[Container]`) block never touches the
  element above it. A nested boundary adds `BOUNDARY_PAD` per level, and a row
  gap reserves the extra type-line room of the frames that close there.
- Container shapes (`web-browser`, `mobile-app`, `folder`, `bucket`, `terminal`)
  keep the cell size. The layout emits their chrome as `SceneDecoration`
  primitives (lines, rectangles, ellipses and the `>_` glyph), so every emitter
  draws the same cues; `BOX_CHROME_HEIGHT` reduces the text height in the
  overflow check. A component's two-rectangle UML icon is a decoration too.
- The legend is built from the scene: one entry per element style (including
  each container shape), one per frame style and one per line style (a
  two-headed relation is `Bidirectional relationship`, with both heads on its
  swatch), in drawing order. Entries are laid out in rows inside the diagram width (the canvas only
  widens when a single entry cannot fit) and placed below the drawing, above the
  caption. `legend: none` leaves the scene geometry and height exactly as before.

The output is a `Scene` dataclass: `width`, `height`, and ordered lists of
`SceneBox` (id, kind, x, y, w, h, fill, stroke, text lines with size and weight,
external, shape, decorations), `SceneFrame` (boundary), `SceneLine` (x1, y1, x2,
y2, label lines, arrow at end), `SceneCircle` (person head), `SceneLegend`
(swatch and label per entry) and an optional caption. Drawing order: frames,
lines, boxes, circles, then relation and frame labels, then the legend.

### Style

C4 colours, kept in one dict so later phases share them:

| Kind | Fill | Text |
|---|---|---|
| person | `#08427B` | white |
| system | `#1168BD` | white |
| container, database, queue | `#438DD5` | white |
| any element with `external: true` | `#999999` | white |
| boundary | no fill, dashed `#444444` stroke | `#444444` |
| relation | `#707070` stroke, 1 pt | `#444444` |

Shapes: `database` is a cylinder (in SVG: path with an elliptical top), `queue` a
horizontal cylinder or a rounded box with a small marker; `system` and `container`
rounded rectangles (radius 6). Phase 2 and 3 map these to the closest preset
shapes (`can` for the cylinder).

### Themes (phase 9)

`style: outline` recolours a finished `Scene` instead of changing its geometry,
so both themes share one layout. The palette is one table in
`diagrams/theme.py`: person `#2E7D32`, internal system/container/database/queue
`#1565C0`, component `#1E88E5`, external element `#B71C1C`, deployment node frame
`#424242` (solid), boundary frame `#1565C0` (dashed) and relation lines `#424242`
(dashed). Every element is filled `#FFFFFF`, with a 2 pt outline and a 1.25 pt
frame border; the name, type line and description use the outline colour, and the
shape chrome (browser dots, phone speaker, terminal glyph, queue marker) uses it
too. A data flow trust boundary keeps its red, and a text-sized data flow store
or external entity is recoloured without moving. A two-headed `bidirectional`
relation keeps both heads on its dashed graphite line, with the
`Bidirectional relationship` legend entry. A sequence keeps its reply as the only
dashed message, because the dash carries meaning there. The legend is themed
after it is built, so its swatches match the drawing. `diagram_style` in the
front matter is the draft-wide default; the diagram's own `style` wins.

### Scene primitives (phase 4a)

Phases 4 and 5 add models and layouts; the drawing features they need already
live in the `Scene` and in all three emitters. Every field has a default that
reproduces the phase 1-3 output.

- `SceneLine`: `dashed` (default `False`), `arrow` (default `"filled"`; `True`
  is `"filled"`, `False` is `"none"`, and `"open"` draws two strokes), `points`
  (default `()`, an optional polyline through intermediate points),
  `label_x`/`label_y` (default `None`; otherwise the label sits at the middle of
  the longest segment) and `stroke` (default `None`, the relation style).
  `glued` (default `True`) keeps a line on its scene geometry even when it names
  a source and a target; a sequence message sets it to `False`, because its
  lifelines are not shapes.
- `SceneBox`: `shape` (derived from the kind when empty: `can` for a database,
  `queue` for a queue, `round` otherwise; also `rect`, `ellipse`, `circle`,
  `diamond`, `store` and `node`), `stroke_width` (default `1.0`) and
  `text_color` (default `None`, the kind's style).
- `SceneFrame`: `style` (`dashed` default, `solid`, `lane`), `label_position`
  (`bottom-left` default, `top-left`, `left-header` for a fixed
  `LANE_HEADER_W = 90` pt header column on the left; its label is horizontal,
  wrapped to the column minus 8 pt, vertically centred and left aligned; `none`
  leaves the label to a `SceneLabel`), `fill` (default `None`; lanes alternate a
  light fill) and `sublabel` (default `None`; a deployment node's technology
  under its label).
- `SceneLabel`: a white label rectangle (`fill`, optional `stroke`, `text_color`,
  `align`) drawn above frames and lifelines. Sequence fragments use one for the
  UML operator tag and one for the guard.
- Variable gutters: `gap_size(base, closing, opening)` is
  `max(base, 2 * 4 + BOUNDARY_PAD * (closing + opening))`. `element_cells`
  widens only the gaps where nested frames need room, so without nesting the
  cells keep `GAP_X`/`GAP_Y`. A frame that opens at a row gap with a top-left
  label (a deployment node) also reserves its header height (label and sublabel
  lines at `LINE_HEIGHT`) plus a small clearance, so a relation label at the gap
  midpoint stays above the header. `boundary_element_ids` resolves a boundary whose
  `contains` names another boundary, so phase 4 only adds the model change.
- Frame labels are drawn last, on a small rectangle filled with the frame fill or
  white, so a relation line that crosses a frame never strikes through the text.
- Emitters: dashed lines use `stroke-dasharray="4 3"`, `MSO_LINE.DASH` and
  `a:prstDash val="dash"`; open arrows are two SVG strokes and
  `a:tailEnd type="arrow"` in PPTX and DOCX; `none` draws no head. Polylines are
  an SVG `<polyline>`, a PPTX freeform (never glued) and one DOCX `a:custGeom`
  path. Shapes map to the closest preset (`ellipse`, `diamond`, `rect`); a data
  store is an open three-edge path (SVG/DOCX) or a no-line text rectangle plus
  three lines (PPTX), and a queue keeps its three white marker strokes in every
  emitter. Frames draw their solid/dashed style, fill, top-left label and
  sublabel, or a left-header label in its column.

## 5. SVG (`diagrams/svg.py`)

`scene_to_svg(scene) -> str`: a standalone `<svg>` with `viewBox`, `width` and
`height` in `pt`, `role="img"`, a `<title>` (the diagram title or "Diagram") and a
`<desc>` listing the elements and relations in plain words, for accessibility and
for text extraction. Font family: `Liberation Sans, Arial, Helvetica, sans-serif`.
Text is escaped. Output is byte-stable: fixed number formatting (`%.1f`), no ids
generated from memory addresses, no timestamps.

## 6. Integration

- `renderers/base.py`: `markdown_to_html` replaces each diagram block with
  `<figure class="diagram">` + the SVG + `<figcaption>` (title) before or after the
  Markdown conversion, so every HTML-based output gets it. An invalid diagram is not
  silently dropped: the build fails with the `DiagramError` message (wrapped in
  `DraftError`), the same as an invalid frontmatter.
- PDF (WeasyPrint): inline SVG renders natively. Check the restricted URL fetcher
  used for proposals does not block it (it should not, nothing is fetched).
- HTML templates: add `figure.diagram { margin: 12pt 0; text-align: center;
  break-inside: avoid; }` and `figure.diagram svg { max-width: 100%;
  max-height: 660pt; height: auto; }` to the shared CSS of every template that
  renders `body_html`, so the drawing, its legend and its caption stay on one
  page and a tall drawing scales down to fit. On a landscape page the paper is
  shorter, so `.landscape-block figure.diagram svg` is fitted to
  `{{ landscape_figure_height }}`, the landscape text height the renderer
  computes from the same geometry.
- DOCX: the same scene as native DrawingML shapes inside one inline group (phase
  3), scaled down to the text width and to the section's text height, never up;
  the caption is a centred, italic paragraph under the drawing, and the drawing
  paragraph keeps with it. Lines are not glued to the boxes, because Word only
  glues connectors inside a drawing canvas.
- PPTX (phase 2): `diagrams/pptx.py` draws the scene with native shapes, scaled
  into the body region of a `content` slide and centred, with no theme shadow.
  Connectors come in two flavours. A relation that is alone between its pair is
  glued: its geometry runs from the nearest connection site of the source box to
  the nearest site of the target box, and `a:stCxn`/`a:endCxn` name those sites,
  so the file, PowerPoint and LibreOffice all show the same line; its label sits
  at the midpoint of that segment. A relation that shares its pair with another
  one (parallel) is the one case where it is not glued: gluing would snap all of
  them to the same sites and collapse the pair into one line, so it keeps the
  offset scene geometry and the scene label offsets. Deck validation reports
  `deck_diagram_count`, `deck_diagram_mixed` and `deck_diagram_layout` as errors
  and `deck_diagram_small` as a warning.
- Page orientation: `diagrams/page.py` reads the paper and margins from the
  template (`@page` in the HTML, the first section in the DOCX) and
  `diagram_page_orientation(scene, portrait_width, landscape_width)` is the one
  pure decision, shared by the PDF renderer, the Word renderer and the validator.
  It turns only a scene wider than `MAX_SAFE_DIAGRAM_WIDTH` (three columns, the
  phase 1 `diagram_too_wide` measure) and only when landscape prints it larger, so
  a diagram that never warned stays portrait.
  `wrap_landscape_figures` groups each landscape figure with the heading(s) and
  the short paragraph that introduce it into `div.landscape-block`; the templates
  give that block the named `diagram-landscape` page, sized from the template's
  own paper (`{{ landscape_page_size }}`), with the same margins and counters. The
  two-column proposal leaves the block outside the column wrapper, because
  WeasyPrint cannot change the page inside a column container. In Word the whole
  block goes inside one next-page landscape section (a page break between two wide
  figures), one column, with the running footer copied from the previous section;
  the section after restores the original `sectPr` children except `titlePg`,
  which belongs to the document's first page. A heading never stays alone on the
  portrait page before its diagram.
- Lint, language and placeholder checks ignore the YAML inside diagram blocks;
  placeholders inside a diagram are still errors. The evidence check instead sees
  the diagram's visible text, through `diagram_visible_text(source)`: title,
  labels, type/technology lines, descriptions, relation labels and technologies,
  and boundary labels. A technology shown only in a diagram is still checked
  against the profile.

## 7. CLI

New command `docforge diagram`, in `cli/documents.py`, registered in
`cli/__init__.py` after `build`:

```
docforge diagram <draft.md | file.yaml> [-o OUT_DIR] [--check]
```

- With a draft, renders every diagram block to `OUT_DIR/<draft-stem>-diagram-N.svg`
  (default `OUT_DIR` is the draft folder's `previews/`).
- With a `.yaml`/`.yml` file, renders that one diagram to `<stem>.svg`.
- `--check` only validates and prints problems, writing nothing. Warnings are
  printed in yellow and do not change the exit code: it is 1 only when a diagram
  has an error.

## 8. Tests (phase 1)

New `tests/test_diagrams.py`, using only fixtures under `tests/fixtures/`:

- Parsing: valid context and container examples; each validation rule triggered by
  a minimal bad example, asserting the rule name.
- Layout: positions of a known 2x2 grid; empty row and column compaction; boundary
  frame encloses its members; line endpoints lie on box borders.
- SVG: well-formed XML (parse with lxml), contains every label, same output twice
  (byte-identical), escapes `<` and `&` in labels.
- Integration: a generic draft and a proposal draft with a diagram build to PDF; the
  PDF text contains the element labels; the DOCX contains a native drawing (see
  `tests/test_diagrams_docx.py`); `validate` reports `diagram_unknown_reference` for
  a broken draft.
- CLI: `docforge diagram` writes the SVG files and `--check` exits 1 on a bad file.

A sample proposal fixture with a C4 container diagram goes in
`tests/fixtures/` and is also shown in the README section on diagrams.

Phase 8 has its own `tests/test_diagrams_phase8.py`: the legend entries, its
placement and all three emitters, the `legend: none` golden files, the caption
prefix rules, boundary type lines and nesting, each container shape and the
component icon, the technology line size, the three warnings (including that they
do not fail validation) and the Mermaid boundary kinds.

Phase 9 has `tests/test_diagrams_phase9.py`: the classic goldens stay byte
identical, the outline SVG fills and palette, the native PPTX and DOCX fill,
line width and text colour, the themed legend, the front-matter default and the
per-diagram override, sequence, swimlane and data flow outlines, and the rejection
of an unknown `style` or `diagram_style`.

Phase 10c has `tests/test_diagrams_icons.py`: the icon model and its validation
(unknown id with suggestions, missing pack warning, pin), the YAML round trip,
sync from a synthetic zip (extraction, PNG fallback, manifest, terms gate,
idempotence), the `--json` envelopes of `list`, `status` and `show`, the
provenance record and its verification, and the CI check that no vendor icon
file is committed. The tests use a fake pack built from synthetic SVGs, never
vendor artwork.

## 9. Docs

- README: a "Diagrams" section with the example above, the kinds table, the
  legend, boundaries, container shapes, icons and notation checks, and the command.
- `docs/diagram-icons.md`: the icon packs, sync and cache, pins, terms,
  offline use with `--from` and provenance.
- AGENTS.md / CLAUDE.md: one line in the quick command reference for
  `docforge diagram`.
