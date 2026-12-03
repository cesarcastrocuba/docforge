# Platform A: Python API layer and `--json` output

Part of the "DocForge as a generic deterministic document toolkit" plan. Wave 1 runs
three tasks in parallel in separate worktrees:
- A, this task: API layer and JSON output.
- B: release provenance manifest and `verify` (touches `publish/`).
- C: data binding (touches the Markdown preprocessing in `renderers/`).

Keep your edits to `cli/`, a new `api.py` and their tests. Copy this file to
`docs/specs/platform-a-api-json.md`.

## Goal

Every command can be driven by a program or an AI agent without parsing coloured
terminal text. Wave 2 adds an MCP server that imports the same API, so the API is the
real product here and `--json` is its CLI face.

## 1. `src/docforge/api.py`

Plain functions that do the work of each command and return pydantic models. They
never print, never call `typer.Exit`, and raise `DocforgeError(code, message)` (new,
in `api.py`) for failures that are not validation findings.

Every result shares one envelope:

```python
class Problem(BaseModel):
    code: str            # stable rule id, e.g. "placeholder", "diagram_too_wide", "evidence_unsupported"
    severity: Literal["error", "warning", "info"]
    message: str
    file: Optional[str] = None   # path relative to the project root
    line: Optional[int] = None

class Result(BaseModel):
    command: str
    ok: bool             # False when there is at least one error-severity problem or the command failed
    data: dict = {}      # command-specific payload (documented below)
    problems: list[Problem] = []
    artifacts: list[str] = []    # files written, relative to the project root
```

Functions, payload in `data`:
- `build(target, formats)`: `{"formats": [...], "pages": {"pdf": n}}`
- `validate(target)`: `{"checks": [names run]}`
- `lint(target)`: `{}`. Findings are problems with severity `"warning"`.
- `ats_check(target)`: per-file readability facts the command already prints.
- `diagram(draft, check=True)`: `{"diagrams": [{"index", "type", "title", "orientation"}]}`. Rendering SVGs adds `artifacts`.
- `match(slug)`: `{"requirements": [{"text", "status": "covered|profile_only|absent|not_claimable", "terms": [...]}]}`
- `status()`: `{"applications": [{"slug", "latest": {"curriculum": "v3", ...}, "stale": bool, "sent": ..., "state": ...}]}`
- `publish(target)` and `release(slug)`: `{"version": "v4", "directory": ...}`
- `doctor()`: `{"binaries": {...}, "packages": {...}, "plugins": [...]}`
- `track(slug, ...)` with no options returns the history. `diff(slug, a, b, domain)` returns `{"diff": [lines]}`. `prep(slug, force)` returns the written path as an artifact.

Map the existing `ValidationReport` issues and `DiagramProblem`s to `Problem` in one
helper each. Keep their existing codes. When an issue has no code, derive a
snake_case one from its check name and document it.

## 2. `--json` on every command above

- With `--json`, the command prints exactly one JSON document, `Result.model_dump(mode="json")`, to stdout and nothing else: no rich output, no progress, warnings only inside `problems`. Anything a library prints to stdout must be suppressed or redirected to stderr.
- Exit codes do not change: 0 when `ok`, 1 otherwise; usage errors stay 2.
- Without `--json`, the human output must stay byte-identical to today. The existing CLI tests are the guard.
- The CLI commands become thin: call `api.*`, then render either JSON or the current rich output.

## 3. Docs

- `docs/json-output.md`: the envelope, each command's `data`, the stable problem codes, and exit codes.
- README: a short "Automation" section pointing to it, with one example.

## Tests

`tests/test_api_json.py`:
- each command's `--json` output parses;
- it matches the envelope;
- `ok` and the exit code agree;
- a failing validate reports error problems with codes and files;
- no stray stdout (the whole stdout is one JSON document);
- the API functions are callable without the CLI.

Use the fictitious fixtures, as the other tests do. The full `uv run pytest -q` must pass.

## Report

Write `report-platform-a.md` in the worktree root (not committed). It must cover:
- files changed;
- decisions and deviations;
- the problem codes you derived;
- evidence: commands and their outputs;
- the final `uv run pytest -q` line.

Do not commit or push.
