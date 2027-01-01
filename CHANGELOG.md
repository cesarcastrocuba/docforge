# Changelog

Notable changes to DocForge, from 0.13.0 on. The notes of every release, earlier ones included, are
on its [GitHub release](https://github.com/cesarcastrocuba/docforge/releases).

## [Unreleased]

## [0.17.0] - 2027-01-01

### Changed

- DiagramForge 0.14.0 (after 0.13.0): relation labels sit beside their arrow without a white panel wherever there is room, and a frame's name with no line under it loses its panel (`DG-DEC-017`). Every document diagram with relation labels draws differently when rebuilt; the diagram golden and the pack baseline are regenerated. 0.13.0 adds the `book` look for book figures and cards; documents keep their colours.

### Added

- Origin seal for case sites (`DOC-DEC-004`): `reusable-cases-release.yml` signs a GitHub
  build-provenance attestation for every download before attaching it to the release; a reader
  checks a file with `gh attestation verify FILE --repo OWNER/REPO`. **Callers must grant
  `attestations: write`** beside `id-token: write` in their release job; `docforge lock pin` adds
  the line, and `docforge init-repo` writes it.

## [0.16.0] - 2026-12-30

### Changed

- DiagramForge 0.12.1: 45 diagram types in six packs (0.12.0, with the units key beside the chart from 0.12.1). Documents gain the new types (bar charts,
  durations, responsibility matrices, fishbones, decision trees, pipelines, use cases, event flows,
  IAM access maps, network maps, account hierarchies, lineage, star schemas and six infographic
  types). Three types draw differently when a document is rebuilt: `pyramid` (a real triangle),
  `units` (stacked columns, same YAML) and the decision branches of `swimlane`.
- A document of the `architecture` pack draws the `architecture`, `infrastructure` and `data`
  diagram packs (`PLAT-DEC-014`): `deployment` and `er-diagram` moved to the last two, so the
  pack pages and `docforge site coverage` keep counting them for architecture case sites. A pack
  names them in `family.diagram_packs` of its `pack.yaml`.
- `docforge site coverage` now expects the new diagram types too: a case site that does not draw
  one lists it under `pending` in its `coverage.yaml`, as with `mindmap` in 0.10.0.

## [0.15.2] - 2026-12-29

### Fixed

- A case site that CoreForge's registry does not list yet keeps its own address. Its
  `cases-index.json`, home page and repository link used to take the first site of its package
  (the solutions architecture cases), so books linked their worked examples to pages that do not
  exist. The site now uses the `site_url` of its `catalog-entry.json`.

## [0.15.1] - 2026-12-28

### Changed

- Documents build faster: DocForge parses each profile and pack manifest once, not several times in
  every build. An edited file is still read as it is now.

## [0.15.0] - 2026-12-26

### Added

- `docforge.workbook`: Excel workbooks with live formulas for programs. Sheets are described row by
  row (texts, numbers, formulas with their result, links between sheets, names for cells, looks and
  highlights) and `workbook_bytes` gives the same `.xlsx` for the same input. A text is never read
  as a formula. The `xlsx` extra now installs XlsxWriter too (`DOC-DEC-003`).
- `table_layout: template` in a profile keeps the tables of its documents as the template and Word
  set them, without the fitted columns, landscape tables and page breaks of 0.14.0. The default,
  `fitted`, changes nothing.

## [0.14.0] - 2026-12-26

### Changed

- Tables in PDF and Word get column widths that follow their text; before, Word made all columns
  equal and the PDF gave a rating as much room as a paragraph. A table with eight or more columns
  that is too wide for the page, such as the threat table, goes on a landscape page. **The pages of
  every document with such tables change.**
- Long tables may continue on the next page instead of leaving the rest of a page empty; a row is
  never split and the caption stays with the table. Short tables are not split.
- A long name in code inside a table, such as `ordering.attempts.review_threshold`, continues on
  the next line after one of its parts in PDF, and gets a wider column in Word.
- The table of contents and the lists of figures and tables share a page when they fit.
- The threat table names each element as the data-flow diagram does, not by its internal id.

### Fixed

- `@fig-`, `@tbl-` and `@sec-` references are resolved in the HTML and plain-text outputs, and
  their figures and tables are numbered.
- `list_of_figures: false` and `list_of_tables: false` in a draft are respected.
- The lists of figures and tables in Word show the right page numbers.

## [0.13.0] - 2026-12-24

### Added

- Pack `ai` with two document types. `ai-impact-assessment` follows clause 6 of ISO/IEC 42005:2025
  and shows where the document answers each point of AI Act Article 27(1); it generates the tables
  of affected parties, benefits and harms, and measures, and checks that every serious harm has a
  measure that does not depend on attention alone. `agent-mandate` states in two or three pages what
  an AI agent may do, its limits per case, customer and period, who can stop it and until when; it
  checks that limits are enforced outside the model.

### Changed

- CoreForge pinned at v0.25.1 (package and workflows). The code checks ignore CVE-2026-137940
  (Pillow 13.0.0 ImageMath divide or modulo by -1; no fixed release; DocForge does not use ImageMath),
  as DiagramForge does.
- DesignForge pinned at v0.16.2 (owner review, 2026-12-22): the feature cards on a home take the full
  width and a code block without a language reads in the dark scheme.
- DesignForge pinned at v0.16.1 (owner review, 2026-12-21): up to 991.98 px wide the site shows
  the phone bar and the left drawer, not Quarto's drop-down menu and its second breadcrumb bar.
- The site is built on the common template of the forge sites (`DOC-DEC-002`, Forge Platform site
  alignment plan, phase F2): `_quarto.yml` comes from CoreForge's `coreforge.quartosite` (the top
  bar and the sidebar from the same sections), the Project pages from `coreforge.projectsite`, and
  the look, the phone drawer, the Library card, the page tools and the code cards from
  DesignForge's `designforge.quartosite` (`quartosite.css`). DocForge keeps only its own parts
  (packs, types, samples, the case sites' look) in `docforge.css`. No visible change: the
  configuration is the same except for the new stylesheet. Page classes are now `site-pagemeta`,
  `site-pagetools` and `site-drawer-*` (were `df-*`). CoreForge pinned at v0.24.0, DesignForge at
  v0.16.0.
- Phone drawer (owner review, 2026-12-21): it scrolls to its last link (it stopped at Guides), and
  a menu's headings are sub-groups under the menu's name, written once (Get started, then First
  steps, How it works, Help; Project, then Status, Changes, Contribute, Policies).
- Site naming (owner review, 2026-12-21): the core's page is "From draft to document"; Examples
  holds one word per thing, Overview, Samples (a new page with every sample by pack, the core's
  under "Core samples") and Worked cases, in the menu and in the sidebar.
- Second site review (owner review, 2026-12-20): the phone drawer follows the bar's order (the
  home) or opens on the sidebar's sections, with Source and the Forges under them and no link
  twice; Get started's group is "How it works" and the page on samples and worked cases opens
  the Examples section; Examples is a menu (Worked cases, Samples and worked cases); Get started
  has groups (First steps, How it works, Help) in both menus and in the phone drawer; packs and
  example sites use the platform Library's card (`site-shelf`, `site-book`).
- Site review fixes (owner review, 2026-12-20): the phone drawer of the home lists every menu
  and the Forges; the collapsed bar keeps the theme switch beside search; Get started is the same
  in the sidebar and the top bar, with a Concepts group; All document types moves from Reference
  to Packs; Project has four groups (Status, Changes, Contribute, Policies) in both menus; the
  guides index follows the sidebar's groups; pack cards are compact (cover, chips, title, one
  line, links) and a phase's type cards drop the standards list; a type page's actions are
  buttons with icons; a link in a table no longer breaks inside a word.
- DesignForge pinned at v0.15.0: the phone menu opens from the left, the Forges menu follows the
  family order and pages with a hero no longer scroll sideways.

### Added

- The site's Project pages are generated from data at every build (`DOC-DEC-001`): Roadmap,
  Releases, Status, Changelog, Decisions, Security and Licences, on the site instead of GitHub,
  and Reference > Dependencies and versions (pinned forges, packages, licences, the repositories
  that use DocForge). `python -m docforge.docsite fetch-project` gathers the network facts; the
  site rebuilds every six hours.
- This changelog, `STATUS.md` and the decision register (`docs/decisions.md`).
- Get started has its own pages: What is DocForge, Install, Quickstart (a first ADR from draft to
  release, and the first command of all seven packs), FAQ and Troubleshooting (what
  `unresolved_placeholders`, `stale_artifact` and the other common messages mean), with a menu in
  the top bar.

### Changed

- Every docs page opens with a metadata line (last updated, from the source's last commit; reading
  time; Copy page; View as Markdown) and ends with Edit this page, View source and Report an
  issue. Reactions and comments (giscus) turn on by themselves once the repository has
  Discussions and the giscus app answers (`fetch-project` checks at each build).
- Packs, document types and samples show three by three on wide screens (two on tablets, one on
  phones); the pack cards stand their cover above their details. A type page opens with its
  actions (Start a draft, See the sample, Copy its Markdown) under its chips and ends with the
  related types of its phase.
- The site's menu follows the common template of the forge sites: Get started, Packs, Guides,
  Examples, Reference, Project, with an icon on every item; guides are grouped (Writing,
  Publishing, Automation, Extending) and every sample has its page under Examples.
