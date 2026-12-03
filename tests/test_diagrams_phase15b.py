"""Diagrams phase 15, unit 15b: geometry that reads like a hand-drawn view (R4-R8)."""

from __future__ import annotations

from pathlib import Path

import pytest

from docforge.diagrams.layout import (
    ARROW_LENGTH,
    MIN_FRAME_CLEARANCE,
    MIN_VISIBLE_STROKE,
    build_scene,
    element_cells,
    fit_region,
    frame_label_rect,
    line_points,
    scene_slide_font_size,
    track_gaps,
    uses_phase_geometry,
)
from docforge.diagrams.model import DiagramError, parse_diagram
from docforge.diagrams.layout import SceneFrame, SceneIcon
from docforge.diagrams.routing import header_line_rects, line_defects
from docforge.diagrams.svg import ARROW_LENGTH as SVG_ARROW_LENGTH

FIXTURES = Path(__file__).parent / "fixtures" / "diagrams" / "phase15"
REGION = (864.0, 356.4)


def _fixture(name: str):
    return parse_diagram((FIXTURES / name).read_text(encoding="utf-8"))


def _source(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def _boxes(scene):
    return {box.id: box for box in scene.boxes}


def _frames(scene):
    return {frame.id: frame for frame in scene.frames}


def _line(scene, source: str, target: str):
    return next(
        line for line in scene.lines if line.source == source and line.target == target
    )


def _path_length(line) -> float:
    points = line_points(line)
    return sum(
        abs(end[0] - start[0]) + abs(end[1] - start[1])
        for start, end in zip(points, points[1:])
    )


# R4: use the room of the region.


def test_r4_region_fit_widens_the_column_gaps_of_a_height_limited_grid():
    diagram = _fixture("r4-region-fit.yaml")
    plain = build_scene(diagram.model_copy(update={"fit": "none"}), caption=False)
    fitted = build_scene(diagram, caption=False, region=REGION)
    plain_gaps = [end - start for start, end in track_gaps(plain, 1)]
    fitted_gaps = [end - start for start, end in track_gaps(fitted, 1)]
    assert len(fitted_gaps) == len(plain_gaps) == 2
    for before, after in zip(plain_gaps, fitted_gaps):
        assert after > before * 1.5, (before, after)
    # The rows are the limiting side, so they must not move: the figure keeps the
    # height it prints at.
    assert fitted.height == pytest.approx(plain.height)
    assert [end - start for start, end in track_gaps(fitted, 0)] == pytest.approx(
        [end - start for start, end in track_gaps(plain, 0)]
    )


def test_r4_the_fit_never_prints_the_text_smaller():
    diagram = _fixture("r4-region-fit.yaml")
    plain = build_scene(diagram.model_copy(update={"fit": "none"}), caption=False)
    fitted = build_scene(diagram, caption=False, region=REGION)
    assert scene_slide_font_size(fitted, REGION) >= scene_slide_font_size(
        plain, REGION
    )


def test_r4_the_fit_stops_at_three_times_the_base_gap():
    diagram = _fixture("r4-region-fit.yaml")
    plain = build_scene(diagram.model_copy(update={"fit": "none"}), caption=False)
    fitted = build_scene(diagram, caption=False, region=REGION)
    plain_gaps = [end - start for start, end in track_gaps(plain, 1)]
    fitted_gaps = [end - start for start, end in track_gaps(fitted, 1)]
    for before, after in zip(plain_gaps, fitted_gaps):
        assert after <= before * 3.0 + 1e-6


@pytest.mark.parametrize(
    "name",
    [
        "r2-key-right.yaml",
        "r3-four-line-kinds.yaml",
        "r4-region-fit.yaml",
        "r5-track-gaps.yaml",
        "r6-aligned-frames.yaml",
    ],
)
def test_r4_no_fixture_prints_smaller_with_the_fit(name: str):
    diagram = _fixture(name)
    plain = build_scene(diagram.model_copy(update={"fit": "none"}), caption=False)
    fitted = build_scene(diagram, caption=False, region=REGION)
    assert scene_slide_font_size(fitted, REGION) >= scene_slide_font_size(
        plain, REGION
    ) - 1e-9


def test_r4_fit_is_off_for_a_historical_diagram():
    source = """
type: c4-context
title: t
layout: grid
elements:
  - {id: a, kind: person, label: A, at: [0, 0]}
  - {id: b, kind: system, label: B, at: [0, 1]}
relations:
  - {from: a, to: b, label: Uses}
"""
    diagram = parse_diagram(source)
    assert fit_region(diagram) is False
    assert uses_phase_geometry(diagram) is False
    plain = build_scene(diagram, caption=False)
    region = build_scene(diagram, caption=False, region=REGION)
    assert (region.width, region.height) == (plain.width, plain.height)


def test_r4_spacing_wide_multiplies_the_gaps_and_the_frame_pad():
    from docforge.diagrams.layout import base_gaps, boundary_pad

    diagram = _fixture("r4-region-fit.yaml")
    normal = build_scene(diagram.model_copy(update={"spacing": "normal"}), caption=False)
    wide = build_scene(diagram.model_copy(update={"spacing": "wide"}), caption=False)
    normal_gaps = [end - start for start, end in track_gaps(normal, 1)]
    wide_gaps = [end - start for start, end in track_gaps(wide, 1)]
    assert wide_gaps[0] == pytest.approx(normal_gaps[0] * 1.6)
    assert boundary_pad(diagram.model_copy(update={"spacing": "wide"})) == pytest.approx(
        boundary_pad(diagram) * 1.6
    )
    wide_gaps = base_gaps(diagram.model_copy(update={"spacing": "wide"}))
    normal_base = base_gaps(diagram)
    assert wide_gaps[0] == pytest.approx(normal_base[0] * 1.6)
    assert wide_gaps[1] == pytest.approx(normal_base[1] * 1.6)


def test_r4_spacing_compact_tightens_the_track_gaps():
    diagram = _fixture("r4-region-fit.yaml")
    normal = build_scene(diagram.model_copy(update={"spacing": "normal"}), caption=False)
    compact = build_scene(
        diagram.model_copy(update={"spacing": "compact"}), caption=False
    )
    assert track_gaps(compact, 1)[0][1] - track_gaps(compact, 1)[0][0] < (
        track_gaps(normal, 1)[0][1] - track_gaps(normal, 1)[0][0]
    )


# R5: per-track gaps, and a frame's clearance under its bottom border.


def test_r5_an_element_under_a_frame_keeps_its_clearance():
    scene = build_scene(_fixture("r5-track-gaps.yaml"), caption=False)
    depot = _frames(scene)["depot"]
    store = _boxes(scene)["store"]
    clearance = store.y - (depot.y + depot.h)
    assert clearance >= MIN_FRAME_CLEARANCE - 1e-6, clearance


def test_r5_row_and_column_gaps_add_the_room_they_name():
    diagram = _fixture("r5-track-gaps.yaml")
    scene = build_scene(diagram, caption=False)
    without = build_scene(
        diagram.model_copy(update={"row_gaps": {}, "column_gaps": {}}), caption=False
    )
    assert _boxes(scene)["registry"].y - _boxes(without)["registry"].y == pytest.approx(
        18.0
    )
    assert _boxes(scene)["sorter"].x - _boxes(without)["sorter"].x == pytest.approx(24.0)
    assert _boxes(scene)["scanner"].x == _boxes(without)["scanner"].x


def test_r5_a_gap_field_round_trips_through_yaml():
    from docforge.diagrams.model import diagram_to_yaml

    diagram = _fixture("r5-track-gaps.yaml")
    again = parse_diagram(diagram_to_yaml(diagram))
    assert again.row_gaps == {2: 18.0}
    assert again.column_gaps == {1: 24.0}
    assert "row_gaps" in diagram_to_yaml(diagram)


@pytest.mark.parametrize(
    "line",
    [
        "row_gaps: {0: -4}",
        "column_gaps: {1: -1}",
    ],
)
def test_r5_a_negative_gap_is_rejected(line: str):
    source = (
        "type: c4-context\nlayout: grid\n"
        + line
        + "\nelements:\n  - {id: a, kind: person, label: A, at: [0, 0]}\n"
    )
    with pytest.raises(DiagramError):
        parse_diagram(source)


# R6: frames line up.


def test_r6_frames_over_the_same_tracks_share_left_and_right():
    scene = build_scene(_fixture("r6-aligned-frames.yaml"), caption=False)
    frames = _frames(scene)
    for first, second in (("north", "south"), ("north", "plant")):
        assert frames[first].x == pytest.approx(frames[second].x)
        assert frames[first].x + frames[first].w == pytest.approx(
            frames[second].x + frames[second].w
        )


def test_r6_an_extended_frame_ends_at_the_same_right_edge():
    scene = build_scene(_fixture("r6-aligned-frames.yaml"), caption=False)
    frames = _frames(scene)
    plant = frames["plant"]
    hub = frames["hub"]
    assert hub.x + hub.w == pytest.approx(plant.x + plant.w)
    assert hub.x > plant.x, "the hub only covers columns 1 and 2"


def test_r6_root_frames_in_one_row_band_share_a_top_edge():
    scene = build_scene(_fixture("r6-aligned-tops.yaml"), caption=False)
    frames = _frames(scene)
    assert frames["left"].y == pytest.approx(frames["right"].y)
    assert frames["left"].y + frames["left"].h >= (
        _boxes(scene)["a"].y + _boxes(scene)["a"].h
    )


def test_r6_a_member_outside_the_declared_columns_is_rejected():
    source = """
type: c4-container
title: t
layout: grid
elements:
  - {id: a, kind: container, label: A, at: [0, 1]}
boundaries:
  - {id: f, label: F, contains: [a], columns: [2, 3]}
"""
    with pytest.raises(DiagramError) as error:
        parse_diagram(source)
    assert "frame 'f'" in str(error.value)
    assert "column 1" in str(error.value)


def test_r6_a_frame_declares_its_tracks_in_yaml():
    from docforge.diagrams.deployment import deployment_to_yaml

    diagram = _fixture("r6-aligned-frames.yaml")
    again = parse_diagram(deployment_to_yaml(diagram))
    hub = next(node for node in again.nodes if node.id == "hub")
    assert hub.columns == [1, 2]
    assert hub.rows == [3, 3]


# R7: one column, one axis.


def test_r7_the_same_column_shares_one_axis():
    scene = build_scene(_fixture("r7-one-axis.yaml"), caption=False)
    boxes = _boxes(scene)
    relay = boxes["relay"]
    gateway = boxes["gateway"]
    assert relay.x + relay.w / 2 == pytest.approx(gateway.x + gateway.w / 2)


def test_r7_the_line_between_nested_frames_is_straight():
    scene = build_scene(_fixture("r7-one-axis.yaml"), caption=False)
    line = _line(scene, "relay", "gateway")
    points = line_points(line)
    assert len(points) == 2
    assert points[0][0] == pytest.approx(points[1][0])
    assert not line_defects(line, scene.frames, scene.boxes)


def test_r7_the_straight_line_never_strikes_a_frame_header():
    scene = build_scene(_fixture("r7-one-axis.yaml"), caption=False)
    line = _line(scene, "relay", "gateway")
    points = line_points(line)
    x = points[0][0]
    low, high = min(point[1] for point in points), max(point[1] for point in points)
    for frame in scene.frames:
        label = frame_label_rect(frame)
        if label is None:
            continue
        overlaps = (
            label[0] < x < label[0] + label[2]
            and label[1] < high
            and low < label[1] + label[3]
        )
        assert not overlaps, frame.id


# R8: a straight line through any header.


def test_r8_a_root_frame_header_with_an_icon_moves_beside_the_line():
    scene = build_scene(_fixture("r8-header-icon.yaml"), caption=False)
    line = _line(scene, "svc", "fw")
    points = line_points(line)
    assert len(points) == 2
    assert points[0][0] == pytest.approx(points[1][0])
    south = _frames(scene)["south"]
    label = frame_label_rect(south)
    assert label is not None
    assert label[0] > points[0][0], "the header moved right of the line"
    assert label[0] + label[2] <= south.x + south.w, "the header stays in its frame"
    bottom = _boxes(scene)["fw"].y
    assert label[1] + label[3] <= bottom, "the header never covers the box below"


def test_r8_a_cleared_header_and_its_icon_are_two_obstacles():
    frame = SceneFrame(
        id="south",
        label="South cloud",
        x=0.0,
        y=0.0,
        w=200.0,
        h=80.0,
        label_position="top-left",
        label_x=90.0,
        label_y=6.0,
        label_width=100.0,
        icon=SceneIcon(10.0, 6.0, 16.0, 16.0, icon=None),
    )
    rects = header_line_rects(frame)
    assert len(rects) == 2
    left, right = sorted(rects, key=lambda rect: rect[0])
    assert left[0] + left[2] < 90.0, "the icon stays on the left of the line"
    assert right[0] > left[0] + left[2], (
        "the two blocks leave the line room between them"
    )


def test_r8_a_header_that_never_moved_is_one_obstacle():
    frame = SceneFrame(
        id="south",
        label="South cloud",
        x=0.0,
        y=0.0,
        w=200.0,
        h=80.0,
        label_position="top-left",
        icon=SceneIcon(10.0, 6.0, 16.0, 16.0, icon=None),
    )
    assert len(header_line_rects(frame)) == 1


def test_r8_the_line_crosses_a_bottom_border_and_the_next_header():
    scene = build_scene(_fixture("r8-header-icon.yaml"), caption=False)
    frames = _frames(scene)
    line = _line(scene, "svc", "fw")
    points = line_points(line)
    # It leaves the source frame at its bottom border and enters the next frame
    # through the top border whose header it has to clear.
    assert points[0][1] >= frames["north"].y + frames["north"].h - 1e-6
    assert points[0][1] < frames["north"].y + frames["north"].h + 4.0
    assert points[1][1] > frames["south"].y
    assert not line_defects(line, scene.frames, scene.boxes)


# Review defect: a line is never only its arrowhead.


def test_review_every_relation_keeps_a_visible_stroke():
    scene = build_scene(_fixture("r3-four-line-kinds.yaml"), caption=False)
    for line in scene.lines:
        heads = 2 if line.bidirectional else 1
        visible = _path_length(line) - SVG_ARROW_LENGTH * heads
        assert visible >= MIN_VISIBLE_STROKE - 1e-6, (line.source, line.target, visible)


def test_review_the_stacked_lines_of_the_cloud_fixture_are_drawn():
    scene = build_scene(_fixture("r3-four-line-kinds.yaml"), caption=False)
    for source, target in (("hub", "api"), ("api", "broker")):
        line = _line(scene, source, target)
        assert _path_length(line) >= ARROW_LENGTH + MIN_VISIBLE_STROKE - 1e-6


@pytest.mark.parametrize(
    "name",
    [
        "r1-technology-pills.yaml",
        "r1-technology-steps.yaml",
        "r2-key-right.yaml",
        "r3-four-line-kinds.yaml",
        "r4-region-fit.yaml",
        "r5-track-gaps.yaml",
        "r6-aligned-frames.yaml",
        "r6-aligned-tops.yaml",
        "r7-one-axis.yaml",
        "r8-header-icon.yaml",
    ],
)
def test_review_no_phase15_line_is_only_an_arrowhead(name: str):
    scene = build_scene(_fixture(name), caption=False)
    for line in scene.lines:
        heads = 2 if line.bidirectional else 1
        visible = _path_length(line) - SVG_ARROW_LENGTH * heads
        assert visible >= MIN_VISIBLE_STROKE - 1e-6, (name, line.source, line.target)


def test_a_wide_diagram_keeps_the_full_pad_above_a_nested_compact_frame():
    """A compact header does not grow with spacing: wide, so the pad must."""
    from docforge.diagrams.deployment import build_deployment_scene, check_deployment
    from docforge.diagrams.layout import boundary_pad
    from docforge.diagrams.model import parse_diagram

    diagram = parse_diagram(
        "type: deployment\n"
        "spacing: wide\n"
        "frames: compact\n"
        "elements:\n"
        "  - {id: store, kind: database, label: Store, technology: Relational, description: Orders, at: [0, 0]}\n"
        "  - {id: adapter, kind: container, label: Adapter, technology: Service, description: Calls out, at: [0, 1]}\n"
        "  - {id: vendor, kind: container, label: Vendor, technology: Gateway, description: Takes orders, at: [0, 2]}\n"
        "nodes:\n"
        "  - {id: cloud, label: Cloud, contains: [net]}\n"
        "  - {id: net, label: Network, contains: [store, adapter]}\n"
        "  - {id: dc, label: Data centre, contains: [dnet]}\n"
        "  - {id: dnet, label: ERP network, contains: [vendor]}\n"
        "relations:\n"
        "  - {from: adapter, to: store, label: Reads}\n"
        "  - {from: adapter, to: vendor, label: Submits}\n"
    )
    frames = {frame.id: frame for frame in build_deployment_scene(diagram, caption=False).frames}
    pad = boundary_pad(diagram)
    for child, parent in (("net", "cloud"), ("dnet", "dc")):
        assert frames[child].y - frames[parent].y >= pad - 0.05
    assert not [p for p in check_deployment(diagram) if p.rule == "diagram_frame_overlap"]
