"""The samples shown on the package pages build and pass validation."""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from docforge.cli import app

ROOT = Path(__file__).resolve().parents[1]
runner = CliRunner()

SAMPLES = [
    (ROOT / "examples", "proposal/ordering-platform"),
    (ROOT / "examples", "generic/operations-report"),
    (ROOT / "examples" / "curriculum", "workspace/curriculum/example-bakeries"),
    (ROOT / "examples" / "curriculum", "workspace/cover_letter/example-bakeries"),
]


@pytest.mark.parametrize("root, folder", SAMPLES, ids=[folder for _, folder in SAMPLES])
def test_sample_builds_and_validates(root, folder, monkeypatch):
    monkeypatch.chdir(root)
    built = runner.invoke(app, ["build", folder])
    assert built.exit_code == 0, built.output
    checked = runner.invoke(app, ["validate", folder, "--json"])
    assert checked.exit_code == 0, checked.output
    assert '"level": "error"' not in checked.output
