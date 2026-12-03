# Platform D: `docforge mcp`, a stdio MCP server over the API

Wave 2. Depends on Platform A, which is merged: `src/docforge/api.py` and the `Result`/`Problem`
envelope. Copy this file to `docs/specs/platform-d-mcp.md`.

## Goal

AI agents (Claude Code, Codex, OpenCode, Antigravity) call DocForge as tools, with structured results,
instead of shelling out and parsing text.

## 1. Server

- **Command:** `docforge mcp [--root PATH]` runs an MCP server over stdio, using the official `mcp` Python SDK (FastMCP) as an optional extra: `pip install docforge[mcp]`. Without the extra, the command prints how to install it and exits 2.
- **Root:** the server works on one project root (default: cwd). Every path argument is resolved under the root. A path that escapes it is rejected with the problem code `path_outside_root`.
- **Tools:** each tool returns `Result.model_dump(mode="json")` as structured content, plus a short text summary. Tools: `build`, `validate`, `lint`, `ats_check`, `diagram_check`, `diagram_render`, `match`, `status`, `diff`, `doctor`, `list_documents` (new: the slugs and doc types under `workspace/`, with their latest versions), `read_draft` and `write_draft`.
  - `write_draft` writes only `workspace/**/draft.md`, and it is the only tool that can create or overwrite files.
  - Each tool's description says what it does and when to use it, in one or two sentences.
- **Guarded tools:** `publish` and `release` are exposed only when the server starts with `--allow-publish`. Otherwise they are not registered at all, because published versions are immutable and an agent must not create them silently.
- **Logging:** logs go to stderr only. Stdout is the protocol.

## 2. Resources

- `docforge://profiles`: the profiles and their checks.
- `docforge://writing-rules`: the Writing Rules section of AGENTS.md.
- `docforge://diagram-types`: the diagram grammar summary from the diagram docs.

## 3. Docs

`docs/mcp.md` covers:
- setup snippets for Claude Code (`claude mcp add docforge -- uv run --directory <repo> docforge mcp`), Codex (`config.toml`), OpenCode (`opencode.json`) and a generic `mcp.json`;
- the tool list;
- the publish guard.

README links to it.

## Tests

`tests/test_mcp.py`:
- start the server in process with the SDK's in-memory client session;
- check `list_tools` (publish absent without the flag, present with it);
- call `validate` on a fictitious fixture and check the envelope;
- check `path_outside_root`;
- check that `write_draft` refuses non-draft paths;
- check the resources.

Skip the module when `mcp` is not installed. CI must install the extra so the tests run there; check the workflow.

## Report

Write `report-platform-d.md` in the worktree root (not committed). It must cover:
- the files changed;
- a real stdio session transcript (initialize, list_tools, call validate), done with the SDK client against `uv run docforge mcp`;
- the final pytest line.

Do not commit or push.
