# Diagrams

Describe a C4 context, container or component diagram, a deployment diagram or a
sequence diagram as YAML inside a `diagram` fenced block. The same layout is
drawn in every output: inline SVG in PDF and HTML, native shapes with glued
connectors in presentations, and native Word shapes in DOCX.

Diagrams are drawn by [DiagramForge](https://cesarcastrocuba.github.io/diagramforge/). This
page uses DocForge's commands (`docforge diagram`, `docforge icons`), which work on a whole
document; for a lone diagram file the `diagramforge` command (`render`, `check`, `import`,
`compare`, `icons status|sync`) does the same without DocForge.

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

Elements sit on a grid: `at: [row, column]`, zero-based; empty rows and columns
are removed before placing. A normal cell is 160×100 pt with a 70 pt horizontal
gap; `size: small` asks for a compact 104×56 pt box (topics, stores and external
systems) that grows taller when its wrapped label and technology need more room,
`size: wide` for a box about 1.5× normal, and `span: [rows, columns]`
makes one element cover a block of cells. Every column is as wide as the widest
element in it and every row as tall as the tallest, so a column of small topics
does not pay for the width of a service. Every box shows its C4 type under the
label (`[Person]`, `[Software System]`, `[Container: <technology>]`,
`[Component: <technology>]`, `[Database: <technology>]`,
`[Queue: <technology>]`); a technology is omitted from the brackets when it is
not given. Allowed kinds:

| Diagram type | Kinds |
| --- | --- |
| `c4-context` | `person`, `system` |
| `c4-container` | `person`, `system`, `container`, `database`, `queue` |
| `c4-component` | `person`, `system`, `container`, `component`, `database`, `queue` |

Set `external: true` to draw an element in grey. Unknown fields are errors
with a "did you mean" hint. The notation follows the
[C4 model recommendations](https://c4model.com/diagrams/notation): a caption
with the diagram type and scope, a key, typed boundaries, short descriptions,
technologies and specific unidirectional relation labels.

## Legend

Every C4 context, container, component and deployment diagram draws a key under
the drawing and above its caption. The entries come from what the diagram
actually uses: one per element style (`Person`, `Software System`, `External
Software System`, `Container`, `Component`, `Database`, `Queue`, and each
container shape), one per frame style (`Boundary`, `Deployment node`, `Trust
boundary`) and one per line style (`Relationship`, `Asynchronous relation`,
`Bidirectional relationship` for a two-headed relation). Each entry is the real
shape, scaled down, with the same colours.

The key wraps into rows inside the diagram width, adds height below the drawing
and never moves an element. Turn it off, or on for a sequence, swimlane or data
flow diagram, with `legend: none` / `legend: auto`; the default is `auto` for the
C4 and deployment types and `none` for the rest.

`key: bottom | top-left | right` moves the key, like the legend of a hand-drawn
view. `bottom` (the default) keeps it under the drawing. `top-left` draws the
numbered key and the line-kind key as one block above the first row and moves the
drawing down by the block's height. `right` puts the same block beside the
drawing, top aligned, wrapping it to the scene height, so a height-limited figure
does not lose size on a slide; a condensed sheet measures the block the scene
actually draws.

## Hidden labels, technology pills and line kinds

`relation_labels: hidden` keeps every relation label and technology in the
source, for alt text and the DOCX/PPTX description, but draws none of them on the
figure. The gaps between tracks then shrink to the routing minimum (24 pt
horizontal and 16 pt vertical, enough for two parallel lines and their
arrowheads), frame headers become one compact line (wrapped to the label, then
the technology, when it does not fit) and nested frames keep a smaller pad, so
the figure prints larger on the same slide. A `step:` marker
still draws in the cloud style, so an author can keep a few numbered callouts.

`relation_labels: technology` is the hand-drawn convention: the relation label
stays off the figure, and each relation's `technology` ("HTTPS 443", "Kafka
9092") is drawn in a small rounded pill on its line, at the diagram's smallest
text size. The pill sits on the longest straight run and slides along it, then
along the next longest, until it touches no box, frame header or border, step
badge, arrowhead, other pill or other line; the gaps reserve the room it needs,
and a short run grows just enough for the pill to clear the arrowhead (on a
slide the figure may shrink to 90% of its size to place more pills). When a
step badge and its pill do not fit apart, they join into one block ("① MQTT
1883"), the badge first in reading order. As a last resort the pill goes beside
its line, right of a vertical run or above a horizontal one, only where no other
line could be mistaken for its owner. A relation without a
technology draws nothing, `pill: false` draws no pill and `pill: "custom text"`
overrides the text for the pill only. When no spot is free the pill is still
drawn where it collides least and `check_diagram` reports
`diagram_label_overlap` naming the relation. `step:` badges still draw and their
key still lists the labels. The SVG, PowerPoint and Word outputs draw the same
pill at the same position.

A diagram's `lines:` map names the line kinds the figure uses. Each entry has a
`label`, a `tone` role (`accent`, `warning`, `positive`, `critical`, `muted` or
`ink`, with tokens per style in `tokens.json`) and an optional dash: `dashed: true`
(the older spelling) or `dash: solid | dashed | dotted`. `ink` is a near-black
stroke that reads as a hand-drawn pen next to the grey default relation, so an
ink solid kind is never reported as indistinct. A relation draws a kind with
`line: <key>`; an unknown key is an error. The key under the figure lists each
used line kind once, as a short sample in its colour and dash followed by its
label, even when `legend: none` is set.

```yaml
# fragment: line kinds with hidden relation labels
type: deployment
style: cloud
relation_labels: hidden
lines:
  egress: {label: Internet egress via the hub firewall, tone: warning}
  private: {label: Kafka over private link, tone: accent, dashed: true}
relations:
  - {from: firewall, to: registry, label: Reaches the address registry, line: egress}
  - {from: endpoint, to: broker, label: Consumes events from, line: private}
```

With pills, the same figure prints the protocol and port on its lines:

```yaml
# fragment: line kinds with technology pills
type: deployment
style: cloud
relation_labels: technology
lines:
  ingress: {label: Internet ingress from partners, tone: warning, dash: dotted}
  internal: {label: Internal egress through the private link, tone: ink}
relations:
  - {from: endpoint, to: broker, label: Publishes events to, technology: Kafka 9092}
  - {from: endpoint, to: hub, label: Reaches the hub, technology: HTTPS 443, pill: "TLS 1.3"}
```

The parcel-tracking fixtures in `tests/fixtures/diagrams/phase13/` show the whole
shape: `application-grid.yaml` (small topics, wide services, two-row spans) and
`infrastructure-grid.yaml` (nested deployment nodes, small managed services and
two line kinds). Their `-flow.yaml` copies use `arrange: flow` instead of `at`.

## Dense grid diagrams

`frames: compact | normal` chooses how a frame header takes its room. The default
is `compact` once `relation_labels: hidden`, `relation_labels: technology`, `size`
or `span` is used, and `normal` otherwise, so a diagram without those features
keeps its historical geometry. In `compact` the header is drawn inside the frame's own top padding,
so each nesting level costs its text plus a 4 pt gap instead of a separate
header band; three nested nodes therefore leave the first row much more height
on a 16:9 slide. Set `frames: normal` to keep the tall header band.

```yaml
# fragment: compact frame headers
type: deployment
style: cloud
layout: grid
relation_labels: hidden
frames: compact
nodes:
  - {id: site, label: Library site, technology: Main branch, contains: [lan]}
```

- A frame's `technology` is never dropped: when "Label · technology" does not
  fit the compact header it wraps to the label, then the technology, and the
  frame grows with the extra lines. If a word cannot fit even then,
  `diagram_frame_header_truncated` names the frame.
- A `size: small` box keeps its width but grows taller so its icon, label and
  technology fit; `check_diagram` reports `diagram_text_overflow` for any box
  whose drawn text still does not fit, in the classic, outline and cloud
  styles. In the cloud style an element's `description:` is drawn under its
  technology as well, not only in a C4 box.
- A straight relation that would enter a frame through its header moves the
  header clear of the line instead of detouring: right of the line first, then
  left, wrapped to the room that side leaves and always inside the frame's top
  band. Every header the line crosses is cleared. When no side fits, the header
  stays inside its frame and its background is dropped so the line stays visible
  behind the text.
- `frames:` shapes a deployment node's header or a cloud-style frame; a C4
  diagram in the classic or outline style has no header band to compact and
  rejects the field.
- A used line kind drawn exactly like the default relation line (same tone and
  dash in the active style) is reported as `diagram_line_kind_indistinct`,
  because its key entry explains nothing. A long line-kind label wraps inside
  the figure's width rather than widening the drawing or the key.

## The room of the region

`spacing: compact | normal | wide` sets how much air a grid keeps between its
tracks. `wide` multiplies the gaps between tracks and the frame pads by 1.6 and
`compact` tightens them to 0.7 (never below the room two arrowheads need);
`normal` keeps the historical gaps. `row_gaps: {<row>: <pt>}` and
`column_gaps: {<column>: <pt>}` add room before one named row or column, for
example to lengthen the run from a frame down to a row of external systems.

`fit: region | none` decides whether a figure grows its track gaps to use a
slide. It defaults to `region` for a diagram that uses a phase 13 feature (a
compact figure leaves width free on the slide) and to `none` otherwise, so a
historical diagram never moves. A frozen grid is measured against the region
after it is drawn: the empty strips between its columns (or between its rows)
grow, at most to three times the base gap, until the scene's aspect ratio
matches the region's. Only the side with room grows, so no text is ever printed
smaller by it; an automatic layout already wraps to the region and is left
alone.

Two rules keep the figure readable, and apply to any diagram that uses a phase
13 feature (a default diagram keeps its byte-identical output):

- An element directly below a frame's bottom border keeps at least 16 pt clear
  of it, so an arrowhead never touches the border.
- A relation between two elements stacked in adjacent rows of one column keeps
  at least 12 pt of stroke beside its arrowhead, so a short drop reads as a line
  and not as a bare triangle. Only a plain gap grows, and only by the missing
  amount: a gap that already holds a frame's pad or header band is wide for that
  reason, and an automatic flow's row blocks are not a column of stacked boxes.

Every relation of a phase 13+ grid is drawn orthogonally: a short diagonal that
the router used to leave is replaced by an elbow, and a route the checks reject
is reported rather than drawn as a diagonal the checks never see. A frame always
holds every member with the pad it gave it, including after the region fit grows
the strips between tracks; a nested frame stays inside its parent and siblings
never overlap.

A frame may also name whole grid tracks: `columns: [first, last]` and
`rows: [first, last]` widen it over those tracks even where it has no members,
so two frames over the same columns share their left and right edges and a
narrower frame below a wider one can end at the same border. The range must
still contain every member, or the diagram is rejected with the member and the
column it sits in. Root frames that share a row band are drawn with the same top
edge. A frame's header keeps an icon against its text on the other side of a
relation line it moves aside for, wraps to at most two lines (the frame widens
when the region fit leaves room), and every element in one grid column shares its
centre, however deeply its frame is nested, so a relation between two of them is
a straight vertical line.

## Placement, text economy and room

A `layout: grid` diagram may leave out `at`. The tool then places every element
by its role in the flow: inputs on the left, the main line by rank, supports
below the element they serve, and external systems in a bottom row. It then
searches for the order with the fewest crossings. `role: input | main | support
| external` overrides the inferred role. Elements that keep an `at` stay pinned,
and the others are placed around them. `docforge diagram <file> --suggest`
prints the block with the chosen `at` values, and `--write` writes them back
into the file. Only `at:` text is added.

Text economy keeps a figure legible on a slide:

- `pills: port` shows only the port in a technology pill.
- `pills: auto` moves the technology that most lines share into the key
  ("Unlabelled lines: HTTPS 443"). `[auto, port]` does both.
- `port_key: true` adds a key line that names each port.
- `key: auto` tries the key top-left, at the bottom and on the right, and keeps
  the position that prints the largest text.
- `min_text: <pt>` takes the steps an author would take, in order: `spacing:
  compact`, `key: auto`, `pills: port`, `pills: auto`. It stops as soon as the
  smallest text reaches the target, and never overrides a field you set. Each
  step is reported as info `diagram_auto_adjusted`. A target still out of reach
  is a warning `diagram_text_below_minimum`.

A diagram that uses any of these fields also gets a room pass. A pill that
finds no free spot widens the gap its line crosses, by at most 48 pt per track.
A relation's `length: short | medium | long` asks for a straight run of at
least 0, 24 or 56 pt.

`spacing: auto` starts from tight gaps and widens only the gaps that a pill, a
frame or a `length` needs. The region fit then spreads the spare room.

## Lines drawn like by hand

- `bundles: auto` gathers three or more lines that leave one box toward the
  same side into one trunk. The trunk splits at a junction dot, halfway to the
  targets. When every line in the bundle has the same technology, a single pill
  names them all. `bundle: false` on a relation keeps that line out.
- `merge_reverse: true` draws a request and its reply between the same two
  boxes as one single-headed arrow from the side that starts the exchange. The
  label becomes "Asks for a record / reply: Pushes updates" and the pill
  "HTTPS 443 / reply WSS 8443". This follows the Azure Well-Architected advice
  to avoid double-headed arrows and to annotate one arrow with its request and
  response instead.

## One infrastructure model, several views

An `infra-model` block describes an estate once:

- `zones` are sites, clouds, networks and clusters, nested with `contains`;
- `elements` are people, workloads, stores, queues, gateways and outside
  systems;
- `relations` link them.

The block draws nothing. A `deployment` block with `model:` and `view:` draws a
view of it:

```yaml
# fragment: view of an external model
type: deployment
style: cloud
relation_labels: technology
model: estate.yaml          # a file next to the draft, `file.yaml#id`, or an inline model's id
view: {level: 2}            # 1 sites and clouds, 2 networks and gateways, 3 workloads
```

A view can also take these fields:

- `include` and `exclude` narrow a view to some zones.
- `focus: <id>` keeps one element and its neighbours, and `depth: 2` reaches
  one step further.
- `at: {id: [row, column]}` pins an element.

A zone below the view's level folds into one box, and so does a zone with
nothing shown inside it; give such a zone a `description:` for that box. Hidden elements inside a
shown frame are summed up in a box such as "2 workloads". Lines between hidden
elements are merged by their visible ends, one per pair. The merged line keeps
the first label plus "(+N)" and names at most two technologies, then "+N".
Merged step badges are reported as info `infra_steps_merged`. A pair with lines
both ways keeps one single-headed line per direction, never a double-headed
arrow.

Zones and elements carry `state: new | retired | moved` with `moves_to: <id>`:

- `as_of: today` draws what exists now.
- The default target view draws what will exist, and moves each line onto the
  item it moves to.
- `transition: true` draws both. Each changed item is prefixed with "New ·",
  "Retired ·" or "Moving ·", a retired element gets a dashed outline, and
  dotted accent "Migration" lines link each item to its new place.

Views of one model share one order. A view keeps the row and column order of
the model's transition view, unless that order costs more than two extra
crossings.

These checks cover models and views:

| Rule | Severity | When |
| --- | --- | --- |
| `infra_retired_in_use` | warning | a retired item is still linked to a new one |
| `infra_move_target_missing` | warning | a `moved` item has no `moves_to` |
| `infra_element_unshown` | info | no view in the document shows an element of the model |
| `infra_view_inconsistent` | warning | two views of one model, or a block and the block it names in `compare_with`, give a shared element different labels or draw a shared line in opposite directions |

A level 1 view in the classic style can be too tight for a merged label. Use
`relation_labels: technology` or the cloud style there.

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
[docs/schemas/diagram-report.schema.json](../schemas/diagram-report.schema.json).
`--baseline <saved.json>` shows each metric's change against an earlier report.

## Vendor diagram guidance

DocForge follows the diagram advice of the three cloud vendors:

- [Azure Well-Architected: architecture design diagrams](https://learn.microsoft.com/azure/well-architected/architect-role/design-diagrams)
- [Azure architecture icons](https://learn.microsoft.com/azure/architecture/icons/)
- [AWS architecture icons](https://aws.amazon.com/architecture/icons/)
- [AWS networking conventions](https://aws.github.io/aws-networking-best-practices/community/conventions/)
- [Google Cloud icons](https://cloud.google.com/icons)

Vendor icons are drawn as the vendor ships them, never cropped, flipped,
stretched or recoloured. Inputs such as users start on the left.

These optional fields carry the rest of that advice:

| Field | Effect |
| --- | --- |
| `version: 1.2`, `updated: 2026-12-02`, `author: Platform team` | Printed after the caption: "Container diagram: Orders · v1.2 · updated 2026-12-02 · Platform team". |
| `contrast: aa` | Darkens any text or fill pair under WCAG AA (4.5:1, or 3:1 for large text), keeping the hue. The classic C4 palette prints white on `#438DD5` at 3.5:1 and on `#999999` at 2.9:1. With the field, those boxes and their legend swatches get a deeper shade of the same colour. |
| `alt: <sentence>` | Replaces the generated description in the SVG `<desc>` and the Word alt text. |
| `arrows: open` | Draws open arrowheads instead of filled ones (AWS prefers open). Named line kinds keep their own. |

The checks add these notices. None of them fails a build:

| Rule | Severity | When |
| --- | --- | --- |
| `diagram_icon_product_unnamed` | info | an element with a vendor icon names the product nowhere in its label, technology or description |
| `diagram_context_vendor_icon` | info | a `c4-context` element uses a vendor icon; context diagrams use generic shapes |
| `diagram_bidirectional_arrow` | info | a two-headed arrow whose label does not read as symmetric (replicates, syncs, mirrors, peers) |
| `diagram_public_address` | warning | an IP address or range outside the private and documentation ranges (`192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32`) |
| `diagram_text_small` | info | on a slide, the smallest text prints under 9 pt (12 px); `min_text` silences it |

## Boundaries

A boundary is a dashed frame around the elements it `contains`. Its `kind`
draws a type line under the label: `[Enterprise]`, `[Software System]` or
`[Container]`. The default is `system` in `c4-container`, `container` in
`c4-component` and no line in `c4-context`; set `kind: enterprise` to override
it. A boundary that contains another boundary is the outer scope of a nested
pair, so it defaults to `[Software System]` in both C4 types.

In `c4-container` and `c4-component` a boundary's `contains` may name another
boundary, so an API boundary can sit inside a platform boundary with sibling
containers in the outer frame only. Each nesting level keeps `BOUNDARY_PAD`
(18 pt) of room, and the grid widens the gaps where nested frames need it. A
boundary inside two parents is `diagram_node_parent`, a cycle is
`diagram_node_cycle`, and nesting in a `c4-context` diagram is
`diagram_boundary_nesting`.

```yaml
# fragment: nested boundaries
type: c4-component
boundaries:
  - {id: platform, label: Payments platform, contains: [api, ui]}
  - {id: api, label: Payments API, kind: container, contains: [gateway, pricing]}
```

## Container shapes

A `container` or `component` may set `shape` to draw the C4 icon in all three
outputs, keeping the cell size:

| `shape` | Drawing |
| --- | --- |
| `web-browser` | box with a top bar and three dots |
| `mobile-app` | rounded box with a speaker bar and a home button |
| `folder` | box with a tab on its top-left |
| `bucket` | cylinder whose bottom is narrower than its top |
| `terminal` | box with a small `>_` glyph at the top-left |

```yaml
type: c4-container
elements:
  - {id: web, kind: container, label: Operator UI, technology: React,
     description: Reviews order payments, shape: web-browser, at: [0, 0]}
```

A `component` also draws the UML component icon (two small rectangles over its
left edge) without setting `shape`. The chrome counts against the text height,
so a long description overflows as before (`diagram_text_overflow`).

## Icons

An element, boundary or deployment node may name a vendor icon with
`icon: <pack>/<name>`, for example `azure/aks`, `aws/eks`, `gcp/gke` or
`k8s/pod`. Icons come from optional packs that are never committed; sync the
ones you use into your cache:

```bash
uv run docforge icons sync azure --accept-terms
uv run docforge icons list azure --search kubernetes
```

Pin a release per pack with a diagram-level `icons:` map, such as
`icons: {azure: V25}`. An unknown id is an error with suggestions; a pack that
is not synced is a warning and the diagram draws without that icon. See
[Icons in diagrams](icons.md) for the terms, the cache layout and
offline use with `--from`.

## Themes

`style: classic` (the default) keeps the filled C4 boxes with white text.
`style: outline` draws white shapes with a coloured 2 pt outline and the text in
that colour, following the newer C4 examples. A draft can set
`diagram_style: outline` in its front matter to apply the theme to every diagram;
a diagram's own `style` wins over it.

```yaml
type: c4-container
style: outline
elements:
  - {id: api, kind: container, label: Payments API, technology: Java, at: [0, 0]}
```

| Kind | Stroke and text |
| --- | --- |
| person | `#2E7D32` |
| software system (internal) | `#1565C0` |
| container, database, queue, container shapes | `#1565C0` |
| component | `#1E88E5` |
| external system, external person | `#B71C1C` |
| deployment node frame | `#424242`, solid |
| boundary frame | `#1565C0`, dashed, label in the same colour |
| relation lines | `#424242`, dashed, arrow filled; a `bidirectional` relation keeps a head at each end |

The fill is white, the outline is 2 pt for elements and 1.25 pt for frames, and
the name, type line and description all take the outline colour. Sequence,
swimlane and data flow diagrams honour the theme too: participants and steps are
outlined, data flow processes stay outlined circles, and a trust boundary stays
red and dashed. A two-headed `bidirectional` relation stays two-headed on its
dashed graphite line, and its legend entry is `Bidirectional relationship`. The
legend draws its swatches with the same style. Shape and border style still
distinguish every kind in black-and-white print.

An unknown `style` value is a `diagram_syntax` problem that names the allowed
values, and an unknown `diagram_style` front-matter value is a front-matter
error with the same message.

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

```bash
# Render every diagram block in a draft to previews/<draft>-diagram-N.svg
uv run docforge diagram workspace/proposal/acme-cloud/draft.md

# Render one diagram YAML file to <stem>.svg
uv run docforge diagram diagrams/payments.yaml -o out/

# Validate without writing anything; exits 1 on an error, 0 on warnings only
uv run docforge diagram workspace/proposal/acme-cloud/draft.md --check
```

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
