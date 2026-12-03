# Diagrams, phase 9: `style: outline` theme

Builds on phases 1-8 (main includes phase 8: legend, container shapes, boundary types).
Phase 7 (landscape pages, outline-accurate arrow endpoints, bidirectional relations) is
being finished in another worktree and will be rebased after you; keep edits to shared
files focused (prefer a theme table plus small lookups over rewriting drawing code).
Copy this file to `docs/specs/diagrams-phase9-outline-theme.md` and update the status in
`docs/specs/diagrams.md`.

## Goal

A second visual theme in the style of the newer c4model.com examples: white-filled shapes
with a coloured 2 pt outline and text in the outline colour, instead of the filled blue
boxes with white text. C4 does not dictate colours; the theme must stay consistent and
readable in black-and-white print (shape and border style must still distinguish kinds).
Do not copy images from c4model.com.

## Syntax

- Diagram field `style: classic | outline` (default `classic`, today's look, byte-identical
  SVG goldens).
- Document-wide default: optional front-matter key `diagram_style: outline` in a draft
  (CV, proposal, generic, deck) applies to every diagram without its own `style`.
  A diagram's own `style` wins.

## Outline palette (one table, used by all three emitters and the legend)

| Kind | Stroke and text |
|---|---|
| person | `#2E7D32` (green) |
| software system (internal) | `#1565C0` |
| container, database, queue, container shapes | `#1565C0` |
| component | `#1E88E5` |
| external system / external person | `#B71C1C` (red) |
| deployment node frame | `#424242` |
| boundary frame | `#1565C0`, dashed, label in the same colour |
| relation lines | `#424242`, dashed in outline style (as in the C4 examples), arrow filled |

- Fill white `#FFFFFF` for every element; the database top cap and the bucket rim are
  drawn as outlines, the queue marker and container-shape chrome use the stroke colour.
- Stroke width 2 pt for elements, 1.25 pt for frames; text: name bold in stroke colour,
  type line and description in stroke colour.
- The person shape keeps the head + body, outlined.
- Sequence, swimlane and data flow honour `style: outline` too (participants and steps
  outlined; data-flow processes outlined circles; trust boundary stays red dashed).
- The legend follows the theme automatically (swatches drawn with the same style).

## Emitters

SVG, PowerPoint and Word draw the outline theme with native shapes (no images). Contrast:
every text colour on white must be >= 4.5:1 (all colours above are). Arrow endpoints and
geometry are unchanged by the theme.

## Validation

Unknown `style` value is `diagram_syntax` with the allowed values. `diagram_style` in
front matter with an unknown value is a front-matter error with the same message.

## Tests

`tests/test_diagrams_phase9.py`: classic goldens unchanged; outline SVG uses white fills
and the palette per kind; PPTX/DOCX shapes have white fill, coloured line of the right
width, text colour; legend in outline style; front-matter default and per-diagram
override; sequence/swimlane/dataflow outline; unknown values rejected.

## Docs

README Diagrams: "Themes" subsection with a short example and the palette table.

## Report

Write `report-phase9.md` in the worktree root (not committed): files changed, decisions,
deviations, evidence (render PDF/DOCX/PPTX and look), final `uv run pytest -q` line. Do not
commit or push.
