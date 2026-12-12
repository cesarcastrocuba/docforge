"""R7 and R12: Markdown and Quarto as DocForge drafts, with provenance."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from docforge import api
from docforge.cli import app
from docforge.packs import clear_cache


def _png() -> bytes:
    import io

    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (4, 4), "white").save(buffer, format="PNG")
    return buffer.getvalue()


PNG = _png()

ADR_MD = """---
title: Use a queue for bakery orders
date: 2026-10-01
---

# Context and Problem Statement

The invented bakery takes orders by phone and loses some at peak hours.[^calls]

![Order flow](img/flow.png "Flow")

| Option | Cost |
| --- | --- |
| Queue | Low |

```python
print("kept as code")
```

# Considered Options

- Queue
- Shared spreadsheet

[^calls]: Invented call log, October 2026.
"""

QUARTO = """---
title: Invented bakery operations
lang: es
---

# Introducción

::: {.callout-warning title="Ojo"}
El horno se apaga a las 22:00.
:::

![Horno](oven.png){#fig-oven fig-alt="Un horno inventado"}

Véase @fig-oven.

{{< include _extra.qmd >}}

```{python}
1 + 1
```
"""


@pytest.fixture()
def project(tmp_path: Path, monkeypatch) -> Path:
    clear_cache()
    root = tmp_path / "project"
    (root / "resources").mkdir(parents=True)
    (root / "workspace").mkdir()
    (root / "resources" / "contact.yaml").write_text("name: Jane Doe\nemail: jane@example.com\n", encoding="utf-8")
    monkeypatch.chdir(root)
    yield root
    clear_cache()


def write_source(base: Path, name: str, text: str, images: dict) -> Path:
    base.mkdir(parents=True, exist_ok=True)
    for relative in images:
        (base / relative).parent.mkdir(parents=True, exist_ok=True)
        (base / relative).write_bytes(PNG)
    path = base / name
    path.write_text(text, encoding="utf-8")
    return path


def test_a_markdown_adr_keeps_its_content_and_gets_the_missing_sections(project: Path, tmp_path: Path):
    source = write_source(tmp_path / "src", "orders.md", ADR_MD, {"img/flow.png": 1})
    res = api.import_document(source, doc_type="adr")
    assert res.ok, res.problems
    draft = project / res.data["draft"]
    text = draft.read_text(encoding="utf-8")
    front = yaml.safe_load(text.split("---\n")[1])
    assert front["title"] == "Use a queue for bakery orders"
    assert front["doc_type"] == "adr"
    assert "| Queue | Low |" in text and 'print("kept as code")' in text
    assert "![Order flow](draft_files/flow.png)" in text
    assert (draft.parent / "draft_files" / "flow.png").read_bytes() == PNG
    # The ADR's decision outcome is required and missing: a placeholder, nothing invented.
    assert "Decision Outcome" in " ".join(res.data["added_sections"])
    assert "[TODO:" in text
    assert "Considered Options" in res.data["imported_sections"]
    assert "Invented call log, October 2026." in text and "<sup>1</sup>" in text


def test_validate_reports_the_placeholders_to_fill(project: Path, tmp_path: Path):
    source = write_source(tmp_path / "src", "orders.md", ADR_MD, {"img/flow.png": 1})
    res = api.import_document(source, doc_type="adr")
    checked = api.validate(project / res.data["draft"], generate_previews=False)
    assert "unresolved_placeholders" in {p.code for p in checked.problems}


def test_provenance_records_the_source(project: Path, tmp_path: Path):
    source = write_source(tmp_path / "src", "orders.md", ADR_MD, {"img/flow.png": 1})
    res = api.import_document(source, doc_type="adr")
    record = yaml.safe_load((project / res.data["draft"]).with_name("provenance.yaml").read_text(encoding="utf-8"))
    (entry,) = record["imports"]
    assert entry["source"] == "orders.md" and entry["format"] == "markdown"
    assert len(entry["sha256"]) == 64
    assert entry["images"] == ["draft_files/flow.png"]
    assert entry["added_sections"]


def test_a_quarto_chapter_maps_callouts_figures_and_keeps_quarto_only_syntax(project: Path, tmp_path: Path):
    source = write_source(tmp_path / "src", "ops.qmd", QUARTO, {"oven.png": 1})
    res = api.import_document(source, doc_type="generic", to=project / "workspace" / "generic" / "ops")
    assert res.ok, res.problems
    text = (project / "workspace" / "generic" / "ops" / "draft.md").read_text(encoding="utf-8")
    assert "> [!WARNING] Ojo" in text and "> El horno se apaga a las 22:00." in text
    assert "![Horno](draft_files/oven.png){#fig-oven} <!-- fig-alt: Un horno inventado -->" in text
    assert "Véase @fig-oven." in text
    assert "```text\n{{< include _extra.qmd >}}\n```" in text
    assert "```python\n1 + 1\n```" in text
    codes = [p.code for p in res.problems]
    assert codes.count("import_unsupported") == 2
    assert not (project / "workspace" / "generic" / "ops-1").exists()


def test_a_remote_image_is_not_downloaded(project: Path, tmp_path: Path):
    source = write_source(tmp_path / "src", "remote.md", "# Intro\n\n![x](https://example.com/x.png)\n", {})
    res = api.import_document(source, doc_type="generic")
    assert "import_remote_image" in {p.code for p in res.problems}
    assert "https://example.com/x.png" in (project / res.data["draft"]).read_text(encoding="utf-8")


def test_the_cli_writes_the_draft_and_refuses_to_overwrite(project: Path, tmp_path: Path):
    source = write_source(tmp_path / "src", "orders.md", ADR_MD, {"img/flow.png": 1})
    target = project / "workspace" / "adr" / "orders-imported"
    first = CliRunner().invoke(app, ["import", str(source), "--type", "adr", "--to", str(target)])
    assert first.exit_code == 0, first.output
    assert (target / "draft.md").is_file()
    again = CliRunner().invoke(app, ["import", str(source), "--type", "adr", "--to", str(target)])
    assert again.exit_code != 0 and "overwrite" in again.output


def test_validate_shows_where_the_draft_came_from(project: Path, tmp_path: Path):
    source = write_source(tmp_path / "src", "orders.md", ADR_MD, {"img/flow.png": 1})
    res = api.import_document(source, doc_type="adr")
    checked = api.validate(project / res.data["draft"], generate_previews=False)
    (info,) = [p for p in checked.problems if p.code == "import_provenance"]
    assert info.severity == "info" and "orders.md (markdown" in info.message


def test_the_release_inputs_include_the_import_record(project: Path, tmp_path: Path):
    from docforge.provenance import collect_inputs
    from docforge.renderers.base import parse_draft_markdown

    source = write_source(tmp_path / "src", "orders.md", ADR_MD, {"img/flow.png": 1})
    draft = project / api.import_document(source, doc_type="adr").data["draft"]
    inputs = collect_inputs(draft, parse_draft_markdown(draft, root=project))
    assert any(str(path).endswith("provenance.yaml") for path in inputs)
