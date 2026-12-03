"""DocForge Model Context Protocol (MCP) server package."""

from __future__ import annotations

from docforge.mcp.server import create_mcp_server, run_mcp_server
from docforge.mcp.tools import PathOutsideRootError

__all__ = ["create_mcp_server", "run_mcp_server", "PathOutsideRootError"]
