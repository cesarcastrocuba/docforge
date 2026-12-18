"""Diagrams phase 13a: sized grid tracks, spans, hidden labels and line kinds."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from docforge.cli import app


def test_diagram_check_reports_the_unknown_line_with_its_line_number(tmp_path: Path):
    draft = tmp_path / "draft.md"
    draft.write_text(
        "Intro\n\n```diagram\n"
        "type: c4-context\n"
        "layout: grid\n"
        "elements:\n"
        "  - {id: a, kind: system, label: A, at: [0, 0]}\n"
        "  - {id: b, kind: system, label: B, at: [0, 1]}\n"
        "relations:\n"
        "  - {from: a, to: b, label: Sends data to, line: missing}\n"
        "```\n",
        encoding="utf-8",
    )
    result = CliRunner().invoke(app, ["diagram", str(draft), "--check"])
    assert result.exit_code == 1
    assert "line 3" in result.output
    assert "diagram_syntax" in result.output
    assert "missing" in result.output
