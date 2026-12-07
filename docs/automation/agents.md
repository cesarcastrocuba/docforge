# Coding agents

DocForge ships instructions and tools for coding agents, so an agent can scaffold, build, check and publish documents the way a person does from the command line. These are the files and the server it uses.

- **AGENTS.md**: Standard operating instructions for Codex, OpenCode, and AGY.
- **CLAUDE.md**: Entry point for Claude Code.
- **.agents/skills/docforge-workflow**: Reusable agent skill for automated document ingestion, tailoring, and publishing.
- **Model Context Protocol (MCP)**: Native tool server (`docforge mcp`) for Claude Code, Codex, OpenCode, and Antigravity over stdio. See [docs/mcp.md](mcp.md).
- **.devcontainer/**: Pre-packaged Docker container with all required system binaries (`poppler-utils`, `libreoffice`, WeasyPrint dependencies, and fonts).
