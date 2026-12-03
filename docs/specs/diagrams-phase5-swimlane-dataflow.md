# Diagrams, phase 5: swimlanes and data flow

Builds on phases 1, 2, 3, 6 and step 4a (scene primitives). Both types render in
SVG/PDF, PowerPoint and Word through the shared `Scene`.

## 1. `swimlane` (process across roles)

````yaml
type: swimlane
title: Payment dispute handling
direction: LR            # lanes are horizontal bands (default); TB makes vertical lanes
lanes:
  - {id: customer, label: Customer}
  - {id: support, label: Support}
  - {id: billing, label: Billing}
steps:
  - {id: s, lane: customer, kind: start}
  - {id: open, lane: customer, kind: task, label: Opens a dispute}
  - {id: check, lane: support, kind: task, label: Checks the order payment}
  - {id: valid, lane: support, kind: decision, label: Valid claim?}
  - {id: refund, lane: billing, kind: task, label: Issues a refund}
  - {id: close, lane: support, kind: task, label: Closes the case}
  - {id: e, lane: support, kind: end}
flows:
  - {from: s, to: open}
  - {from: open, to: check}
  - {from: check, to: valid}
  - {from: valid, to: refund, label: "yes"}
  - {from: valid, to: close, label: "no"}
  - {from: refund, to: close}
  - {from: close, to: e}
````

- Step kinds: `start` (circle), `end` (circle, bold border), `task` (rounded rect),
  `decision` (diamond), `event` (circle with label below it). `label` is required for
  `task`, `decision` and `event`.
- Optional `at: N` on a step fixes its column (position along the flow); otherwise
  columns come from a deterministic topological order of the flows (longest path from the
  start steps, cycles broken in YAML order, like phase 6). Two steps in the same lane and
  column is `diagram_overlap`.
- Layout (`diagrams/swimlane.py`): one band per lane in YAML order, header column with the
  lane label (`SceneFrame(style="lane", label_position="left-header")` from step 4a:
  horizontal text in a `LANE_HEADER_W` = 90 pt column; never vertical text),
  alternating light fills (`#F5F7FA` / white), step boxes `120 x 56` (circles 28,
  diamonds 90 x 64) centred in their cell. Flows are orthogonal: same lane -> straight;
  different lane -> elbow polyline (horizontal, vertical, horizontal) through the middle
  of the column gap. Label at the middle of the longest segment.
- Validation: unknown lane or step, duplicate ids, a flow into a `start` or out of an
  `end` (`diagram_flow_direction`), a decision with fewer than two outgoing flows
  (`diagram_decision` warning... keep it an error for consistency: every rule is an error),
  text overflow, an elbow route that passes through another step (`diagram_line_crosses_element`).

## 2. `dataflow` (DFD, Yourdon/DeMarco notation)

````yaml
type: dataflow
title: Order payment processing (level 1)
elements:
  - {id: merchant, kind: external, label: Merchant, at: [0, 0]}
  - {id: p1, kind: process, label: 1. Capture event, at: [0, 1]}
  - {id: p2, kind: process, label: 2. Price trip, at: [1, 1]}
  - {id: d1, kind: store, label: D1 Order payments, at: [1, 0]}
boundaries:
  - {id: trust, label: Company network, contains: [p1, p2, d1]}
relations:
  - {from: merchant, to: p1, label: settlement file}
  - {from: p1, to: d1, label: event}
  - {from: d1, to: p2, label: event}
  - {from: p2, to: merchant, label: invoice}
````

- Kinds: `external` (rectangle, grey border, white fill), `process` (circle or rounded
  ellipse filling the cell height, blue), `store` (open-right rectangle from 4a).
  Boundaries are trust boundaries: dashed frame in red `#C0392B` with the label.
- Same grid / auto layout and validation as C4 (reuse, do not duplicate). Extra rules:
  every relation has a label (data on the flow; already required), a flow between two
  stores or two externals is an error `diagram_dataflow_rule` (data must go through a
  process), a process with no input or no output is `diagram_dataflow_rule`.

## Model and evidence

Extend the model the same way phase 4 does (it runs in parallel; coordinate by keeping
your additions in separate classes/functions and minimal edits to shared lines). The
evidence text includes lane labels, step labels, flow labels, element labels.

## Import (phase 6 extension, small)

Mermaid flowchart with `subgraph` lanes can import into `swimlane` with
`--type swimlane` (each subgraph is a lane; nodes `((x))` start/end, `{x}` decision,
others task). Unsupported statements fail with their line number.

## Tests

`tests/test_diagrams_phase5.py`: each type renders in SVG, PPTX and DOCX; every rule;
elbow routes avoid other steps in the example; columns from flows are deterministic;
decision diamond and end circle shapes present; dataflow store drawn open-right in every
emitter; evidence sees a step label; Mermaid swimlane import golden.

## Docs

README: "Swimlanes" and "Data flow" subsections with the examples. Spec status update.
