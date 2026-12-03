# Follow-up to platform B: checksums and verify in the API

Small and focused. Copy this file to `docs/specs/platform-b2-verify-api.md`.

1. **`SHA256SUMS.txt` in every release.** Next to `manifest.json`, `publish` and `release` write a `SHA256SUMS.txt` in the `sha256sum` format (`<hash>  <name>`).
   - It lists every file in the release except itself, sorted by path, using POSIX relative paths, subfolders included.
   - It follows the handbooks-hub publication convention (`docs/publication-integrity.md` in `/home/ubuntu/github/handbooks-hub`; read it, do not modify it).
   - The test proves that running `sha256sum -c SHA256SUMS.txt` inside the release passes.
   - `verify` also checks the sums. A mismatch is `different`; a missing file is `missing`.
   - Old releases without the file are skipped, not failed.
2. **`api.verify(target, version=None, domain=None) -> Result`.**
   - Move the logic of the `verify` CLI command into `docforge.api`, following the pattern of the other commands.
   - `data` is `{"release": <dir>, "has_manifest": bool, "artifacts": [{"name", "status", "details"}], "inputs": [{"path", "status"}]}`.
   - A `different` artifact gives an error problem with the code `artifact_different`. An input changed since the release gives an `info` problem with the code `input_changed`.
   - The `verify` CLI gets `--json`, and its human output stays byte-identical.
   - Document both in `docs/json-output.md`.
3. **MCP:**
   - Add a `verify` tool in `src/docforge/mcp/`. It is read-only, so it is always registered, not only with `--allow-publish`.
   - Add a test with the in-memory client, as in `tests/test_mcp.py`.

Tests go in the existing `tests/test_provenance.py`, `tests/test_api_json.py` and `tests/test_mcp.py`. Use only fictitious data. The full `uv run pytest -q` must pass.

Write `report-verify-api.md` in the worktree root. Do not commit or push.
