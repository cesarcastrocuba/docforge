"""Tests for the phase 9 outline theme: palette, front-matter default, emitters."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from diagramforge.theme import (
    OUTLINE_FILL,
    OUTLINE_PALETTE,
)
from support import builtin_templates
from typer.testing import CliRunner

from docforge.cli import app
from docforge.models.document import DocumentFrontmatter
from docforge.renderers.base import DraftError, markdown_to_html, parse_draft_markdown

TEMPLATES = builtin_templates()
runner = CliRunner()


CONTAINER = """
type: c4-component
style: outline
elements:
  - {id: user, kind: person, label: Customer, description: Opens the app, at: [0, 0]}
  - {id: api, kind: container, label: API, technology: Go, description: Serves requests, at: [1, 0]}
  - {id: comp, kind: component, label: Pricing, technology: Go, description: Prices, at: [1, 1]}
  - {id: db, kind: database, label: DB, technology: SQL, at: [2, 0]}
  - {id: bus, kind: queue, label: Bus, technology: Kafka, at: [2, 1]}
  - {id: bank, kind: system, external: true, label: Bank, description: Settles, at: [0, 1]}
boundaries:
  - {id: platform, label: Platform, contains: [api, comp]}
relations:
  - {from: user, to: api, label: Sends requests to, technology: HTTPS}
  - {from: api, to: db, label: Reads and writes, technology: JDBC}
"""


# 1. Classic stays byte-identical


# 2. Outline palette


# 3. The legend follows the theme


# 4. Document default and per-diagram override


def test_markdown_to_html_applies_the_document_default_and_the_override():
    source = CONTAINER.replace("style: outline\n", "")
    container = OUTLINE_PALETTE["container"]
    default = markdown_to_html(f"```diagram\n{source}```\n", diagram_style="outline")
    assert f'fill="{OUTLINE_FILL}"' in default
    assert f'stroke="{container}"' in default
    plain = markdown_to_html(f"```diagram\n{source}```\n")
    assert 'fill="#438DD5"' in plain
    forced = markdown_to_html(
        "```diagram\n" + CONTAINER + "```\n", diagram_style="classic"
    )
    assert f'fill="{OUTLINE_FILL}"' in forced


def test_frontmatter_accepts_diagram_style():
    frontmatter = DocumentFrontmatter.model_validate(
        {"title": "A", "diagram_style": "outline"}
    )
    assert frontmatter.diagram_style == "outline"


def test_an_unknown_frontmatter_style_is_rejected_with_the_allowed_values(tmp_path: Path):
    draft = tmp_path / "draft.md"
    draft.write_text(
        "---\ntitle: A\ndoc_type: generic\ndiagram_style: neon\n---\n\nBody\n",
        encoding="utf-8",
    )
    with pytest.raises(DraftError) as error:
        parse_draft_markdown(draft, root=tmp_path)
    assert "diagram_style: Input should be 'classic', 'outline' or 'cloud'" in str(error.value)


# 5. Native emitters


# 6. CLI and integration


def test_the_cli_uses_the_draft_default_and_writes_outline_svg(tmp_path: Path):
    draft = tmp_path / "draft.md"
    draft.write_text(
        "---\ntitle: A\ndoc_type: generic\ndiagram_style: outline\n---\n\n"
        "```diagram\n" + CONTAINER.replace("style: outline\n", "") + "```\n",
        encoding="utf-8",
    )
    result = runner.invoke(
        app, ["diagram", str(draft), "-o", str(tmp_path / "out")]
    )
    assert result.exit_code == 0, result.output
    svg = (tmp_path / "out" / "draft-diagram-1.svg").read_text(encoding="utf-8")
    assert f'fill="{OUTLINE_FILL}"' in svg
    container = OUTLINE_PALETTE["container"]
    assert f'stroke="{container}"' in svg


def test_the_cli_rejects_an_unknown_draft_default(tmp_path: Path):
    draft = tmp_path / "draft.md"
    draft.write_text(
        "---\ntitle: A\ndoc_type: generic\ndiagram_style: neon\n---\n\n"
        "```diagram\n" + CONTAINER + "```\n",
        encoding="utf-8",
    )
    result = runner.invoke(app, ["diagram", str(draft)])
    assert result.exit_code == 1
    assert "Input should be 'classic', 'outline' or 'cloud'" in result.output


def test_a_draft_with_an_outline_diagram_builds_pdf_and_docx(tmp_path: Path, monkeypatch):
    root = tmp_path / "project"
    root.mkdir()
    (root / "workspace").mkdir()
    (root / "published").mkdir()
    (root / "resources").mkdir()
    shutil.copytree(TEMPLATES, root / "templates")
    monkeypatch.chdir(root)
    directory = root / "workspace" / "generic" / "sample"
    directory.mkdir(parents=True)
    draft = directory / "draft.md"
    draft.write_text(
        "---\ntitle: Outline note\ndoc_type: generic\ntemplate: modern\n"
        "language: en\ndiagram_style: outline\n---\n\n# Architecture\n\n"
        "```diagram\n" + CONTAINER.replace("style: outline\n", "") + "```\n",
        encoding="utf-8",
    )
    result = runner.invoke(
        app, ["build", str(directory), "--templates", str(root / "templates")]
    )
    assert result.exit_code == 0, result.output
    assert draft.with_suffix(".pdf").is_file()
    assert draft.with_suffix(".docx").is_file()
    import pypdf

    text = "".join(
        page.extract_text() or ""
        for page in pypdf.PdfReader(str(draft.with_suffix(".pdf"))).pages
    )
    assert "API" in text
    assert "Platform" in text


# 7. Review fixes


# 8. Phase 7 interactions


def test_a_landscape_figure_keeps_the_outline_theme():
    from diagramforge.page import page_geometry_for_template

    geometry = page_geometry_for_template(TEMPLATES / "generic" / "modern.html")
    wide = "type: c4-container\nelements:\n" + "".join(
        f"  - {{id: c{i}, kind: container, label: Service {i}, at: [0, {i}]}}\n"
        for i in range(5)
    )
    html = markdown_to_html(
        "```diagram\n" + wide + "```\n", geometry, diagram_style="outline"
    )
    assert 'class="diagram landscape"' in html
    assert f'fill="{OUTLINE_FILL}"' in html
    container = OUTLINE_PALETTE["container"]
    assert f'stroke="{container}"' in html
