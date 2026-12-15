# Contributing

How changes to DocForge are checked before they reach `main`: the CI jobs, the scan for personal data and the test suite.

## Continuous Integration

`.github/workflows/ci.yml` runs on every pull request and on pushes to `main`:

- **tests**: installs LibreOffice, Poppler, Tesseract (Spanish and English) and the fonts, then runs `docforge doctor` and `uv run pytest -q` with coverage (line and branch, `src/docforge`), and checks it with `coreforge coverage` against DocForge's floor in the CoreForge registry (`coverage.floor`, forge-platform `PLAT-DEC-007`). Below the floor the job fails; with no floor it only reports the figure.
- **sensitive-data**: scans the files a pull request changes for national identifiers.

Two more workflows call the shared SDLC baseline from [CoreForge](https://github.com/cesarcastrocuba/coreforge/blob/main/sdlc/README.md), pinned by commit, and both are blocking (`enforce: true`):

- **hygiene** (`.github/workflows/hygiene.yml`): workflow lint (actionlint, zizmor), secret scan (gitleaks), spelling (typos, with project words in `_typos.toml`) and editorconfig, and on pull requests the branch name (`<type>/<topic>`) and the Conventional Commit title.
- **code** (`.github/workflows/code.yml`): Ruff with the rules `E4,E7,E9,F` on `src`, `tests` and `scripts`, pip-audit and the license check (mypy is off until its paths are set). An exception is a `# noqa: <rule>` on that line, never a file- or rule-wide ignore.

`main` is protected by a ruleset: every change goes through a pull request (squash merge only), and `tests`, `sensitive-data` and the `hygiene` and `code` jobs must pass before merging.

The test suite uses fictitious applications in `tests/fixtures/applications/`, so it never reads the real drafts in `workspace/`, `published/` or `resources/`.

## Sensitive Data

`scripts/pii_scan.py` finds Spanish DNI and NIE numbers (checking the control letter), Spanish and US social security numbers, IBANs, payment card numbers, and labelled passport numbers or birth dates, also inside `.docx`, `.pptx` and `.pdf` files. Phone numbers and email addresses are expected in a CV and are not blocked.

```bash
git config core.hooksPath .githooks          # block such values in every commit (once per clone)
python3 scripts/pii_scan.py --all            # check every tracked file
python3 scripts/pii_scan.py --history        # check every version in the Git history
python3 scripts/pii_scan.py --hash VALUE     # hash for .pii-allowlist, which never stores the value
```

## Running Tests
```bash
uv run pytest -v
```

### Freshness of render inputs

Each successful build records `input_sha256` per format in `.build.json` for
local draft images, configured `base_docx`/`base_pptx` templates, and the document
type's project profile (`profiles/<type>.yaml` or `.yml`). Paths are relative to
the project root; packaged base templates outside that root use relative parent
paths. Optional profile paths are recorded as absent so adding an override also
requires a rebuild. No resources are fetched over the network.

`status`, `validate`, `publish`, and `release` use this snapshot: changed or
removed inputs produce `stale_artifact` diagnostics naming the affected file.
A release checks freshness after building both documents. Old build records
without `input_sha256` keep their previous behavior until the next build. This
bookkeeping does not change rendered DOCX/PDF/PPTX content.

## Releasing DocForge

A release is two steps, both after the owner approves it:

1. A pull request that sets the new version in `pyproject.toml` and `uv.lock`.
2. A run of the `Release` workflow (`.github/workflows/release.yml`), started
   by hand on `main` with the version, the release notes and, optionally, the
   commit of `main` to tag. It checks that the version looks like `X.Y.Z`,
   that the commit is on `main`, that `pyproject.toml` at that commit has the
   same version and that the tag does not exist yet, then creates tag
   `vX.Y.Z` and its GitHub release.

Example repositories move to the new version through their `docforge.lock`.
