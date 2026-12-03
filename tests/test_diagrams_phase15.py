"""Diagrams phase 15: diagrams that read like a hand-drawn view (R9)."""

from __future__ import annotations

from pathlib import Path

from docforge.diagrams.layout import SceneLine, build_scene, line_points
from docforge.diagrams.model import parse_diagram
from docforge.diagrams.routing import (
    line_crossing_count,
    line_crossing_pairs,
    lines_cross,
)
from docforge.diagrams.validate import check_diagram, check_diagram_source

FIXTURES = Path(__file__).parent / "fixtures" / "diagrams"
PHASE13 = FIXTURES / "phase13"
PHASE14 = FIXTURES / "phase14"
PHASE15 = FIXTURES / "phase15"


def _line(
    source: str, target: str, start: tuple[float, float], end: tuple[float, float], *points
) -> SceneLine:
    return SceneLine(
        source=source,
        target=target,
        x1=start[0],
        y1=start[1],
        x2=end[0],
        y2=end[1],
        points=tuple(points),
    )


def _source(path: Path) -> str:
    return path.read_text(encoding="utf-8")


# R9: the crossing metric.


def test_two_lines_that_cross_are_counted():
    horizontal = _line("a", "b", (0.0, 10.0), (100.0, 10.0))
    vertical = _line("c", "d", (50.0, 0.0), (50.0, 100.0))

    assert lines_cross(horizontal, vertical)
    assert line_crossing_pairs([horizontal, vertical]) == [(horizontal, vertical)]
    assert line_crossing_count(horizontal, [vertical]) == 1


def test_lines_that_share_a_box_or_touch_do_not_cross():
    left = _line("hub", "alpha", (0.0, 10.0), (40.0, 10.0))
    right = _line("hub", "beta", (0.0, 20.0), (40.0, 20.0))
    # A run that stops on another line touches it instead of crossing it.
    touching = _line("c", "d", (20.0, 0.0), (20.0, 10.0))
    # Two runs along one track read as a single line.
    collinear = _line("e", "f", (10.0, 10.0), (90.0, 10.0))

    assert not lines_cross(left, right)
    assert not lines_cross(left, touching)
    assert not lines_cross(left, collinear)


def test_a_bend_of_one_line_is_not_a_crossing_of_its_own_segments():
    bent = _line("a", "b", (0.0, 0.0), (100.0, 50.0), (100.0, 0.0))

    assert line_crossing_pairs([bent]) == []


def test_the_crossing_count_is_reported_as_an_info_problem():
    source = _source(PHASE13 / "application-grid.yaml")
    scene = build_scene(parse_diagram(source), caption=False)
    expected = len(line_crossing_pairs(scene.lines))

    problems = [
        problem
        for problem in check_diagram_source(source)
        if problem.rule == "diagram_line_crossings"
    ]

    assert expected > 0
    assert len(problems) == 1
    assert problems[0].severity == "info"
    assert f"{expected} relation crossings" in problems[0].message


def test_a_default_diagram_reports_no_crossing_count():
    source = """
type: c4-context
title: t
layout: grid
elements:
  - {id: a, kind: system, label: A, at: [0, 0]}
  - {id: b, kind: system, label: B, at: [0, 1]}
relations:
  - {from: a, to: b, label: Sends data to}
"""

    rules = [problem.rule for problem in check_diagram_source(source)]

    assert "diagram_line_crossings" not in rules


def test_a_default_diagram_with_crossing_lines_reports_nothing():
    source = """
type: c4-context
title: t
layout: grid
elements:
  - {id: a, kind: system, label: A, at: [0, 0]}
  - {id: b, kind: system, label: B, at: [1, 1]}
  - {id: c, kind: system, label: C, at: [1, 0]}
  - {id: d, kind: system, label: D, at: [0, 1]}
relations:
  - {from: a, to: b, label: Sends data to}
  - {from: c, to: d, label: Sends data to}
"""
    diagram = parse_diagram(source)
    scene = build_scene(diagram, caption=False)

    assert line_crossing_pairs(scene.lines), "the fixture must really cross"
    assert "diagram_line_crossings" not in [
        problem.rule for problem in check_diagram(diagram)
    ]


def test_line_kinds_alone_do_not_switch_the_crossing_count_on():
    """`lines:` and `step:` keep the historical layout, and its check output."""
    source = """
type: deployment
title: t
style: cloud
layout: grid
lines:
  egress: {label: Internet egress, tone: warning}
elements:
  - {id: a, kind: container, label: A, technology: Go, at: [0, 0]}
  - {id: b, kind: container, label: B, technology: Go, at: [1, 1]}
  - {id: c, kind: container, label: C, technology: Go, at: [1, 0]}
  - {id: d, kind: container, label: D, technology: Go, at: [0, 1]}
relations:
  - {from: a, to: b, label: Sends data to, line: egress, step: 1}
  - {from: c, to: d, label: Sends data to, step: 2}
"""
    diagram = parse_diagram(source)

    assert "diagram_line_crossings" not in [
        problem.rule for problem in check_diagram(diagram)
    ]


# R9: the router draws fewer crossings.


def _hub_fixture():
    return parse_diagram(_source(PHASE15 / "r9-fewer-crossings.yaml"))


def _hub_lines():
    scene = build_scene(_hub_fixture(), caption=False)
    return scene, {f"{line.source}->{line.target}": line for line in scene.lines}


def test_r9_repro_draws_no_crossing_between_its_relations():
    scene, _ = _hub_lines()

    assert line_crossing_pairs(scene.lines) == []


def test_r9_repro_reports_no_crossing_count():
    source = _source(PHASE15 / "r9-fewer-crossings.yaml")

    assert "diagram_line_crossings" not in [
        problem.rule for problem in check_diagram_source(source)
    ]


def test_r9_attachments_on_one_side_follow_the_other_ends():
    scene, lines = _hub_lines()
    hub = next(box for box in scene.boxes if box.id == "hub")
    attachments = []
    for key in ("hub->alpha", "hub->beta", "hub->gamma", "hub->idp"):
        line = lines[key]
        points = line_points(line)
        if abs(points[0][0] - hub.x) < 0.5:
            other = points[-1]
            attachments.append((points[0][1], other[1], key))
    attachments.sort()

    assert len(attachments) >= 3, attachments
    other_ends = [item[1] for item in attachments]
    assert other_ends == sorted(other_ends), attachments


def test_r9_no_two_lines_share_a_corridor():
    from docforge.diagrams.layout import lines_share_corridor

    scene, _ = _hub_lines()

    for index, first in enumerate(scene.lines):
        for second in scene.lines[index + 1 :]:
            assert not lines_share_corridor(first, second), (
                (first.source, first.target),
                (second.source, second.target),
            )


def test_r9_an_alternative_side_avoids_a_crossing():
    from docforge.diagrams.routing import reduce_line_crossings

    crossing = _line("hub", "a", (0.0, 10.0), (100.0, 10.0))
    blocker = _line("hub", "b", (50.0, 0.0), (50.0, 100.0))
    detour = _line("hub", "a", (0.0, 10.0), (100.0, 10.0), (0.0, 0.0), (100.0, 0.0))

    def route(line, others, bends):
        return detour

    repaired = reduce_line_crossings([crossing, blocker], route)

    assert repaired[0] == detour
    assert not lines_cross(repaired[0], repaired[1])


def test_r9_a_long_detour_is_refused():
    from docforge.diagrams.routing import reduce_line_crossings

    crossing = _line("hub", "a", (0.0, 10.0), (100.0, 10.0))
    blocker = _line("hub", "b", (50.0, 0.0), (50.0, 100.0))
    long_detour = _line(
        "hub", "a", (0.0, 10.0), (100.0, 10.0), (0.0, 300.0), (100.0, 300.0)
    )

    repaired = reduce_line_crossings(
        [crossing, blocker], lambda line, others, bends: long_detour
    )

    assert repaired[0] == crossing


def test_r9_a_corridor_another_line_draws_is_refused():
    from docforge.diagrams.routing import reduce_line_crossings

    crossing = _line("hub", "a", (0.0, 10.0), (100.0, 10.0))
    blocker = _line("hub", "b", (50.0, 0.0), (50.0, 100.0))
    shared = _line("other", "c", (0.0, 20.0), (100.0, 20.0))
    detour = _line("hub", "a", (0.0, 10.0), (100.0, 10.0), (0.0, 20.0), (100.0, 20.0))

    repaired = reduce_line_crossings(
        [crossing, blocker, shared], lambda line, others, bends: detour
    )

    assert repaired[0] == crossing

# R9 cost control: the ordering pass only pays for a route when a crossing is at
# stake. A wide phase 15 grid makes one visibility search per attachment expensive
# (the merge of the phase 15 geometry with this unit), so a group whose lines
# cross nothing keeps its ordered points without asking the router.


def _hub_side_lines(*extra: SceneLine) -> list[SceneLine]:
    return [
        _line("hub", "a", (40.0, 100.0), (40.0, 220.0)),
        _line("hub", "b", (44.0, 100.0), (44.0, 220.0)),
        *extra,
    ]


def test_r9_ordering_without_a_crossing_does_not_route():
    from docforge.diagrams.routing import order_side_attachments

    asked: list[int] = []

    def reroute(constrained, index):
        asked.append(index)
        return constrained

    ordered = order_side_attachments(
        _hub_side_lines(),
        {"hub": (0.0, 0.0, 100.0, 100.0)},
        valid=lambda candidate: True,
        reroute=reroute,
    )

    assert asked == []
    assert [line.x1 for line in ordered] == [38.0, 46.0]


def test_r9_ordering_with_a_crossing_still_asks_the_router():
    from docforge.diagrams.routing import order_side_attachments

    asked: list[int] = []

    def reroute(constrained, index):
        asked.append(index)
        return constrained

    ordered = order_side_attachments(
        _hub_side_lines(_line("c", "d", (20.0, 150.0), (60.0, 150.0))),
        {"hub": (0.0, 0.0, 100.0, 100.0)},
        valid=lambda candidate: True,
        reroute=reroute,
    )

    assert asked == [0, 1]
    assert [line.x1 for line in ordered[:2]] == [38.0, 46.0]
