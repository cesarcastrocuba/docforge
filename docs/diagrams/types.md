# Diagram types

## C4 component

`c4-component` uses the same syntax as `c4-container` and adds the `component`
kind. A component is drawn in a lighter blue (`#85BBF0`) with dark text and a
`[Component: <technology>]` type line. The boundary is usually the container
being decomposed. Grid and automatic layout both work.

```yaml
type: c4-component
title: Components of the payments API
elements:
  - {id: gateway, kind: component, label: HTTP gateway, technology: Spring MVC, description: Routes each request, at: [0, 0]}
  - {id: pricing, kind: component, label: Pricing engine, technology: Java, description: Prices every order payment, at: [0, 1]}
  - {id: db, kind: database, label: Transactions DB, technology: Azure SQL, at: [1, 1]}
boundaries:
  - {id: api, label: Payments API, contains: [gateway, pricing, db]}
relations:
  - {from: gateway, to: pricing, label: Passes each event to, technology: in-process}
  - {from: pricing, to: db, label: Reads and writes, technology: JDBC}
```

## Deployment

A `deployment` diagram describes the physical view. `nodes` replace
`boundaries`: a node may hold elements and other nodes. Each node is a solid
frame whose top-left label carries its technology as
`[Deployment Node: <technology>]`; nested frames keep `BOUNDARY_PAD` of room per
level, and the grid widens the gaps where nested frames need it.

```yaml
type: deployment
title: Production, West Europe
nodes:
  - {id: azure, label: Microsoft Azure, technology: West Europe, contains: [aks, sql]}
  - {id: aks, label: AKS cluster, technology: Kubernetes 1.29, contains: [api]}
  - {id: sql, label: Azure SQL, technology: Business Critical, contains: [db]}
elements:
  - {id: api, kind: container, label: Payments API, technology: Java, description: Receives order payments, at: [0, 0]}
  - {id: db, kind: database, label: Transactions DB, technology: Azure SQL, at: [0, 1]}
relations:
  - {from: api, to: db, label: Reads and writes, technology: JDBC}
```

Allowed element kinds are `container`, `database`, `queue`, `system` and
`person`. Validation reports an unknown id, a node that contains itself directly
or through a cycle (`diagram_node_cycle`), a member in two parents
(`diagram_node_parent`), and a frame that covers a foreign element or intersects
a sibling frame. Members of a node stay together under `layout: auto`; the
placement runs from the innermost node out. `boundaries` is an error for a
deployment diagram, and `nodes` is an error for every other type.

## Sequence

A `sequence` diagram describes the process and scenario views. Participants sit
in one row, each lifeline drops from its box centre, and messages get one row
each (`MESSAGE_GAP = 34` pt). `sync` is a filled arrow, `async` an open arrow and
`reply` a dashed open arrow; `from == to` draws a self message as a small loop
30 pt to the right. Fragments (`loop`, `alt`, `opt`, `par`, `critical`) span the
lifelines of their messages; each draws the UML operator tag (`loop`) in a white
box at the frame's top-left and its guard (`[every order]`) next to it. They nest
but may not partially overlap. A message label sits above its arrow in the
adjacent lifeline gap nearest the sender, so it never breaks an intermediate
lifeline; a self message's label sits to the right of its loop.

```yaml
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
  - {from: api, to: api, label: Settle the order}
  - {from: api, to: merchant, label: Send invoice, kind: async}
fragments:
  - {kind: loop, label: every order, first: 2, last: 4}
```

At least two participants and one message are required. An unknown participant
is `diagram_unknown_reference`, a duplicated id `diagram_duplicate_id`, a
message label that wraps to more than two lines `diagram_text_overflow`, and a
fragment index outside `1..messages` or a partial overlap `diagram_fragment`.
`at` is not allowed in a sequence diagram. When more than eight messages are
drawn, the participant boxes repeat at the bottom in the UML style. In
PowerPoint the arrows are **not** glued to the boxes: lifelines are not shapes,
so the connectors keep their scene geometry.

## The 4+1 view model

| 4+1 view | DocForge type |
| --- | --- |
| Logical | `c4-component` (and `c4-container`) |
| Development | `c4-container`, `c4-component` |
| Physical | `deployment` |
| Process | `sequence` |
| Scenarios (+1) | `sequence` |

## Swimlanes

A `swimlane` shows a process across the roles that own it. Each lane is a band
with a header column; steps sit in columns that follow the flows.

````markdown
```diagram
type: swimlane
title: Payment dispute handling
lanes:
  - {id: customer, label: Customer}
  - {id: support, label: Support}
  - {id: billing, label: Billing}
steps:
  - {id: s, lane: customer, kind: start}
  - {id: open, lane: customer, kind: task, label: Opens a dispute}
  - {id: check, lane: support, kind: task, label: Checks the order payment}
  - {id: valid, lane: support, kind: decision, label: "Valid claim?"}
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
```
````

Kinds are `start` (circle), `end` (circle with a bold border), `task` (rounded
box), `decision` (diamond) and `event` (circle with its label below). A `task`,
`decision` or `event` needs a label. Lanes are horizontal bands in YAML order;
`direction: TB` turns each lane into a vertical band. Columns come from the
longest path over the flows (a cycle is broken at the flow that closes it, in
YAML order); an optional `at: N` on a step pins its column. Two steps in the same
lane and column are `diagram_overlap`. A flow inside one lane is a straight line;
a flow that changes lane is an elbow through the gap between columns. A flow into
a `start` or out of an `end` is `diagram_flow_direction`, and a decision with
fewer than two outgoing flows is `diagram_decision`.

`validate` also reports `diagram_line_crosses_element` when an elbow would pass
through another step, and `diagram_text_overflow` when a lane or step label does
not fit. `--print-layout` fills the computed column into every step.

## Data flow

A `dataflow` uses Yourdon/DeMarco notation: externals are rectangles with a grey
border, processes are blue ellipses that fill the cell height, and stores are open
on the right. Both are sized to their text and centred in the cell, so a store's
edges never run into a boundary label. Dashed red frames are trust boundaries.

````markdown
```diagram
type: dataflow
title: Order payment processing (level 1)
elements:
  - {id: merchant, kind: external, label: Merchant, at: [0, 2]}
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
```
````

Elements use the same `at: [row, column]` grid and the same automatic layout as
C4, and every relation needs a label because it carries the data. A flow between
two stores or two externals is `diagram_dataflow_rule`: data must pass through a
process. A process with no input or no output is the same rule. The other checks
(`diagram_overlap`, `diagram_boundary_overlap`, `diagram_line_crosses_element`,
`diagram_text_overflow`) are the C4 ones.

## Capability maps

A `capability-map` draws business capabilities as nested boxes, following the
BIZBOK Guide and TOGAF levels L1 to L3 and the ArchiMate nesting convention.
Level 1 capabilities are columns, level 2 capabilities are boxes inside a
column, and level 3 capabilities sit inside a level 2 box. Every capability
takes one colour of a five-step heat scale (CMMI maturity, strategic importance
or investment) and the key under the map shows the scale.

````markdown
```diagram
type: capability-map
title: "Northwind Retail Group"
heat_scale: maturity
capabilities:
  - {id: customer, name: Customer experience, level: 1, heat: 3}
  - {id: onboarding, name: Customer onboarding, level: 2, parent: customer, heat: 2}
  - {id: identity, name: Identity verification, level: 3, parent: onboarding, heat: 4}
```
````

The layout is automatic and deterministic; there are no `at` coordinates.
`heat` on each capability is 1 to 5, and `heat_scale` is `maturity`,
`importance` or `investment`. A child is exactly one level below its parent.
A capability that cannot be reached from a level 1 root is drawn in its own
column, and `validate` reports the reason. The `capability-map` document type
generates the diagram from `data.capabilities` at `<!-- capability-map -->` and
a definitions table at `<!-- capability-definitions -->`; see
[docs/packs/architecture-capability-map.md](../packs/architecture/types/capability-map.md).

## Unit charts

A `units` chart answers "how many of what at each step" with one small square
per unit: one column per step, one row per series. It suits small integer counts
where the handover between two series is the point, such as pods moving from one
cloud to another during a cutover.

````markdown
```diagram
type: units
id: pod-shift
title: "Pods per cloud at each cutover step"
unit: "one pod"
note: "illustrative"
steps: ["0 start", "1 canary", "2 half", "3 most", "4 done"]
series:
  - {label: "Azure", counts: [4, 3, 2, 1, 0]}
  - {label: "GCP", counts: [0, 1, 2, 3, 4]}
```
````

One row per series, one column per step, and one square per unit in the series
colour. `unit` names what a square stands for and `note` is a caveat; both are
shown in the key under the grid (`= one pod (illustrative)`), which `legend:
none` hides. Up to 8 steps, 4 series and 12 units per cell, with the counts of a
series matching the steps one for one; a cell wraps to at most two rows and every
square takes the same size, chosen from the widest cell. Series take the
categorical roles of the diagram tokens in order (`series1` to `series4`), and
`tone: <role>` picks another named role (`accent`, `positive`, `warning`,
`critical`, `muted`). The layout is automatic, there are no `at` coordinates,
and the chart works in documents, full slides and condensed panels.
