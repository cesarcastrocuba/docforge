# Onboarding for contributors

Your first day changing DocForge: set up the environment, run the parts of the
suite that matter, make a change and get it merged. To use DocForge rather than
change it, read [Getting started](getting-started.md).

## Set up

You need Python 3.14 or later and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/cesarcastrocuba/docforge.git
cd docforge
uv sync --extra dev                   # the environment with pytest
uv run docforge doctor                # what this machine can build
git config core.hooksPath .githooks   # block personal data in commits
```

Optional extras: `--extra mcp` for the MCP server, `--extra xlsx` for
spreadsheet data files, `--extra vision` for diagram import from images. The
system tools that CI installs (LibreOffice, Poppler, Tesseract with English
and Spanish, Hunspell, fonts) let more tests run locally: tests that need one
of them are skipped when it is missing, and `doctor` lists what this machine
has. The `.devcontainer/` image has
them all.

## Read first

1. [Architecture](architecture.md): the layers and how a draft becomes a release.
2. [Codebase guide](codebase-guide.md): where each thing lives and where to
   make a common change.
3. [From draft to document](concepts/core.md) and [Packs](concepts/packages.md): the
   user's view of the same parts.
4. `AGENTS.md`: the rules for agents, which are also good rules for people
   (writing rules, never inventing facts in samples).
5. [Glossary](glossary.md): the words the code and the docs use.

## Try it

```bash
uv run docforge new checkout --type sad
uv run docforge build workspace/sad/checkout/
uv run docforge validate workspace/sad/checkout/
```

`validate` fails on the `[TODO]` markers the scaffold leaves; that is the gate
working. The samples under `examples/` are complete drafts of every type to
build instead.

## Make a change

1. Branch from `main`.
2. Make the change with its tests. A change that alters behaviour, a command
   or a workflow updates the docs page that describes it in the same pull
   request; `tests/test_docs.py` fails when a type has no page, when the
   command reference is out of date
   (`uv run python scripts/generate_command_reference.py`) or when a link is
   broken.
3. Run the test files that cover the change, not the whole suite: the full run
   takes more than 20 minutes locally, and CI runs it.
4. Open a pull request. CI runs `tests` and `sensitive-data`; both must pass
   before `main` accepts the merge. See [Contributing](contributing.md).

## Release

The version lives in `pyproject.toml` (and `uv.lock`). A release is a pull
request that bumps it, then a run of the `Release` workflow on `main` with that
version, which creates tag `vX.Y.Z` and the GitHub release. Example
repositories adopt the new version through their `docforge.lock`. See
[Contributing](contributing.md#releasing-docforge).

## Where to ask

Design decisions and their reasons are in [the design specs](specs/README.md),
one per phase. When the code and a spec disagree, the code is what runs; fix
the spec or open an issue.
