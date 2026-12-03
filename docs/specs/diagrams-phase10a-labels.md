# Diagrams phase 10a: labels, frames and the visual check

Part of [phase 10](diagrams-phase10-cloud-icons.md). Branch `diagrams-10a-labels`, from
`diagrams-10`. Runs in parallel with 10b (placement) and 10c (icon packs): stay out of
`autolayout.py`, `deployment._arrange`/`deployment_positions` and anything under icons.

## Problems to fix (all reproduced by the fixtures)

Fixtures: `tests/fixtures/diagrams/phase10/` (`context-auto.md`, `container-auto.md`,
`deployment.md`). Render with `uv run docforge diagram <fixture> -o <dir>`.

1. **Overlapping relation labels pass the check.** In `context-auto.md` the labels
   "Order changes (connectors)" and "Looks up products" are drawn on top of each other in the
   middle of the figure, yet `docforge diagram --check` prints "No diagram problems".
2. **Labels erase frame borders.** In `deployment.md` the label backgrounds of "Same consumer
   group" and "Private endpoint" are painted over the right edge of "Current cloud" and the
   top edge of "Managed streaming", so the frames look broken.
3. **Lines through frame headers.** The arrow into "Hub firewall" runs through the header
   text of "Network hub"; the arrow into "Event cluster" runs through "Managed streaming"'s
   header.
4. **Diagonal relations crossing frames** ("Private endpoint" cuts through the corner of
   "Managed streaming"'s frame before entering it).
5. **Clipped text.** In `deployment.md`, "Order services" has technology "Same images,
   autoscaled", but the box shows "[Container: Same images," and drops the rest. Element
   text must never be dropped: wrap it, grow the box (all boxes in the same grid row grow
   together) or, as the last resort, report it as an error.

## Requirements

### Label placement
- After routing, every relation label is checked against: every other relation label, every
  element box, every frame (boundary or deployment node) header block, and every frame
  border. A label must not overlap any of them.
- Resolution order per label: (1) slide along its own line, longest segments first; (2) try
  the other side of the line, offset by half the label height plus 2 pt; (3) re-wrap to a
  narrower width (no narrower than 60 pt); (4) replace the text with a numbered marker
  (a small circle with 1, 2, 3 …) on the line and add a key under the figure,
  "1  Order changes (connectors)". Markers are numbered in relation order and are stable.
- Placement is deterministic: same input, same bytes.
- Reuse the existing helpers in `layout.py` (`label_overlaps`, `frame_edge_overlaps`,
  `clear_line_label_center`, `place_line_labels`); extend them rather than adding a second
  mechanism. Every diagram type that draws relation labels on a `Scene` benefits
  (C4, deployment, dataflow; swimlane and sequence keep their own rules unless a fixture
  shows the same defect).

### Lines and frames
- A relation line must not pass through a frame's header block (label + type line). Route
  the last segment so it enters the frame below its header, or start the elbow lower.
- A line that enters or leaves a frame crosses its border once, roughly perpendicular;
  prefer an orthogonal elbow over a diagonal when the diagonal would cross a frame corner.
  Do not change routes that are already clean (existing goldens must not move unless they
  had one of these defects; list every golden you update and why).

### Check and warnings
- `docforge diagram --check` and `docforge validate` report, as warnings with element and
  relation ids: label overlaps that could not be resolved, markers that were used, lines
  crossing a frame header, and clipped text (as an error).
- `--json` output carries the same problems with `code`, `severity`, `ids`.

### Visual check in `validate`
- `docforge validate <folder>` writes one PNG per diagram to `previews/diagrams/`
  (`<diagram-id or index>.png`), the way decks already get previews, using the tools already
  in the environment (render the SVG to PDF with WeasyPrint, then `pdftoppm`; skip with a
  note if a tool is missing, never fail).

## Acceptance

- The three fixtures render with no overlapping labels, intact frame borders, no line
  through a header, and the full technology text. Check by rendering PNGs and looking at
  them; attach the before/after PNG paths in the report.
- `--check` on a copy of `context-auto.md` from before the fix would have reported the
  overlap (add a test that builds a scene with two forced-overlapping labels and asserts the
  warning).
- Tests for each resolution step, marker numbering, the key under the figure in SVG, DOCX and
  PPTX, header avoidance, frame border preservation, clipped-text detection.
- SVG, DOCX and PPTX draw the same placement (markers and key included).
- Run only `tests/test_diagram*` and the tests you add while iterating; run the full suite
  once at the end, alone (it takes about 50 minutes; never two runs at once).

## Report

Write `REPORT.md` in the worktree root: what changed, files, tests, goldens updated and why,
before/after PNGs, anything left.
