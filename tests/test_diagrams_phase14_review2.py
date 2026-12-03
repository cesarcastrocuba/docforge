"""Diagrams phase 14 review 2: stacked frames never touch.

The repro found on a real deck: two sibling frames inside one parent were drawn
with 0 pt between them, the parent kept a 3 pt border, and a relation squeezed
into the sliver. The layout now reserves a sibling gap, the check reports a
touch or an overlap and a child closer than the nesting pad, and the router
never draws a run between two frame borders narrower than the line clearance.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from docforge.diagrams.layout import (
    SIBLING_FRAME_GAP,
    Scene,
    SceneFrame,
    SceneLine,
    build_scene,
)
from docforge.diagrams.model import parse_diagram
from docforge.diagrams.routing import CLEARANCE, narrow_frame_corridors
from docforge.diagrams.validate import (
    check_diagram_source,
    frame_overlap_problems,
    scene_line_frame_gap_problems,
)

FIXTURES = Path(__file__).parent / "fixtures" / "diagrams" / "phase14"
REPRO = FIXTURES / "review2-stacked-frames.yaml"
REGION = (864.0, 356.4)
CLOUD_COMPACT_PAD = 3.0
CLOUD_PAD = 8.0


def _scene(name: str = REPRO.name) -> Scene:
    diagram = parse_diagram((FIXTURES / name).read_text(encoding="utf-8"))
    return build_scene(diagram, caption=False)


def _rect(frame: SceneFrame):
    return (frame.x, frame.y, frame.w, frame.h)


def _contains(outer, inner, tolerance: float = 0.01) -> bool:
    return (
        outer[0] <= inner[0] + tolerance
        and outer[1] <= inner[1] + tolerance
        and outer[0] + outer[2] >= inner[0] + inner[2] - tolerance
        and outer[1] + outer[3] >= inner[1] + inner[3] - tolerance
    )


def _gap(first, second) -> float:
    x1, y1, w1, h1 = first
    x2, y2, w2, h2 = second
    return max(
        max(x2 - (x1 + w1), x1 - (x2 + w2)),
        max(y2 - (y1 + h1), y1 - (y2 + h2)),
    )


def _siblings(scene: Scene):
    frames = scene.frames
    rectangles = {frame.id: _rect(frame) for frame in frames}
    parents = {}
    for frame in frames:
        containing = [
            other
            for other in frames
            if other.id != frame.id
            and _contains(rectangles[other.id], rectangles[frame.id])
            and other.w * other.h > frame.w * frame.h + 1e-6
        ]
        parents[frame.id] = (
            min(containing, key=lambda other: other.w * other.h).id
            if containing
            else None
        )
    for index, first in enumerate(frames):
        for second in frames[index + 1 :]:
            if parents[first.id] == parents[second.id]:
                yield first, second


def test_stacked_sibling_frames_keep_eight_points():
    scene = _scene()
    pairs = list(_siblings(scene))

    assert pairs, "the repro has sibling frames"
    for first, second in pairs:
        gap = _gap(_rect(first), _rect(second))
        assert gap >= SIBLING_FRAME_GAP - 0.01, (
            first.id,
            second.id,
            gap,
        )


def test_nested_frames_keep_the_nesting_pad_on_every_side():
    scene = _scene()
    rectangles = {frame.id: _rect(frame) for frame in scene.frames}
    checked = 0
    for child in scene.frames:
        for parent in scene.frames:
            if parent.id == child.id:
                continue
            if not _contains(rectangles[parent.id], rectangles[child.id]):
                continue
            if parent.w * parent.h <= child.w * child.h + 1e-6:
                continue
            pads = (
                rectangles[child.id][0] - rectangles[parent.id][0],
                rectangles[child.id][1] - rectangles[parent.id][1],
                (rectangles[parent.id][0] + rectangles[parent.id][2])
                - (rectangles[child.id][0] + rectangles[child.id][2]),
                (rectangles[parent.id][1] + rectangles[parent.id][3])
                - (rectangles[child.id][1] + rectangles[child.id][3]),
            )
            assert min(pads) >= CLOUD_COMPACT_PAD - 0.01, (child.id, parent.id, pads)
            checked += 1
    assert checked, "the repro has nested frames"


def test_stacked_repro_checks_clean():
    problems = check_diagram_source(REPRO.read_text(encoding="utf-8"))

    assert [problem for problem in problems if problem.severity == "error"] == []


def test_repro_has_no_relation_in_a_narrow_frame_gap():
    scene = _scene()

    for line in scene.lines:
        assert narrow_frame_corridors(line, scene.frames) == []


@pytest.mark.parametrize("style", ["classic", "cloud"])
def test_check_reports_two_touching_sibling_frames(style: str):
    scene = Scene(
        width=320.0,
        height=220.0,
        frames=[
            SceneFrame(id="left", label="Left", x=10.0, y=10.0, w=140.0, h=180.0),
            SceneFrame(id="right", label="Right", x=150.0, y=10.0, w=140.0, h=180.0),
        ],
    )

    problems = frame_overlap_problems(scene, style)

    assert [(problem.rule, problem.severity) for problem in problems] == [
        ("diagram_frame_overlap", "error")
    ]
    assert "touches" in problems[0].message
    assert f"measured in the {style} style" in problems[0].message


def test_check_reports_sibling_frames_closer_than_the_gap():
    scene = Scene(
        width=320.0,
        height=220.0,
        frames=[
            SceneFrame(id="left", label="Left", x=10.0, y=10.0, w=140.0, h=180.0),
            SceneFrame(id="right", label="Right", x=153.0, y=10.0, w=140.0, h=180.0),
        ],
    )

    problems = frame_overlap_problems(scene, "cloud")

    assert [problem.rule for problem in problems] == ["diagram_frame_overlap"]
    assert "sits too close" in problems[0].message


@pytest.mark.parametrize("style", ["classic", "cloud"])
def test_check_reports_a_child_below_the_nesting_pad(style: str):
    scene = Scene(
        width=320.0,
        height=320.0,
        frames=[
            SceneFrame(id="outer", label="Outer", x=10.0, y=10.0, w=260.0, h=280.0),
            SceneFrame(id="inner", label="Inner", x=13.0, y=60.0, w=120.0, h=120.0),
        ],
    )

    problems = frame_overlap_problems(scene, style, minimum_pad=CLOUD_PAD)

    assert [problem.rule for problem in problems] == ["diagram_frame_overlap"]
    assert "nesting pad" in problems[0].message
    assert f"measured in the {style} style" in problems[0].message


def test_check_accepts_the_minimum_pad_and_the_sibling_gap():
    scene = Scene(
        width=400.0,
        height=360.0,
        frames=[
            SceneFrame(id="outer", label="Outer", x=10.0, y=10.0, w=260.0, h=320.0),
            SceneFrame(id="inner", label="Inner", x=18.0, y=60.0, w=120.0, h=120.0),
            SceneFrame(id="below", label="Below", x=18.0, y=188.0, w=120.0, h=120.0),
            SceneFrame(id="apart", label="Apart", x=290.0, y=10.0, w=100.0, h=100.0),
        ],
    )

    problems = frame_overlap_problems(scene, "cloud", minimum_pad=CLOUD_PAD)

    assert [problem.message for problem in problems] == []


def test_check_reports_a_run_in_a_narrow_frame_gap():
    scene = Scene(
        width=320.0,
        height=260.0,
        frames=[
            SceneFrame(id="outer", label="Outer", x=10.0, y=10.0, w=300.0, h=240.0),
            SceneFrame(id="inner", label="Inner", x=60.0, y=40.0, w=247.0, h=180.0),
        ],
        lines=[
            SceneLine(
                308.5,
                60.0,
                308.5,
                200.0,
                source="a",
                target="b",
            )
        ],
    )

    assert narrow_frame_corridors(scene.lines[0], scene.frames) == [("inner", "outer")]
    problems = scene_line_frame_gap_problems(scene, "cloud")

    assert [problem.rule for problem in problems] == ["diagram_line_in_frame_gap"]
    assert CLEARANCE >= SIBLING_FRAME_GAP
