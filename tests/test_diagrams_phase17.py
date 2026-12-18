"""Diagrams phase 17: one infrastructure model, several views."""

from __future__ import annotations

from pathlib import Path

import pytest
from diagramforge.infra import (
    register_model_dir,
)
from typer.testing import CliRunner

from docforge.cli import app

PHASE17 = Path(__file__).parent / "fixtures" / "diagrams" / "phase17"
MODEL = (PHASE17 / "riverside.yaml").read_text(encoding="utf-8")
runner = CliRunner()


@pytest.fixture(autouse=True)
def _model_dir():
    register_model_dir(PHASE17)


# R1: the model.


# R2: views by level, with no element written twice.


# R3: aggregation.


# R4: focus.


# R5: states and transition.


# R6: checks.


# Equivalence: a view is exactly the hand-written block.


# Drafts: an inline model, and a model file next to the draft.


def test_an_inline_model_feeds_the_views_of_its_draft(tmp_path: Path):
    model = MODEL.replace("id: riverside", "id: inline-estate")
    draft = tmp_path / "draft.md"
    draft.write_text(
        "# Estate\n\n```diagram\n" + model + "```\n\n"
        "```diagram\ntype: deployment\nstyle: cloud\nmodel: inline-estate\nview: {level: 1}\n```\n",
        encoding="utf-8",
    )
    result = runner.invoke(app, ["diagram", str(draft), "-o", str(tmp_path / "svg")])

    assert result.exit_code == 0, result.output
    written = sorted(path.name for path in (tmp_path / "svg").glob("*.svg"))
    assert written == ["draft-diagram-2.svg"]  # the model block draws nothing


def test_a_model_file_is_found_next_to_the_draft(tmp_path: Path):
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "estate.yaml").write_text(MODEL, encoding="utf-8")
    draft = tmp_path / "draft.md"
    draft.write_text(
        "# Estate\n\n```diagram\ntype: deployment\nstyle: cloud\nrelation_labels: technology\n"
        "model: models/estate.yaml#riverside\nview: {level: 1}\n```\n",
        encoding="utf-8",
    )
    result = runner.invoke(app, ["diagram", str(draft), "--check"])

    assert result.exit_code == 0, result.output
