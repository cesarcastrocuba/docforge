# Diagrams phase 13: diagrams that read in the direction of the flow

Branch `diagrams-13`, from `main` after PR #79. Status: **implemented** (units 13a, 13b and the review fixes 13c).

## Why

The author compared DocForge's redraw of a real case with the hand-built originals (an
application view and an infrastructure view). The hand-built ones read better because of
one convention and a few drawing features:

- **Convention**: inputs on the left (or at the top), the main components to the right,
  and whatever else they connect to underneath. The application view: the external systems
  on the left, their connectors, the topics, then the services; the provider handler sits
  under the services, with the external data sources under it. The infrastructure view:
  the corporate network on the left, the cloud on the right (hub network, application
  network with nested subnets, managed services in a column), third-party services at the
  bottom left, the event platform at the bottom right.
- **Sized columns**: topics are small cylinders, services are wide boxes; a column is as
  wide as what it holds, so seven columns fit a slide at a readable size. Today every cell
  is 160 × 100 pt with 70 pt and 50 pt gaps, so a seven-column grid prints at 3.7 pt.
- **Spans**: a main component (the cluster, the handler) occupies several cells.
- **Unlabelled lines**: the lines carry no text; the figure's key explains them. Today
  every relation label is drawn, and the gaps are sized for those labels.
- **Line kinds**: "Internet egress via the hub firewall" in orange, "Kafka over Private
  Link" in the relation colour, each with an entry in the key.

DocForge can already place every element on a grid (`layout: grid` with `at`), and
deployment nodes and boundaries draw as frames around their members, nested. A trial with
both originals on a grid got the order right but printed at 3.7 pt, with crowded labels.

The case stays outside the repository. Fixtures use invented content (a parcel-tracking
platform: shops and carriers instead of CRMs and Finance; see Fixture).

## Requirements

### R1 Sized grid tracks

- In `layout: grid` (c4 and deployment, which shares the grid), each column is as wide as
  the widest element whose cell is in it, and each row as tall as the tallest, instead of
  the fixed `CELL_W` × `CELL_H`. Empty columns and rows take no room.
- Element `size: small | normal | wide` (default `normal`, which keeps today's box): `small`
  is a compact box for topics, stores and external systems (about 104 × 56 pt, label and
  one technology line, text not smaller than today's), `wide` is about 1.5 × `normal`.
  `queue` and `database` keep their shapes (cylinder, stack) at the smaller size.
- A diagram without `size` or `span` (R2) and with labels shown (R3) renders exactly as
  today: byte-identical scenes, so the pack baselines and existing fixtures do not move.

### R2 Spans

- `span: [rows, columns]` next to `at` (both ≥ 1, default `[1, 1]`) makes the element cover
  that block of cells; it is drawn as one box filling the block (minus the usual inset), its
  text centred. Frames and boundaries that contain it grow to cover the block.
- Two elements whose blocks overlap, or a block that crosses a frame it is not in, is a
  `DiagramError` naming both ids and the cells.
- Relations attach to the spanned box's sides like any other box; routing treats the whole
  block as an obstacle.

### R3 Hidden relation labels

- Diagram field `relation_labels: shown | hidden` (default `shown`). With `hidden`, no
  relation label or technology is drawn on the figure; labels stay required in the source
  and are still used for alt text, the SVG `<title>`s and the DOCX/PPTX description.
- With `hidden`, the gaps between tracks shrink to the routing minimum (about 28 pt
  horizontal, 24 pt vertical, enough for two parallel lines and arrowheads), since no label
  needs the room.
- `step:` markers (cloud style) still draw when labels are hidden; that is how an author
  keeps a few numbered callouts.

### R4 Line kinds and the key

- Diagram field `lines:` maps a key to `{label, tone, dashed}`; `tone` is a role from the
  theme (`accent`, `warning`, `positive`, `critical`, `muted`; tokens in `tokens.json`
  for each style, with defaults), `dashed` a boolean. Relation field `line: <key>` draws
  that relation in the tone and dash.
- The key under the figure (the existing legend, or the cloud step key) lists each used
  line kind once: a short line sample in its colour and dash, then its label. An unknown
  key is a `DiagramError` with the line.
- Element kinds already have legend entries (`legend: auto`); line kinds add to them and
  appear with `legend: none` too, since a coloured line needs its key.

### R5 Flow arrangement for automatic layout

`arrange: flow` (diagram field; default `layers`, today's behaviour) applies the
convention when the author does not place elements:

- **Sources first**: an element that only starts relations (an external system sending
  in, a person) goes in the first layer: left with `direction: LR`, top with `TB`. Several
  sources keep their document order.
- **Main line**: the elements on the longest path from the sources form the main line,
  left to right (or top to bottom), as the layered layout does today.
- **Extras below**: an element that connects to exactly one main-line element and is not
  a source (a store, a downstream external, a side service) is placed on the next row
  under that element (LR), or in the next column beside it (TB), instead of starting a new
  layer. A chain of such extras stacks below in order (handler, then its externals).
- **Deployment nodes**: root nodes are ordered the same way. The node or root element
  that holds the sources goes left, the node with the most elements (the main platform)
  goes to its right, and a root node or external reached only through one main-node
  element goes under that element's column (the event platform under the cluster, the
  third-party services under the firewall that reaches them).
- Ties and anything the rules do not decide fall back to today's placement score. The
  result must never be worse than `layers` on the existing score for crossings and line
  length by more than a small margin; tests compare both on the fixtures.

### R6 Check and docs

- `docforge diagram --check` and `docforge validate` report the new errors with lines.
- README (diagrams section), `docs/diagrams.md` or the existing diagram docs: the fields
  `size`, `span`, `relation_labels`, `lines` / `line`, `arrange: flow`, with the two
  fixture diagrams as examples, and the convention in one paragraph ("inputs left or top,
  main components to their right, what they connect to underneath").

## Units

- **13a (grid)**: R1, R2, R3, R4. `diagrams/model.py`, `deployment.py` (fields only),
  `layout.py` (track sizes, spans), `routing.py` (spanned obstacles, gaps), `pptx.py`,
  `svg.py`, `docx.py` if it draws lines itself, `legend.py`, `theme.py`, `tokens.json`
  and its schema, tests, the fixture.
- **13b (flow)**: R5. `autolayout.py` and the deployment `_arrange` path, tests on the
  same fixture written without `at`, docs (R6).

13b starts after 13a is merged into the branch.

## Fixture

`tests/fixtures/diagrams/phase13/` (invented content), two diagrams, each written twice:
once on a grid with `at`/`span`/`size` (13a) and once with `arrange: flow` and no `at`
(13b).

1. **Application view** (`c4-container`, `style: classic`, `relation_labels: hidden`):
   - left column: `Shops` (one per country) and `Carriers` (regional), external systems;
   - a boundary "Shop connectors" with source and sink connectors, and one "Carrier
     connectors" with HTTP source and sink;
   - a column of small topics: scan events, label requests, address updates, carrier
     feed, carrier bookings;
   - `Event Normaliser` (wide, spans two rows), then two small topics (route request,
     route response), then `Route Planner` (wide, two rows), and a column of two small
     stores (shipment state, task queue state);
   - under the planner: two small topics (lookup request, lookup response), then
     `Lookup Gateway` spanning two columns, and under it two small externals (address
     registry, geocoding API);
   - about 26 relations, all with labels in the source.
2. **Infrastructure view** (`deployment`, `style: cloud`, `relation_labels: hidden`):
   - root node "Head office network" on the left with two people (operators, developer
     laptops); under it, outside every node, two small externals (address registry,
     geocoding API);
   - root node "Public cloud · one region" on the right holding: a "Hub network" node
     (egress firewall, network peering), an "Application network" node holding a "Private
     subnet" node (the cluster spanning two rows, an internal load balancer, private DNS)
     and a "Broker endpoint subnet" node (private endpoint, wide), a column of three
     managed services (identity, key vault, registry), and an "Event broker" node at the
     bottom right (cluster, connectors);
   - `lines`: `egress` (warning, "Internet egress via the hub firewall") and `private`
     (accent, dashed, "Kafka over private link"); the firewall-to-externals relations use
     `egress`, the endpoint-to-broker relation `private`.

## Acceptance

- Both grid diagrams, drawn on a full content slide of the presentation pack, print their
  smallest text at **7 pt or more** (today's trial of the same shape: 3.7 pt), and their
  box labels at 8 pt or more. Report the numbers.
- Geometry tests: no two boxes overlap, every frame contains its members' blocks and no
  foreign box, no line passes through a box it does not connect to, spanned boxes fill
  their block.
- With `arrange: flow` and no `at`, the sources sit in the first column, every main-line
  element lies right of its predecessor, and the extras (handler, its externals, the event
  platform, the third-party externals) sit below the element they connect to. Tests read
  the scene positions.
- Existing diagrams, decks and documents render byte-identically (pack baselines and the
  diagram fixture tests unchanged).
- Previews of both fixture diagrams (PNG from the PPTX and the SVG) reviewed by eye.
