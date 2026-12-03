# Model Context Protocol (MCP) Server for DocForge

`docforge mcp` runs a standard Model Context Protocol (MCP) server over `stdio`. It enables coding agents (**Claude Code, Codex, OpenCode, and Antigravity**) to invoke DocForge tools deterministically, receiving structured JSON results (`Result` envelope) and text summaries directly into their agent context without shelling out and parsing terminal output.

---

## 1. Installation

The MCP server is provided as an optional extra:

```bash
pip install "docforge[mcp]"
# or with uv
uv add "docforge[mcp]"
```

Without the extra, running `docforge mcp` prints installation instructions and exits with code `2`.

---

## 2. Configuration & Setup Snippets

### Claude Code

Add the server using Claude Code's CLI:

```bash
claude mcp add docforge -- uv run --directory /path/to/repo docforge mcp
```

### Codex (`config.toml`)

```toml
[mcp_servers.docforge]
command = "uv"
args = ["run", "--directory", "/path/to/repo", "docforge", "mcp"]
```

### OpenCode (`opencode.json`)

```json
{
  "mcpServers": {
    "docforge": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/repo", "docforge", "mcp"]
    }
  }
}
```

### Generic (`mcp.json`)

```json
{
  "mcpServers": {
    "docforge": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/repo", "docforge", "mcp"]
    }
  }
}
```

---

## 3. Safety Guards & Architecture

### Path Sandboxing (`path_outside_root`)
Every path argument is strictly resolved under the designated project root (default: current project root or working directory). Any path attempting directory traversal outside the root is rejected with problem code `path_outside_root`.

### Single Write Boundary (`write_draft`)
`write_draft` is the **only** tool permitted to create or overwrite files, and it is strictly constrained to files matching `workspace/**/draft.md`. Any attempt to write outside `workspace/` or target non-draft files is rejected with `invalid_draft_path`.

### Publish Guard (`--allow-publish`)
Because published versions (`published/<domain>/<slug>/vN/`) are immutable historical records, the `publish` and `release` tools are **not registered** by default. They are exposed only when the server is explicitly started with:

```bash
docforge mcp --allow-publish
```

### Build Serialization Lock
PDF rendering temporarily sets `SOURCE_DATE_EPOCH` in `os.environ` to ensure byte-reproducible PDF outputs. The server serializes all `build`, `validate`, `diagram_render`, `publish`, and `release` operations using an internal process lock (`BUILD_LOCK`) to eliminate concurrency race conditions.

### Protocol Cleanliness
Logging is routed strictly to `sys.stderr`. `sys.stdout` is dedicated exclusively to the JSON-RPC stdio protocol.

---

## 4. Available Tools

Each tool returns a structured JSON envelope matching `Result.model_dump(mode="json")` in `structured_content`, plus a human-readable text summary in `content`.

| Tool | Parameters | Guarded | Description |
|---|---|:---:|---|
| `build` | `target: str`, `formats: Optional[str]` | No | Compile Markdown drafts into ATS-compliant Word (DOCX) and PDF documents. |
| `validate` | `target: str`, `generate_previews: bool = True` | No | Check drafts against page count limits, unresolved placeholders, and verified profile evidence. |
| `lint` | `target: str` | No | Audit prose style, repetitive structures, and sentence habits against target voice. |
| `ats_check` | `target: str` | No | Verify machine readability and text layer integrity of compiled PDF and DOCX files. |
| `diagram_check` | `draft: str` | No | Validate syntax, layout parameters, and C4/flow notation in draft diagram blocks. |
| `diagram_render` | `draft: str`, `output: Optional[str]` | No | Render draft diagram blocks into standalone SVG images. |
| `match` | `slug: str` | No | Analyze keyword and profile fact alignment between a job offer and a tailored CV. |
| `status` | None | No | Report workspace document inventory, release freshness, and application states. |
| `diff` | `slug: str`, `a: str`, `b: str`, `domain: Optional[str]` | No | Compare textual diff between two published release versions of a document. |
| `doctor` | None | No | Diagnose environment configuration, system binaries, fonts, and Python dependencies. |
| `list_documents` | None | No | Discover all workspace document slugs, types, and their latest published release versions. |
| `read_draft` | `target: str` | No | Read the intermediate Markdown draft content for a workspace document. |
| `write_draft` | `target: str`, `content: str` | No | Write or update a workspace draft Markdown file (`workspace/**/draft.md` only). |
| `publish` | `target: str`, `domain: Optional[str]`, `notes: Optional[str]`, `force: bool = False` | **Yes** | Publish an immutable release version with validation and release provenance. |
| `release` | `slug: str`, `notes: Optional[str]`, `force: bool = False` | **Yes** | Build, validate, and publish all drafts associated with an offer slug atomically. |

---

## 5. Resources

The server exposes three live documentation and configuration resources:

- `docforge://profiles`: Active document profiles, their required frontmatter, default formats, and enabled validation checks.
- `docforge://writing-rules`: The 7 canonical writing rules from `AGENTS.md`.
- `docforge://diagram-types`: Diagram grammar reference, C4 containers, sequence parameters, and visual styles.
