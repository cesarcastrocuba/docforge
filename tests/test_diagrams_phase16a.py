"""Diagrams phase 16a: the tool places grid elements (R1) and cuts crossings (R2)."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from docforge.cli import app

FIXTURES = Path(__file__).parent / "fixtures" / "diagrams"
PHASE16 = FIXTURES / "phase16"
runner = CliRunner()


def _source(name: str) -> str:
    return (PHASE16 / name).read_text(encoding="utf-8")


# R1: placement with the flow convention.


# R1: --suggest and --write.


def test_suggest_prints_and_write_rewrites_a_draft(tmp_path: Path):
    block = _source("r1-clinic-unplaced.yaml")
    draft = tmp_path / "draft.md"
    draft.write_text(f"# Notes\n\nText.\n\n```diagram\n{block}```\n\nAfter.\n", encoding="utf-8")

    printed = runner.invoke(app, ["diagram", str(draft), "--suggest"])
    assert printed.exit_code == 0, printed.output
    assert "at: [0, 0]" in printed.stdout
    assert "at:" not in draft.read_text(encoding="utf-8")

    written = runner.invoke(app, ["diagram", str(draft), "--write"])
    assert written.exit_code == 0, written.output
    once = draft.read_text(encoding="utf-8")
    assert once.startswith("# Notes\n\nText.\n\n```diagram\n")
    assert once.endswith("```\n\nAfter.\n")
    assert once.count("at: [") == 7

    again = runner.invoke(app, ["diagram", str(draft), "--write"])
    assert again.exit_code == 0, again.output
    assert draft.read_text(encoding="utf-8") == once
    assert "nothing to write" in again.output


def test_write_keeps_an_indented_block_indented(tmp_path: Path):
    draft = tmp_path / "draft.md"
    draft.write_text(
        "- item\n\n  ```diagram\n  type: c4-context\n  layout: grid\n  elements:\n"
        "    - {id: a, kind: person, label: Alpha, description: Reads}\n  ```\n",
        encoding="utf-8",
    )
    result = runner.invoke(app, ["diagram", str(draft), "--write"])

    assert result.exit_code == 0, result.output
    assert "    - {id: a, kind: person, label: Alpha, description: Reads, at: [0, 0]}\n  ```" in (
        draft.read_text(encoding="utf-8")
    )


# R2: fewer crossings by placement.
