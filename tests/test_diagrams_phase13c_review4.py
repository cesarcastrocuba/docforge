"""Diagrams phase 13c review 4: the router may not reject its own route."""

from __future__ import annotations

from pathlib import Path

import pytest

from docforge.diagrams import build_scene, check_diagram, parse_diagram
from docforge.diagrams.layout import PARALLEL_SAME_LINE, line_points

PHASE13 = Path(__file__).resolve().parent / "fixtures" / "diagrams" / "phase13"
REPRO = PHASE13 / "hug-repro.yaml"
LINE_RULES = frozenset(
    {
        "diagram_line_crosses_element",
        "diagram_line_crosses_header",
        "diagram_line_hugs_element",
    }
)


def _shared_corridor(first, second) -> float:
    """The longest collinear stretch two relations draw as one segment."""
    longest = 0.0
    for a1, a2 in zip(line_points(first), line_points(first)[1:]):
        for b1, b2 in zip(line_points(second), line_points(second)[1:]):
            if (
                abs(a1[1] - a2[1]) < 0.1
                and abs(b1[1] - b2[1]) < 0.1
                and abs(a1[1] - b1[1]) < PARALLEL_SAME_LINE
            ):
                low = max(min(a1[0], a2[0]), min(b1[0], b2[0]))
                high = min(max(a1[0], a2[0]), max(b1[0], b2[0]))
                longest = max(longest, high - low)
            elif (
                abs(a1[0] - a2[0]) < 0.1
                and abs(b1[0] - b2[0]) < 0.1
                and abs(a1[0] - b1[0]) < PARALLEL_SAME_LINE
            ):
                low = max(min(a1[1], a2[1]), min(b1[1], b2[1]))
                high = min(max(a1[1], a2[1]), max(b1[1], b2[1]))
                longest = max(longest, high - low)
    return longest


def test_hug_repro_checks_clean():
    diagram = parse_diagram(REPRO.read_text(encoding="utf-8"))

    problems = check_diagram(diagram)
    errors = [problem for problem in problems if problem.severity == "error"]

    assert errors == []
    assert [problem for problem in problems if problem.rule in LINE_RULES] == []


def test_hug_repro_draws_no_shared_corridor():
    scene = build_scene(parse_diagram(REPRO.read_text(encoding="utf-8")))

    for index, first in enumerate(scene.lines):
        for second in scene.lines[index + 1 :]:
            assert _shared_corridor(first, second) <= 8.0, (
                f"{first.source} -> {first.target} and "
                f"{second.source} -> {second.target} share a corridor"
            )


@pytest.mark.parametrize(
    "path",
    sorted(PHASE13.glob("*.yaml")),
    ids=lambda path: path.name,
)
def test_every_phase13_fixture_reports_no_line_error(path: Path):
    diagram = parse_diagram(path.read_text(encoding="utf-8"))

    problems = [
        problem for problem in check_diagram(diagram) if problem.rule in LINE_RULES
    ]

    assert problems == [], problems
