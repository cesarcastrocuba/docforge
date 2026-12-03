# Diagrams phase 17: one infrastructure model, several views (C4 for infrastructure)

Branch `diagrams-17`, from `main` after phase 16. Status: **proposed**.

## Why

A migration deck draws the same estate several times:

- the cloud landscape;
- the networks;
- one cluster in detail;
- today;
- the target;
- the transition.

Today each view is a separate diagram block. The author copies elements between them and
keeps them consistent by hand: the same names, the same ports, the same arrow directions.
C4 solves this for software with one model and several levels of zoom. This phase does the
same for infrastructure. All examples below use invented content.

Delivery is split into three units, each with its own review:

- **17a** is R1–R2 (model and views);
- **17b** is R3–R4 (aggregation and focus);
- **17c** is R5–R6 (transition).

## Requirements

### R1 Infrastructure model

- New block type `infra-model`, in a draft or in a separate `.yaml` file. Its parts:
  - `id`.
  - `zones`: a tree of `{id, label, kind, technology?, icon?, contains: [...]}`. `kind` is
    one of `cloud | site | region | network | subnet | cluster | zone`.
  - `elements`: the existing `Element` fields, plus `kind` values `gateway | firewall |
    load-balancer | endpoint | workload | store | queue | person | system`.
  - `relations`: the existing `Relation` fields; `technology` holds the protocol and port.
- Each zone and element has a detail level, inferred from its kind and overridable with
  `level:`:
  - level 1 is cloud, site and person, plus systems outside every zone;
  - level 2 is region, network, subnet, gateway, firewall and load balancer;
  - level 3 is cluster, zone, workload, endpoint, store and queue.
- The model is validated on its own: unknown references and cycles in `contains` are errors.
  The model draws nothing by itself.

### R2 Views

- A `deployment` block may take `model: <id or path#id>` and `view:` instead of its own
  elements. The view fields are:
  - `level: 1 | 2 | 3`;
  - `include: [ids]` and `exclude: [ids]`;
  - `focus: id` and `depth: 1 | 2` (R4);
  - the usual diagram fields (`style`, `relation_labels`, `key`, `min_text`, ...).
- The view keeps every zone and element at or above its level, inside `include` and outside
  `exclude`, and it draws them. Placement comes from phase 16 R1. `at:` overrides may be given
  per id in `view.at: {id: [r, c]}`.
- An unknown id in a view is a `DiagramError` naming the block line. An element the model has
  but no view in the document shows is an info `infra_element_unshown`.
- Repro, the model "Riverside clinics":
  - two sites, each with a LAN and staff;
  - one cloud with a hub network, a spoke network and a cluster holding three workloads;
  - a store, a queue and two external systems;
  - 14 relations with ports.

  Three views at levels 1, 2 and 3 render from it with no element written twice.

### R3 Aggregation

- When a zone is shown but its children are below the view's level, the zone is drawn as one
  box with its own icon and label.
- Relations between hidden elements are merged by their visible endpoints:
  - one line per visible pair and direction;
  - the technologies joined, unique, in order of first appearance ("443, 9092"). At most
    two are named; the rest are counted ("HTTPS 443, AMQP 5671 +1") so the line keeps one
    label line;
  - a pair with relations both ways keeps one single-headed line per direction. An earlier
    draft merged it into one `bidirectional` line; the Azure Well-Architected diagram
    guidance asks to avoid double-headed arrows.
- A relation whose two ends fold into the same box is dropped.
- The merged line's label is the first label, plus "(+N)" when N other relations were
  merged. The step badges of merged relations are dropped, and info `infra_steps_merged` says
  so.

### R4 Focus view

- `focus: id` keeps that element and everything within `depth` relations of it (default 1),
  plus the zones that hold them. Everything else is hidden, and nothing is aggregated.
- Repro: focus on the queue at depth 1. It shows the queue, its producers and consumers, and
  their zones.

### R5 States and transition view

- Model zones and elements may set:
  - `state: kept | moved | new | retired`, default `kept`;
  - `moves_to: <id>`, on a moved or retired item.
- A view with `transition: true` shows every state:
  - `new` with a positive tone and a "new" badge;
  - `retired` in muted tone with a dashed outline;
  - `moved` with a dotted line to its `moves_to` target, a "migration" line kind added to
    the key.
- As implemented, the transition view marks the states this way, in every style and format
  without new emitter code:
  - the label of a changed item is prefixed with "New ·", "Retired ·" or "Moving ·";
  - a retired element is drawn with the dashed outline of an `external` element;
  - each `moves_to` adds a `migration` line kind (accent tone, dotted, "Migration" in the
    key) from the item to its target.
- In a deck, keep the model in its own `.yaml` file next to the draft. Each slide's view
  then names it, and no slide has to carry the model block.
- Views without `transition` show the target state: retired items hidden, moved items at
  their target. `as_of: today` shows the current state instead: new items hidden, moved items
  at their source.
- So "today", "target" and "transition" are three views of one model.
- Repro: the clinic model, with the hub network moving from one cloud to another, the queue
  replaced by a new managed service, and one site retired. Three views, consistent by
  construction.

### R6 Checks

- `moves_to` pointing to an unknown id, or to an item that is not `new` or `kept`, is a
  `DiagramError`.
- A `retired` item that still has relations to `new` items gets a warning
  `infra_retired_in_use`.
- A `moved` item without `moves_to` gets a warning `infra_move_target_missing`.

## Constraints

- Blocks without `model:` render byte-identically to `main` (same proof as phase 15).
- A view renders exactly like the equivalent hand-written `deployment` block. Test: each repro
  view against its hand-written equivalent, which gives the same SVG.
- Invented content only, in fixtures under `tests/fixtures/diagrams/phase17/`.
- The model block and the views appear in the docs (`docs/diagrams.md`) with one example per
  level.

## Acceptance

- R1–R2: the three level views of the repro render, and no element is written twice.
- R3: the level 1 view has one line per pair of sites and clouds, with the ports merged.
- R4: the focus view holds exactly the expected elements.
- R5: the today, target and transition views of the repro are correct, with the key entries.
- R6: each error and warning has a fixture.
- Previews reviewed by eye. Byte-identity shows 0 differences. The full suite passes.
