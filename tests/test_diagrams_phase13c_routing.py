"""Diagrams phase 13c review: a route never shadows its own end box border."""

from __future__ import annotations

from types import SimpleNamespace

from docforge.diagrams import build_scene, check_diagram_source, parse_diagram
from docforge.diagrams.layout import (
    SceneBox,
    SceneLine,
    line_hugs_box_border,
    line_points,
)
from docforge.diagrams.validate import scene_line_border_problems


def _hugging_lines(scene):
    boxes = {box.id: box for box in scene.boxes}
    found = []
    for line in scene.lines:
        points = line_points(line)
        for element_id in (line.source, line.target):
            box = boxes.get(element_id)
            if box is None:
                continue
            if line_hugs_box_border(points, (box.x, box.y, box.w, box.h)):
                found.append((line.source, line.target, element_id))
    return found


def test_classic_one_bend_route_does_not_shadow_the_end_border():
    source = """
type: c4-container
title: t
layout: grid
relation_labels: hidden
elements:
  - {id: a, kind: container, label: A, technology: x, at: [0,0], size: small}
  - {id: b, kind: container, label: B, technology: x, at: [1,1], span: [2,1]}
  - {id: z, kind: container, label: Z, technology: x, at: [3,3], size: small}
relations:
  - {from: a, to: b, label: x, technology: t}
  - {from: b, to: a, label: x, technology: t}
"""
    diagram = parse_diagram(source)
    scene = build_scene(diagram, caption=False)

    assert _hugging_lines(scene) == []
    assert [
        problem
        for problem in check_diagram_source(source)
        if problem.rule == "diagram_line_hugs_element"
    ] == []


def test_cloud_arrow_does_not_stop_beside_the_icon():
    source = """
type: c4-container
title: t
layout: grid
style: cloud
relation_labels: hidden
elements:
  - {id: a, kind: container, label: A, technology: x, at: [0,0], size: small}
  - {id: b, kind: container, label: B, technology: x, at: [0,1], span: [2,1]}
  - {id: c, kind: container, label: C, technology: x, at: [1,0], size: small}
relations:
  - {from: a, to: b, label: x, technology: t}
  - {from: c, to: b, label: x, technology: t}
"""
    scene = build_scene(parse_diagram(source), caption=False)

    assert _hugging_lines(scene) == []


def test_check_reports_a_line_that_runs_along_its_own_box_border():
    box = SceneBox(
        id="a",
        kind="container",
        x=0.0,
        y=0.0,
        w=100.0,
        h=50.0,
        fill="#ffffff",
        stroke="#000000",
        text=(),
    )
    other = SceneBox(
        id="b",
        kind="container",
        x=200.0,
        y=0.0,
        w=100.0,
        h=50.0,
        fill="#ffffff",
        stroke="#000000",
        text=(),
    )
    # The run bends onto the target's left border and slides down it.
    line = SceneLine(
        source="a",
        target="b",
        x1=100.0,
        y1=10.0,
        x2=200.0,
        y2=40.0,
        points=((200.0, 10.0),),
    )
    scene = SimpleNamespace(boxes=[box, other], lines=[line])

    problems = scene_line_border_problems(scene, "classic")

    assert [problem.rule for problem in problems] == ["diagram_line_hugs_element"]
    assert "b" in problems[0].message
