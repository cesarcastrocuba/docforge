# Getting started

Install DocForge, check that the machine has what it needs, and build a first document in each pack.

## Install

DocForge needs Python 3.14 or later and [uv](https://docs.astral.sh/uv/). Clone the
repository and run any command through `uv run`; uv creates the environment on
the first call.

```bash
git clone https://github.com/cesarcastrocuba/docforge.git
cd docforge
uv run docforge --help
```

The `.devcontainer/` folder has a Docker image with every optional tool already
installed, for VS Code or GitHub Codespaces.

## Check the environment

```bash
uv run docforge doctor
```

`doctor` lists the Python packages, the fonts, the optional tools on `PATH` and
which formats each one enables. Nothing is required beyond the Python packages to
build Word and PDF; LibreOffice, Poppler and Tesseract add a filled table of
contents, PDF previews and OCR. See [Tech stack](concepts/stack.md).

## A first document in each pack

Every pack follows the same four steps: create a draft, write it, build it,
check it. Then publish an immutable version.

| Pack | Create the draft | Then |
| --- | --- | --- |
| Architecture | `uv run docforge new checkout --type sad` | Fill in the twelve arc42 sections in `workspace/sad/checkout/draft.md` |
| Career | `uv run docforge ingest --domain curriculum`, then `uv run docforge new acme-architect --company "Acme" --role "Architect"` | Write the CV and the letter from your profile and the offer |
| Presentations | `uv run docforge deck q4-plan --topic "Platform plan" --slides 8` | One idea per slide, detail in speaker notes |
| Business | Write `workspace/proposal/<client>/draft.md` with `doc_type: proposal` | Fill in client, reference, date and validity |
| Generic | `uv run docforge convert notes.pdf -o notes.md` or write any Markdown | Build it with the house style |

```bash
uv run docforge build workspace/sad/checkout/
uv run docforge validate workspace/sad/checkout/
uv run docforge lint workspace/sad/checkout/
uv run docforge publish workspace/sad/checkout/ --notes "First version"
```

`build` writes the documents beside the draft. `validate` fails on placeholders,
missing sections and the checks of the type; `lint` only warns about writing
habits. `publish` copies the draft and its outputs into
`published/<type>/<slug>/v<N>/` with a manifest that `docforge verify` can rebuild.

Commands find the project root by walking up from the current directory, so they
give the same result from the root or from any subfolder.

## Next

- Read the page of your pack: [Architecture](packs/architecture/index.md),
  [Career](packs/curriculum/index.md), [Presentations](packs/presentation/index.md),
  [Business](packs/proposal/index.md) or [Generic](packs/generic/index.md).
- Add diagrams: [Diagrams in documents](https://cesarcastrocuba.github.io/diagramforge/in-documents.html), and DiagramForge's [guide](https://cesarcastrocuba.github.io/diagramforge/writing.html) for the YAML.
- Apply your own colours and fonts: [Brand tokens](guides/brand-tokens.md).
