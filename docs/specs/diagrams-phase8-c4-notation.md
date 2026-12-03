# Diagrams, phase 8: C4 notation (legend, titles, boundary types, container shapes)

Builds on phases 1-6 and the polish PR (#30). Copy this file to
`docs/specs/diagrams-phase8-c4-notation.md` and add a status line to
`docs/specs/diagrams.md`. Another agent works on phase 7 (landscape pages, arrows ending on
the real shape outline, bidirectional relations) in parallel in another worktree: keep your
edits to shared files (`layout.py`, `svg.py`, `pptx.py`, `docx.py`, `model.py`) focused,
in separate helper functions where possible, so the later rebase is easy.

Source: the C4 notation guidance at https://c4model.com/diagrams/notation and the
example diagrams on https://c4model.com/diagrams/container and
https://c4model.com/diagrams/component. Recommendations there: every diagram has a title
with type and scope, and a key/legend; every element states its type, has a short
description, and containers/components state their technology; every line is
unidirectional and labelled specifically (avoid "Uses"); container-to-container lines
state the protocol. C4 does not dictate colours. Do not copy images from the site.

## 1. Legend (key)

- New diagram field `legend: auto | none`. Default `auto` for `c4-context`,
  `c4-container`, `c4-component` and `deployment`; default `none` for `sequence`,
  `swimlane`, `dataflow` (they may set `auto`).
- The legend is built from what the diagram actually uses: one entry per element style
  present (Person, Software System, External Software System, Container, Component,
  Database, Queue, each container shape from section 4 that appears), one per frame style
  present (boundary, deployment node, trust boundary, lane is not needed), and one per
  line style present (relationship, dashed/async, bidirectional if phase 7 lands first; do
  not depend on it). Each entry is a small swatch (the real shape, scaled down, same
  colours) and a short text label.
- It is part of the `Scene` (new scene items or reuse `SceneBox`/`SceneLabel`), placed below
  the diagram and above the caption, wrapping into rows within the diagram width, so all
  three emitters draw it with native shapes and no emitter decides positions.
- It must not move any existing element. It adds height only.
- Golden SVGs will change because of the default legend. Regenerate them deliberately and
  list them; keep a test that `legend: none` reproduces the previous golden bytes exactly
  (save the old goldens under a `legend-none` name before changing code).

## 2. Title with type and scope

- The caption becomes `<Type> diagram: <title>`, e.g. "System Context diagram: Online shop
  payments platform", "Container diagram: ...", "Component diagram: ...", "Deployment
  diagram: ...", "Sequence diagram: ...", "Swimlane diagram: ...", "Data flow diagram:
  ...". If the title already starts with the type words (case-insensitive) do not repeat
  them. Without a title, the caption is just the type ("Container diagram").
- Apply to SVG/PDF captions, the Word caption, and the deck slide caption if decks show one
  (the deck slide title stays what the author wrote).

## 3. Boundaries show their type, and nest

- `Boundary.kind: Optional[Literal["enterprise", "system", "container"]]`. Defaults:
  `system` in `c4-container`, `container` in `c4-component`, none in `c4-context`. The
  frame draws a type line under the label: "[Enterprise]", "[Software System]",
  "[Container]" (reuse `SceneFrame.sublabel`).
- In `c4-container` and `c4-component`, a boundary's `contains` may name another boundary
  (nesting), like deployment nodes do. Reuse the deployment nesting machinery and its
  rules (`diagram_node_cycle`/`diagram_node_parent` semantics, or equivalently named
  boundary rules), variable gutters from step 4a, and autolayout contiguity. Typical use: a
  component diagram with the container boundary inside the software-system boundary, with
  sibling containers (UI, databases) inside the outer boundary only.
- The Mermaid C4 importer maps `System_Boundary`, `Container_Boundary` and
  `Enterprise_Boundary` to the matching `kind`, and nested boundaries to nesting.

## 4. Container shapes

- `Element.shape: Optional[Literal["web-browser", "mobile-app", "folder", "bucket",
  "terminal"]]`, allowed on `container` and `component` elements only (else
  `diagram_syntax`).
- Drawn in all three emitters with native shapes, keeping the cell size:
  - `web-browser`: the box with a top bar holding three small dots (window chrome).
  - `mobile-app`: a rounded box with a short speaker bar at the top and a small home
    button circle at the bottom (portrait-phone cues inside the landscape cell).
  - `folder`: a box with a tab on its top-left.
  - `bucket`: a cylinder whose bottom is narrower than its top (object storage).
  - `terminal`: the normal box with a small ">_" glyph at the top-left.
- `component` elements get the UML component icon by default: two small rectangles
  overlapping the left edge (no `shape` needed).
- Text must still fit (reserve the chrome height when wrapping); existing text overflow
  rules apply.
- Legend entries use the same shapes.

## 5. Relation technology on its own smaller line

The relation label shows the description, then the technology on a second line in
brackets in a smaller size (about 0.8 of the label size), as in the C4 examples. Keep
wrapping and label-collision logic consistent with the new height.

## 6. Notation warnings

`DiagramProblem` gains `severity: Literal["error", "warning"] = "error"`; all existing rules
stay errors. The document validator reports warnings as warnings (they do not fail
`validate`), `docforge diagram --check` prints them but exits 0 if there are only warnings.
New warnings, C4 types and deployment only:

- `diagram_vague_label`: a relation label that is a single generic word or phrase
  ("uses", "calls", "use", "uses data", "connects to"), case-insensitive.
- `diagram_missing_description`: a person, system, container or component without
  `description` (not for database/queue).
- `diagram_missing_technology`: a container, component, database or queue without
  `technology`; and a relation between two containers without `technology`
  (component-to-component calls inside one container are in process).

Each message says what C4 recommends and how to fix it in one sentence.

## Tests

`tests/test_diagrams_phase8.py`: legend entries match the used styles (and nothing else);
legend below the diagram, not overlapping, all emitters draw it; `legend: none` golden
equality; caption prefix rules (with/without title, no duplication); boundary type lines;
nested boundaries geometry and rules; each container shape in SVG/PPTX/DOCX; component
icon; technology line size; each warning and that warnings do not fail validation; Mermaid
boundary kinds import.

## Docs

README Diagrams section: "Legend", "Boundaries" (types, nesting), "Container shapes",
"Notation checks" subsections, and a short note that the notation follows the C4 model
recommendations (link to c4model.com/diagrams/notation). Update the README examples so they
pass the new warnings (no "Uses", descriptions and technologies present). Spec status
update.

## Report

Write `report-phase8.md` in the worktree root (not committed): files changed, decisions,
deviations with reasons, regenerated goldens, evidence (commands and results), final
`uv run pytest -q` line. Do not commit or push.
