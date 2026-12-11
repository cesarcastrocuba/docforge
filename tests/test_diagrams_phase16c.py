"""Diagrams phase 16c: room for pills and line lengths (R6)."""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from docforge.diagrams.layout import build_scene
from docforge.diagrams.model import parse_diagram
from docforge.diagrams.room import room_applies
from docforge.diagrams.svg import scene_to_svg
from docforge.diagrams.validate import check_diagram_source

FIXTURES = Path(__file__).parent / "fixtures" / "diagrams"
PHASE16 = FIXTURES / "phase16"
REGION = (864.0, 356.4)


def _source(name: str) -> str:
    return (PHASE16 / name).read_text(encoding="utf-8")


def _longest(line) -> float:
    points = [(line.x1, line.y1), *list(line.points or ()), (line.x2, line.y2)]
    return max(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(points, points[1:]))


def _lines(source: str, region=None) -> dict:
    scene = build_scene(parse_diagram(source), region=region)
    return {(line.source, line.target): line for line in scene.lines}, scene


def test_length_long_gives_the_longest_run_56_points():
    lines, scene = _lines(_source("r6-long-lines.yaml"))

    for pair in (("valves", "weather"), ("store", "market"), ("planner", "water")):
        assert _longest(lines[pair]) >= 56.0 - 0.5, pair
    assert all(pill.placed for pill in scene.pills)


def test_without_length_the_runs_grow_only_as_much_as_their_pill_needs():
    lines, _ = _lines(_source("r6-short-lines.yaml"))

    # Phase 19b: the pill must clear the arrowhead, so the run grows a little,
    # never by a whole cell.
    assert _longest(lines[("valves", "weather")]) < 24.0 + 16.0


def test_length_short_adds_nothing():
    short = _source("r6-long-lines.yaml").replace("length: long", "length: short")
    baseline = _source("r6-short-lines.yaml").replace(
        "label: Opens, technology: Modbus 502}",
        "label: Opens, technology: Modbus 502, length: short}",
    )
    # Both use the field, so both take the same room pass.
    assert scene_to_svg(build_scene(parse_diagram(short))) == scene_to_svg(
        build_scene(parse_diagram(baseline))
    )


def test_length_medium_is_between_short_and_long():
    medium = _source("r6-long-lines.yaml").replace("length: long", "length: medium")
    lines, _ = _lines(medium)

    assert 24.0 - 0.5 <= _longest(lines[("valves", "weather")]) < 56.0


def test_no_row_gaps_are_written_by_hand():
    assert "row_gaps" not in _source("r6-long-lines.yaml")
    assert "diagram_label_overlap" not in {
        problem.rule for problem in check_diagram_source(_source("r6-long-lines.yaml"))
    }


def test_a_pill_without_room_gets_its_gap_widened():
    # The roles fixture places its pills only once the tool widens a gap.
    source = _source("r1-roles.yaml")
    scene = build_scene(parse_diagram(source))

    assert all(pill.placed for pill in scene.pills)
    assert "diagram_label_overlap" not in {p.rule for p in check_diagram_source(source)}


def test_parallel_lines_in_one_row_leave_room_for_both_pills():
    # Phase 19c: the second line from the gateway used to hug the box border
    # and run 4 pt from its neighbour, so its pill had no room. It now slides
    # whole, stays straight 8 pt away, and both pills are placed. (A pill that
    # has no room is still reported: see phases 7 and 10a.)
    source = _source("r1-roles-inferred.yaml")
    scene = build_scene(parse_diagram(source))

    assert all(pill.placed for pill in scene.pills)
    assert "diagram_label_overlap" not in {p.rule for p in check_diagram_source(source)}


def test_widening_shrinks_a_region_only_to_place_more_pills():
    from docforge.diagrams.economy import effective_diagram
    from docforge.diagrams.layout import compose_scene, scene_slide_font_size

    from docforge.diagrams.room import PILL_SHRINK_FLOOR

    for name in ("r1-roles.yaml", "r5-pills-auto.yaml", "r2-dense-depot.yaml"):
        diagram = parse_diagram(_source(name))
        plain = compose_scene(effective_diagram(diagram), True, None, REGION)
        grown = build_scene(diagram, region=REGION)
        before, after = scene_slide_font_size(plain, REGION), scene_slide_font_size(grown, REGION)
        # Phase 19b: a slide may shrink to the floor, and only to place more pills.
        assert after >= before * PILL_SHRINK_FLOOR - 1e-6
        if after < before - 1e-6:
            placed = lambda scene: sum(pill.placed for pill in scene.pills)  # noqa: E731
            assert placed(grown) > placed(plain), name


@pytest.mark.parametrize(
    "path",
    sorted((FIXTURES / "phase15").glob("*.yaml")) + sorted((FIXTURES / "phase14").glob("*.yaml")),
    ids=lambda path: f"{path.parent.name}/{path.name}",
)
def test_earlier_fixtures_take_the_room_pass_only_for_pills(path: Path):
    diagram = parse_diagram(path.read_text(encoding="utf-8"))
    # Phase 19b: technology pills take the room pass so they clear arrowheads.
    pilled = getattr(diagram, "relation_labels", None) == "technology"
    assert room_applies(diagram) == pilled


def test_the_length_field_round_trips():
    from docforge.diagrams.model import diagram_to_yaml

    text = diagram_to_yaml(parse_diagram(_source("r6-long-lines.yaml")))

    assert text.count("length: long") == 3
