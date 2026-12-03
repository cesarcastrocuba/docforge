# Diagrams phase 10e: `style: cloud`, the vendor architecture look

Part of [phase 10](diagrams-phase10-cloud-icons.md). Branch `diagrams-10e-cloud`, from
`diagrams-10` after 10a, 10b and 10d are in it.

## Goal

The same diagram source draws either as C4 (`classic`, `outline`) or in the style of the
Azure Architecture Center and the AWS reference architectures: icons as the elements, nested
group frames, numbered flow steps. Choose with `style: cloud` on the diagram or
`diagram_style: cloud` in the front matter. Supported for `deployment`, `c4-container` and
`c4-context`; other types reject `cloud` with a clear error.

## Drawing rules

- **Elements.** The icon (40 pt box, aspect kept) with the label centred under it (bold,
  9 pt) and the technology under that (8 pt, grey), no surrounding box. An element without a
  vendor icon uses the `generic` pack icon for its kind (person → user, database, queue,
  web-browser → browser, mobile-app → phone, system → cloud, container → server). The
  description is not drawn; it goes into the step key or the alt text.
- **External elements** draw their label in grey and, when they have no icon, a dashed
  generic icon.
- **Groups.** Deployment nodes and boundaries become group frames: a 1 pt rounded rectangle,
  white or a very light tint per nesting level, with the node's icon (16 pt) and label in the
  top-left corner, the technology after the label in grey. Known group kinds get the vendor
  convention when the node's icon is a group icon from the pack (account or subscription,
  region, virtual network, subnet, availability zone, resource group): that pack's border
  colour and dash pattern (record the colours in the pack's `pack.yaml`, from the vendor's
  published group-icon sheet).
- **Relations.** Straight or orthogonal lines with an arrowhead, 1.25 pt, no label on the
  line by default. A relation may set `step: <n>`; the cloud style draws a numbered circle
  (16 pt, filled with the theme accent, white number) at the line's label position, and a
  key under the figure: "1  <label> (<technology>)". Relations without `step` show their
  label as small text beside the line, placed with the 10a rules. `step` is ignored by the C4
  styles except that `--check` warns when steps are not 1..n without gaps.
- **Layout.** Reuse the 10b placement, with cloud-style cell sizes (icon plus two text lines
  instead of a C4 box), so diagrams are more compact than their C4 version.
- **Legend.** No C4 key; the step key and, if icons are used, nothing else (the labels name
  every icon).
- **Colours.** From the brand tokens (Platform E): a new `diagram.cloud` token group (frame
  stroke, frame tint per level, step accent, text, muted text). The vendor group colours from
  the pack override frame strokes only.
- All three emitters (SVG, PPTX, DOCX) draw it from the same `Scene`.

## Example

`examples/architecture/cloud-style/` (invented content): one deployment diagram drawn twice
in the same document, once with `style: outline` and once with `style: cloud`, with group
icons for region, network and subnet and four numbered steps. It must build with only the
`generic` pack synced (vendor icons fall back to generic ones with the warning), so CI does
not need vendor archives.

## Acceptance

- The example's two figures, rendered to PNG, look like an Azure Architecture Center diagram
  and a C4 deployment diagram respectively. Attach the PNGs to the report.
- Tests: style validation per type, generic fallbacks, group frame nesting and corner labels,
  steps (markers, key, numbering check), compact cells, SVG/PPTX/DOCX parity, determinism.
- The full suite once at the end, alone.
