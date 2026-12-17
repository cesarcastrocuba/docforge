"""Diagrams phase 14 review 1: frame icons and routes the checks accept.

Both faults were found on a real deck the fixtures did not cover: a compact
frame header with an icon raised ``NameError`` (the geometry used
``FRAME_ICON_GAP`` without importing it), and the cloud router drew a route its
own ``check_diagram`` rejects (a forced orthogonal relation hugging the border
of its source box).
"""

from __future__ import annotations

import shutil
from pathlib import Path

from support import builtin_templates
from typer.testing import CliRunner

from docforge.cli import app

PHASE14 = Path(__file__).parent / "fixtures" / "diagrams" / "phase14"
ICON_FIXTURE = PHASE14 / "review1-frame-icons.yaml"
runner = CliRunner()


# R1 of the review: a compact frame header with an icon must not crash.


def _write_icon_deck(project: Path) -> Path:
    templates = project / "templates" / "presentation"
    templates.mkdir(parents=True, exist_ok=True)
    shutil.copy2(
        builtin_templates() / "presentation" / "base.pptx",
        templates / "base.pptx",
    )
    folder = project / "workspace" / "presentation" / "frame-icons"
    folder.mkdir(parents=True, exist_ok=True)
    diagram = ICON_FIXTURE.read_text(encoding="utf-8").strip()
    body = (
        "---\n"
        "title: 'Frame icons'\n"
        "doc_type: 'presentation'\n"
        "language: 'en'\n"
        "template: 'modern'\n"
        "---\n\n"
        "<!-- layout: content -->\n"
        "# Reading room network\n\n"
        "- Nested frames carry their own icons\n\n"
        "```diagram\n" + diagram + "\n```\n"
    )
    draft = folder / "draft.md"
    draft.write_text(body, encoding="utf-8")
    return folder


def test_node_icons_build_a_deck(tmp_path: Path):
    folder = _write_icon_deck(tmp_path)

    result = runner.invoke(app, ["build", str(folder)])

    assert result.exit_code == 0, result.output
    assert (folder / "draft.pptx").is_file()
    assert (folder / "draft.pdf").is_file()


# R2 of the review: the router may not draw a route `check_diagram` rejects.
