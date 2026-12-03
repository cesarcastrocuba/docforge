# Diagrams phase 10d: icons in C4 diagrams, themes and D2

Part of [phase 10](diagrams-phase10-cloud-icons.md). Branch `diagrams-10d-render`, from
`diagrams-10` after 10c (and 10a/10b if merged) are in it. Uses `resolve_icon` from 10c.

## Drawing (styles `classic` and `outline`)

- An element with a resolved icon gets a fixed 24 pt icon box centred above its label inside
  the C4 shape; the shape grows by the icon box plus 4 pt, and every box in the same grid row
  grows with it (as today for wrapped text). Person, database, queue and the container
  shapes keep their outline; the icon sits in the text area.
- A boundary or deployment node with an icon draws it 16 pt high before its label in the
  header.
- The icon keeps its aspect ratio inside the box, is never cropped, rotated or recoloured,
  and the element's label stays the product or element name (the vendor rule "name near the
  icon").
- The `Scene` gains `SceneIcon(x, y, width, height, icon: ResolvedIcon)`; emitters only draw
  what the scene says.
- **SVG:** inline the vendor SVG as a nested `<svg>` with its own viewBox, ids prefixed per
  occurrence so two icons never share `id`s or gradients.
- **PPTX:** an SVG picture with the PNG fallback (`asvg:svgBlip` extension on a `blip` whose
  main embed is the PNG), as PowerPoint writes it. Without a PNG fallback, embed the PNG only
  if present, else skip the icon and warn.
- **DOCX:** the same SVG-plus-PNG picture inside the diagram group, anchored like the other
  shapes.
- Legend: an extra row "Icons" listing each icon used with its title, in the order first used.
- Determinism: same input and same cache contents, same bytes. Media file names derive from
  the icon's SHA-256.

## Themes

- Diagram or front-matter `icon_theme: <pack>` (or a list, in priority order) maps
  `technology:` strings to icons using the pack index `technologies` and `aliases`
  (case-insensitive whole-string match first, then the longest alias contained in the
  string). An explicit `icon:` always wins; `icon: none` opts one element out.
- `docforge diagram --print-layout` shows the icon each element resolved to, so authors can
  freeze it.

## D2

- The D2 importer maps `icon:` URLs it recognises (the common icon CDNs used for AWS, Azure,
  GCP and Kubernetes, matched by file name against the pack indexes) to pack ids, and warns
  with the line number for each it cannot map.

## Word check

- Before calling 10d done, build `tests/fixtures/diagrams/phase10/probe-icons.md` to DOCX and
  PPTX and ask for screenshots from Word and PowerPoint (LibreOffice rendering is not proof).
  Record the outcome in the report.

## Acceptance

- Fixtures with synthetic icons render the icon above the label in SVG, DOCX and PPTX, with
  the legend row; text never overlaps the icon.
- Tests: scene geometry, SVG id prefixing, PPTX and DOCX XML for svgBlip and fallback, theme
  matching and precedence, `icon: none`, missing pack fallback, D2 mapping, determinism.
- The full suite once at the end, alone.
