# Diagrams phases 16–18: test plan and use cases

This plan covers the specs `diagrams-phase16.md`, `diagrams-phase17.md` and
`diagrams-phase18.md`. Every fixture uses invented content: clinics, orchards, libraries,
depots. Nothing is copied from `workspace/`, `resources/` or `published/`.

## How each unit is verified

The same six gates apply to every unit, in this order:

1. **Unit tests.** Each requirement has a test that fails on `main` and passes on the branch.
   Only that unit's test files run while iterating, one pytest at a time.
2. **Byte-identity proof.** A script renders, on `main` and on the branch, every diagram that
   does not use the new fields, and compares the hashes:
   - every fixture under `tests/fixtures/diagrams/` (phases 4–15 included);
   - every diagram block in `docs/`, `README.md` and the pack scaffolds;
   - the 1 000-case generated fuzz.

   For each one it compares the SVG, the PPTX slide XML, the DOCX body and the
   `check_diagram` output. The expected result is 0 differences.
3. **Visual review.** PNG previews of every new fixture, as an SVG and on a content slide
   (864 × 356.4 pt), checked by eye.
4. **Independent code review.** A separate review subagent reads the diff against the spec,
   and every finding is answered or fixed.
5. **Real deck.** The private Azure → GCP deck is built with the branch. It may only improve
   or stay the same. It is never copied into the repository.
6. **Full suite**, once per phase, on the integrated branch, with nothing else heavy running.

Each phase then gets one PR, which I merge once CI is green.

---

## Phase 16: the tool places and fits

### Use cases

| # | Situation | What the author writes | What the tool does |
|---|---|---|---|
| U1 | First draft of a deployment, no idea of the grid yet | Elements, frames and relations, `layout: grid`, no `at:` | Places everything with the flow convention |
| U2 | One element is in the wrong place | `at:` on that element only | Keeps it, places the rest around it |
| U3 | The author disagrees with an inferred role | `role: support` on one element | Moves it under its anchor |
| U4 | Freeze the suggestion to edit by hand | `docforge diagram draft.md --suggest` | Prints the blocks with `at:` added, comments kept |
| U5 | Freeze it in place | `--suggest --write` | Rewrites the draft, and the render is unchanged |
| U6 | Dense figure with many crossings | Nothing extra | Reorders the placed elements to cut crossings |
| U7 | Slide letters too small | `min_text: 6` | Compact spacing, best key, port pills, common technology in the key, and a report of each step |
| U8 | Every line is HTTPS 443 except two | `pills: auto` | One key entry "Unlabelled lines: HTTPS 443", pills only on the two others |
| U9 | Pills that show only ports | `pills: port`, `port_key: true` | "443", "9092" on lines, and a port key |
| U10 | Lines to externals too short for a pill | `length: long` on those relations | Longer gap and the pill fits, with no `row_gaps` |

### Fixtures (`tests/fixtures/diagrams/phase16/`)

- `r1-clinic-unplaced.yaml`:
  - a "Clinic staff" person;
  - a "Clinic LAN" frame holding "Front desk app";
  - a "Health cloud" frame holding "Booking API", "Patient store" and "Reminder worker";
  - externals "SMS gateway" and "Insurer API";
  - no `at:`.
- `r1-clinic-pinned.yaml`: the same, with "Insurer API" pinned at the top right.
- `r1-roles.yaml`: an orchard pipeline, where `role: support` moves a sensor hub under its
  gateway.
- `r1-tb.yaml`: the clinic in `direction: TB`, with inputs on top.
- `r1-c4.yaml`: a `c4-container` with boundaries and no `at:` (the same placement for C4).
- `r2-dense-depot.yaml`: 14 elements and 18 relations, a hub and two frames, no `at:`.
- `r3-min-text.yaml`: a dense depot view on a content slide that falls under 6 pt.
- `r5-pills-auto.yaml`: 8 relations, 6 on "HTTPS 443", one "Kafka 9092", one "SSH 22".
- `r5-port-key.yaml`: the same, with `pills: port` and `port_key: true`.
- `r6-long-lines.yaml`: two frames and a row of three externals reached with `length: long`.

### Tests

**16a, placement**
- An unplaced clinic puts:
  - the staff at column 0, row 0;
  - the LAN to the left of the cloud;
  - the store and the worker in the API's column, below it;
  - both externals in one row below the cloud's bottom row.
- Every frame is a rectangle that holds only its members (no overlap), checked with the
  existing structural checks.
- A pinned element keeps its `at:` exactly, and no other element takes its cell.
- `role:` overrides the inference. An unknown role is a schema error naming the line.
- TB transposes LR: every `(row, column)` becomes `(column, row)`.
- A C4 diagram with boundaries is placed with the same rules.
- `--suggest` output parses back. Rendering it gives the same SVG as the unplaced source.
  Comments and key order are kept, and only `at:` lines are added.
- `--write` rewrites the draft. A second `--write` changes nothing (idempotent).
- Existing behaviour changes only where it was an error. `layout: grid` with missing `at:` is
  placed instead of rejected. A mixed diagram without `layout:` is still
  `diagram_layout_mixed`.
- The dense depot has at most half the crossing pairs of document order, and no line has more
  than 3 bends.
- Time: placement plus routing under 10 s per fixture, and `--suggest` on the dense fixture
  under 20 s.

**16b, text economy**
- `min_text: 6` takes the steps in order and reports `diagram_auto_adjusted` with the steps
  taken. When it falls short, `diagram_text_below_minimum` gives the reached size.
- An explicit `spacing:`, `key:` or `pill:` is never overridden (parametrized test).
- `key: auto` picks the position with the largest smallest text, with the tie-break. Without
  a region, it means `bottom`.
- `pill: port`: "HTTPS 443" becomes "443", and "gRPC" stays "gRPC".
- `pills: auto` hides the common pills when they reach the 60 % threshold. At 50 % it hides
  none. A `pill: "text"` is kept.
- `port_key` lists each port once, in order of first use.
- The pills and key entries are the same in SVG, PPTX and DOCX (the geometry is compared).

**16c, line length**
- A pill that did not fit gets its gap widened and is not reported. A capped gap still
  reports `diagram_label_overlap`.
- `length: long` gives a longest segment of 56 pt or more, and `short` adds nothing.
- With no new field set, the phase 15 fixtures are unchanged.

---

## Phase 17: one infrastructure model, several views

### Use cases

| # | Situation | What the author writes | What the tool does |
|---|---|---|---|
| U11 | Describe the estate once | One `infra-model` block | Validates it, draws nothing |
| U12 | Executive slide | `view: {level: 1}` | Clouds and sites, one line per pair, ports merged |
| U13 | Network slide | `view: {level: 2}` | Networks, subnets, firewalls, gateways |
| U14 | Deep-dive on a cluster | `view: {level: 3, include: [cluster]}` | Workloads, endpoints, ports |
| U15 | "Who talks to the queue?" | `view: {focus: queue, depth: 1}` | The queue, its neighbours and their zones |
| U16 | Migration deck: today, target, transition | `as_of: today`, the default, `transition: true` | Three consistent views from one model |
| U17 | A forgotten dependency | A retired site still linked to a new service | Warning `infra_retired_in_use` |

### Fixture: the "Riverside clinics" model (`tests/fixtures/diagrams/phase17/`)

- Two sites, "North clinic" and "South clinic", each with a LAN and staff.
- One cloud, "Health cloud", with a hub network (a firewall and a VPN gateway), a spoke
  network, and a cluster with three workloads.
- A managed store, an event queue, and two external systems ("Insurer API", "SMS gateway").
- 14 relations with ports.
- States: the hub moves to a new cloud, "Care cloud"; the queue is replaced by a new managed
  stream; the South clinic is retired.

### Tests

- The model parses. A cycle in `contains`, or an unknown reference, is an error with its line.
- The level inferred from each kind matches the table, and `level:` overrides it.
- Level 1, 2 and 3 views hold exactly the expected ids (set equality).
- Aggregation:
  - one line per visible pair and direction;
  - technologies joined, unique, in order ("443, 9092");
  - a pair with relations both ways becomes `bidirectional`;
  - "(+N)" on merged labels;
  - an internal line is dropped;
  - `infra_steps_merged` when steps are lost.
- Focus at depth 1 and depth 2 holds the expected ids.
- Transition:
  - `new` gets a positive tone and a badge;
  - `retired` is muted and dashed;
  - `moved` draws a migration line with its key entry.
- The today and target views hide the right items. Each error and warning has a fixture:
  - bad `moves_to`;
  - `infra_retired_in_use`;
  - `infra_move_target_missing`;
  - `infra_element_unshown`.
- **Equivalence:** each view gives the same SVG as a hand-written `deployment` block
  with the same content.
- A model in a separate `.yaml` file, referenced as `path#id`, works from a draft.

---

## Phase 18: lines like by hand, measured quality, stable views

### Use cases

| # | Situation | What the author writes | What the tool does |
|---|---|---|---|
| U18 | A gateway fanning out to five services | `bundles: auto` | One trunk, a junction dot, five branches |
| U19 | Request and reply between two boxes | `merge_reverse: true` | One line with two arrowheads, "443 / 8443" |
| U20 | "Use the room well" without presets | `spacing: auto` | Gaps sized from pills, nesting and `length:` |
| U21 | Compare two versions of a deck | `docforge diagram draft.md --report --json --baseline old.json` | Numeric deltas: text size, crossings, bends |
| U22 | Today and transition slides one after the other | Two views of one model | The same elements in the same order and on the same side |
| U23 | A renamed element in one view | `compare_with:` or two views | Warning `infra_view_inconsistent` |

### Tests

- Bundles: the trunk is shared up to the junction, and each branch has its own arrowhead and
  pill. There is no bundle when it would cross a box, and `bundle: false` opts a line out.
  The output is the same in SVG, PPTX and DOCX.
- `merge_reverse`: two relations become one line with two heads, and their pills are joined.
  Lines of different kinds are not merged.
- `spacing: auto` on the phase 15 transition fixture prints at the same or a larger text size
  than `compact`, and every pill fits.
- `--report` reports the same numbers as the internal metrics on three fixtures, and `--json`
  validates against `docs/schemas/diagram-report.json`. `--baseline` shows the deltas, and the
  report changes no output.
- Stable views: the elements present in both views keep their relative order. The result
  does not depend on the order of the views in the document.
- The renamed-element and reversed-relation fixtures each warn.

---

## What I will report at the end of each phase

- The test list with pass and fail, and the new test count.
- The byte-identity result (number of hashes compared, number of differences).
- Before and after sizes of the phase 13–15 fixtures and of the real deck slides.
- The routing and placement timings.
- The PNG previews, and the PR link.
