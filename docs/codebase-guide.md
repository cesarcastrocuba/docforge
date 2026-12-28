# Codebase guide

A map of the repository for people who change DocForge: what each folder and
module holds, where to make a common change and which tests cover it. The
[Architecture](architecture.md) page explains how the parts work together.

## Repository layout

| Path | What it holds |
| --- | --- |
| `src/docforge/` | The package: about 200 Python modules |
| `tests/` | The pytest suite (152 test files) and `fixtures/` with invented data |
| `docs/` | This documentation; it is also the source of the DocForge site |
| `docs/specs/` | Internal design specs, one per phase or platform feature |
| `examples/` | One invented sample per type and template, built for the site |
| `catalog/catalog.json` | The catalog of example repositories shown on the site's Examples page |
| `scripts/` | Maintenance scripts: command reference, pack baseline, Office templates, social images, brand parity, PII scan |
| `resources/contact.example.yaml` | The shape of the contact details scaffolds read |
| `workspace/` | Where a user's drafts go; empty in the repository |
| `.github/workflows/` | `ci.yml`, `pages.yml`, `release.yml` |
| `.githooks/pre-commit` | Runs the PII scan on staged files when enabled |
| `.devcontainer/` | A development container that runs `uv sync --extra dev` |
| `.agents/skills/`, `.claude/skills/` | Skills for coding agents |
| `AGENTS.md`, `CLAUDE.md` | Instructions for coding agents |

## The package, by area

Line counts are rounded and show where the weight of the code is.

| Area | Lines | Main modules |
| --- | --- | --- |
| `packs/` | 16,300 | `__init__.py` (registry and discovery) and eight packs: `architecture` (30 types, one module each), `security` (8 types), `ai` (2 types), `learning` (6 types), `curriculum`, `presentation`, `proposal`, `generic` |
| `renderers/` | 10,200 | `base.py` (draft parsing, shared helpers), `docx_renderer.py`, `pdf_renderer.py`, `pptx_renderer.py`, `text_exports.py`, `txt_renderer.py`, `registry.py` |
| top-level modules | 8,800 | `api.py`, `data.py`, `deck.py`, `sources.py`, `provenance.py`, `delivery.py`, `scaffold.py`, `importing*.py`, `callouts.py`, `build_state.py`, `lock.py`, `doctor.py`, `configuration.py` (profiles and manifests, parsed once), `tables.py` (column widths), `workbook.py` (Excel) |
| `validate/` | 3,900 | `checker.py` (the gate), `deck.py`, `ats.py`, `evidence.py`, `lint.py`, `proposal.py`, `voice.py`, `language.py` |
| `cli/` | 2,300 | One module per group of commands; `__init__.py` registers them in a fixed order |
| `initiative/` | 2,100 | Initiatives: manifest, workflow, publish, versions |
| `design/` | 1,900 | Design tokens, Office themes and the web look; fonts and the Handbook theme come from DesignForge, contrast and `llms.txt` from CoreForge |
| `site/` | 1,800 | `init-repo` and `site build/check/coverage` for example repositories |
| `docsite/` | 1,400 | The DocForge site: `build.py`, `samples.py`, `links.py` |
| `longdoc/` | 1,200 | Captions, numbering, cross-references, document control |
| `ingest/` | 1,100 | Text extraction and the SHA-256 manifest of ingested sources |
| `mcp/` | 900 | MCP server, tools and resources |
| `profiles/` | 500 | Profile model and loading |
| `catalog/` | 500 | Catalog of example repositories and the type reference |
| `publish/` | 200 | `ReleaseManager` |
| `models/` | 160 | `DocumentFrontmatter`, `DocumentIR`, validation and ingest models |

## Inside a pack

Each built-in pack follows the same layout, which is also the layout of a
project pack ([Write your own pack](packs/authoring.md)).

| File or folder | Role |
| --- | --- |
| `pack.yaml` | Name, pack API version, document types, families, site phases |
| `profiles/<type>.yaml` | Required frontmatter, sections, formats, styles and checks of a type |
| `templates/` | Templates per type for the renderers |
| `scaffolds/<type>.md` | The Jinja draft `docforge new` writes |
| `fields.py` | Frontmatter fields the pack adds to the core model |
| `checks.py` | Checks `validate` runs for the pack's types |
| `hooks.py` | Hooks of the pack API, such as cover fields |
| `preprocess.py` | Markdown transforms run after data binding (architecture) |
| `commands.py` | Commands the pack adds to the CLI |

In the architecture pack, a type with generated tables has its own module
(for example `risk_register.py`) with a frontmatter model, an `expand_*`
function that fills markers such as `<!-- risk-register -->` from a data file
through `tabular.py`, and a `check_*` function used by `checks.py`.

## Where to make a common change

| Change | Files | Tests |
| --- | --- | --- |
| A new architecture type | a module in `packs/architecture/`, its profile, template, scaffold, registration in `pack.yaml`, `preprocess.py`, `checks.py`, `fields.py`; a page in `docs/packs/architecture/types/`; a sample in `examples/architecture/` | `tests/test_architecture_<type>.py`, `test_catalog.py`, `test_word_pdf_sizes.py`, `test_docs.py` |
| A new diagram type | in DiagramForge first (a module, dispatch in `extended5.py`, `model.DIAGRAM_TYPE_NAMES`, `legend.DEFAULT_LEGEND`, `theme.py`), then a DocForge pin bump; a section in DiagramForge's `docs/diagrams/types.md` | DiagramForge's tests (every engine test lives there, `DG-DEC-007`), `test_docsite.py` |
| A new command | a module in `cli/` and its entry in `cli/__init__.py`; an `api.py` operation if it returns a result | `test_docs.py` (the command reference is generated by `scripts/generate_command_reference.py`) |
| A new output format | a renderer in `renderers/` registered in `registry.py`, or a `docforge.renderers` entry point | `test_pipeline.py` and the format's tests |
| A validation rule | `validate/checker.py`, or the pack's `checks.py` | the type's or area's test file |
| The look | `design/` (key palette: DiagramForge `tokens/builtin.json`) | `test_brand_tokens.py`, `test_handbook_style.py` |
| The DocForge site | `docsite/build.py`, pages under `docs/` | `test_docsite.py`, `test_docs.py` |

## Tests

The suite is large: the full run takes more than 20 minutes on a laptop, and CI
runs it on every pull request. Locally, run the files that cover the change:

```bash
uv run pytest -q tests/test_docs.py tests/test_docsite.py
uv run pytest -q tests/test_architecture_risk_register.py
```

Tests use invented data under `tests/fixtures/` and never read `workspace/`,
`published/` or `resources/`. Shared helpers are in `tests/support.py` and
`tests/conftest.py`. `test_docs.py` checks that every type has a page, that the
command reference matches the CLI, that relative links resolve and that each
page has one title, headings in order and an opening paragraph.

## Conventions

- Every command calls an operation in `api.py` that returns a `Result` with
  `problems` and `artifacts`; the CLI prints it, `--json` serializes it and the
  MCP server wraps it.
- Errors carry a code (`DocforgeError(code, message)`, `Problem.code`); a
  validation issue carries a `rule`.
- Output must be deterministic: no current time, no network, sorted
  iteration where order reaches a file.
- Samples and examples use invented organizations and people only;
  `scripts/pii_scan.py` blocks national identifiers and similar numbers.
