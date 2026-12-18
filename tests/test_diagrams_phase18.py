"""Diagrams phase 18: lines like by hand, automatic spacing, a quality report,
stable views of one model and checks between views."""

from __future__ import annotations

import json
import re
from pathlib import Path

import jsonschema
import pytest
from diagramforge.layout import build_scene
from diagramforge.model import parse_diagram
from diagramforge.report import REPORT_SCHEMA
from typer.testing import CliRunner

from docforge.cli import app

ROOT = Path(__file__).parent.parent
FIXTURES = Path(__file__).parent / "fixtures" / "diagrams"
PHASE18 = FIXTURES / "phase18"
SCHEMA = json.loads(REPORT_SCHEMA.read_text(encoding="utf-8"))
runner = CliRunner()


def _source(name: str) -> str:
    return (PHASE18 / f"{name}.yaml").read_text(encoding="utf-8")


# R1: bundles.


# R2: merge_reverse.


# R3: automatic spacing.


# R4: the quality report.


def test_the_report_prints_every_metric_and_writes_nothing(tmp_path: Path):
    target = tmp_path / "fan.yaml"
    target.write_text(_source("r1-bundle"), encoding="utf-8")
    result = runner.invoke(app, ["diagram", str(target), "--report"])

    assert result.exit_code == 0, result.output
    for metric in ("smallest text", "crossings", "bends total", "bends max", "line length", "pills hidden", "pills shortened", "whitespace balance"):
        assert metric in result.output
    assert sorted(p.name for p in tmp_path.iterdir()) == ["fan.yaml"]


def test_the_json_report_matches_its_schema():
    result = runner.invoke(app, ["diagram", str(PHASE18 / "r1-bundle.yaml"), "--report", "--json"])
    data = json.loads(result.output)["data"]

    jsonschema.validate(data, SCHEMA)
    entry = data["diagrams"][0]
    assert entry["crossings"] == 0 and entry["pills_hidden"] == 0


def test_a_baseline_shows_the_deltas(tmp_path: Path):
    saved = tmp_path / "before.json"
    before = runner.invoke(app, ["diagram", str(PHASE18 / "r1-no-bundle.yaml"), "--report", "--json"])
    saved.write_text(before.output, encoding="utf-8")
    after = runner.invoke(
        app, ["diagram", str(PHASE18 / "r3-spacing-auto.yaml"), "--report", "--json", "--baseline", str(saved)]
    )
    data = json.loads(after.output)["data"]

    jsonschema.validate(data, SCHEMA)
    assert "delta" in data["diagrams"][0]
    text = runner.invoke(
        app, ["diagram", str(PHASE18 / "r3-spacing-auto.yaml"), "--report", "--baseline", str(saved)]
    ).output
    assert re.search(r"line length: [0-9.]+ \([+-]", text)


@pytest.mark.parametrize(
    "path",
    sorted(
        p
        for phase in ("phase13", "phase15", "phase16", "phase18")
        for p in (FIXTURES / phase).glob("*.yaml")
    ),
    ids=lambda p: f"{p.parent.name}/{p.stem}",
)
def test_the_report_runs_on_every_phase_13_to_18_fixture(path: Path):
    result = runner.invoke(app, ["diagram", str(path), "--report", "--json"])
    data = json.loads(result.output)["data"]

    jsonschema.validate(data, SCHEMA)


def test_the_report_changes_no_output(tmp_path: Path):
    source = _source("r1-bundle")
    before = build_scene(parse_diagram(source))
    runner.invoke(app, ["diagram", str(PHASE18 / "r1-bundle.yaml"), "--report"])
    after = build_scene(parse_diagram(source))

    assert before.lines == after.lines and before.pills == after.pills


# R5: stable views.


# R6: checks between views.


def test_compare_with_reports_a_label_and_a_direction():
    result = runner.invoke(app, ["diagram", str(PHASE18 / "r6-compare-with.md"), "--check", "--json"])
    messages = [p["message"] for p in json.loads(result.output)["problems"] if p["code"] == "infra_view_inconsistent"]

    assert len(messages) == 2
    assert any("'Counter app'" in m and "'Front desk'" in m for m in messages)
    assert any("points the other way" in m for m in messages)
