# Diagrams, phase 4: C4 component, deployment and sequence (4+1 coverage)

Status: implemented.

Builds on phases 1, 2, 3, 6 and step 4a (scene primitives, variable gutters). Every new
type renders in SVG/PDF, PowerPoint and Word through the shared `Scene`; no emitter
changes should be needed beyond what 4a provides (if one is, keep it generic).

With these types the 4+1 view model is covered:

| 4+1 view | DocForge type |
|---|---|
| Logical | `c4-component` (and `c4-container`) |
| Development | `c4-container`, `c4-component` |
| Physical | `deployment` |
| Process | `sequence` |
| Scenarios (+1) | `sequence` |

Document this table in the README.

## 1. `c4-component`

Same syntax as `c4-container`. Allowed kinds: `person`, `system`, `container`,
`component`, `database`, `queue`. `component` is drawn like a container in a lighter blue
`#85BBF0` with dark text `#000000` and type line `[Component: <technology>]`. The
boundary is usually the container being decomposed. Grid and auto layout both work.

## 2. `deployment`

````yaml
type: deployment
title: Production, West Europe
nodes:                                  # deployment nodes, may nest
  - id: azure
    label: Microsoft Azure
    technology: West Europe
    contains: [aks, sql]
  - id: aks
    label: AKS cluster
    technology: Kubernetes 1.29
    contains: [api]
  - id: sql
    label: Azure SQL
    technology: Business Critical
    contains: [db]
elements:
  - {id: api, kind: container, label: Payments API, technology: Java, at: [0, 0]}
  - {id: db, kind: database, label: Transactions DB, technology: Azure SQL, at: [0, 1]}
relations:
  - {from: api, to: db, label: Reads and writes, technology: JDBC}
````

- `nodes` replace `boundaries` for this type (a `boundaries` key is an error for
  `deployment`; `nodes` is an error for other types). A node's `contains` lists element
  ids and/or node ids. Kinds allowed for elements: `container`, `database`, `queue`,
  `system`, `person`.
- Drawn as `SceneFrame(style="solid", label_position="top-left", sublabel="[Deployment
  Node: technology]")`, nested frames padded by `BOUNDARY_PAD` per level, using the
  variable gutters from 4a.
- Validation: unknown ids, a node containing itself directly or through a cycle
  (`diagram_node_cycle`), an element or node in two different parents
  (`diagram_node_parent`), the existing overlap rules applied to frames at every level.
- Auto layout: members of the same node stay contiguous (reuse the boundary logic of
  phase 6, applied recursively from the innermost node out).

## 3. `sequence`

````yaml
type: sequence
title: Pricing a order payment
participants:
  - {id: shopper, kind: person, label: Online shopper}
  - {id: api, kind: container, label: Payments API}
  - {id: db, kind: database, label: Transactions DB}
  - {id: merchant, kind: system, label: Merchant, external: true}
messages:
  - {from: shopper, to: api, label: Pays at checkout}
  - {from: api, to: db, label: Store event, technology: JDBC}
  - {from: db, to: api, label: Event id, kind: reply}
  - {from: api, to: api, label: Settle the order}          # self message
  - {from: api, to: merchant, label: Send invoice, kind: async}
fragments:
  - {kind: loop, label: every order, first: 2, last: 4}   # 1-based message indices, inclusive
````

- `participants` (at least two; kinds as in `c4-container`, plus `external`),
  `messages` (at least one; `kind`: `sync` default = filled arrow, `async` = open
  arrow, `reply` = dashed line with open arrow; `from == to` is a self message),
  `fragments` (optional; `kind` one of `loop`, `alt`, `opt`, `par`, `critical`; `first` /
  `last` message indices; fragments may nest but not partially overlap).
- Layout (`diagrams/sequence.py`, pure arithmetic): participant boxes in one row at the
  top (width `CELL_W`, height 60, gap `GAP_X`), dashed lifelines down to the bottom,
  messages at successive rows `MESSAGE_GAP = 34` pt apart starting under the boxes,
  message label above its arrow, self message as a polyline loop 30 pt to the right
  and one row tall, fragments as frames spanning the lifelines of the participants
  involved in their messages (plus 12 pt padding) from above the first message to
  below the last, with the `kind` tag at the top-left and the label next to it. The
  participant boxes are repeated at the bottom (UML style) only if the diagram has more
  than 8 messages.
- Validation: unknown participant (`diagram_unknown_reference`), duplicate ids,
  message label overflow (labels wrap to the distance between the two lifelines minus
  10 pt; more than 2 lines is `diagram_text_overflow`), fragment index out of range or
  partially overlapping (`diagram_fragment`), `at` not allowed (`diagram_syntax`).
- Lines in PPTX are not glued in sequence diagrams (lifelines are not shapes);
  document it.

## Model

Make `Diagram` a discriminated union on `type` or keep one model with per-type validators;
choose the cleaner option, but the YAML error messages must stay as clear as today
(unknown field with "did you mean", missing field). `diagram_visible_text` covers every
new text (node labels and technologies, participants, messages, fragment labels) so the
evidence check still sees everything.

## Import (phase 6 extension, small)

Mermaid `sequenceDiagram` (participant/actor, `->>` sync, `-)` async, `-->>` reply,
`loop/alt/opt/par/critical ... end`) and Mermaid `C4Component`/`C4Deployment`
(`Component`, `ComponentDb`, `ComponentQueue`, `Deployment_Node(id, "label", "tech") {}`)
import into the new types. Unsupported statements still fail with their line number.

## Tests

`tests/test_diagrams_phase4.py`: one valid example per type rendering in SVG, PPTX and
DOCX (shape and text checks); every new validation rule; nested node frames do not
intersect and contain their members; sequence geometry (lifeline x equals box centre,
message y strictly increasing, self loop shape, fragment encloses its messages);
determinism; evidence sees a technology mentioned only in a deployment node; Mermaid
sequence and C4Deployment golden imports.

## Docs

README: "C4 component", "Deployment" and "Sequence" subsections with the examples and
the 4+1 table. Spec status update.
