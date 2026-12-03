"""Diagrams phase 14: dense grid diagrams that fit a slide (R1-R7)."""

from __future__ import annotations

from pathlib import Path

import pytest

from docforge.diagrams.layout import (
    KEY_TOP_GAP,
    MARGIN,
    build_scene,
    frame_label_rect,
    line_points,
    scene_slide_font_size,
)
from docforge.diagrams.model import parse_diagram
from docforge.diagrams.routing import line_defects
from docforge.diagrams.validate import check_diagram_source

FIXTURES = Path(__file__).parent / "fixtures" / "diagrams" / "phase14"
REGION = (864.0, 356.4)


def _fixture(name: str):
    return parse_diagram((FIXTURES / name).read_text(encoding="utf-8"))


def _rules(source: str) -> list[str]:
    return [problem.rule for problem in check_diagram_source(source)]


# R1: a straight line may enter a frame through its header.


def test_r1_straight_relation_enters_through_the_frame_header():
    diagram = _fixture("r1-straight-into-header.yaml")
    scene = build_scene(diagram, caption=False)
    line = next(item for item in scene.lines if item.source == "kiosk" and item.target == "index")
    points = line_points(line)
    assert len(points) == 2
    assert points[0][0] == pytest.approx(points[1][0]), "the line must stay vertical"
    assert not line.points, "a single straight run, no detour"


def test_r1_header_moves_clear_and_does_not_cover_a_box():
    diagram = _fixture("r1-straight-into-header.yaml")
    scene = build_scene(diagram, caption=False)
    catalogue = next(frame for frame in scene.frames if frame.id == "catalogue")
    label = frame_label_rect(catalogue)
    boxes = [(box.x, box.y, box.w, box.h) for box in scene.boxes]
    for bx, by, bw, bh in boxes:
        assert not (
            label[0] < bx + bw
            and bx < label[0] + label[2]
            and label[1] < by + bh
            and by < label[1] + label[3]
        ), "the moved header still overlaps a box"
    assert "diagram_line_crosses_header" not in _rules(
        (FIXTURES / "r1-straight-into-header.yaml").read_text(encoding="utf-8")
    )


# R2: a frame's technology is never dropped silently.


def test_r2_both_frame_technologies_are_drawn():
    diagram = _fixture("r2-frame-technology.yaml")
    scene = build_scene(diagram, caption=False)
    headers = {frame.id: (frame.label, frame.sublabel) for frame in scene.frames}
    assert "Sorting hall retired next spring" in " ".join(
        part for part in headers["depot"] if part
    )
    assert "Central sorting site" in " ".join(
        part for part in headers["hub"] if part
    )


def test_r2_no_header_text_is_lost():
    for name in ("r2-frame-technology.yaml", "r4-compact-frames.yaml"):
        diagram = _fixture(name)
        scene = build_scene(diagram, caption=False)
        for frame in scene.frames:
            node = next(node for node in diagram.nodes if node.id == frame.id)
            text = " ".join(part for part in (frame.label, frame.sublabel) if part)
            if node.technology:
                assert node.technology in text, (name, frame.id)


# R3: a small box grows to hold its text, or reports it.


@pytest.mark.parametrize("name", ["r3-small-box-grows.yaml", "r3-small-box-classic.yaml"])
def test_r3_small_box_grows_for_its_two_line_text(name: str):
    diagram = _fixture(name)
    scene = build_scene(diagram, caption=False)
    tracker = next(box for box in scene.boxes if box.id == "tracker")
    assert tracker.w == pytest.approx(96.0 if "grows" in name else 104.0)
    assert tracker.h > (52.0 if "grows" in name else 56.0)
    text = " ".join(line.text for line in tracker.text)
    if "grows" in name:
        assert "same images" in text
    assert "Kubernetes" in text


def test_r3_external_description_is_drawn_in_cloud_style():
    diagram = _fixture("r3-small-box-grows.yaml")
    scene = build_scene(diagram, caption=False)
    shops = next(box for box in scene.boxes if box.id == "shops")
    assert " ".join(line.text for line in shops.text) == (
        "Shops Allowlist the new IPs"
    )


def test_r3_check_still_reports_text_that_does_not_fit():
    source = """
type: c4-container
title: t
layout: grid
elements:
  - {id: a, kind: container, label: A, technology: T, at: [0, 0], size: small,
     description: "one two three four five six seven eight nine ten eleven twelve"}
"""
    assert "diagram_text_overflow" in _rules(source)


# R4: compact nested frame headers.


def test_r4_compact_frames_beat_normal_frames_by_twenty_percent():
    diagram = _fixture("r4-compact-frames.yaml")
    compact = build_scene(diagram, caption=False, region=REGION)
    normal = build_scene(
        diagram.model_copy(update={"frames": "normal"}),
        caption=False,
        region=REGION,
    )
    compact_pt = scene_slide_font_size(compact, REGION)
    normal_pt = scene_slide_font_size(normal, REGION)
    assert compact_pt >= normal_pt * 1.2, (compact_pt, normal_pt)


def test_r4_compact_header_sits_inside_its_top_padding():
    diagram = _fixture("r4-compact-frames.yaml")
    scene = build_scene(diagram, caption=False)
    frames = {frame.id: frame for frame in scene.frames}
    boxes = {box.id: box for box in scene.boxes}
    for frame_id, member_id in (
        ("site", "desk"),
        ("lan", "desk"),
        ("desk-subnet", "desk"),
    ):
        frame = frames[frame_id]
        label = frame_label_rect(frame)
        assert label[1] >= frame.y - 0.5
        assert label[1] + label[3] <= boxes[member_id].y + 0.5


# R5: the step key never overlaps a frame on the slide.


def test_r5_step_key_starts_below_every_frame_and_box():
    diagram = _fixture("r5-step-key.yaml")
    scene = build_scene(diagram, caption=False)
    assert scene.key is not None
    frame_bottom = max(frame.y + frame.h for frame in scene.frames)
    box_bottom = max(box.y + box.h for box in scene.boxes)
    assert scene.key.y >= frame_bottom + KEY_TOP_GAP - 1e-6
    assert scene.key.y >= box_bottom + KEY_TOP_GAP - 1e-6


def test_r5_key_rectangle_does_not_intersect_a_frame_in_slide_geometry():
    diagram = _fixture("r5-step-key.yaml")
    scene = build_scene(diagram, caption=False, region=REGION)
    scale = min(REGION[0] / scene.width, REGION[1] / scene.height)
    key = (scene.key.x, scene.key.y, scene.key.w, scene.key.h)
    for frame in scene.frames:
        scrolled = tuple(value * scale for value in (
            frame.x, frame.y, frame.w, frame.h
        ))
        assert not (
            key[0] < scrolled[0] + scrolled[2]
            and scrolled[0] < key[0] + key[2]
            and key[1] < scrolled[1] + scrolled[3]
            and scrolled[1] < key[1] + key[3]
        )


# R6: line kinds stay distinguishable and the key stays compact.


def test_r6_a_muted_line_kind_is_reported_as_indistinct():
    source = (FIXTURES / "r6-line-kind-key.yaml").read_text(encoding="utf-8")
    problems = check_diagram_source(source)
    assert any(
        problem.rule == "diagram_line_kind_indistinct" and "muted" in problem.message
        for problem in problems
    )


def test_r6_line_kind_key_wraps_to_the_figure_width():
    diagram = _fixture("r6-line-kind-key.yaml")
    scene = build_scene(diagram, caption=False)
    entry = next(
        item for item in scene.legend.items if item.label.startswith("Internet egress")
    )
    assert len(entry.text) > 1, "a long key label wraps instead of widening the scene"
    assert scene.legend.x + scene.legend.w <= scene.width - MARGIN + 0.5
