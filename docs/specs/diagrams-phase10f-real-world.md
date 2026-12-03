# Diagrams phase 10f: real-world deployment and cloud fixes

Part of [phase 10](diagrams-phase10-cloud-icons.md). Branch `diagrams-10f`, from `main` after
PR #74. Status: **implemented**.

## Why

A real migration case (an Azure network with nested subnets and private endpoints, a
Kafka process design with ten topics, and an Azure-to-Google transition) was redrawn with
DocForge in both C4 and `style: cloud`. The process design in cloud style matched the
original. The two deployment figures did not. The test bed reproduces every defect with
invented content:

| Fixture | What it exercises |
|---|---|
| `tests/fixtures/diagrams/phase10f/two-roots.md` | Three root nodes (two clouds and a vendor), one external system, steps 1–5 and unnumbered relations |
| `tests/fixtures/diagrams/phase10f/network.md` | Three roots, one of them nested four levels deep with 7 elements in one subnet, labels with ports |
| `tests/fixtures/diagrams/phase10f/process.md` | A dense 5 × 7 `c4-container` grid with two boundaries and 28 relations |

Each fixture holds the same model twice: `style: classic` first, `style: cloud` second.

## Measured defects (before)

1. **Root frames overlap in cloud style.** In `two-roots` the *Google Cloud* frame and the
   *Microsoft Azure* frame overlap by about 40 pt; in the case network the *Head office* frame
   overlaps the *Resource group* frame and hides the person's label. Nested headers in cloud
   style take more height than the grid spacing between root blocks allows. Nothing reports
   it: `--check` is silent about two frames that overlap without one containing the other.
2. **Deployment layouts ignore `orientation: landscape`.** `place_deployment` is always called
   with `DEPLOYMENT_ROW_WIDTH` (three portrait cells), from `autolayout.py:126`,
   `cloud.py:246`, `deployment.py:500` and `deployment.py:838`. Root nodes therefore stack
   vertically: `network` C4 is 845 × 1564 pt and must be scaled to 27 % (1.7 pt text);
   `two-roots` C4 is 836 × 997 pt. A landscape diagram should pack root blocks side by side
   up to the landscape text width.
3. **Step markers collide.** In the case network two markers sit on top of each other
   (2 and 4), a marker covers a relation label (4 over "Same consumer group" in
   `two-roots`), and step 7 ("Pulls images") is drawn detached from any visible line segment.
4. **Lines through icons and labels in cloud style.** Lines cross the icon of *Internal load
   balancer* and the label of *Tracking cluster*; an arrowhead lands on the *Container
   Registry* icon instead of its frame edge. The cloud checks miss these.
5. **The two styles judge crossings differently.** `process.md` in classic fails with four
   `diagram_line_crosses_element` errors and builds nothing; the cloud version of the same
   grid builds. `network.md` cloud fails with `diagram_label_overlap` while the case version
   with the same topology rendered with overlaps. Same model, same grid, different verdict.

## Requirements

### R1. Root frames never overlap (cloud and C4)

- Lay out root blocks with their real frame extents: header height per nesting depth, frame
  padding and the cloud header icon. Frames of siblings (at any level) keep at least
  `GAP_Y` / `GAP_X` between their borders.
- New check `diagram_frame_overlap` (error) in both styles: two frames intersect and neither
  contains the other. Wire it into `--check`, `validate` and the API like the other checks.

### R2. Landscape deployment layouts use the landscape width

- Thread the available width from the diagram's orientation (the same page widths
  `page.py` uses for the fit check) into `place_deployment` at every call site.
- `two-roots` in landscape: the Google and Azure roots side by side, broker and external
  system on a second row or alongside; no root stacked alone on its own row when it fits.
- `network` in landscape: fits the landscape page at ≥ 70 % scale (smallest text ≥ 8 pt), or
  the check says why not. Portrait behaviour is unchanged (existing tests are the guard).

### R3. Step markers stay clear

- A marker never overlaps another marker, a relation label, an element icon or label, or a
  frame header; it sits on a visible segment of its own line (not on a hidden or zero-length
  segment). If no clear spot exists on the line, move along the line, then try the other
  segments, then report `diagram_marker_collision` (warning) with the relation.
- Auto-numbered markers (labels moved to the key because they did not fit) follow the same
  rules.

### R4. Lines keep off icons and labels in cloud style

- Routing in cloud style treats each element's icon box plus its label block as an obstacle,
  like a C4 box. Arrowheads end on the icon frame edge.
- `diagram_line_crosses_element` applies to cloud elements using that same obstacle.

### R5. One verdict for one model

- The classic and cloud versions of the same model run the same crossing and overlap checks
  on their own geometry. Document in the check messages which style was measured.
- Prefer fixing the layout over relaxing a check: after R1–R4 all six fixture diagrams must
  build with no errors. A warning is acceptable only if it names a real, unfixable trade-off
  and is listed in the report.

## Acceptance

- The six fixture diagrams render to PNG with no overlapping frames, no marker collisions, no
  line through an icon or label, and no error from `--check`. Attach the PNGs in `REPORT.md`
  (before/after for each).
- `two-roots` and `network` in landscape are wider than tall.
- Tests (in `tests/test_diagrams_phase10f.py`): frame overlap check (positive and negative),
  landscape width reaches `place_deployment`, root blocks side by side, marker clearance
  against markers, labels, icons and headers, cloud obstacle routing, and the same verdict for
  both styles on the process grid. Each test fails before the fix.
- Existing diagram tests stay green: run `tests/test_diagram*.py` while iterating. Do **not**
  run the full suite; it is run once on the integrated branch by the reviewer.
- No vendor icon files committed; `generic` fallbacks are enough for the tests. The fixtures
  name Azure, GCP and k8s icon ids; without the packs they fall back with a warning.

## Report

`REPORT.md` in the worktree root: root causes found, files changed, before/after PNGs for the
six diagrams, tests added, anything left.
