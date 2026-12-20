# Install

DocForge needs Python 3.14 or later and [uv](https://docs.astral.sh/uv/). Clone the repository
and run every command through `uv run`; uv creates the environment on the first call.

```bash
git clone https://github.com/cesarcastrocuba/docforge.git
cd docforge
uv run docforge --help
```

The `.devcontainer/` folder has a Docker image with every optional tool already installed, for
VS Code or GitHub Codespaces.

## Check the machine

```bash
uv run docforge doctor
```

`doctor` prints three tables: the required Python packages and font, the optional tools found on
`PATH`, and each format with what it needs. Word and PDF need only the Python packages.

| Optional tool | What it adds |
| --- | --- |
| LibreOffice (`soffice`) | Fills the Word table of contents, the DOCX page-limit check, PDF of a deck |
| Poppler (`pdftoppm`, `pdftotext`, `pdftohtml`) | PNG page previews, better PDF text extraction, structured PDF import |
| Tesseract | OCR of scanned PDFs (`--ocr`) and diagram import with `--recognise` |

Install what you need with your system's package manager and run `doctor` again.
[Tech stack](../concepts/stack.md) lists every library and tool.

## Optional extras

```bash
uv sync --extra mcp      # the MCP server for coding agents (docforge mcp)
uv sync --extra xlsx     # tables read from spreadsheets
uv sync --extra vision   # diagram import from a PNG or JPG (--recognise, with Tesseract)
```

## Cloud icons

Cloud icon packs are never bundled. Download them once, after reading and accepting their
vendors' terms:

```bash
uv run docforge icons sync aws --accept-terms    # also azure, gcp, k8s
```

Next: [Quickstart](quickstart.md).
