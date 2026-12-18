"""Tests for phase 5: swimlane and data flow diagrams.

Each type is parsed, validated, laid out, and drawn by all three emitters. The
fixtures live in ``tests/fixtures/diagrams/`` and the Mermaid import golden was
generated from the same public serializer the CLI uses.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import docx
import pytest
from diagramforge import (
    build_scene,
    parse_diagram,
)
from diagramforge.docx import EMU_PER_PT
from diagramforge.layout import (
    Scene,
)
from support import builtin_templates
from typer.testing import CliRunner

from docforge.cli import app

TEMPLATES = builtin_templates()
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "diagrams"
runner = CliRunner()


@pytest.fixture
def project(tmp_path: Path, monkeypatch) -> Path:
    """A disposable DocForge project, with no fixtures from workspace/ or resources/."""
    root = tmp_path / "project"
    (root / "workspace").mkdir(parents=True)
    (root / "published").mkdir()
    (root / "resources").mkdir()
    shutil.copytree(TEMPLATES, root / "templates")
    monkeypatch.chdir(root)
    return root


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def one_scene(source: str, caption: bool = True) -> Scene:
    return build_scene(parse_diagram(source), caption=caption)


# Parsing and validation


# Columns and routing


# Scene shapes


# PowerPoint


# Word


def test_a_wide_swimlane_docx_is_scaled_to_the_generic_text_width(project: Path):
    directory = project / "workspace" / "generic" / "sample"
    directory.mkdir(parents=True)
    draft = directory / "draft.md"
    draft.write_text(
        "---\ntitle: Wide swimlane\n---\n\n```diagram\n"
        + fixture("swimlane.yaml")
        + "```\n",
        encoding="utf-8",
    )
    result = runner.invoke(
        app,
        ["build", str(directory), "--templates", str(project / "templates"), "-f", "docx"],
    )
    assert result.exit_code == 0, result.output

    document = docx.Document(str(draft.with_suffix(".docx")))
    # A wide swimlane now prints on its own landscape page.
    section = document.sections[1] if len(document.sections) > 1 else document.sections[0]
    text_width = section.page_width - section.left_margin - section.right_margin
    extent = document.element.body.xpath(".//wp:extent")[0]
    assert int(extent.get("cx")) <= text_width
    # The scene margins are not part of the drawn group, so the drawing stops a
    # little short of the text width; it still uses most of it.
    assert int(extent.get("cx")) >= text_width - 40 * EMU_PER_PT
    assert one_scene(fixture("swimlane.yaml"), caption=False).width * EMU_PER_PT > text_width


# Evidence and import
