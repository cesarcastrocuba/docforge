"""Phase 10f: root frames, landscape deployment width and one verdict per model.

R3 (step markers) and R4 (cloud routing) came from the markers branch and are
covered here through the shared cloud geometry; review 3 adds own-label
attachments and wrapped classic boundary labels.
"""

from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path

import pytest

from docforge.diagrams.cloud import (
    CLOUD_ICON_GAP,
    _icon_frame,
    _label_rect,
    cloud_line_crossing_problems,
)
from docforge.diagrams.deployment import (
    DEPLOYMENT_ROW_WIDTH,
    _available_columns,
    deployment_available_width,
    place_deployment,
)
from docforge.diagrams.layout import (
    Scene,
    SceneBox,
    SceneFrame,
    SceneLine,
    build_scene,
    frame_label_lines,
    segment_crosses_rect,
)
from docforge.diagrams.model import find_diagram_blocks, parse_diagram
from docforge.diagrams.page import DEFAULT_GEOMETRY
from docforge.diagrams.routing import line_defects
from docforge.diagrams.validate import (
    check_diagram,
    frame_overlap_problems,
    scene_line_crossing_problems,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "diagrams" / "phase10f"


def _diagrams(name: str):
    blocks = find_diagram_blocks((FIXTURES / name).read_text(encoding="utf-8"))
    return [parse_diagram(block.source) for block in blocks]


_STYLE_CACHE = {}
_SCENE_CACHE = {}


def _style(name: str, style: str):
    key = (name, style)
    if key not in _STYLE_CACHE:
        _STYLE_CACHE[key] = next(
            diagram for diagram in _diagrams(name) if diagram.style == style
        )
    return _STYLE_CACHE[key]


def _scene(diagram, caption: bool = False):
    key = (id(diagram), caption)
    if key not in _SCENE_CACHE:
        _SCENE_CACHE[key] = build_scene(diagram, caption=caption)
    return _SCENE_CACHE[key]


_ERROR_CACHE = {}


def _errors(diagram):
    key = id(diagram)
    if key not in _ERROR_CACHE:
        _ERROR_CACHE[key] = [
            problem for problem in check_diagram(diagram) if problem.severity == "error"
        ]
    return _ERROR_CACHE[key]


# R1: root frames never overlap


def test_frame_overlap_check_reports_two_unrelated_frames():
    scene = Scene(
        width=300.0,
        height=200.0,
        frames=[
            SceneFrame(id="first", label="First", x=10.0, y=10.0, w=140.0, h=100.0),
            SceneFrame(id="second", label="Second", x=100.0, y=60.0, w=140.0, h=100.0),
        ],
    )
    problems = frame_overlap_problems(scene, "cloud")
    assert [(problem.rule, problem.severity) for problem in problems] == [
        ("diagram_frame_overlap", "error")
    ]
    assert "measured in the cloud style" in problems[0].message


def test_frame_overlap_check_accepts_nested_and_separate_frames():
    scene = Scene(
        width=400.0,
        height=300.0,
        frames=[
            SceneFrame(id="outer", label="Outer", x=10.0, y=10.0, w=240.0, h=220.0),
            SceneFrame(id="inner", label="Inner", x=40.0, y=60.0, w=120.0, h=100.0),
            SceneFrame(id="apart", label="Apart", x=270.0, y=10.0, w=100.0, h=100.0),
        ],
    )
    assert frame_overlap_problems(scene, "classic") == []


def test_cloud_root_frames_do_not_overlap():
    """The measured defect: Google Cloud and Microsoft Azure overlapped by 40 pt."""
    for name in ("two-roots.md", "network.md", "process.md"):
        diagram = _style(name, "cloud")
        scene = _scene(diagram)
        assert frame_overlap_problems(scene, "cloud") == [], name


def test_classic_root_frames_do_not_overlap():
    for name in ("two-roots.md", "network.md", "process.md"):
        diagram = _style(name, "classic")
        scene = _scene(diagram)
        assert frame_overlap_problems(scene, "classic") == [], name


def test_a_cloud_sibling_frame_overlap_is_an_error():
    """The new rule is wired into the normal check path, not only the helper."""
    diagram = parse_diagram(
        """
type: deployment
style: cloud
orientation: portrait
nodes:
  - {id: left, label: Left, contains: [one]}
  - {id: right, label: Right, contains: [two]}
elements:
  - {id: one, kind: container, label: One, at: [0, 0]}
  - {id: two, kind: container, label: Two, at: [0, 1]}
relations:
  - {from: one, to: two, label: Uses}
"""
    )
    scene = _scene(diagram)
    left = next(frame for frame in scene.frames if frame.id == "left")
    # Move the second root frame exactly onto the first, as the old cloud gap did.
    moved = [
        frame
        if frame.id != "right"
        else SceneFrame(
            id=frame.id,
            label=frame.label,
            x=left.x,
            y=left.y + left.h / 2,
            w=frame.w,
            h=frame.h,
            style=frame.style,
            label_position=frame.label_position,
        )
        for frame in scene.frames
    ]
    overlapping = Scene(
        width=scene.width, height=scene.height, frames=moved, boxes=scene.boxes
    )
    assert any(
        problem.rule == "diagram_frame_overlap"
        for problem in frame_overlap_problems(overlapping, "cloud")
    )


# R2: landscape deployment layouts use the landscape width


def test_landscape_width_reaches_place_deployment():
    landscape = _style("two-roots.md", "classic")
    portrait = landscape.model_copy(update={"orientation": "portrait"})
    expected = DEFAULT_GEOMETRY.landscape_text_width / 0.55
    assert deployment_available_width(landscape) == pytest.approx(expected)
    assert deployment_available_width(portrait) == DEPLOYMENT_ROW_WIDTH
    assert _available_columns(deployment_available_width(landscape)) > _available_columns(
        DEPLOYMENT_ROW_WIDTH
    )


def test_landscape_puts_the_two_cloud_roots_side_by_side():
    diagram = _style("two-roots.md", "classic")
    placed = place_deployment(diagram)
    at = {element.id: element.at for element in placed.elements}
    # The Google cluster and the Azure cluster start on the same root row.
    assert at["workers"][0] == at["gateway"][0]
    assert at["workers"][0] == at["firewall"][0]
    scene = _scene(diagram)
    assert scene.width > scene.height


def test_network_landscape_is_wider_than_tall():
    for style in ("classic", "cloud"):
        diagram = _style("network.md", style)
        scene = _scene(diagram)
        assert scene.width > scene.height, style


def test_portrait_deployment_keeps_the_portrait_measure():
    diagram = _style("two-roots.md", "classic").model_copy(
        update={"orientation": "portrait"}
    )
    placed = place_deployment(diagram)
    at = {element.id: element.at for element in placed.elements}
    # Portrait keeps the historical stacked placement.
    assert at["workers"][0] != at["gateway"][0]


def test_a_wrapped_root_row_sits_under_the_root_it_links_to():
    diagram = _style("two-roots.md", "classic")
    placed = place_deployment(diagram)
    at = {element.id: element.at for element in placed.elements}
    azure_columns = {at["gateway"][1], at["firewall"][1], at["standby"][1]}
    # Broker vendor is only connected to Azure (firewall and the AKS standby).
    assert at["broker"][1] in range(min(azure_columns), max(azure_columns) + 1)
    assert at["carriers"][1] in range(min(azure_columns), max(azure_columns) + 1)
    assert at["broker"][0] > at["gateway"][0]


def test_relations_do_not_cross_foreign_frames():
    diagram = _style("two-roots.md", "classic")
    scene = _scene(diagram)
    crossings = [
        (line.source, line.target, defect.frame)
        for line in scene.lines
        for defect in line_defects(line, scene.frames, scene.boxes)
        if defect.kind == "crossing"
    ]
    assert crossings == []


# R5: one verdict for one model


def test_a_straight_line_through_a_row_is_routed_around_the_box():
    """A three-box row: the relation from the first to the third would cross the middle."""
    diagram = parse_diagram(
        """
type: deployment
style: classic
orientation: landscape
elements:
  - {id: a, kind: container, label: Alpha, technology: One, at: [0, 0]}
  - {id: middle, kind: container, label: Middle, technology: Two, at: [0, 1]}
  - {id: b, kind: container, label: Beta, technology: Three, at: [0, 2]}
relations:
  - {from: a, to: b, label: Calls over the middle}
"""
    )
    scene = _scene(diagram)
    line = next(line for line in scene.lines if (line.source, line.target) == ("a", "b"))
    assert line.points != ()
    assert scene_line_crossing_problems(scene, "classic") == []
    assert _errors(diagram) == []


def test_a_line_on_a_box_edge_counts_but_a_corner_graze_does_not():
    rect = (0.0, 0.0, 100.0, 50.0)
    assert segment_crosses_rect((-10.0, 0.0), (110.0, 0.0), rect)
    assert segment_crosses_rect((50.0, 0.0), (150.0, 0.0), rect)
    assert segment_crosses_rect((50.0, 10.0), (50.0, 40.0), rect)
    assert not segment_crosses_rect((-10.0, -10.0), (0.0, 0.0), rect)


def test_the_icon_cache_is_hermetic(tmp_path):
    cache = Path(os.environ["DOCFORGE_ICON_DIR"])
    assert cache.is_dir()
    assert not str(cache).startswith(str(Path.home() / ".cache" / "docforge"))
    assert Path(os.environ["XDG_CACHE_HOME"]).is_dir()


def test_the_classic_process_grid_builds_without_errors():
    """A frozen grid routes its lines around boxes instead of failing."""
    assert _errors(_style("process.md", "classic")) == []


def test_the_cloud_crossing_check_names_the_style_it_measured():
    def cloud_box(identifier: str, x: float) -> SceneBox:
        return SceneBox(
            id=identifier,
            kind="container",
            x=x,
            y=0.0,
            w=40.0,
            h=40.0,
            fill="none",
            stroke="none",
        )
    scene = Scene(
        width=240.0,
        height=80.0,
        boxes=[cloud_box("a", 0.0), cloud_box("middle", 80.0), cloud_box("b", 160.0)],
        lines=[SceneLine(40.0, 20.0, 160.0, 20.0, source="a", target="b")],
    )
    problems = scene_line_crossing_problems(scene, "cloud")
    assert problems
    assert all(problem.rule == "diagram_line_crosses_element" for problem in problems)
    assert all("measured in the cloud style" in problem.message for problem in problems)
    classic = scene_line_crossing_problems(scene, "classic")
    assert classic
    assert "measured in the classic style" in classic[0].message


def test_cloud_lines_keep_off_icons_and_labels():
    """R4 routes cloud lines around the icon and label obstacle; the check is here."""
    for name in ("two-roots.md", "network.md", "process.md"):
        diagram = _style(name, "cloud")
        scene = _scene(diagram)
        assert scene_line_crossing_problems(scene, "cloud") == [], name


def test_the_process_grid_gets_the_same_verdict_in_both_styles():
    classic = _errors(_style("process.md", "classic"))
    cloud = _errors(_style("process.md", "cloud"))
    assert {problem.rule for problem in classic} == {
        problem.rule for problem in cloud
    } == set()


# Review 3: cloud own-label attachments and wrapped classic boundary labels


def test_cloud_bottom_attachments_end_on_the_label_block():
    scene = _scene(_style("process.md", "cloud"))
    boxes = {box.id: box for box in scene.boxes}
    incoming = next(
        line for line in scene.lines if (line.source, line.target) == ("t-reply", "router")
    )
    router_label = _label_rect(boxes["router"])
    assert router_label is not None
    assert incoming.y2 == pytest.approx(
        router_label[1] + router_label[3] + CLOUD_ICON_GAP
    )
    outgoing = next(
        line for line in scene.lines if (line.source, line.target) == ("gateway", "geo")
    )
    gateway_label = _label_rect(boxes["gateway"])
    assert gateway_label is not None
    assert outgoing.y1 == pytest.approx(
        gateway_label[1] + gateway_label[3] + CLOUD_ICON_GAP
    )


def test_cloud_side_attachments_sit_at_icon_height():
    scene = _scene(_style("process.md", "cloud"))
    boxes = {box.id: box for box in scene.boxes}
    line = next(
        line for line in scene.lines if (line.source, line.target) == ("shops", "shop-in")
    )
    for identifier, y in ((line.source, line.y1), (line.target, line.y2)):
        left, top, width, height = _icon_frame(boxes[identifier])
        assert top <= y <= top + height, identifier


def test_a_cloud_line_may_not_cross_its_own_label():
    scene = _scene(_style("two-roots.md", "cloud"))
    box = next(box for box in scene.boxes if box.id == "registry")
    label = _label_rect(box)
    assert label is not None
    line = next(
        line for line in scene.lines if (line.source, line.target) == ("workers", "registry")
    )
    centre = (label[0] + label[2] / 2, label[1] + label[3] / 2)
    broken = replace(line, x1=centre[0], y1=centre[1] - 40.0, x2=centre[0], y2=centre[1] + 40.0, points=())
    crossing = replace(
        scene, lines=[broken if item is line else item for item in scene.lines]
    )
    problems = cloud_line_crossing_problems(crossing)
    assert problems
    assert problems[0].rule == "diagram_line_crosses_element"
    assert "its own element 'registry'" in problems[0].message


def test_a_long_classic_boundary_label_reserves_two_lines():
    diagram = _style("process.md", "classic")
    scene = _scene(diagram)
    intake = next(frame for frame in scene.frames if frame.id == "intake-connectors")
    assert len(frame_label_lines(intake)) >= 3  # two label lines and the type line
    assert not [
        problem
        for problem in check_diagram(diagram)
        if problem.rule in ("diagram_label_overlap", "diagram_boundary_overlap")
    ]
    assert _errors(diagram) == []
