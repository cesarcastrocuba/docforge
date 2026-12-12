# Diagrams

A DocForge document draws its diagrams from YAML inside a `diagram` fenced block in the draft.
The same layout is drawn in every output: inline SVG in PDF and HTML, native shapes with glued
connectors in presentations, and native Word shapes in DOCX.

The diagrams are drawn by [DiagramForge](https://cesarcastrocuba.github.io/diagramforge/), the platform's diagram product, which DocForge
installs at a released commit. **The diagram language is documented once, in DiagramForge's
guide**; this page covers only what DocForge adds: diagram blocks in a draft, where a diagram goes
in each output, the `docforge diagram` and `docforge icons` commands and the checks `validate` runs.

| To learn | Read, in DiagramForge's guide |
| --- | --- |
| Every diagram type, with its YAML and drawing | [Diagram types](https://cesarcastrocuba.github.io/diagramforge/types.html) |
| The YAML: grid and `at`, sizes, legend, labels and line kinds, boundaries, shapes, themes, one infrastructure model in several views | [Writing diagrams](https://cesarcastrocuba.github.io/diagramforge/writing.html) |
| Automatic layout, flow arrangement, two-way relations, importing from Mermaid, D2, draw.io, PlantUML or a picture | [Embedding and layout](https://cesarcastrocuba.github.io/diagramforge/embedding-and-layout.html) |
| Cloud icon packs: terms, cache, packs, cloud style | [Icons](https://cesarcastrocuba.github.io/diagramforge/icons.html) |

For a lone diagram file, the `diagramforge` command (`render`, `check`, `import`, `compare`,
`icons status|sync`) does the same as the DocForge commands below, without DocForge.

## A diagram in a draft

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
    description: Receives the daily invoices
    at: [1, 3]
boundaries:
  - id: platform
    label: Payments platform
    contains: [api, db]
relations:
  - from: shopper
    to: api
    label: Sends order payments to
    technology: HTTPS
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

The YAML is DiagramForge's; see [Writing diagrams](https://cesarcastrocuba.github.io/diagramforge/writing.html) for every field.

## Where a diagram goes

### In presentations

A `content` slide may hold one diagram block, alone on the slide; the title and
the speaker `Note:` stay. DocForge draws it with native PowerPoint shapes and
connectors glued to the boxes, scaled into the body region and centred; a
relation that shares its pair with another one keeps its offset scene geometry
and is the one case where a connector is not glued, so the pair stays visible as
two lines. The deck check reports `deck_diagram_count` (more than one block),
`deck_diagram_mixed` (a diagram next to text, a table, a chart or an image) and
`deck_diagram_layout` (any layout but `content`), and warns `deck_diagram_small`
when fitting the diagram would print its smallest text below 8 pt.

### In Word

The DOCX draws the same scene as native DrawingML shapes inside one inline group,
so the diagram flows with the text instead of floating over it and its caption
cannot drift away from it. Boxes are rounded rectangles, a database is a `can`,
a person's head is an ellipse, boundaries are dashed frames, and every relation
carries its label on a white text box. The drawing is scaled down to the section's
text width (page width minus margins), never up, keeping its aspect ratio; the
layout has already wrapped the lines, so Word does not re-wrap them.

Word only glues connectors inside a drawing canvas, so the arrows are not glued to
the boxes: they point at the right places, but they do not follow a box moved in
Word. The caption is a centred, italic paragraph under the drawing.

### Page orientation

A diagram wider than the three columns a portrait page prints cleanly gets a page
of its own, turned sideways, instead of being scaled down until its text is
unreadable. The heading that introduces it travels with it, so a heading never
stays alone at the bottom of the page before the diagram; a short sentence (or a
line ending in a colon) between the heading and the diagram goes with them, while
a word or two of section body stays where it is. The first `h1` of a document is
its title and never moves. The paper size comes from the template (A4 or Letter), never from a
constant, and the footer with its page numbers continues.

- PDF: the heading and the figure are set on the template's named
  `diagram-landscape` page, whose size is the template's own paper turned
  sideways, with the same margins and page counters; the flow returns to portrait
  after them.
- Word: a next-page section break before the run of wide figures and another after
  it; the middle section is landscape with the page size swapped, and the section
  after returns to the original portrait settings, columns included.
- Presentations: no change, the slide already fits the diagram.

`auto` (the default) chooses landscape only for a diagram the portrait page would
have to shrink past the three-column measure, and only when the landscape page
prints it larger. A diagram that never raised `diagram_too_wide` stays on a
portrait page. Force one or the other per diagram:

```yaml
type: c4-container
orientation: landscape   # auto, portrait or landscape

elements:
  - {id: a, kind: container, label: API, at: [0, 0]}
```

The same field works for every diagram type. `--print-layout` keeps it, so a
frozen layout still renders the way you saw it.

## Commands

```bash
# Render every diagram block in a draft to previews/<draft>-diagram-N.svg
uv run docforge diagram workspace/proposal/acme-cloud/draft.md

# Validate without writing anything; exits 1 on an error, 0 on warnings only
uv run docforge diagram workspace/proposal/acme-cloud/draft.md --check

# Print the same YAML with the computed `at` filled in and `layout` removed
uv run docforge diagram diagrams/payments.yaml --print-layout

# Write imported diagram YAML as a fenced block ready to paste in a draft
uv run docforge diagram import architecture.mmd --fenced

# List indexed icons, or explain one id (sync works as in DiagramForge)
uv run docforge icons list azure --search kubernetes
uv run docforge icons show azure/aks
```

`docforge diagram <file> --suggest` proposes positions for elements without `at`. Every
`docforge icons` command takes `--json` and returns the usual `Result`/`Problem` envelope, with a
matching function in `docforge.api` (`icons_sync`, `icons_list`, `icons_status`, `icons_show`).

## Quality report

`docforge diagram <file> --report` measures each block and writes nothing. It
reports:

- the smallest text, on its slide region in a deck;
- crossing pairs;
- bends, in total and the most on one line;
- the total line length;
- pills hidden or shortened;
- the whitespace balance (the widest gap between tracks over the narrowest);
- the phase 16 steps taken.

`--json` prints the same data for CI, following
[`docs/schemas/diagram-report.schema.json`](../schemas/diagram-report.schema.json).
`--baseline <saved.json>` shows each metric's change against an earlier report.

## Vendor diagram guidance

DocForge's diagrams follow the diagram advice of the three cloud vendors:

- [Azure Well-Architected: architecture design diagrams](https://learn.microsoft.com/azure/well-architected/architect-role/design-diagrams)
- [Azure architecture icons](https://learn.microsoft.com/azure/architecture/icons/)
- [AWS architecture icons](https://aws.amazon.com/architecture/icons/)
- [AWS networking conventions](https://aws.github.io/aws-networking-best-practices/community/conventions/)
- [Google Cloud icons](https://cloud.google.com/icons)

The optional fields that carry it (`version`, `updated`, `author`, `contrast: aa`, `alt`,
`arrows: open`) and the notices it adds (`diagram_icon_product_unnamed`,
`diagram_context_vendor_icon`, `diagram_bidirectional_arrow`, `diagram_public_address`,
`diagram_text_small`, none of which fails a build) are described in DiagramForge's
[Writing diagrams](https://cesarcastrocuba.github.io/diagramforge/writing.html#vendor-diagram-guidance).

## Checks

`validate` reports diagram problems with their rule name (`diagram_syntax`,
`diagram_kind`, `diagram_duplicate_id`, `diagram_unknown_reference`,
`diagram_overlap`, `diagram_boundary_overlap`, `diagram_boundary_nesting`,
`diagram_self_relation`, `diagram_line_crosses_element`,
`diagram_line_hugs_element`, `diagram_text_overflow`,
`diagram_line_crossings` (an info count for the compact layout),
plus `diagram_node_cycle`, `diagram_node_parent` for deployment nodes and nested
boundaries, and `diagram_fragment` for sequence fragments). Relations between the
same pair of elements are offset so they do not overlap. Style and language
checks ignore the YAML; placeholders inside a diagram are still errors, while the
evidence check reads the diagram's visible labels and technologies. A diagram
wider than three grid columns (660 pt, from `3*CELL_W + 2*GAP_X + 2*MARGIN`) is
wider than a portrait page prints cleanly. It moves to its own landscape page and
only warns `diagram_too_wide` when it is still too wide there; the message names
the columns that fit.


## Notation checks

`validate` and `docforge diagram --check` also report three notation warnings,
for C4 and deployment diagrams only. Warnings are printed but never fail a
build or make `validate` invalid:

| Rule | When |
| --- | --- |
| `diagram_vague_label` | a relation label is a generic word such as "Uses", "Calls" or "Connects to" |
| `diagram_missing_description` | a person, system, container or component has no `description` |
| `diagram_missing_technology` | a container, component, database or queue has no `technology`, or a relation between two containers does |

A relation ends on the visible outline of the shape it touches, not on the
rectangle around it: the arrowhead of a line into a database stops on the curve
of its top, one into a circle on the circle, and one into a diamond on its edge.

### Icon checks

`docforge validate`, `docforge diagram` and the API check every icon:

- an unknown pack or name is an **error**, with up to three full ids taken from
  the index's names, aliases and vendor file names, closest first (for example
  "did you mean 'gcp/gke'?"). A name that belongs to another pack is named:
  "unknown icon 'azure/gke'; 'gke' is a Google Cloud icon: gcp/gke";
- a known icon whose pack is not synced is a **warning**: "icon pack azure is
  not installed; run `docforge icons sync azure`", and the diagram renders
  without the icon;
- a pin to a release that is not synced is a **warning** with the same fallback.

`docforge icons list` shows what is available, and `docforge icons show` explains
one id.

### Icon provenance

When a release is published, `manifest.json` records every icon it used:

```json
"icons": [{"id": "azure/aks", "pack": "azure", "release": "V25", "sha256": "..."}]
```

`docforge verify` compares each record with the cache and reports an icon whose
release is missing or whose bytes changed, so a diagram can be reproduced with
the exact artwork it was published with.
