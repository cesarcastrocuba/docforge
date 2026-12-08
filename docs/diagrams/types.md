# Diagram types

Every kind of diagram DocForge draws, with when to use it and one complete example. Each example is drawn from the YAML shown in its second tab.

## C4 context

Use a `c4-context` diagram to show a software system in its environment: the
people who use it and the external systems it exchanges data with. It leaves out
internal containers and implementation details, so stakeholders can agree on
scope and system boundaries before design begins.

```yaml
type: c4-context
title: "Library loans"
alt: "Members borrow through the loans system, which sends reminders through an email service."
elements:
  - {id: member, kind: person, label: "Member", description: "Borrows books", at: [0, 0]}
  - {id: loans, kind: system, label: "Loans system", description: "Records loans and returns", at: [0, 1]}
  - {id: mail, kind: system, external: true, label: "Email service", description: "Sends reminders", at: [0, 2]}
relations:
  - {from: member, to: loans, label: "Borrows and returns", technology: "HTTPS"}
  - {from: loans, to: mail, label: "Sends reminders", technology: "SMTP"}
```

## C4 container

Use a `c4-container` diagram to zoom into one software system and show its
separately runnable or deployable units: web applications, APIs, workers,
databases, and message queues. It shows how responsibilities are split across
processes and which protocols connect them.

```yaml
type: c4-container
title: "Loans system containers"
alt: "Inside the loans system, the web app calls the loans API, which stores loans in a database."
boundaries:
  - {id: loans, label: "Loans system", contains: [web, api, db]}
elements:
  - {id: member, kind: person, label: "Member", description: "Borrows books", at: [0, 0]}
  - {id: web, kind: container, label: "Web app", technology: "TypeScript", description: "Search and loans", at: [0, 1]}
  - {id: api, kind: container, label: "Loans API", technology: "Python", description: "Loan rules", at: [0, 2]}
  - {id: db, kind: database, label: "Loans database", technology: "PostgreSQL", description: "Loans and copies", at: [0, 3]}
relations:
  - {from: member, to: web, label: "Borrows", technology: "HTTPS"}
  - {from: web, to: api, label: "Sends loan requests", technology: "JSON"}
  - {from: api, to: db, label: "Reads and writes", technology: "SQL"}
```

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

## Context maps

A `context-map` draws the bounded contexts of a domain and how their models
relate, in the notation of Domain-Driven Design (Eric Evans, *Domain-Driven
Design*, 2003, chapter 14). Each context is a box coloured by its subdomain type:
core, supporting or generic (Vaughn Vernon, *Implementing Domain-Driven Design*,
2013). Each relationship is a line from the upstream context to the downstream
one, labelled with the context-mapping pattern on each side.

````markdown
```diagram
type: context-map
title: "Checkout context map"
contexts:
  - {id: ordering, name: Ordering, kind: core, team: Checkout team}
  - {id: payments, name: Payments, kind: supporting, team: Payments team}
  - {id: identity, name: Identity, kind: generic}
relationships:
  - {upstream: payments, downstream: ordering, patterns: [open-host-service, published-language, anticorruption-layer]}
  - {upstream: identity, downstream: ordering, patterns: [conformist]}
```
````

`patterns` takes Evans's patterns or their abbreviations: `partnership` (P),
`shared-kernel` (SK), `customer-supplier` (C/S), `conformist` (CF),
`anticorruption-layer` (ACL), `open-host-service` (OHS), `published-language` (PL),
`separate-ways` (SW) and `big-ball-of-mud`. The line label puts the upstream tags
after `U:` (OHS, PL, Supplier) and the downstream tags after `D:` (ACL, CF,
Customer), such as `U: OHS, PL / D: ACL`; `label` replaces it. Partnership, shared
kernel and separate ways are symmetric and are drawn without an arrow.
`legacy: true` on a context dashes its lines. The layout is the C4 one: automatic,
or a grid with `layout: grid` and `at` on each context. `validate` reports an
unknown context, a context related to itself, a pair related twice and a
relationship that is both conformist and an anticorruption layer
(`diagram_context_map_rule`). The `domain-model` document type generates the
diagram from its data at `<!-- context-map -->`; see
[the domain-model type](../packs/architecture/types/domain-model.md).

## Layered views

A `layered-view` draws enterprise architecture elements in horizontal bands, one
per ArchiMate core layer, top to bottom: `strategy`, `business`, `application`,
`technology` and `physical` (*ArchiMate 3.2 Specification*, The Open Group,
chapter 3 and the layered viewpoint). Each element names its ArchiMate element
type in `kind`, which is written above its label. Each relation uses one of the
eleven ArchiMate relationships: `composition`, `aggregation`, `assignment`,
`realization`, `serving`, `access`, `influence`, `triggering`, `flow`,
`specialization` and `association`.

````markdown
```diagram
type: layered-view
title: "Order to delivery"
elements:
  - {id: proc, layer: business, kind: Business process, label: Fulfil order}
  - {id: oms, layer: application, kind: Application component, label: Order service}
  - {id: erp, layer: application, kind: Application component, label: Legacy ERP}
  - {id: k8s, layer: technology, kind: Node, label: Container platform}
relations:
  - {from: oms, to: proc, kind: serving}
  - {from: erp, to: proc, kind: serving}
  - {from: oms, to: erp, kind: flow, label: Orders}
  - {from: k8s, to: oms, kind: serving}
```
````

The layers use the usual ArchiMate tool colours (yellow business, blue
application, green technology); the specification itself fixes none. Realization,
access, influence and flow are dashed, and the key under the view names the
relationships used. Boxes are rectangles: the ArchiMate icons are not drawn, so
the element type is written instead. The layout is automatic: each lower layer is
ordered under the elements it serves, and lines meeting one box edge are spread
along it. `validate` reports an unknown element, an element related to itself
and a layer with more than six elements (`diagram_layered_rule`).

## Value streams

A `value-stream` draws the stages that create value for a stakeholder, left to
right, as the TOGAF Series Guide *Value Streams* and the BIZBOK Guide describe
them: the triggering stakeholder, the stages in order and the value item at the
end. The business capabilities that enable each stage hang below it, which is the
value stream to capability cross-mapping.

````markdown
```diagram
type: value-stream
title: "Acquire Product"
trigger: Customer
value_item: Product obtained as promised
stages:
  - {id: order, label: Place Order, stakeholder: Customer, capabilities: [Order Management, Payment Management]}
  - {id: fulfil, label: Fulfil Order, stakeholder: Store associate, capabilities: [Inventory Management]}
  - {id: deliver, label: Deliver Product, stakeholder: Carrier, capabilities: [Shipment Management]}
```
````

BIZBOK draws stages as chevrons; here a stage is a box and arrows give the order.
`trigger_heading` and `value_heading` translate the two end labels. `validate`
warns when the trigger or the value item is missing and when a stream has more
than eight stages (`diagram_value_stream_rule`). The `value-stream` document type
generates the diagram from its data at `<!-- value-stream-diagram -->`; see
[the value-stream type](../packs/architecture/types/value-stream.md).

## Class diagrams

A `class-diagram` follows the UML 2.5.1 class notation (OMG, *Unified Modeling
Language* 2.5.1, clauses 9 and 11). Each class has a name compartment with an
optional «stereotype», an attribute compartment and an operation compartment;
write members as UML does, with their visibility (`+`, `-`, `#`, `~`). Each
relation has one `kind`: `association`, `directed-association` (open arrow),
`aggregation` (hollow diamond at the whole), `composition` (filled diamond at the
whole), `generalization` (hollow triangle at the parent), `realization` (dashed,
hollow triangle at the interface) or `dependency` (dashed, open arrow).
`from_multiplicity` and `to_multiplicity` are written at each end.

````markdown
```diagram
type: class-diagram
title: "Ordering module"
classes:
  - {id: order, name: Order, stereotype: aggregate root, attributes: ["- id: OrderId", "- status: OrderStatus"], operations: ["+ place(): void", "+ cancel(reason: String): void"], at: [0, 0]}
  - {id: line, name: OrderLine, attributes: ["- sku: Sku", "- quantity: int"], at: [0, 1]}
  - {id: repo, name: OrderRepository, stereotype: interface, operations: ["+ save(order: Order): void"], at: [1, 0]}
  - {id: sql, name: SqlOrderRepository, operations: ["+ save(order: Order): void"], at: [1, 1]}
relations:
  - {from: order, to: line, kind: composition, from_multiplicity: "1", to_multiplicity: "1..*", label: lines}
  - {from: sql, to: repo, kind: realization}
  - {from: repo, to: order, kind: dependency}
```
````

`inheritance`, `extends`, `implements` and `uses` are accepted as aliases. The
layout is a grid, automatic or placed with `at: [row, column]` on every class.
`validate` reports an unknown class, a class related to itself, a generalization
cycle and a multiplicity on a generalization or realization
(`diagram_class_rule`). Lines are straight, so it also warns when one passes
through a third box (`diagram_line_crosses_element`); place the boxes with `at`
to clear it.

## Entity-relationship diagrams

An `er-diagram` uses the Information Engineering (crow's foot) notation of James
Martin and Clive Finkelstein. Each entity lists its attributes; prefix a key with
`PK` or `FK`. At each end of a relationship, the outer symbol is the minimum (a
circle for zero, a bar for one) and the inner symbol the maximum (a bar for one,
a crow's foot for many): `one`, `zero-or-one`, `one-or-many`, `zero-or-many` or
`many` (or `1`, `0..1`, `1..*`, `0..*`). `identifying: false` draws a
non-identifying relationship dashed.

````markdown
```diagram
type: er-diagram
title: "Ordering schema"
entities:
  - {id: customer, name: customer, attributes: ["PK customer_id", "email"]}
  - {id: order, name: order, attributes: ["PK order_id", "FK customer_id", "status"]}
  - {id: line, name: order_line, attributes: ["PK order_id", "PK line_no", "sku", "quantity"]}
relations:
  - {from: customer, to: order, from_cardinality: one, to_cardinality: zero-or-many, label: places}
  - {from: order, to: line, from_cardinality: one, to_cardinality: one-or-many, label: contains}
```
````

An entity lists attributes only. `validate` warns when an entity has no primary
key (`diagram_er_rule`).

## State machines

A `state-machine` follows the UML 2.5.1 behavior state machine notation (clause
14). A state is a rounded box with its name and its `entry`, `do` and `exit`
behaviours. `kind: initial` is a filled circle, `kind: final` a bull's eye and
`kind: choice` a diamond. A transition is labelled `trigger [guard] / effect` from
its `trigger`, `guard` and `effect`; a transition from a state to itself is drawn
as a loop on its top-right corner.

````markdown
```diagram
type: state-machine
title: "Order lifecycle"
states:
  - {id: start, kind: initial, at: [0, 0]}
  - {id: placed, label: Placed, entry: reserve stock, at: [0, 1]}
  - {id: pending, label: PAYMENT_PENDING, entry: request authorisation, at: [0, 2]}
  - {id: cancelled, label: Cancelled, entry: release stock, at: [1, 1]}
  - {id: check, kind: choice, at: [1, 2]}
  - {id: done, kind: final, at: [2, 1]}
  - {id: paid, label: Paid, at: [2, 2]}
transitions:
  - {from: start, to: placed}
  - {from: placed, to: pending, trigger: checkout}
  - {from: pending, to: pending, trigger: timeout, guard: retries < 3}
  - {from: pending, to: check, trigger: provider reply}
  - {from: check, to: paid, guard: authorised}
  - {from: check, to: cancelled, guard: else}
  - {from: placed, to: cancelled, trigger: cancel}
  - {from: paid, to: done}
  - {from: cancelled, to: done}
```
````

Composite states, regions, history and fork or join pseudostates are not drawn;
show a composite state's inside as a second diagram. `validate` reports more than
one initial pseudostate, a transition into an initial or out of a final state, a
trigger or guard on the initial transition and a choice with fewer than two ways
out (`diagram_state_machine_rule`). It warns about unguarded choice branches,
transitions that make a state non-deterministic, states that cannot be reached and
states with no way out. The grid and automatic layout are the C4 ones; place the
states with `at` when the automatic layout grows too tall.

## Module dependencies

A `module-dependencies` diagram shows which modules of one system use which
others: the uses relation of David Parnas and the module uses style of
*Documenting Software Architectures* (Clements et al., 2nd ed., 2010). An arrow
goes from the module that depends to the module it depends on; `weight` (for
example the number of imports) is written on it. Dependencies in a cycle are red.

````markdown
```diagram
type: module-dependencies
title: "Order service modules"
layers: [API, Domain, Infrastructure]
modules:
  - {id: api, label: HTTP API, layer: API}
  - {id: ordering, label: Ordering, layer: Domain}
  - {id: payment, label: Payment, layer: Domain}
  - {id: store, label: Persistence, layer: Infrastructure}
dependencies:
  - {from: api, to: ordering, weight: 6}
  - {from: ordering, to: payment, weight: 5}
  - {from: payment, to: ordering, weight: 2}
  - {from: ordering, to: store, weight: 7}
  - {from: payment, to: store, weight: 2}
```
````

`view: dsm` draws the same data as a dependency structure matrix (Sangal et al.,
OOPSLA 2005): modules are numbered in rows and columns in the same order, and a
mark in row A, column B means that A depends on B, with its weight when given.
`dsm_heading` translates the note above the matrix.

````markdown
```diagram
type: module-dependencies
view: dsm
title: "Order service modules, matrix"
modules:
  - {id: api, label: HTTP API}
  - {id: ordering, label: Ordering}
  - {id: payment, label: Payment}
  - {id: store, label: Persistence}
dependencies:
  - {from: api, to: ordering, weight: 6}
  - {from: ordering, to: payment, weight: 5}
  - {from: payment, to: ordering, weight: 2}
  - {from: ordering, to: store, weight: 7}
  - {from: payment, to: store, weight: 2}
```
````

`validate` reports an unknown module and a module that depends on itself, and
warns about each cycle, a repeated dependency and, when `layers` lists the layers
from top to bottom, a dependency from a lower layer to a higher one
(`diagram_dependency_rule`).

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

## Cloud styles

Set `style: cloud` on a `deployment` diagram to render vendor icons from synced
icon packs alongside group frames styled with each provider's conventions.

### AWS

Use the `aws` icon pack when documenting workloads deployed on Amazon Web
Services, grouping services inside AWS region, account, or VPC nodes.

```yaml
type: deployment
title: "Fictional photo service on AWS"
alt: "Users reach a CDN, which calls an API gateway and a function that stores photos in a bucket and metadata in a table, inside one region."
style: cloud
elements:
  - {id: cdn, kind: container, label: "CDN", technology: "Amazon CloudFront", icon: aws/cloudfront, description: "Caches and serves photos", at: [0, 0]}
  - {id: api, kind: container, label: "Photo API", technology: "Amazon API Gateway", icon: aws/api-gateway, description: "Accepts uploads", at: [0, 1]}
  - {id: fn, kind: container, label: "Upload function", technology: "AWS Lambda", icon: aws/lambda, description: "Checks and stores each upload", at: [0, 2]}
  - {id: bucket, kind: database, label: "Photo bucket", technology: "Amazon S3", icon: aws/s3, description: "Original photos", at: [1, 2]}
  - {id: table, kind: database, label: "Photo metadata", technology: "Amazon DynamoDB", icon: aws/dynamodb, description: "Owner, size and tags", at: [1, 1]}
nodes:
  - {id: region, label: "eu-west-1", technology: "AWS region", contains: [api, fn, bucket, table], icon: aws/region}
relations:
  - {from: cdn, to: api, label: "Forwards uploads", technology: "HTTPS"}
  - {from: api, to: fn, label: "Invokes", technology: "HTTPS"}
  - {from: fn, to: bucket, label: "Stores photos"}
  - {from: fn, to: table, label: "Writes metadata"}
```

### Azure

Use the `azure` icon pack when documenting Microsoft Azure topologies across
subscriptions, virtual networks, and managed PaaS or AKS services.

```yaml
type: deployment
title: "Fictional order platform on Azure"
alt: "An application gateway routes orders to a Kubernetes service that writes to an SQL database and publishes events to a service bus, inside one virtual network."
style: cloud
elements:
  - {id: gateway, kind: container, label: "API gateway", technology: "Azure Application Gateway", icon: azure/application-gateways, description: "TLS ingress and routing", at: [0, 0]}
  - {id: orders, kind: container, label: "Order service", technology: "Azure Kubernetes Service", icon: azure/aks, description: "Validates and stores orders", at: [0, 1]}
  - {id: db, kind: database, label: "Orders database", technology: "Azure SQL Database", icon: azure/azure-sql, description: "System of record", at: [1, 0]}
  - {id: queue, kind: queue, label: "Order events", technology: "Azure Service Bus", icon: azure/service-bus, description: "Outbox to downstream services", at: [1, 1]}
nodes:
  - {id: vnet, label: "Order VNet", technology: "10.20.0.0/16", contains: [gateway, orders, db, queue], icon: azure/virtual-networks}
relations:
  - {from: gateway, to: orders, label: "Routes requests", technology: "HTTP"}
  - {from: orders, to: db, label: "Writes orders", technology: "TDS"}
  - {from: orders, to: queue, label: "Publishes events", technology: "AMQP"}
```

### Google Cloud

Use the `gcp` icon pack when documenting Google Cloud architectures inside
project, region, or VPC boundaries.

```yaml
type: deployment
title: "Fictional event pipeline on Google Cloud"
alt: "A load balancer sends requests to a Cloud Run service, which publishes to Pub/Sub and stores results in Cloud SQL and Cloud Storage, inside one project."
style: cloud
elements:
  - {id: lb, kind: container, label: "Load balancer", technology: "Cloud Load Balancing", icon: gcp/cloud-load-balancing, description: "Public HTTPS entry", at: [0, 0]}
  - {id: run, kind: container, label: "Ingest service", technology: "Cloud Run", icon: gcp/cloud-run, description: "Parses incoming events", at: [0, 1]}
  - {id: topic, kind: queue, label: "Events", technology: "Pub/Sub", icon: gcp/pubsub, description: "Fans events out", at: [0, 2]}
  - {id: sql, kind: database, label: "Results", technology: "Cloud SQL", icon: gcp/cloud-sql, description: "Aggregated results", at: [1, 1]}
  - {id: files, kind: database, label: "Raw files", technology: "Cloud Storage", icon: gcp/cloud-storage, description: "Original payloads", at: [1, 2]}
nodes:
  - {id: project, label: "events-prod", technology: "Google Cloud project", contains: [lb, run, topic, sql, files], icon: gcp/project}
relations:
  - {from: lb, to: run, label: "Routes requests", technology: "HTTPS"}
  - {from: run, to: topic, label: "Publishes"}
  - {from: run, to: sql, label: "Writes results"}
  - {from: run, to: files, label: "Stores files"}
```

### Kubernetes

Use the `k8s` icon pack when documenting cluster resources such as ingresses,
services, deployments, config maps, and persistent volumes inside a namespace.

```yaml
type: deployment
title: "Fictional shop in one namespace"
alt: "An ingress routes traffic to the web service and its pods; the pods read a config map and write to a persistent volume claim, inside one namespace."
style: cloud
elements:
  - {id: ing, kind: container, label: "Ingress", technology: "Ingress", icon: k8s/ingress, description: "Public entry for the shop", at: [0, 0]}
  - {id: svc, kind: container, label: "web", technology: "Service", icon: k8s/service, description: "Stable address for the pods", at: [0, 1]}
  - {id: deploy, kind: container, label: "web", technology: "Deployment, 3 pods", icon: k8s/deployment, description: "Serves the shop", at: [0, 2]}
  - {id: cfg, kind: container, label: "web-config", technology: "ConfigMap", icon: k8s/config-map, description: "Feature flags and URLs", at: [1, 1]}
  - {id: pvc, kind: database, label: "uploads", technology: "PersistentVolumeClaim", icon: k8s/persistent-volume-claim, description: "Customer uploads", at: [1, 2]}
nodes:
  - {id: ns, label: "shop", technology: "Namespace", contains: [ing, svc, deploy, cfg, pvc], icon: k8s/namespace}
relations:
  - {from: ing, to: svc, label: "Routes traffic", technology: "HTTP"}
  - {from: svc, to: deploy, label: "Balances across pods", technology: "HTTP"}
  - {from: deploy, to: cfg, label: "Reads settings", technology: "Volume mount"}
  - {from: deploy, to: pvc, label: "Writes files", technology: "Volume mount"}
```
