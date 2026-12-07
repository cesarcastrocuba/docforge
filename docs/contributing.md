# Contributing

How changes to DocForge are checked before they reach `main`: the CI jobs, the scan for personal data and the test suite.

## Continuous Integration

`.github/workflows/ci.yml` runs on every pull request and on pushes to `main`:

- **tests**: installs LibreOffice, Poppler, Tesseract (Spanish and English) and the fonts, then runs `docforge doctor` and `uv run pytest -q`.
- **sensitive-data**: scans the files a pull request changes for national identifiers.

`main` is protected: every change goes through a pull request, and both checks must pass before merging.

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
