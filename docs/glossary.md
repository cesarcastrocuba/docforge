# Glossary

The words DocForge's code and documentation use, with the module or file
where each one lives. Terms from the standards the document types follow (arc42,
MADR, STRIDE and the others) are explained on each type's page instead.

| Term | Meaning | In the code |
| --- | --- | --- |
| Annex | A section after the main body, lettered A, B, C | `longdoc/` |
| Artifact | A file a command writes, such as a DOCX or `.build.json`; listed in a `Result` | `api.Result.artifacts` |
| Assumptions register | One list of assumptions shared by the documents of an initiative | `initiative/assumptions.py` |
| Brand | A project's design tokens that override the default look | `design/`, `docforge brand` |
| Build record | `.build.json` beside the outputs: which inputs, with which SHA-256, built which format | `build_state.py` |
| Callout | A boxed note written as a GitHub alert (`> [!NOTE]`); kinds note, tip, important, warning, caution and review | `callouts.py` |
| Catalog | The list of released example repositories shown on the site's Examples page | `catalog/`, `catalog/catalog.json` |
| Check | A rule a document must pass; errors block `validate`, warnings do not | `validate/`, pack `checks.py` |
| Clean copy | A copy of a built document for sending outside the project: no speaker notes, comments, writer template or tool provenance | `delivery.py`, `docforge share` |
| Core | Everything that does not depend on the kind of document | all of `src/docforge/` outside `packs/` |
| Cover fields | Type-specific rows on the Word cover of a document | `packs/architecture/cover.py` |
| Data file | A CSV, JSON, YAML or spreadsheet a draft names under `data:` for variables, tables and charts | `data.py` |
| Deck | A presentation draft (`doc_type: presentation`) built to PPTX | `deck.py`, `packs/presentation/` |
| Design tokens | The colours, type sizes, spacing and component styles every format reads | DiagramForge's `tokens/builtin.json` (the key palette) with the Handbook look from DesignForge; a project brand in `resources/brand/tokens.json` |
| Diagram block | A fenced `diagram` block of YAML inside a draft | `diagrams/model.py` |
| Diagram style | The look of a diagram: `classic`, `outline` or `cloud` | `diagrams/theme.py`, `diagrams/cloud.py` |
| Doc type | The `doc_type` frontmatter value that selects a profile, such as `adr` or `sad` | `models/document.py` |
| DocumentIR | The parsed draft: validated frontmatter, normalized Markdown and the profile | `models/document.py` |
| Draft | `draft.md` in `workspace/<type>/<slug>/`: Markdown with YAML frontmatter | `renderers/base.parse_draft_markdown` |
| Evidence check | The Career check that a CV or letter only states facts found in the profile | `validate/evidence.py` |
| Example repository | A repository of worked cases built with DocForge and published as a site | `site/`, `docforge init-repo` |
| Family | Where a package's types sit on the hub and in example repositories, such as `architecture` | `packs.FamilySpec` |
| Frontmatter | The YAML block at the top of a draft | `models/document.DocumentFrontmatter` |
| Icon pack | Vendor icons (AWS, Azure, Google Cloud, Kubernetes) downloaded with `icons sync` and never committed | `diagrams/icons/` |
| Ingest | Turning raw PDFs, Word files and notes into normalized Markdown with a SHA-256 manifest | `ingest/` |
| Initiative | A set of documents versioned and published together | `initiative/` |
| Lock | `docforge.lock`: the exact DocForge an example repository builds with | `lock.py` |
| Marker | An HTML comment such as `<!-- risk-register -->` that a pack replaces with generated content | `packs/architecture/tabular.py` |
| Package (pack) | The unit of domain knowledge: types, profiles, templates, scaffolds, checks, commands | `packs/` |
| Pack API | The version of the contract between the core and a package (`pack_api: 1`) | `packs/__init__.py`, [Pack API](packs/pack-api.md) |
| Phase | A step of a package's method on the site, such as the architecture lifecycle | `pack.yaml` `site.phases` |
| Placeholder | `[TODO]`, `[INSERT]`, `TBD`, `XXXX` or `{{...}}` left in a draft; blocks `validate` | `validate/checker.py` |
| Preprocessor | A pack function that rewrites a draft's Markdown after data binding | `packs/architecture/preprocess.py` |
| Problem | One error, warning or note in a `Result`, with a code, severity and file | `api.Problem` |
| Profile | The YAML definition of a type: required fields, sections, formats, styles and checks | `profiles/`, `packs/*/profiles/` |
| Provenance | The release manifest: tool version, commit, input and output hashes | `provenance.py` |
| Release | An immutable folder `published/<type>/<slug>/v<N>/` with the draft, its inputs, outputs and `manifest.json` | `publish/manager.py` |
| Renderer | The writer of one output format, registered by name | `renderers/` |
| Result | What every API operation returns: status, data, problems and artifacts | `api.Result` |
| Sample | One invented document per type and template, built for the site | `examples/`, `docsite/samples.py` |
| Scaffold | The Jinja draft `docforge new` writes for a type | `scaffold.py`, `packs/*/scaffolds/` |
| Scene | A laid-out diagram: boxes, lines and decorations in points, drawn by every format | `diagrams/layout.py` |
| Source registry | The list of sources a draft may cite, checked by `docforge sources` | `sources.py` |
| Stale artifact | A built file whose inputs changed since it was built | `build_state.py` |
| Variant | A second build of the same deck, such as `condensed` | `deck.py`, `renderers/deck_condensed.py` |
