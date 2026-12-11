# Architecture

How DocForge is put together, as the code in `src/docforge/` implements it: the
layers, how a draft becomes a release, where packages plug in and what runs in
CI. This page is for people who change DocForge; to use it, start with
[Getting started](getting-started.md).

## System context

DocForge is a local command-line tool and Python library. It reads drafts and
data files from a project folder, writes documents and releases back into it,
and calls a few optional system tools when they are installed. Building a
document needs no network; only `icons sync` downloads anything.

```mermaid
flowchart LR
    author([Author or coding agent])
    subgraph project[Project folder]
        drafts["workspace/TYPE/SLUG/draft.md<br/>data files, images, sources"]
        published["published/TYPE/SLUG/vN/"]
    end
    docforge[DocForge<br/>CLI, Python API, MCP server]
    tools[Optional system tools<br/>LibreOffice, Poppler, Tesseract,<br/>fontconfig, Hunspell]
    icons[(Vendor icon packs<br/>downloaded on request)]
    author -->|docforge ... / api / MCP| docforge
    docforge -->|reads| drafts
    docforge -->|writes DOCX, PDF, PPTX, HTML, MD| drafts
    docforge -->|publish| published
    docforge -.->|subprocess, when present| tools
    docforge -.->|icons sync| icons
```

`doctor` (`src/docforge/doctor.py`) reports which of the optional tools are
present; the code finds them with `shutil.which` (`soffice`, `pdftoppm`,
`pdftotext`, `pdftocairo`, `pdftohtml`, `pdfinfo`, `tesseract`, `fc-list`,
`fc-match`) and degrades when one is missing.

## Layers

The code is layered so that the core never names a package, and every entry
point goes through the same silent API.

```mermaid
flowchart TB
    cli[cli/<br/>Typer commands] --> api
    mcp[mcp/<br/>MCP server and tools] --> api
    api["api.py<br/>silent operations returning Result"]
    api --> parse["renderers/base.py<br/>parse_draft_markdown, returns DocumentIR"]
    api --> render["renderers/<br/>RendererRegistry: docx, pdf, pptx, html, md, qmd, txt"]
    api --> check["validate/, longdoc/, sources.py, data.py<br/>checks"]
    api --> release["publish/, provenance.py, delivery.py<br/>releases and clean copies"]
    parse --> profiles[profiles/<br/>document-type profiles]
    parse --> packs[packs/<br/>pack registry and built-in packs]
    render --> diagrams[diagrams/<br/>model, layout, drawing]
    render --> design[design/<br/>tokens, fonts, Office themes]
```

| Layer | Modules | Responsibility |
| --- | --- | --- |
| Entry points | `cli/`, `mcp/`, `api.py` | The `docforge` command (`docforge.cli:app`), the MCP server and the Python API. Commands are thin: they call an `api` operation and print its `Result`, or its JSON with `--json`. |
| Draft model | `models/document.py`, `renderers/base.py`, `profiles/`, `packs/` | A draft is parsed into a `DocumentIR`: validated frontmatter, normalized Markdown and the resolved profile. |
| Content expansion | `data.py`, `callouts.py`, `longdoc/`, `sources.py`, pack preprocessors | Data-bound tables and charts, callouts, captions and cross-references, citations, and the generated sections a pack adds. |
| Renderers | `renderers/` | One renderer per format, registered by name; installed plugins can add more. |
| Diagrams | `diagrams/` | Diagram YAML is parsed, laid out once into a `Scene`, then drawn as SVG, DrawingML (Word), PowerPoint shapes or exported formats. |
| Checks | `validate/`, `longdoc/validator.py`, `diagrams/validate.py`, pack `checks.py` | `validate` blocks on errors; `lint` only warns. |
| Releases | `publish/manager.py`, `provenance.py`, `build_state.py`, `delivery.py`, `initiative/` | Immutable versions, manifests, freshness of built files, clean copies, and initiatives that version several documents together. |
| Sites | `site/`, `docsite/`, `catalog/`, `design/` | Example repositories and their sites, the DocForge site, the catalog of example repositories, and the shared web look. |

## From draft to release

```mermaid
sequenceDiagram
    actor A as Author
    participant C as CLI / API
    participant P as parse_draft_markdown
    participant R as RendererRegistry
    participant V as DocumentValidator
    participant M as ReleaseManager
    A->>C: docforge build workspace/sad/checkout/
    C->>P: draft.md
    P->>P: frontmatter, profile of doc_type,<br/>required fields, pack frontmatter model
    P-->>C: DocumentIR
    C->>R: render_all(formats)
    R-->>C: RenderResult per format
    C->>C: record_build writes .build.json
    A->>C: docforge validate ...
    C->>V: validate_package(draft, outputs)
    V-->>C: ValidationReport (errors block)
    A->>C: docforge publish ...
    C->>M: publish_release(draft)
    M-->>C: published/sad/checkout/vN/ with manifest.json
```

1. **Parse.** `parse_draft_markdown` reads the YAML frontmatter, defaults
   `doc_type` to `generic`, loads the profile with `get_profile`, checks the
   required fields and validates the frontmatter against the model the pack
   declares (`packs.frontmatter_model`). Data references are expanded unless the
   caller asks not to.
2. **Build.** `api.build` picks the formats (the profile's `default_formats`
   unless given), asks `RendererRegistry` for each renderer and calls
   `render_all`. A DOCX reports the page count of the PDF built in the same run.
   `record_build` (`build_state.py`) writes `.build.json` with the SHA-256 of
   every input, so later commands can report a `stale_artifact`.
3. **Check.** `api.validate` runs `DocumentValidator.validate_package`:
   Markdown syntax, data expansion, unresolved placeholders (`[TODO]`, `TBD`,
   `{{...}}`), diagrams, freshness, sources, the built files, and the optional
   gates the profile turns on (`ats`, `evidence`, `language`, `proposal`,
   `deck`), plus the checks of the pack.
4. **Release.** `ReleaseManager.publish_release` refuses a release identical to
   the latest one unless forced, copies the draft and every input it reads into
   `published/<type>/<slug>/v<N>/`, and `provenance.py` writes `manifest.json`
   (an initiative release also gets `SHA256SUMS`). `verify` rebuilds a release in a temporary folder and
   compares it.

## Extension points

| Extension | Where it is declared | Discovered by |
| --- | --- | --- |
| Package (document types, profiles, templates, scaffolds, commands, checks, hooks) | `pack.yaml` in a project's `packs/<name>/`, an installed `docforge.packs` entry point, or `src/docforge/packs/<name>/` | `packs.load_packs`; a project pack wins over an entry point, which wins over a built-in pack |
| Profile override | `profiles/<type>.yaml` in the project | `profiles.get_profile` |
| Renderer | `docforge.renderers` entry point | `RendererRegistry` (`renderers/registry.py`) |
| Brand | project brand tokens (`docforge brand`) | `design/` |

`plugins.py` loads renderers only from installed entry points. A project
pack's own modules (`hooks.py`, `checks.py` and the like) are loaded from its
folder by `packs._load_module`. See
[Write your own package](packs/authoring.md), [Pack API](packs/pack-api.md) and
[Plugins](packs/plugins.md).

## Diagrams

The diagram package is the largest part of the code (about 40% of the lines).
A fenced `diagram` block is parsed by `diagrams/model.py` into a typed model,
laid out by `layout.py` and `autolayout.py` (with `routing.py` for orthogonal
lines and `placement.py` for suggested positions) into a `Scene` of boxes,
lines and decorations, and drawn by `svg.py`, `docx.py` and `pptx.py`. Types
beyond C4 (deployment, sequence, swimlane, data flow, capability maps, context
maps, layered views, value streams, class, ER, state machines, module
dependencies, units) live in their own modules; `extended5.py` dispatches them
without touching the C4 path. Imports from Mermaid, D2, PlantUML, draw.io, SVG
and raster images, and exports to draw.io, Mermaid and PlantUML, sit beside the
model. See [Diagrams](diagrams/index.md).

The package is being prepared to become a standalone product (owner decision of
2026-12-11: an internal boundary first, then its own repository). Two rules hold
meanwhile, checked by `tests/test_diagrams_boundary.py`:

- **One door in.** No module of `diagrams/` imports from the rest of DocForge
  except `diagrams/host.py`, which may reach only `docforge.design` (the active,
  built-in and platform tokens) and `renderers/package_meta.py` (reproducible PDF
  properties). Whatever a caller must give a standalone diagram package is that
  file's list. `diagrams/compare.py` receives the render command from
  `api.diagram` instead of importing the API.
- **A known surface out.** The rest of DocForge imports from the package only the
  names in the test's `PUBLIC_SURFACE`. A new name is added there in the same pull
  request; a name no longer used is removed.

## Delivery

```mermaid
flowchart LR
    pr[Pull request] --> ci[CI: tests + sensitive-data]
    ci --> main[(main)]
    main --> pages[Pages workflow:<br/>samples, docsite build/check,<br/>quarto render, site audit]
    pages --> site[GitHub Pages site]
    main --> rel[Release workflow<br/>dispatched by hand]
    rel --> tag[tag vX.Y.Z + GitHub release]
    tag --> lock[example repositories pin it<br/>in docforge.lock]
```

| Workflow | Trigger | What it does |
| --- | --- | --- |
| `ci.yml` | pull requests, pushes to `main` | Installs LibreOffice, Poppler, Tesseract, Hunspell and fonts, runs `uv sync --locked --extra dev`, `docforge doctor` and `pytest -q`; a second job runs `scripts/pii_scan.py` on the changed files. |
| `pages.yml` | pushes to `main`, by hand | Builds every sample, writes the site from `docs/`, the packs and the samples, renders it with Quarto, audits the HTML and deploys it. |
| `release.yml` | by hand | Checks that the version matches `pyproject.toml` at the chosen commit of `main`, creates tag `vX.Y.Z` and the GitHub release. |

Example repositories build with the exact DocForge their `docforge.lock` names
(`lock.py`), so a new DocForge release reaches them only through a reviewed
change to that file.

## Determinism

Builds are meant to rebuild byte for byte. The code honours
`SOURCE_DATE_EPOCH` for timestamps, ships its fonts and points fontconfig at
them (`FONTCONFIG_FILE`), keeps diagram SVG output byte-stable, and records
input and output hashes in `.build.json` and `manifest.json`. Other environment
variables it reads: `DOCFORGE_ICON_DIR`, then `XDG_CACHE_HOME`, for the icon
cache and `QUARTO_PROJECT_OUTPUT_DIR` (site builds).
