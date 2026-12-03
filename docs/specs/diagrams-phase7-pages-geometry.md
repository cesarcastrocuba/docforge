# Diagrams, phase 7: landscape pages, shape-accurate arrows, bidirectional relations

Builds on phases 1-6 and the polish PR (#30). Copy this file to
`docs/specs/diagrams-phase7-pages-geometry.md` and add a status line to
`docs/specs/diagrams.md`. Another agent works on phase 8 (C4 notation: legend, title
prefix, boundary types, container shapes) in parallel in another worktree: keep your edits
to shared files (`layout.py`, `svg.py`, `pptx.py`, `docx.py`, `model.py`) focused, in
separate helper functions where possible, so the later rebase is easy.

## 1. Landscape pages for wide diagrams (Word and PDF documents)

Today every diagram in a document (CV, proposal, etc.; not decks) sits on a portrait page
and a wide diagram is scaled down until its text is tiny (`diagram_too_wide` warning).

- New optional diagram field `orientation: auto | portrait | landscape` (default `auto`),
  valid for every diagram type. `--print-layout` and `diagram_to_yaml` keep it when set.
- `auto`: the diagram goes on its own landscape page when, on the portrait text width of
  the document's template, its smallest text would print below the same threshold used by
  `diagram_too_wide`, and landscape gives it a larger scale. Otherwise portrait. Put this
  decision in ONE pure function (e.g. `diagram_page_orientation(scene, portrait_width,
  landscape_width) -> "portrait" | "landscape"`) used by both renderers and by the
  validator.
- PDF (WeasyPrint, `renderers/base.py` + every `templates/*/*.html`): the figure (diagram +
  caption) gets a CSS named page, e.g. `figure.diagram.landscape { page: diagram-landscape;
  }` with `@page diagram-landscape { size: <template paper> landscape; }` keeping the same
  margins, header/footer and page counters as the template's normal `@page`. The flow
  returns to portrait after the figure. Check every template, including the CV ones.
- Word (`renderers/docx_renderer.py`): a section break (next page) before the figure and
  another after it; the middle section is landscape (`w:orient="landscape"`, width and
  height swapped, margins rotated sensibly), headers/footers linked to previous so page
  numbers and footer text continue. The section after returns to the original portrait
  settings, including columns and any other `sectPr` children the template had. The
  diagram is sized to the landscape text width.
- The paper size comes from the template (A4 or Letter), never hard-coded.
- `diagram_too_wide` is only reported when the diagram is still below the threshold on a
  landscape page (or the user forced `portrait`).
- The table of contents and page numbers must remain correct (verify with a real build
  and a PDF render of the DOCX through LibreOffice).
- Decks (PowerPoint) are unchanged; `orientation` is ignored there without an error.

## 2. Arrows end on the visible outline of the shape

Today a line between two elements is clipped against the rectangle of the cell box, so it
stops short of circles, ellipses, diamonds, cylinders and data stores (there is a visible
gap in the data-flow example between the arrows and the process circles).

- One geometry helper (e.g. `outline_point(box, toward_x, toward_y)` or
  `clip_to_outline(box, segment)`) that returns where a segment from inside the box
  leaves the visible outline for every `SceneBox.shape`: `rect`, `round` (rect is fine),
  `ellipse`/`circle` (analytic), `diamond` (four edges), `can` (side rectangle plus
  the elliptical top/bottom caps), `queue`, `store`, `node`, and the person shape (body
  rectangle plus head circle).
- Use it everywhere a line endpoint is placed against an element: C4 relations, deployment,
  data flow, swimlane steps (start/end circles, decision diamonds), and the autolayout
  crossing check if it shares the geometry. Axis-aligned routing and parallel offsets keep
  working (offset lines still end on the outline).
- The arrowhead tip touches the outline (gap <= 1 pt, no overlap into the shape).
- PowerPoint glued connectors are unchanged (they attach to connection sites).
- Golden SVGs: rectangles must stay byte-identical. Where an endpoint changes because the
  shape is not a rectangle, regenerate that golden and list each regenerated file and why
  in your report.

## 3. Data-flow store and frame labels

In the data-flow example the store "D1 Order payments" fills its whole cell, so its bottom
edge runs into the trust boundary label "Company network".

- Size the store box like an external element (text-sized height, cell-centred), not the
  full cell.
- Generalise the existing `diagram_label_overlap` check (or add one) so a frame label that
  overlaps a box or a box edge is reported, and make the layouts reserve room for frame
  labels so the example does not trigger it.

## 4. `bidirectional: true` on relations

The C4 convention is one unidirectional arrow per relationship, labelled from the side that
initiates it. Two-headed arrows are allowed only for symmetric relationships where neither
side is the caller (replication, synchronisation, peer exchange).

- `Relation.bidirectional: bool = False`, allowed in `c4-context`, `c4-container`,
  `c4-component` and `deployment`. In any other type it is `diagram_syntax` with a message
  that explains why (sequence: use a reply message; data flow: two named flows; swimlane:
  two flows).
- Drawn as a single line with an arrowhead at both ends: SVG marker-start/marker-end (or
  two heads), PPTX `a:headEnd` + `a:tailEnd`, DOCX `a:headEnd` + `a:tailEnd`. One label.
  Glued in PPTX like a normal straight relation.
- A relation `A -> B` with `bidirectional: true` plus another `B -> A` is
  `diagram_syntax` ("already bidirectional").
- Mermaid `BiRel*` imports as ONE relation with `bidirectional: true` (update the golden
  files and say which changed). D2 `<->` likewise if the D2 importer supports it.
- `diagram_to_yaml` writes it only when true.

## Tests

`tests/test_diagrams_phase7.py`: orientation decision function (portrait, landscape,
forced values); PDF HTML contains the landscape page rule for a wide diagram and not for a
narrow one; DOCX has three sections with the middle one landscape and swapped page size,
footer linked; endpoints on the outline for each shape (distance from the shape outline <=
1 pt, by geometry); no regression for rectangles (existing goldens); store sized to text;
frame label vs box overlap rule; bidirectional in each emitter and its rules; BiRel import.

## Docs

README Diagrams section: "Page orientation" subsection and a short "Two-way relations"
note explaining the convention above. Spec status update.

## Report

Write `report-phase7.md` in the worktree root (not committed): files changed, decisions,
deviations with reasons, regenerated goldens, evidence (commands and results), final
`uv run pytest -q` line. Do not commit or push.
