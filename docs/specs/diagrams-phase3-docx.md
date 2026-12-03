# Diagrams, phase 3: native Word shapes

Builds on phase 1 (`docs/specs/diagrams.md`). The layout (`build_scene`) is reused
unchanged; this phase draws a `Scene` as native DrawingML shapes in the DOCX and
removes the phase 1 placeholder paragraph and the `diagram_docx_pending` warning.

python-docx has no API for shapes, so the XML is generated with lxml through
python-docx's oxml layer. No new dependency.

## Output structure (`src/docforge/diagrams/docx.py`)

`add_scene_paragraph(builder_or_doc, paragraph, scene, max_width_pt) -> None` puts the
whole diagram in **one inline drawing** inside its own paragraph, so it flows with
the text, never floats over it, and cannot be separated:

```
w:p (centred, keep with next so the caption stays with it)
  w:r
    w:drawing
      wp:inline (extent = scaled scene size, docPr id unique in the document, name "Diagram N", descr = the SVG <desc> text)
        a:graphic
          a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingGroup"
            wpg:wgp
              wpg:cNvGrpSpPr
              wpg:grpSpPr  (a:xfrm off 0,0 ext = scene size; chOff/chExt identical)
              wps:wsp ... one per shape, in scene drawing order
```

Wrap it in `mc:AlternateContent` / `mc:Choice Requires="wpg"` only if Word or
LibreOffice needs it; declare the `wpg`, `wps`, `wp14`, `a` and `mc` namespaces and
add the prefixes to `mc:Ignorable` on the document root as Word itself does. Decide
with evidence: build a document, open it with python-docx, convert it to PDF with
LibreOffice (`soffice --headless --convert-to pdf`) and look at the page image. Report
which variant you kept and why.

### Shapes (`wps:wsp`)

- Element boxes: `a:prstGeom prst="roundRect"` (radius via `a:avLst` guide `adj`
  matching 6 pt), database `prst="can"`, person head `prst="ellipse"`, boundary
  `prst="rect"` with `a:noFill` and `a:ln` dashed (`a:prstDash val="dash"`).
- Colours from `DIAGRAM_STYLES` (`a:solidFill/a:srgbClr`).
- Text inside boxes: `wps:txbx/w:txbxContent` with one `w:p` per `SceneText` line,
  centred, run size in half-points, bold where required, colour from the style;
  `wps:bodyPr` with insets equal to the scaled `TEXT_PAD`, `anchor="ctr"`,
  `wrap="none"` (the layout already wrapped the lines).
- Relations: a `wps:wsp` with `a:prstGeom prst="line"` (or `straightConnector1`)
  whose `a:xfrm` covers the segment, using `flipH` / `flipV` for the direction, and
  `a:ln` with `a:tailEnd type="triangle"`. The lines are **not glued** (Word only glues
  connectors inside a drawing canvas); that is expected.
- Relation labels: a text-box `wps:wsp` with white fill and no line, at the scene label
  position, size from the scene.
- Boundary label: a text-box `wps:wsp` at the bottom left of the frame.

### Size

Scale the scene to fit `max_width_pt` = the section's page width minus its left and
right margins, keeping the aspect ratio; never scale up. Every coordinate and font size
is scaled. Text sizes are rounded to whole half-points.

### Caption

When the diagram has a title, a paragraph after the drawing with the title, centred,
italic, body style (the PDF uses the figcaption the same way).

### Determinism

`docPr` ids and shape ids come from a counter owned by the builder, starting at a fixed
value per document; no random or memory-based ids. Same draft, same bytes.

## Integration

`_DocxBuilder._render_diagram` builds the scene from the figure's source. The figure in
`markdown_to_html` therefore needs to carry what the DOCX needs: add a
`data-diagram-index` attribute, and give the builder access to the parsed diagrams of
the draft (parse with `find_diagram_blocks(ir.markdown_content)` in the renderer and
look them up by index). Do not parse the SVG back.

## Tests (`tests/test_diagrams_docx.py`)

- A generic and a proposal draft with a diagram build; the DOCX contains one
  `w:drawing` with a `wpg:wgp` per diagram; shape count equals boxes + circles + frames
  + relation lines + labels; texts present in `w:txbxContent`.
- The drawing width never exceeds the text width; a wide diagram is scaled down.
- No placeholder paragraph and no `diagram_docx_pending` warning any more.
- Two builds give identical bytes.
- The document opens with python-docx and LibreOffice converts it to PDF whose text
  contains the element labels (skip the LibreOffice part if `soffice` is missing, as
  other tests do).
- `docPr` ids are unique across a document with two diagrams.

## Docs

README "Diagrams" section: subsection "In Word". Update `docs/specs/diagrams.md` phase
status. Mention that lines in Word are not glued to boxes.
