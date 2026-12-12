"""CLI command for launching the DocForge MCP server."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer


def mcp(
    root: Optional[Path] = typer.Option(
        None,
        "--root",
        help="Project root directory (defaults to current project root or cwd)",
    ),
    allow_publish: bool = typer.Option(
        False,
        "--allow-publish",
        help="Expose publish and release tools in the MCP server",
    ),
) -> None:
    """Run an MCP server over stdio for AI agent tool integration."""
    try:
        import mcp as _mcp_pkg  # noqa: F401
    except ImportError:
        typer.echo(
            "DocForge MCP server requires the 'mcp' extra.\n"
            "Install it with: pip install 'docforge[mcp]'",
            err=True,
        )
        raise typer.Exit(code=2) from None

    from docforge.mcp import run_mcp_server

    run_mcp_server(root=root, allow_publish=allow_publish)
