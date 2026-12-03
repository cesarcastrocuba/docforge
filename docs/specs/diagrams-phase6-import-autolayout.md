# Diagrams, phase 6: automatic layout and import from Mermaid and D2

Builds on phase 1 (`docs/specs/diagrams.md`). No new runtime dependency: the layout
and both importers are written in Python inside `src/docforge/diagrams/`.

## A. Automatic layout (`diagrams/autolayout.py`)

### Authoring

- `at` becomes optional on elements.
- New optional top-level field `layout`: `grid` (default when every element has `at`)
  or `auto` (default when no element has `at`), plus `direction: TB | LR` (default
  `TB`, only used by `auto`).
- Mixing elements with and without `at` is an error `diagram_layout_mixed`, unless
  `layout: auto`, in which case any `at` given is an error too (keep it simple: auto
  means no `at` at all).

### Algorithm (deterministic layered layout)

1. **Ranks:** longest path from the sources over the relations, treating the graph as
   directed; break cycles by ignoring the relation that closes a cycle in YAML order
   (DFS in YAML order). Elements with no relations get rank 0.
2. **Boundaries:** keep the members of a boundary contiguous inside each rank (sort by
   boundary first, then by the order computed in step 3), and members of different
   boundaries apart, so frames do not intersect.
3. **Order inside ranks:** barycenter heuristic, 4 down/up sweeps, ties broken by YAML
   order. Fixed iteration count, no randomness.
4. **Cells:** rank -> row (TB) or column (LR); position inside rank -> the other axis.
   Then insert empty cells where a relation would pass through an element of an
   intermediate rank: if a straight segment between two elements would cross a third,
   shift the later elements of that rank by one cell (repeat a bounded number of times).
5. The result is a list of `at` coordinates. The diagram then goes through the **same**
   grid layout and the **same** validation as a hand-placed one. If validation still
   finds `diagram_line_crosses_element` or `diagram_boundary_overlap`, report it with
   the hint "set `at` by hand for these elements".

### CLI

`docforge diagram <file> --print-layout` prints the YAML of each diagram with the
computed `at` filled in (and `layout` removed), so an author can freeze it and adjust
by hand. Output is stable (key order: type, title, elements, boundaries, relations).

## B. Import (`diagrams/importers.py`)

`docforge diagram import <file.mmd|file.mermaid|file.d2> [-o out.yaml] [--type TYPE]`

Writes the diagram YAML (with `layout: auto`, no `at`) to stdout or `-o`. It also
prints a fenced ```` ```diagram ```` block when `--fenced` is given, ready to paste in a
draft. Unsupported syntax fails with exit 1 and `line N: <what is not supported>`.
Never silently drop a statement.

### Mermaid

Two families:

1. **Mermaid C4** (`C4Context`, `C4Container`): `title`, `Person(id, "label",
   "descr")`, `Person_Ext`, `System`, `System_Ext`, `SystemDb`, `SystemQueue`,
   `Container(id, "label", "tech", "descr")`, `ContainerDb`, `ContainerQueue`,
   `Container_Ext`, `System_Boundary(id, "label") { ... }`, `Container_Boundary`,
   `Enterprise_Boundary`, `Boundary`, `Rel(from, to, "label", "tech")` and its variants
   `Rel_D`, `Rel_U`, `Rel_L`, `Rel_R`, `BiRel` (two relations). Map to our kinds and
   `external: true` for `_Ext`. `UpdateLayoutConfig`, `UpdateRelStyle`,
   `UpdateElementStyle` are ignored with a printed note (they are styling only).
2. **Flowchart** (`flowchart TD|LR`, `graph TD|LR`): nodes `id[Label]`,
   `id(Label)`, `id([Label])`, `id[(Label)]` (database), `id((Label))` (person),
   `id>Label]`; edges `a --> b`, `a --- b`, `a -->|label| b`, `a -- label --> b`,
   chains `a --> b --> c`; `subgraph id [Label] ... end` -> boundary. Direction maps to
   `direction`. Type is `c4-container` unless `--type` says otherwise; node kind
   `container` unless the shape says database or person.

### D2

Subset: `id: Label`, `id.shape: person|cylinder|queue|rectangle`, `id.tooltip` ignored
with a note, `a -> b: label`, `a <- b`, `a <-> b` (two relations), `a -- b` (relation
without arrow is still a relation), containers `platform: Label { api; db }` and
`platform.api` references -> boundary membership, `direction: right|down`. Comments
(`#`) and blank lines are ignored.

## Tests (`tests/test_diagrams_autolayout.py`, `tests/test_diagrams_import.py`)

- Auto layout: a chain A->B->C gets three rows (TB) or columns (LR); a fan-out keeps YAML
  order; a cycle terminates; boundary members are contiguous; output is identical on
  repeated runs; a case where a straight line would cross a middle element gets an
  empty cell inserted and passes validation.
- `layout`/`at` mixing rules.
- `--print-layout` output parses back and renders the same SVG as the auto version.
- Mermaid C4: a representative C4Container sample imports to the expected YAML (golden
  file under `tests/fixtures/diagrams/import/`), including boundaries, `_Ext` and
  `BiRel`.
- Mermaid flowchart and D2 samples import to golden YAML.
- Unsupported line reports its line number and exits 1.
- Imported YAML validates and builds to SVG.

## Docs

README "Diagrams" section: subsections "Automatic layout" and "Import from Mermaid or
D2". Update `docs/specs/diagrams.md` phase status.
