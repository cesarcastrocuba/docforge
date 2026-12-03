# Platform B: release provenance manifest and `docforge verify`

Part of the "DocForge as a generic deterministic document toolkit" plan. Wave 1 runs
three tasks in parallel in separate worktrees:
- A: API layer and `--json` (touches `cli/`).
- B, this task: provenance.
- C: data binding.

Keep your edits to `publish/`, a new `provenance.py`, the renderers' save step (only
for reproducible output) and tests. Add your CLI command in `cli/releases.py` with
minimal lines, because A is refactoring `cli/`. Copy this file to
`docs/specs/platform-b-provenance.md`.

## Goal

Every published version can prove what it was built from and can be rebuilt to the
same result. Determinism is DocForge's promise; this makes it checkable.

## 1. Reproducible builds

- DOCX and PPTX:
  - Every ZIP entry gets a fixed timestamp (1980-01-01, or `SOURCE_DATE_EPOCH` when set).
  - Entries are written in a stable order.
  - The core properties `created`, `modified` and `lastModifiedBy` are fixed: the draft's frontmatter `date` when present, else `SOURCE_DATE_EPOCH`, else a constant. Revision is 1.
- PDF (WeasyPrint): the metadata dates are fixed the same way. If identical PDF bytes are not achievable, say so in the report and compare the PDF by extracted text and page count in `verify`.
- Test: building the same draft twice in two directories gives byte-identical DOCX and PPTX, and an identical PDF when achieved.

## 2. `manifest.json` in every release directory

Written by `publish` and `release`, next to the published files:

```json
{
  "schema": 1,
  "docforge": {"version": "0.1.0", "git_commit": "abc123 or null"},
  "python": "3.12.3",
  "published_at": "2026-11-21T22:10:00Z",
  "profile": {"name": "curriculum", "sha256": "<hash of the resolved profile dump>"},
  "template": {"name": "modern", "files": {"templates/curriculum/modern.html": "<sha256>"}},
  "inputs": {"draft.md": "<sha256>", "resources/curriculum/profile.md": "<sha256>"},
  "outputs": {"CV-Name.docx": {"sha256": "...", "bytes": 12345}}
}
```

- **Inputs:** every file the build read, as one function, `collect_inputs(draft_path, ir) -> dict[Path, str]`, in `provenance.py`:
  - the draft;
  - images and diagram import files it references;
  - `offer.md` and `profile.md` when the profile's checks use them;
  - the base DOCX/PPTX template;
  - the template files.

  Platform C (data binding) will add its data files through this function later, so keep it the single source of truth.
- Paths are relative to the project root, and hashes are SHA-256.
- `published_at` is the only non-deterministic field.

## 3. `docforge verify <slug-or-release-dir> [--version vN] [--domain ...]`

- **Rebuild:** rebuilds the published `draft.md` of that version in a temporary directory, with the same profile and template. It never writes into `published/`: published versions are immutable and must not be rebuilt in place.
- **Compares:**
  - input hashes against today's files ("input changed since release" is information, not failure);
  - outputs byte by byte;
  - for PDF, if not byte-reproducible, text and page count.
- **Reports** each artifact as `identical`, `equivalent` (PDF text match) or `different`. Exit code 1 on `different`.
- **Old releases** without a manifest are reported as `no manifest` with exit 0.

## Docs

- README section "Provenance and verification".
- Status line in `docs/specs/diagrams.md` is not needed; add `docs/specs/platform.md` with one line per platform phase (A, B, C, ...) and its status, creating the file if it does not exist.

## Tests

`tests/test_provenance.py`:
- reproducible DOCX and PPTX bytes;
- the manifest's fields, hashes and relative paths;
- `collect_inputs` includes referenced images and templates;
- verify gives `identical` on a fresh release;
- verify gives `different` after tampering with a published file (in a temporary copy);
- verify gives `no manifest` for a release without one;
- verify never writes into `published/`.

Use the fictitious fixtures. The full `uv run pytest -q` must pass.

## Report

Write `report-platform-b.md` in the worktree root (not committed). It must cover:
- files changed;
- decisions and deviations, including PDF byte reproducibility (yes or no, and why);
- evidence;
- the final `uv run pytest -q` line.

Do not commit or push.
