"""MCP tool implementations wrapping DocForge's silent API."""

from __future__ import annotations

import threading
from pathlib import Path

from docforge.api import DocforgeError, Problem, Result
from docforge.publish.manager import latest_release
from docforge.renderers.base import parse_draft_markdown
from mcp.types import CallToolResult, TextContent

# Global lock to serialize document compilation and rendering operations.
# Required because PDF and preview rendering temporarily mutate process environment
# variables (such as SOURCE_DATE_EPOCH).
BUILD_LOCK = threading.Lock()


class PathOutsideRootError(Exception):
    """Raised when an operation targets a path outside the project root."""

    pass


def resolve_safe_path(root: Path, path: str | Path) -> Path:
    """Resolve a path safely under the project root, preventing path traversal."""
    p = Path(path)
    resolved_root = root.resolve()
    target = (resolved_root / p).resolve() if not p.is_absolute() else p.resolve()
    try:
        target.relative_to(resolved_root)
    except ValueError:
        raise PathOutsideRootError(f"Path escapes project root: {path}") from None
    return target


def make_summary(command: str, res: Result) -> str:
    """Generate a concise human-readable summary for a command result."""
    if not res.ok:
        errs = [p.message for p in res.problems if p.severity == "error"]
        first_err = errs[0] if errs else "Command failed"
        return f"{command} failed: {first_err}"

    if command == "build":
        formats = ", ".join(res.data.get("formats", []))
        return f"Built {formats} artifacts successfully"
    if command == "validate":
        n_warn = len([p for p in res.problems if p.severity == "warning"])
        return f"Validation passed with {n_warn} warnings"
    if command == "lint":
        n_warn = len([p for p in res.problems if p.severity == "warning"])
        return f"Lint check passed with {n_warn} style findings"
    if command == "ats_check":
        return "ATS readability check passed"
    if command == "diagram_check":
        n_diag = res.data.get("diagrams", 0)
        return f"Diagram check passed for {n_diag} diagrams"
    if command == "diagram_render":
        n_diag = res.data.get("rendered", 0)
        return f"Rendered {n_diag} diagrams successfully"
    if command == "match":
        covered = len(res.data.get("covered", []))
        missing = len(res.data.get("missing", []))
        return f"Match completed: {covered} covered, {missing} missing requirements"
    if command == "status":
        docs = len(res.data.get("documents", []))
        return f"Project status reported for {docs} documents"
    if command == "diff":
        return f"Diff generated for {res.data.get('slug', 'document')}"
    if command == "doctor":
        return "Environment diagnostic check passed"
    if command == "list_documents":
        count = len(res.data.get("documents", []))
        return f"Found {count} workspace documents"
    if command == "read_draft":
        path = res.data.get("path", "draft")
        chars = len(res.data.get("content", ""))
        return f"Read {path} ({chars} characters)"
    if command == "write_draft":
        path = res.data.get("path", "draft")
        bytes_w = res.data.get("bytes_written", 0)
        return f"Wrote {bytes_w} bytes to {path}"
    if command == "publish":
        version = res.data.get("version", "new version")
        return f"Published release {version}"
    if command == "release":
        version = res.data.get("version", "new version")
        return f"Released application {version}"
    return f"{command} succeeded"


def to_call_tool_result(res: Result) -> CallToolResult:
    """Package a Result into an MCP CallToolResult with structured and text content."""
    summary = make_summary(res.command, res)
    return CallToolResult(
        content=[TextContent(type="text", text=summary)],
        structured_content=res.model_dump(mode="json"),
        is_error=not res.ok,
    )


def handle_tool_call(command: str, func, *args, **kwargs) -> CallToolResult:
    """Execute an API function safely, converting errors into standard Result envelopes."""
    try:
        res = func(*args, **kwargs)
        return to_call_tool_result(res)
    except PathOutsideRootError as err:
        return to_call_tool_result(
            Result(
                command=command,
                ok=False,
                problems=[
                    Problem(
                        code="path_outside_root",
                        severity="error",
                        message=str(err),
                    )
                ],
            )
        )
    except DocforgeError as err:
        return to_call_tool_result(
            Result(
                command=command,
                ok=False,
                problems=[
                    Problem(
                        code=err.code,
                        severity="error",
                        message=err.message,
                    )
                ],
            )
        )
    except Exception as err:
        return to_call_tool_result(
            Result(
                command=command,
                ok=False,
                problems=[
                    Problem(
                        code=f"{command}_error",
                        severity="error",
                        message=str(err),
                    )
                ],
            )
        )


def list_documents_data(root: Path) -> list[dict]:
    """Scan workspace/ for draft documents and inspect their types and latest versions."""
    workspace_dir = root / "workspace"
    if not workspace_dir.exists():
        return []

    docs = []
    for draft_path in sorted(workspace_dir.glob("**/draft.md")):
        rel_path = draft_path.relative_to(root).as_posix()
        slug = draft_path.parent.name
        domain = (
            draft_path.parent.parent.name
            if draft_path.parent.parent != workspace_dir
            else None
        )

        doc_type = domain or "generic"
        title = None
        target_company = None
        target_role = None

        try:
            ir = parse_draft_markdown(draft_path, root=root)
            doc_type = ir.raw_frontmatter.get("doc_type") or doc_type
            title = ir.raw_frontmatter.get("title")
            target_company = ir.raw_frontmatter.get("target_company")
            target_role = ir.raw_frontmatter.get("target_role")
        except Exception:
            pass

        latest = None
        try:
            release = latest_release(root, domain or doc_type, slug)
            latest = release.name if release else None
        except Exception:
            pass

        docs.append(
            {
                "slug": slug,
                "domain": domain,
                "doc_type": doc_type,
                "path": rel_path,
                "title": title,
                "target_company": target_company,
                "target_role": target_role,
                "latest_version": latest,
            }
        )
    return docs
