"""Diagrams phase 13b: the flow arrangement."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from docforge.cli import app

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "diagrams"
PHASE13 = FIXTURES / "phase13"
APPLICATION = PHASE13 / "application-flow.yaml"


def fixture(path: Path) -> str:
    return path.read_text(encoding="utf-8")


# Parsing and geometry


# Reading order: inputs left, main line right, extras below


# Score: flow is never meaningfully worse than layers


# Defaults and serialisation


# Printing size on the deck content region


def test_diagram_check_accepts_a_flow_diagram(tmp_path: Path):
    draft = tmp_path / "draft.md"
    draft.write_text(
        "Intro\n\n```diagram\n" + fixture(APPLICATION) + "```\n",
        encoding="utf-8",
    )
    result = CliRunner().invoke(app, ["diagram", str(draft), "--check"])
    assert result.exit_code == 0, result.output


# Review 2: no two relations share a corridor, and a spanned cloud element
# attaches its lines to its icon + label group.
