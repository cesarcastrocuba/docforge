# Diagrams, phase 2: native PowerPoint shapes

Builds on phase 1 (`docs/specs/diagrams.md`). The layout (`build_scene`) is reused
unchanged; this phase only draws a `Scene` with native PowerPoint shapes.

## Authoring

A slide may contain one diagram block. The slide keeps its title and speaker notes.

````markdown
---
<!-- layout: content -->
# The platform at a glance

```diagram
type: c4-container
...
```

Note: Walk through the flow from the customer to the invoice.
````

Deck validation (`validate/deck.py`), all errors unless stated:

| Rule | When |
|---|---|
| `deck_diagram_count` | More than one diagram block on a slide |
| `deck_diagram_mixed` | A slide has a diagram together with body text, a table, a chart or an image |
| `deck_diagram_layout` | The slide layout is not `content` (a diagram needs the body region) |
| `deck_diagram_small` (warning) | After scaling to the body region, the smallest text would be below 8 pt |

The phase 1 warning `deck_diagram_pending` is removed. `SlideData` gets
`diagram_source: Optional[str]` (and `diagram_line`), keeping `has_diagram`.

## Drawing (`src/docforge/diagrams/pptx.py`)

`draw_scene_on_slide(slide, scene, region) -> None`, called from
`PptxRenderer._render_content` when the slide has a diagram.

- **Scale:** fit the scene into the body region (the same region used for tables and
  charts), keeping its aspect ratio, centred. Every coordinate and every font size is
  multiplied by the same factor. Convert points to EMU with `Pt()`.
- **Shapes**, drawn in the scene order (frames, boxes, circles; then connectors; then
  labels on top, so z-order matches the SVG):
  - container, system, person box: `MSO_SHAPE.ROUNDED_RECTANGLE`, adjustment set so the
    corner radius matches 6 pt at the scaled size.
  - database: `MSO_SHAPE.CAN`.
  - queue: rounded rectangle (same as container); the three marker strokes are optional.
  - person head: `MSO_SHAPE.OVAL`.
  - boundary: `MSO_SHAPE.RECTANGLE`, no fill, 1 pt dashed line (`MSO_LINE.DASH`) in the
    boundary colour, plus a separate text box for its label at the bottom left.
  - Fill and line colours from `DIAGRAM_STYLES`; no shadow (set `shadow.inherit = False`).
- **Text in boxes:** one paragraph per `SceneText` line (the layout already wrapped
  them), centred, bold where the scene says so, colour from the style, size scaled,
  vertical anchor middle, zero insets except the scaled `TEXT_PAD`, word wrap off,
  auto-size none. Do not set a font name: the deck theme font applies.
- **Connectors:** `shapes.add_connector(MSO_CONNECTOR.STRAIGHT, ...)` from the scene's
  `(x1, y1)` to `(x2, y2)`, glued to the source and target shapes with the connection
  site nearest to each endpoint (rectangles: 0 top, 1 left, 2 bottom, 3 right; for
  the can and oval use their sites in the same spirit). Arrow head: `a:tailEnd
  type="triangle"` on the line properties. Line colour and width from the relation style.
  **Gluing must not move the drawn endpoints away from the scene geometry in the PDF.**
  python-pptx's `begin_connect` moves the endpoint to the site; if that changes the
  picture, write the `a:stCxn` / `a:endCxn` references directly in the connector XML
  and keep the scene coordinates. Then convert the deck to PDF with the existing
  LibreOffice path and check whether LibreOffice re-routes glued connectors. Report what
  you observe and choose the option whose PDF matches the SVG geometry; if no option
  can keep both gluing and geometry, keep gluing to the nearest sites and document the
  difference in the spec.
- **Relation labels:** a text box at the scene label position with white fill, the
  scaled relation font size, centred, one paragraph per line.
- **Determinism:** shape names are `Diagram <element id>`, `Diagram relation N`,
  `Diagram boundary <id>`; no random ids. Two builds produce identical bytes (the
  existing deterministic save already normalises timestamps).

## Tests (`tests/test_diagrams_pptx.py`)

- A deck fixture with one diagram slide builds; the slide has one shape per element,
  head, boundary and relation label, with the expected names and texts.
- Every connector is glued: its XML has `a:stCxn` and `a:endCxn` pointing at the ids of
  the source and target shapes.
- Arrow heads present (`tailEnd type="triangle"`).
- Scaling: a scene wider than the region is scaled down; shapes stay inside the region.
- Each new deck rule triggered by a minimal fixture.
- Same deck built twice gives identical bytes.
- The PDF built from the deck contains the element labels (text extraction).

## Docs

README "Diagrams" section: a subsection "In presentations". Update
`docs/specs/diagrams.md` phase list status. CLAUDE.md presentation workflow: one line
saying a slide may hold one diagram block.
