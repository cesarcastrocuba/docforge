"""Diagrams phase 10a: relation labels, frames and the visual check."""

from __future__ import annotations

from pathlib import Path

import docx
import pytest
from pptx import Presentation
from pptx.util import Pt

from docforge.diagrams.docx import add_scene_paragraph
from docforge.diagrams.layout import (
    LABEL_BOX_TOLERANCE,
    MIN_LABEL_WRAP_WIDTH,
    MIN_RELATION_LABEL_WIDTH,
    Scene,
    SceneBox,
    SceneFrame,
    SceneLine,
    SceneText,
    box_label_overlaps,
    build_scene,
    frame_edge_overlaps,
    frame_header_band,
    frame_header_overlaps,
    frame_label_box_overlaps,
    frame_label_rect,
    label_overlaps,
    line_label_rect,
    line_points,
    marker_rect,
    place_line_labels,
    relation_label_overlaps,
)
from docforge.diagrams.routing import BOX_CLEARANCE, CORNER_ATTACH_MARGIN
from docforge.diagrams.model import find_diagram_blocks, parse_diagram
from docforge.diagrams.pptx import draw_scene_on_slide
from docforge.diagrams.routing import line_defects, route_frame_lines
from docforge.diagrams.svg import scene_to_svg
from docforge.diagrams.validate import check_diagram_source, scene_label_problems

FIXTURES = Path(__file__).parent / "fixtures" / "diagrams"
PHASE10 = FIXTURES / "phase10"


def fixture_scene(name: str, caption: bool = False) -> Scene:
    text = (PHASE10 / name).read_text(encoding="utf-8")
    block = find_diagram_blocks(text)[0]
    return build_scene(parse_diagram(block.source), caption=caption)


def box(identifier: str, x: float, y: float, w: float = 160, h: float = 100) -> SceneBox:
    return SceneBox(
        id=identifier, kind="container", x=x, y=y, w=w, h=h, fill="#FFFFFF", stroke="#000000"
    )


def text(value: str, size: float = 8.0) -> tuple[SceneText, ...]:
    return (SceneText(value, size),)


def relation(
    source: str,
    target: str,
    label_text: str,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    **kwargs,
) -> SceneLine:
    return SceneLine(
        x1,
        y1,
        x2,
        y2,
        text(label_text),
        source=source,
        target=target,
        label_text=label_text,
        **kwargs,
    )


class _Diagram:
    """The minimum a scene builder reads from a diagram, for the key test."""

    type = "c4-context"
    legend = "auto"


# 1. The check sees labels that overlap


def test_two_forced_overlapping_labels_are_reported_as_a_warning():
    scene = Scene(
        width=400,
        height=200,
        lines=[
            SceneLine(
                10, 100, 390, 100, text("First label"), label_x=200, label_y=100,
                source="a", target="b",
            ),
            SceneLine(
                10, 90, 390, 110, text("Second label"), label_x=200, label_y=100,
                source="c", target="d",
            ),
        ],
    )
    problems = scene_label_problems(scene)
    assert [problem.rule for problem in problems] == ["diagram_label_overlap"]
    assert problems[0].severity == "warning"
    assert problems[0].ids == ("c", "d", "a", "b")
    assert "First label" not in problems[0].message


def test_a_label_over_a_box_is_reported():
    boxes = [box("a", 20, 20), box("b", 266, 20)]
    scene = Scene(
        width=430,
        height=200,
        boxes=boxes,
        lines=[relation("a", "b", "Sits on the box", 180, 70, 250, 70, label_x=90, label_y=70)],
    )
    problems = scene_label_problems(scene)
    assert [problem.rule for problem in problems] == ["diagram_label_overlap"]
    assert problems[0].ids == ("a", "b", "a")


# 2. Resolution steps: slide, other side, narrower wrap, marker


def test_the_context_fixture_labels_slide_apart_without_a_marker():
    scene = fixture_scene("context-auto.md")
    assert relation_label_overlaps(scene.lines) == []
    assert label_overlaps(scene.frames, scene.lines) == []
    assert not any(line.marker for line in scene.lines)
    svg = scene_to_svg(scene)
    assert "Order changes" in svg
    assert "Looks up" in svg


def test_a_blocked_label_moves_to_the_other_side_of_its_line():
    boxes = [
        box("a", 20, 20),
        box("b", 250, 20),
        box("wall", 20, 152, 380, 60),
    ]
    line = relation("a", "b", "Says hello", 180, 150, 250, 150)
    placed = place_line_labels([line], [], boxes)[0]
    assert placed.marker == 0
    rect = line_label_rect(placed)
    assert rect is not None
    # It sits above the line, clear of the wall that blocks the line itself.
    assert rect[1] + rect[3] <= 152.0
    assert rect[1] < 150.0


def test_a_label_narrower_than_the_sixty_point_floor_is_the_last_wrap_before_a_marker():
    # The run leaves room for the arrowhead: a label may not cover its own head.
    boxes = [box("a", 20, 20), box("b", 266, 20)]
    frames = [SceneFrame(id="zone", label="Zone", x=20, y=0, w=166, h=200)]
    line = relation("a", "b", "Sends every order payment quickly", 180, 70, 266, 70)
    placed = place_line_labels([line], frames, boxes)[0]
    assert placed.marker == 0
    assert len(placed.label) > 1
    widest = max(len(item.text) * item.size * 0.55 for item in placed.label)
    assert widest <= MIN_RELATION_LABEL_WIDTH
    assert MIN_LABEL_WRAP_WIDTH <= widest
    assert line_label_rect(placed) is not None


def test_markers_are_numbered_in_relation_order_with_their_full_text_in_the_key():
    boxes = [box("a", 20, 20), box("b", 250, 20)]
    lines = [
        relation(
            "a", "b",
            "Sends every shipment event to the warehouse and confirms each acknowledgement",
            180, 70, 250, 70,
        ),
        relation(
            "b", "a",
            "Reads every settlement record from the ledger and reconciles the total",
            250, 50, 180, 50,
        ),
    ]
    placed = place_line_labels(lines, [], boxes)
    assert [line.marker for line in placed] == [1, 2]
    scene = Scene(width=430, height=250, lines=placed, boxes=boxes)
    from docforge.diagrams.legend import with_legend

    scene = with_legend(scene, _Diagram)
    assert scene.key is not None
    assert [line.text for line in scene.key.lines] == [
        "1  Sends every shipment event to the warehouse and confirms each acknowledgement",
        "2  Reads every settlement record from the ledger and reconciles the total",
    ]
    # A marker is small enough to sit on the line where the text could not.
    for line in placed:
        rect = marker_rect(line)
        assert rect is not None and rect[2] == rect[3]


def test_the_key_under_the_figure_is_drawn_in_svg_docx_and_pptx():
    boxes = [box("a", 20, 20), box("b", 250, 20)]
    lines = place_line_labels(
        [
            relation(
                "a", "b",
                "Sends every shipment event to the warehouse and confirms each acknowledgement",
                180, 70, 250, 70,
            )
        ],
        [],
        boxes,
    )
    scene = Scene(width=430, height=250, lines=lines, boxes=boxes)
    from docforge.diagrams.legend import with_legend

    scene = with_legend(scene, _Diagram)
    assert scene.key is not None

    svg = scene_to_svg(scene)
    assert 'class="diagram-key"' in svg
    assert "1  Sends every shipment event" in svg

    document = docx.Document()
    add_scene_paragraph(document, document.add_paragraph(), scene, 1000)
    names = document.element.body.xpath(".//*[local-name()='cNvPr']/@name")
    assert "Diagram key" in names
    assert "Relation marker 1" in names

    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    draw_scene_on_slide(slide, scene, (0, 0, Pt(600), Pt(400)))
    shape_names = [shape.name for shape in slide.shapes]
    assert "Diagram key" in shape_names
    assert "Diagram relation marker 1" in shape_names


# 3. Frames: headers, borders and routes


def test_the_deployment_fixture_has_no_header_crossing_and_intact_frame_borders():
    scene = fixture_scene("deployment.md")
    assert frame_header_overlaps(scene.frames, scene.lines) == []
    assert frame_edge_overlaps(scene.frames, scene.lines) == []
    assert label_overlaps(scene.frames, scene.lines) == []
    assert box_label_overlaps(scene.boxes, scene.lines) == []
    assert relation_label_overlaps(scene.lines) == []
    for line in scene.lines:
        assert line_defects(line, scene.frames, scene.boxes) == []


def test_a_defective_line_is_re_routed_on_orthogonal_tracks():
    scene = fixture_scene("deployment.md")
    routed = [line for line in scene.lines if line.points]
    assert routed, "the fixture must exercise the router"
    for line in routed:
        points = line_points(line)
        for start, end in zip(points, points[1:]):
            assert abs(start[0] - end[0]) < 0.01 or abs(start[1] - end[1]) < 0.01


def test_a_clean_line_keeps_its_straight_route():
    text = """
type: deployment
nodes:
  - {id: cloud, label: Cloud, technology: Region, contains: [api, db]}
elements:
  - {id: api, kind: container, label: API, technology: Java, description: A, at: [0, 0]}
  - {id: db, kind: database, label: DB, technology: SQL, at: [1, 0]}
relations:
  - {from: api, to: db, label: Reads and writes, technology: JDBC}
"""
    scene = build_scene(parse_diagram(text), caption=False)
    assert all(not line.points for line in scene.lines)
    routed = route_frame_lines(scene.lines, scene.boxes, scene.frames)
    assert routed == scene.lines


# 4. Clipped text


def test_the_deployment_fixture_draws_the_whole_technology_line():
    scene = fixture_scene("deployment.md")
    services = next(box for box in scene.boxes if box.id == "services")
    lines = [line.text for line in services.text]
    assert "[Container: Same images," in lines
    assert "autoscaled]" in lines
    assert "Active runtime" in lines
    text = (PHASE10 / "deployment.md").read_text(encoding="utf-8")
    source = find_diagram_blocks(text)[0].source
    assert check_diagram_source(source) == []


def test_element_text_that_cannot_wrap_inside_the_box_is_an_error():
    problems = check_diagram_source(
        """
type: c4-container
elements:
  - {id: a, kind: container, label: A, technology: One very long technology name that cannot fit two lines of text, description: D, at: [0, 0]}
  - {id: b, kind: container, label: B, technology: Two, description: D, at: [1, 0]}
relations:
  - {from: a, to: b, label: Calls, technology: HTTPS}
"""
    )
    assert any(
        problem.rule == "diagram_text_overflow"
        and problem.severity == "error"
        and problem.ids == ("a",)
        for problem in problems
    )


# 5. JSON ids


def test_json_problems_carry_the_element_and_relation_ids(tmp_path):
    from docforge import api

    path = tmp_path / "diagram.yaml"
    path.write_text(
        """
type: deployment
nodes:
  - {id: zone, label: Zone, technology: Region, contains: [aks, sql]}
  - {id: aks, label: AKS, technology: One, contains: [api]}
  - {id: sql, label: SQL, technology: Two, contains: [db]}
elements:
  - {id: api, kind: container, label: API, at: [0, 0]}
  - {id: db, kind: database, label: DB, at: [1, 0]}
relations:
  - from: api
    to: db
    label: Sends every shipment event to the warehouse and confirms each acknowledgement before the next batch starts, then sends every shipment event to the warehouse and confirms each acknowledgement before the next batch starts
""",
        encoding="utf-8",
    )
    result = api.diagram(path)
    payload = [problem.model_dump() for problem in result.problems]
    marker = next(problem for problem in payload if problem["code"] == "diagram_marker_used")
    assert marker["severity"] == "warning"
    assert marker["ids"] == ["api", "db"]


# 6. The visual check in validate


def test_validate_writes_one_png_preview_per_diagram(tmp_path, monkeypatch):
    from docforge import api
    from docforge.diagrams.preview import preview_tools

    missing = preview_tools()
    if missing is not None:
        pytest.skip(f"{missing} is not available")

    draft = tmp_path / "workspace" / "generic" / "example" / "draft.md"
    draft.parent.mkdir(parents=True)
    draft.write_text(
        """---
title: Example report
doc_type: generic
language: en
---

## Findings

A fictional report with two diagrams, for the preview check.

```diagram
type: c4-context
id: fig-context
elements:
  - {id: a, kind: system, label: Alpha, description: One, at: [0, 0]}
  - {id: b, kind: system, label: Beta, description: Two, at: [1, 0]}
relations:
  - {from: a, to: b, label: Sends events, technology: HTTPS}
```

```diagram
type: c4-context
elements:
  - {id: c, kind: system, label: Gamma, description: One, at: [0, 0]}
```
""",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    result = api.validate(draft)
    previews = draft.parent / "previews" / "diagrams"
    assert (previews / "fig-context.png").is_file()
    assert (previews / "2.png").is_file()
    assert any(path.endswith("previews/diagrams/fig-context.png") for path in result.artifacts)


# 7. Review regressions: frames, clearances and label context


def _distance_to_corner(point, rect):
    corners = (
        (rect[0], rect[1]),
        (rect[0] + rect[2], rect[1]),
        (rect[0] + rect[2], rect[1] + rect[3]),
        (rect[0], rect[1] + rect[3]),
    )
    return min(
        ((point[0] - x) ** 2 + (point[1] - y) ** 2) ** 0.5 for x, y in corners
    )


def _segment_enters_rect(start, end, rect, tolerance=0.05):
    """Does the segment go inside the rectangle, beyond a small tolerance?"""
    from docforge.diagrams.layout import segment_rect_interval

    shrunk = (
        rect[0] + tolerance,
        rect[1] + tolerance,
        rect[2] - 2 * tolerance,
        rect[3] - 2 * tolerance,
    )
    if shrunk[2] <= 0 or shrunk[3] <= 0:
        return False
    return segment_rect_interval(start, end, shrunk) is not None


def test_a_deployment_header_wraps_inside_its_frame():
    scene = fixture_scene("deployment.md")
    frame = next(frame for frame in scene.frames if frame.id == "old")
    rect = frame_label_rect(frame)
    assert rect is not None
    assert frame.x < rect[0]
    assert rect[0] + rect[2] <= frame.x + frame.w
    assert frame.y < rect[1]
    assert rect[1] + rect[3] < frame.y + frame.h
    header = next(
        item for item in scene.frames if item.id == "old"
    )
    from docforge.diagrams.layout import frame_label_lines

    assert len(frame_label_lines(header)) >= 2
    assert frame_label_box_overlaps(scene.frames, scene.boxes) == []


def test_a_header_wider_than_its_frame_is_reported_with_the_frame_id():
    from docforge.diagrams.layout import frame_label_too_wide

    frame = SceneFrame(
        id="narrow", label="Header", x=10, y=10, w=2, h=40, label_position="top-left"
    )
    assert frame_label_too_wide(frame) == "H"
    problems = scene_label_problems(Scene(width=40, height=60, frames=[frame]))
    assert any(
        problem.rule == "diagram_label_overlap" and problem.ids == ("narrow",)
        for problem in problems
    )


def test_routed_lines_keep_eight_points_from_foreign_boxes():
    scene = fixture_scene("deployment.md")
    for line in scene.lines:
        points = line_points(line)
        for box in scene.boxes:
            if box.id in (line.source, line.target):
                continue
            padded = (
                box.x - BOX_CLEARANCE,
                box.y - BOX_CLEARANCE,
                box.w + 2 * BOX_CLEARANCE,
                box.h + 2 * BOX_CLEARANCE,
            )
            for start, end in zip(points, points[1:]):
                assert not _segment_enters_rect(
                    start, end, padded
                ), f"{line.source}->{line.target} runs into {box.id}"


def test_a_routed_line_never_attaches_at_a_box_corner():
    scene = fixture_scene("deployment.md")
    boxes = {box.id: box for box in scene.boxes}
    for line in scene.lines:
        for point, box in (
            ((line.x1, line.y1), boxes[line.source]),
            ((line.x2, line.y2), boxes[line.target]),
        ):
            assert (
                _distance_to_corner(point, (box.x, box.y, box.w, box.h))
                >= CORNER_ATTACH_MARGIN
            )


def test_labels_sit_on_a_straight_run_and_out_of_a_header_band():
    scene = fixture_scene("deployment.md")
    bands = [
        band for band in (frame_header_band(frame) for frame in scene.frames) if band
    ]
    for line in scene.lines:
        rect = line_label_rect(line) or marker_rect(line)
        assert rect is not None
        for band in bands:
            assert not (
                rect[0] < band[0] + band[2]
                and band[0] < rect[0] + rect[2]
                and rect[1] < band[1] + band[3]
                and band[1] < rect[1] + rect[3]
            ), f"{line.source}->{line.target} label is in a header band"
        for vertex in line_points(line)[1:-1]:
            inside = (
                rect[0] <= vertex[0] <= rect[0] + rect[2]
                and rect[1] <= vertex[1] <= rect[1] + rect[3]
            )
            assert not inside, f"{line.source}->{line.target} label sits on a bend"


def test_a_label_never_covers_a_box_edge():
    scene = fixture_scene("context-auto.md")
    assert box_label_overlaps(scene.boxes, scene.lines) == []
    assert LABEL_BOX_TOLERANCE <= 0.5


def test_a_label_slides_away_from_another_line_crossing():
    scene = fixture_scene("context-auto.md")
    for line in scene.lines:
        rect = line_label_rect(line)
        if rect is None:
            continue
        for other in scene.lines:
            if other is line:
                continue
            if {other.source, other.target} == {line.source, line.target}:
                continue
            points = line_points(other)
            for start, end in zip(points, points[1:]):
                from docforge.diagrams.layout import segment_rect_interval

                shrunk = (rect[0] + 0.5, rect[1] + 0.5, rect[2] - 1.0, rect[3] - 1.0)
                assert segment_rect_interval(start, end, shrunk) is None, (
                    f"{line.source}->{line.target} label covers "
                    f"{other.source}->{other.target}"
                )
