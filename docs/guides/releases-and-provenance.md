# Releases and provenance

Every published release includes a cryptographic provenance manifest (`manifest.json`) next to the published artifacts:

- **Reproducible builds:** DOCX, PPTX, and PDF artifacts are compiled deterministically. ZIP entry timestamps are fixed (`1980-01-01` or `SOURCE_DATE_EPOCH`), ZIP entry order is sorted, and core properties are normalized (`revision = 1`). WeasyPrint metadata dates and font subset timestamps follow `SOURCE_DATE_EPOCH` and draft frontmatter `date`.
- **Release manifest:** `manifest.json` tracks compiler version, git commit, python version, publication timestamp, profile hash, template hashes, every build input hash (`collect_inputs`), and output artifact hashes and byte counts.
- **Self-contained releases:** images, diagram imports and data files (`data:`) that sit beside the draft are copied into the release at the same relative paths and listed in the manifest's inputs, so a release can be rebuilt on its own.
- **Verification (`docforge verify`):** Rebuilds the published `draft.md` in a temporary directory and verifies that generated artifacts match the published artifacts byte-for-byte (or compares text content and page count for PDFs). It reports whether inputs have changed since release and never modifies the immutable `published/` directory. Legacy releases lacking a manifest report `no manifest` with exit code 0.

```bash
# Verify a published release by slug or directory
uv run docforge verify acme-cloud
uv run docforge verify acme-cloud -v v1
uv run docforge verify published/curriculum/acme-cloud/v1
```
