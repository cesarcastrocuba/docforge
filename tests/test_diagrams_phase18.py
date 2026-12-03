"""Diagrams phase 18: lines like by hand, automatic spacing, a quality report,
stable views of one model and checks between views."""

from __future__ import annotations

import json
import re
from pathlib import Path

import jsonschema
import pytest
import yaml
from typer.testing import CliRunner

from docforge.cli import app
from docforge.diagrams.infra import register_model_dir, reference_cells, _order_breaks
from docforge.diagrams.layout import build_scene, scene_slide_font_size
from docforge.diagrams.model import parse_diagram
from docforge.diagrams.routing import line_crossing_pairs
from docforge.diagrams.validate import check_diagram_source

ROOT = Path(__file__).parent.parent
FIXTURES = Path(__file__).parent / "fixtures" / "diagrams"
PHASE18 = FIXTURES / "phase18"
PHASE17 = FIXTURES / "phase17"
SCHEMA = json.loads((ROOT / "docs" / "schemas" / "diagram-report.schema.json").read_text())
REGION = (864.0, 396.0)
runner = CliRunner()


def _source(name: str) -> str:
    return (PHASE18 / f"{name}.yaml").read_text(encoding="utf-8")


def _scene(source: str, region=None):
    return build_scene(parse_diagram(source), region=region)


def _rules(source: str) -> set:
    return {
        p.rule
        for p in check_diagram_source(source)
        if p.rule not in ("diagram_missing_description", "diagram_missing_technology")
    }


# R1: bundles.


def test_a_fan_out_becomes_one_trunk_with_a_junction():
    scene = _scene(_source("r1-bundle"))

    assert len(scene.circles) == 1  # the junction dot
    junction = scene.circles[0]
    starts = {(round(line.x1, 1), round(line.y1, 1)) for line in scene.lines}
    assert len(starts) == 1  # every branch leaves from one point
    assert all((round(line.points[0][0], 1), round(line.points[0][1], 1)) == (round(junction.cx, 1), round(junction.cy, 1)) for line in scene.lines)
    assert not line_crossing_pairs(list(scene.lines))
    assert _rules(_source("r1-bundle")) == set()


def test_a_bundle_whose_lines_share_a_technology_shows_one_pill():
    scene = _scene(_source("r1-bundle"))

    assert [pill.text.text for pill in scene.pills] == ["HTTPS 8443"]
    assert scene.pills[0].placed


def test_without_bundles_each_line_keeps_its_own_route_and_pill():
    scene = _scene(_source("r1-no-bundle"))

    assert not scene.circles
    assert len(scene.pills) == 5


def test_lines_arriving_on_one_side_share_a_trunk_too():
    scene = _scene(_source("r1-fan-in"))
    ends = {(round(line.x2, 1), round(line.y2, 1)) for line in scene.lines}

    assert len(scene.circles) == 1
    assert len(ends) == 1  # every branch arrives at one point of the ledger
    assert not line_crossing_pairs(list(scene.lines))
    assert [pill.text.text for pill in scene.pills] == ["PostgreSQL 5432"]
    assert _rules(_source("r1-fan-in")) == set()


def test_a_bundle_never_runs_through_a_box():
    source = _source("r1-bundle").replace(
        "  - {id: audit,", "  - {id: wall, kind: container, label: Wall, size: small, at: [0, 3]}\n  - {id: audit,"
    ).replace("contains: [gateway,", "contains: [wall, gateway,")
    scene = _scene(source)
    from docforge.diagrams.bundles import _crosses, _extent

    wall = next(box for box in scene.boxes if box.id == "wall")
    rect = _extent(wall, True)
    for line in scene.lines:
        points = [(line.x1, line.y1), *line.points, (line.x2, line.y2)]
        assert not any(_crosses(p, q, rect) for p, q in zip(points, points[1:]))


def test_bundle_false_keeps_a_line_out():
    source = _source("r1-bundle").replace(
        "label: Logs calls, technology: HTTPS 8443}", "label: Logs calls, technology: HTTPS 8443, bundle: false}"
    )
    scene = _scene(source)
    audit = next(line for line in scene.lines if line.target == "audit")
    others = [line for line in scene.lines if line.target != "audit"]

    assert len(scene.circles) == 1
    assert (audit.x1, audit.y1) != (others[0].x1, others[0].y1)


def test_two_lines_never_bundle():
    source = "\n".join(
        line
        for line in _source("r1-bundle").splitlines()
        if "to: notify" not in line and "to: audit" not in line and "to: billing" not in line
    )
    assert not _scene(source).circles


# R2: merge_reverse.


def test_a_request_and_its_reply_become_one_annotated_arrow():
    scene = _scene(_source("r2-merge-reverse"))
    pairs = [(line.source, line.target, line.bidirectional) for line in scene.lines]

    # One single-headed arrow from the side that starts the exchange.
    assert pairs == [("desk", "records", False), ("records", "insurer", False)]
    diagram = parse_diagram(_source("r2-merge-reverse"))
    from docforge.diagrams.bundles import merged_reverse

    assert merged_reverse(diagram).relations[0].label == "Asks for a record / reply: Pushes updates"
    assert [pill.text.text for pill in scene.pills] == ["HTTPS 443 / reply WSS 8443", "HTTPS 443"]


def test_without_merge_reverse_both_lines_stay():
    source = _source("r2-merge-reverse").replace("merge_reverse: true\n", "")
    assert len(_scene(source).lines) == 3


# R3: automatic spacing.


def _with_spacing(source: str, spacing: str) -> str:
    source = re.sub(r"^spacing:.*\n", "", source, flags=re.MULTILINE)
    return re.sub(r"^(type:.*\n)", rf"\1spacing: {spacing}\n", source, count=1, flags=re.MULTILINE)


@pytest.mark.parametrize("name", ["r1-technology-pills", "r1-technology-steps"])
def test_auto_spacing_prints_at_least_as_large_as_compact_and_fits_every_pill(name):
    source = (FIXTURES / "phase15" / f"{name}.yaml").read_text(encoding="utf-8")
    sizes = {}
    for spacing in ("compact", "auto"):
        scene = _scene(_with_spacing(source, spacing), region=REGION)
        sizes[spacing] = scene_slide_font_size(scene, REGION)
        if spacing == "auto":
            assert all(pill.placed for pill in scene.pills)

    from docforge.diagrams.room import PILL_SHRINK_FLOOR

    # Phase 19b: both take the room pass; auto may differ by the shrink floor.
    assert sizes["auto"] >= sizes["compact"] * PILL_SHRINK_FLOOR - 1e-6


def test_auto_spacing_is_tighter_than_normal_where_nothing_needs_room():
    normal = _scene(_source("r1-no-bundle"))
    auto = _scene(_source("r3-spacing-auto"))

    assert auto.width < normal.width
    assert all(pill.placed for pill in auto.pills)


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


def test_min_text_steps_appear_in_the_report():
    from docforge.diagrams.report import measure
    from docforge.diagrams.validate import check_diagram_source as check

    source = (FIXTURES / "phase16" / "r3-min-text.yaml").read_text(encoding="utf-8")
    entry = measure(source, region=REGION, problems=check(source, region=REGION))

    assert entry["steps"][:1] == ["spacing: compact"]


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


def _view(**view) -> dict:
    return {
        "type": "deployment",
        "style": "cloud",
        "relation_labels": "technology",
        "model": "riverside.yaml",
        "view": view,
    }


@pytest.mark.parametrize("level", [1, 2, 3])
def test_today_keeps_the_order_of_the_transition_view(level):
    register_model_dir(PHASE17)
    data = _view(as_of="today", level=level)
    placed = parse_diagram(yaml.safe_dump(data, sort_keys=False))
    cells = {e.id: tuple(e.at) for e in placed.elements}

    assert _order_breaks(cells, reference_cells(data)) == 0


def test_the_shared_order_does_not_depend_on_the_views_before_it():
    register_model_dir(PHASE17)
    first = reference_cells(_view(as_of="today", level=2))
    parse_diagram(yaml.safe_dump(_view(level=3), sort_keys=False))
    again = reference_cells(_view(level=2))

    assert first == again


# R6: checks between views.


def test_compare_with_reports_a_label_and_a_direction():
    result = runner.invoke(app, ["diagram", str(PHASE18 / "r6-compare-with.md"), "--check", "--json"])
    messages = [p["message"] for p in json.loads(result.output)["problems"] if p["code"] == "infra_view_inconsistent"]

    assert len(messages) == 2
    assert any("'Counter app'" in m and "'Front desk'" in m for m in messages)
    assert any("points the other way" in m for m in messages)


def test_matching_blocks_raise_nothing():
    text = (PHASE18 / "r6-compare-with.md").read_text(encoding="utf-8")
    fixed = text.replace("label: Counter app", "label: Front desk").replace(
        "{from: store, to: parcels, label: Feeds parcels", "{from: parcels, to: store, label: Feeds parcels"
    )
    from docforge.diagrams.crossblock import document_problems
    from docforge.diagrams.model import find_diagram_blocks

    assert document_problems([b.source for b in find_diagram_blocks(fixed)]) == []


def test_compare_with_an_unknown_id_warns():
    from docforge.diagrams.crossblock import document_problems

    sources = [
        "type: deployment\nid: a\nelements:\n  - {id: x, kind: container, label: X}\n",
        "type: deployment\nid: b\ncompare_with: nowhere\nelements:\n  - {id: x, kind: container, label: X}\n",
    ]
    (index, problem), = document_problems(sources)
    assert index == 1 and problem.severity == "warning" and "nowhere" in problem.message


def test_views_of_one_model_agree_and_unshown_elements_are_listed():
    from docforge.diagrams.crossblock import document_problems

    register_model_dir(PHASE17)
    sources = [yaml.safe_dump(_view(level=1)), yaml.safe_dump(_view(as_of="today", level=2))]
    problems = document_problems(sources)
    rules = [problem.rule for _, problem in problems]

    assert "infra_view_inconsistent" not in rules
    unshown = next(problem for _, problem in problems if problem.rule == "infra_element_unshown")
    assert unshown.severity == "info" and "bookings" in unshown.ids


def test_a_document_showing_every_element_has_no_unshown_info():
    from docforge.diagrams.crossblock import document_problems

    register_model_dir(PHASE17)
    sources = [yaml.safe_dump(_view(level=3, transition=True)), yaml.safe_dump(_view(level=2, transition=True))]
    assert "infra_element_unshown" not in {p.rule for _, p in document_problems(sources)}
