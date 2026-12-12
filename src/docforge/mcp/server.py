"""MCP server factory and runner for DocForge."""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from typing import Optional

try:
    from mcp.server.mcpserver import MCPServer
except ImportError:
    try:
        from mcp.server.fastmcp import (  # type: ignore[attr-defined,no-redef]
            FastMCP as MCPServer,
        )
    except ImportError:
        MCPServer = None  # type: ignore[assignment,misc]

from docforge import api
from docforge.api import Problem, Result
from docforge.mcp.resources import (
    get_diagram_types_resource,
    get_profiles_resource,
    get_writing_rules_resource,
)
from docforge.mcp.tools import (
    BUILD_LOCK,
    PathOutsideRootError,
    handle_tool_call,
    list_documents_data,
    resolve_safe_path,
    to_call_tool_result,
)
from docforge.project import find_project_root
from mcp.types import CallToolResult


def create_mcp_server(
    root: Optional[Path] = None, allow_publish: bool = False
) -> MCPServer:
    """Instantiate and configure the DocForge MCP server."""
    if MCPServer is None:
        raise RuntimeError(
            "MCP support is not installed. Install it with: pip install 'docforge[mcp]'"
        )

    resolved_root = (root or find_project_root() or Path.cwd()).resolve()
    server = MCPServer("docforge")

    @server.tool(
        description="Compile Markdown drafts into ATS-compliant Word (DOCX) and PDF documents. Use when generating distributable document artifacts."
    )
    def build(target: str, formats: Optional[str] = None) -> CallToolResult:
        with BUILD_LOCK:
            try:
                safe_target = resolve_safe_path(resolved_root, target)
            except PathOutsideRootError as err:
                return to_call_tool_result(
                    Result(
                        command="build",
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
            return handle_tool_call(
                "build", api.build, safe_target, formats=formats
            )

    @server.tool(
        description="Check drafts against page count limits, unresolved placeholders, and verified profile evidence. Use before publishing or reviewing."
    )
    def validate(
        target: str, generate_previews: bool = True
    ) -> CallToolResult:
        with BUILD_LOCK:
            try:
                safe_target = resolve_safe_path(resolved_root, target)
            except PathOutsideRootError as err:
                return to_call_tool_result(
                    Result(
                        command="validate",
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
            return handle_tool_call(
                "validate",
                api.validate,
                safe_target,
                generate_previews=generate_previews,
            )

    @server.tool(
        description="Audit prose style, repetitive structures, and sentence habits against target voice. Use to refine writing quality without blocking builds."
    )
    def lint(target: str) -> CallToolResult:
        try:
            safe_target = resolve_safe_path(resolved_root, target)
        except PathOutsideRootError as err:
            return to_call_tool_result(
                Result(
                    command="lint",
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
        return handle_tool_call("lint", api.lint, safe_target)

    @server.tool(
        description="Verify machine readability and text layer integrity of compiled PDF and DOCX files. Use to ensure applicant tracking systems can parse the document."
    )
    def ats_check(target: str) -> CallToolResult:
        try:
            safe_target = resolve_safe_path(resolved_root, target)
        except PathOutsideRootError as err:
            return to_call_tool_result(
                Result(
                    command="ats_check",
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
        return handle_tool_call("ats_check", api.ats_check, safe_target)

    @server.tool(
        description="Validate syntax, layout parameters, and C4/flow notation in draft diagram blocks. Use to verify diagram correctness without rendering."
    )
    def diagram_check(draft: str) -> CallToolResult:
        try:
            safe_draft = resolve_safe_path(resolved_root, draft)
        except PathOutsideRootError as err:
            return to_call_tool_result(
                Result(
                    command="diagram_check",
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
        return handle_tool_call(
            "diagram_check", api.diagram, safe_draft, check=True
        )

    @server.tool(
        description="Render draft diagram blocks into standalone SVG images. Use when generating architectural visual assets."
    )
    def diagram_render(
        draft: str, output: Optional[str] = None
    ) -> CallToolResult:
        with BUILD_LOCK:
            try:
                safe_draft = resolve_safe_path(resolved_root, draft)
                safe_output = (
                    resolve_safe_path(resolved_root, output)
                    if output
                    else None
                )
            except PathOutsideRootError as err:
                return to_call_tool_result(
                    Result(
                        command="diagram_render",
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
            return handle_tool_call(
                "diagram_render",
                api.diagram,
                safe_draft,
                check=False,
                output=safe_output,
            )

    @server.tool(
        description="Analyze keyword and profile fact alignment between a job offer and a tailored CV. Use to assess qualification coverage and identify gaps."
    )
    def match(slug: str) -> CallToolResult:
        return handle_tool_call("match", api.match, slug)

    @server.tool(
        description="Report workspace document inventory, release freshness, and application states. Use to inspect overall project state."
    )
    def status() -> CallToolResult:
        return handle_tool_call("status", api.status)

    @server.tool(
        description="Compare textual diff between two published release versions of a document. Use to inspect changes across versions."
    )
    def diff(
        slug: str, a: str, b: str, domain: Optional[str] = None
    ) -> CallToolResult:
        return handle_tool_call(
            "diff", api.diff, slug=slug, a=a, b=b, domain=domain
        )

    @server.tool(
        description="Diagnose environment configuration, system binaries, fonts, and Python dependencies. Use to troubleshoot setup issues."
    )
    def doctor() -> CallToolResult:
        return handle_tool_call("doctor", api.doctor)

    @server.tool(
        description="Discover all workspace document slugs, types, and their latest published release versions. Use to locate documents to read or edit."
    )
    def list_documents() -> CallToolResult:
        try:
            docs = list_documents_data(resolved_root)
            return to_call_tool_result(
                Result(
                    command="list_documents",
                    ok=True,
                    data={"documents": docs},
                )
            )
        except Exception as err:
            return to_call_tool_result(
                Result(
                    command="list_documents",
                    ok=False,
                    problems=[
                        Problem(
                            code="list_documents_error",
                            severity="error",
                            message=str(err),
                        )
                    ],
                )
            )

    @server.tool(
        description="Read the intermediate Markdown draft content for a workspace document. Use to inspect the current draft text and frontmatter."
    )
    def read_draft(target: str) -> CallToolResult:
        try:
            safe_path = resolve_safe_path(resolved_root, target)
        except PathOutsideRootError as err:
            return to_call_tool_result(
                Result(
                    command="read_draft",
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
        if safe_path.is_dir():
            safe_path = safe_path / "draft.md"
        if not safe_path.is_file():
            return to_call_tool_result(
                Result(
                    command="read_draft",
                    ok=False,
                    problems=[
                        Problem(
                            code="draft_not_found",
                            severity="error",
                            message=f"Draft file not found at: {target}",
                            file=str(target),
                        )
                    ],
                )
            )
        try:
            content = safe_path.read_text(encoding="utf-8")
            rel = (
                safe_path.relative_to(resolved_root).as_posix()
                if safe_path.is_relative_to(resolved_root)
                else str(target)
            )
            return to_call_tool_result(
                Result(
                    command="read_draft",
                    ok=True,
                    data={"path": rel, "content": content},
                )
            )
        except Exception as err:
            return to_call_tool_result(
                Result(
                    command="read_draft",
                    ok=False,
                    problems=[
                        Problem(
                            code="read_draft_error",
                            severity="error",
                            message=str(err),
                            file=str(target),
                        )
                    ],
                )
            )

    @server.tool(
        description="Write or update a workspace draft Markdown file (workspace/**/draft.md only). Use to author or edit document drafts."
    )
    def write_draft(target: str, content: str) -> CallToolResult:
        try:
            safe_path = resolve_safe_path(resolved_root, target)
        except PathOutsideRootError as err:
            return to_call_tool_result(
                Result(
                    command="write_draft",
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
        if safe_path.is_dir():
            safe_path = safe_path / "draft.md"

        workspace_dir = (resolved_root / "workspace").resolve()
        try:
            safe_path.relative_to(workspace_dir)
        except ValueError:
            return to_call_tool_result(
                Result(
                    command="write_draft",
                    ok=False,
                    problems=[
                        Problem(
                            code="invalid_draft_path",
                            severity="error",
                            message=f"write_draft can only write under workspace/, got: {target}",
                            file=str(target),
                        )
                    ],
                )
            )

        if safe_path.name != "draft.md":
            return to_call_tool_result(
                Result(
                    command="write_draft",
                    ok=False,
                    problems=[
                        Problem(
                            code="invalid_draft_path",
                            severity="error",
                            message=f"write_draft can only write files named draft.md, got: {safe_path.name}",
                            file=str(target),
                        )
                    ],
                )
            )

        try:
            safe_path.parent.mkdir(parents=True, exist_ok=True)
            safe_path.write_text(content, encoding="utf-8")
            rel = (
                safe_path.relative_to(resolved_root).as_posix()
                if safe_path.is_relative_to(resolved_root)
                else str(target)
            )
            return to_call_tool_result(
                Result(
                    command="write_draft",
                    ok=True,
                    data={
                        "path": rel,
                        "bytes_written": len(content.encode("utf-8")),
                    },
                )
            )
        except Exception as err:
            return to_call_tool_result(
                Result(
                    command="write_draft",
                    ok=False,
                    problems=[
                        Problem(
                            code="write_draft_error",
                            severity="error",
                            message=str(err),
                            file=str(target),
                        )
                    ],
                )
            )

    @server.tool(
        description="Rebuild a published release in a temporary directory and verify its artifacts, inputs and SHA-256 checksums. Read-only."
    )
    def verify(
        target: str,
        version: Optional[str] = None,
        domain: Optional[str] = None,
    ) -> CallToolResult:
        with BUILD_LOCK:
            argument: str | Path = target
            candidate = Path(target)
            if candidate.is_absolute() or (resolved_root / candidate).exists():
                try:
                    argument = resolve_safe_path(resolved_root, target)
                except PathOutsideRootError as err:
                    return to_call_tool_result(
                        Result(
                            command="verify",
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
            return handle_tool_call(
                "verify",
                api.verify,
                argument,
                version=version,
                domain=domain,
                root=resolved_root,
            )

    if allow_publish:

        @server.tool(
            description="Publish an immutable release version with validation and release provenance. Use to finalize a release (requires --allow-publish)."
        )
        def publish(
            target: str,
            domain: Optional[str] = None,
            notes: Optional[str] = None,
            force: bool = False,
        ) -> CallToolResult:
            with BUILD_LOCK:
                try:
                    safe_target = resolve_safe_path(resolved_root, target)
                except PathOutsideRootError as err:
                    return to_call_tool_result(
                        Result(
                            command="publish",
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
                return handle_tool_call(
                    "publish",
                    api.publish,
                    safe_target,
                    domain=domain,
                    notes=notes,
                    force=force,
                )

        @server.tool(
            description="Build, validate, and publish all drafts associated with an offer slug atomically. Use to publish a complete application (requires --allow-publish)."
        )
        def release(
            slug: str,
            notes: Optional[str] = None,
            force: bool = False,
        ) -> CallToolResult:
            with BUILD_LOCK:
                return handle_tool_call(
                    "release",
                    api.release,
                    slug=slug,
                    notes=notes,
                    force=force,
                )

    # Register Resources
    @server.resource("docforge://profiles")
    def resource_profiles() -> str:
        return get_profiles_resource(resolved_root)

    @server.resource("docforge://writing-rules")
    def resource_writing_rules() -> str:
        return get_writing_rules_resource(resolved_root)

    @server.resource("docforge://diagram-types")
    def resource_diagram_types() -> str:
        return get_diagram_types_resource(resolved_root)

    return server


def run_mcp_server(
    root: Optional[Path] = None, allow_publish: bool = False
) -> None:
    """Run the MCP server over stdio. Logging is sent strictly to stderr."""
    logging.basicConfig(
        stream=sys.stderr,
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    if root is not None:
        # The server serves one project: API calls that locate the project
        # from the working directory (status, match, diff) must see --root.
        os.chdir(Path(root).resolve())
    server = create_mcp_server(root=root, allow_publish=allow_publish)
    server.run(transport="stdio")
