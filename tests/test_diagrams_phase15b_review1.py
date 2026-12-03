"""Diagram phase 15, unit 15b review 1: geometry that must survive a region fit.

The invariant is structural: whatever a stretch does to a scene, every frame still
holds its members with the pad it started with, a nested frame stays inside its
parent, sibling frames never overlap, and every relation is drawn orthogonally
from the border of one element to the border of the other.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from docforge.diagrams.layout import (
    build_scene,
    frame_label_lines,
    frame_label_rect,
    line_points,
    scene_slide_font_size,
)
from docforge.diagrams.model import parse_diagram
from docforge.diagrams.layout import has_diagonal_segment

FIXTURES = Path(__file__).parent / "fixtures" / "diagrams"
PHASE13 = FIXTURES / "phase13"
PHASE14 = FIXTURES / "phase14"
PHASE15 = FIXTURES / "phase15"
REGION = (864.0, 356.4)
ALLOWED_CLOUD_TYPES = frozenset({"c4-context", "c4-container", "deployment"})


def _fixtures():
    return sorted(PHASE13.glob("*.yaml")) + sorted(
        PHASE14.glob("*.yaml")
    ) + sorted(PHASE15.glob("*.yaml"))


def _styles(diagram):
    declared = getattr(diagram, "style", None) or "classic"
    styles = [declared]
    for style in ("classic", "outline", "cloud"):
        if style == declared:
            continue
        if style == "cloud" and getattr(diagram, "type", "") not in ALLOWED_CLOUD_TYPES:
            continue
        styles.append(style)
    return styles


def _variant(diagram, style):
    declared = getattr(diagram, "style", None) or "classic"
    return diagram if style == declared else diagram.model_copy(update={"style": style})


def _rect(item):
    return (item.x, item.y, item.x + item.w, item.y + item.h)


def _within(inner, outer, tolerance=1e-6):
    return (
        inner[0] >= outer[0] - tolerance
        and inner[1] >= outer[1] - tolerance
        and inner[2] <= outer[2] + tolerance
        and inner[3] <= outer[3] + tolerance
    )


def _overlaps(first, second):
    return (
        min(first[2], second[2]) - max(first[0], second[0]) > 1e-6
        and min(first[3], second[3]) - max(first[1], second[1]) > 1e-6
    )


def _members(diagram):
    """frame id -> (element ids, child frame ids) named directly in ``contains``."""
    elements = {element.id for element in getattr(diagram, "elements", ())}
    frames = (
        list(diagram.nodes)
        if getattr(diagram, "nodes", None) is not None
        else list(diagram.boundaries)
    )
    frame_ids = {frame.id for frame in frames}
    found = {}
    for frame in frames:
        found[frame.id] = (
            [member for member in frame.contains if member in elements],
            [member for member in frame.contains if member in frame_ids],
        )
    return found


def _pad(frame_id, boxes, frames, members):
    """The pad the frame gives its members in the unstretched scene."""
    frame = frames[frame_id]
    element_ids, frame_ids = members[frame_id]
    rects = [_scene_rect(boxes[element]) for element in element_ids]
    rects += [_scene_rect(frames[child]) for child in frame_ids]
    if not rects:
        return None
    left = min(rect[0] for rect in rects)
    top = min(rect[1] for rect in rects)
    right = max(rect[2] for rect in rects)
    bottom = max(rect[3] for rect in rects)
    outer = _scene_rect(frame)
    return (
        left - outer[0],
        top - outer[1],
        outer[2] - right,
        outer[3] - bottom,
    )


def _scene_rect(item):
    return (item.x, item.y, item.x + item.w, item.y + item.h)


def _as_xyxy(rect):
    left, top, width, height = rect
    return (left, top, left + width, top + height)


def _attachment_rects(box, cloud):
    """The borders a line end may touch: the element box and, in cloud style,
    the icon frame and the hanging label block."""
    rects = [_scene_rect(box)]
    if not cloud:
        return rects
    from docforge.diagrams.cloud import _label_rect, _padded_icon_frame

    rects.append(_as_xyxy(_padded_icon_frame(box)))
    label = _label_rect(box)
    if label is not None:
        rects.append(
            (
                label[0] - 6.0,
                label[1] - 6.0,
                label[0] + label[2] + 6.0,
                label[1] + label[3] + 6.0,
            )
        )
    return rects


def _on_border(point, rect, tolerance=2.0):
    """A line end on, or just inside, an element's attachment border.

    A cylinder's cap is drawn inset from its bounding rectangle, and a cloud
    label hangs 6 pt below its icon, so the drawn edge may sit a few points
    inside the box. The invariant is that the end still touches its element, not
    that it lands on the bounding rectangle to the tenth of a point.
    """
    left, top, right, bottom = rect
    if abs(point[0] - left) <= tolerance or abs(point[0] - right) <= tolerance:
        return top - tolerance <= point[1] <= bottom + tolerance
    if abs(point[1] - top) <= tolerance or abs(point[1] - bottom) <= tolerance:
        return left - tolerance <= point[0] <= right + tolerance
    return (
        left - tolerance <= point[0] <= right + tolerance
        and top - tolerance <= point[1] <= bottom + tolerance
    )


def _scene_failures(diagram, scene, plain_scene, style):
    failures = []
    members = _members(diagram)
    plain_frames = {frame.id: frame for frame in plain_scene.frames}
    plain_boxes = {box.id: box for box in plain_scene.boxes}
    frames = {frame.id: frame for frame in scene.frames}
    boxes = {box.id: box for box in scene.boxes}
    cloud = style == "cloud"

    # frame ⊇ members + pad, and a child frame inside its parent with the pad
    for frame_id, (element_ids, child_ids) in members.items():
        if frame_id not in frames or frame_id not in plain_frames:
            continue
        outer = _scene_rect(frames[frame_id])
        pad = _pad(frame_id, plain_boxes, plain_frames, members)
        if pad is None:
            continue
        assert min(pad) > -1e-6, (frame_id, "negative pad in the plain scene", pad)
        for element_id in element_ids:
            if element_id not in boxes:
                continue
            inner = _scene_rect(boxes[element_id])
            needed = (
                inner[0] - pad[0],
                inner[1] - pad[1],
                inner[2] + pad[2],
                inner[3] + pad[3],
            )
            if not _within(needed, outer):
                failures.append(
                    f"{frame_id} does not hold {element_id} plus its pad: "
                    f"{needed} outside {outer}"
                )
        for child_id in child_ids:
            if child_id not in frames:
                continue
            inner = _scene_rect(frames[child_id])
            needed = (
                inner[0] - pad[0],
                inner[1] - pad[1],
                inner[2] + pad[2],
                inner[3] + pad[3],
            )
            if not _within(needed, outer):
                failures.append(
                    f"{frame_id} does not hold nested {child_id} plus its pad: "
                    f"{needed} outside {outer}"
                )

    # siblings never overlap
    parents = {}
    for frame_id, (_, child_ids) in members.items():
        for child_id in child_ids:
            parents[child_id] = frame_id
    groups = {}
    for frame_id in frames:
        groups.setdefault(parents.get(frame_id), []).append(frame_id)
    for siblings in groups.values():
        for index, first in enumerate(siblings):
            for second in siblings[index + 1 :]:
                if _overlaps(_scene_rect(frames[first]), _scene_rect(frames[second])):
                    failures.append(f"sibling frames {first} and {second} overlap")

    # every relation is orthogonal and still attached to its elements
    for line in scene.lines:
        if has_diagonal_segment(line):
            failures.append(f"{line.source}->{line.target} is drawn diagonally")
        points = line_points(line)
        for point, element_id in ((points[0], line.source), (points[-1], line.target)):
            box = boxes.get(element_id)
            if box is None:
                continue
            rects = _attachment_rects(box, cloud)
            if not any(_on_border(point, rect) for rect in rects):
                failures.append(
                    f"{line.source}->{line.target} ends at {point}, off {element_id}"
                )
    return failures


@pytest.mark.parametrize("path", _fixtures(), ids=lambda path: path.name)
def test_every_phase13_to_15_fixture_keeps_its_geometry(path: Path):
    diagram = parse_diagram(path.read_text(encoding="utf-8"))
    for style in _styles(diagram):
        variant = _variant(diagram, style)
        plain = build_scene(
            variant.model_copy(update={"fit": "none"}), caption=False
        )
        for region in (None, REGION):
            scene = build_scene(
                variant,
                caption=False,
                region=region,
            )
            failures = _scene_failures(variant, scene, plain, style)
            assert failures == [], (path.name, style, region, failures)


# R8 review: a cleared header stays readable.


def test_the_icon_header_stays_two_lines_with_its_icon():
    diagram = parse_diagram((PHASE15 / "r8-header-icon.yaml").read_text(encoding="utf-8"))
    scene = build_scene(diagram, caption=False)
    frames = {frame.id: frame for frame in scene.frames}
    south = frames["south"]
    lines = frame_label_lines(south)
    assert len(lines) <= 2, [line.text for line in lines]
    assert south.icon is not None
    icon = south.icon
    label = frame_label_rect(south)
    assert label is not None
    # The icon sits against the label, not back at the frame's left edge.
    adjacent = (
        abs(icon.x + icon.width + 4.0 - label[0]) <= 8.0
        or abs(label[0] + label[2] + 4.0 - icon.x) <= 8.0
    )
    assert adjacent, (icon, label)
    # Both are on the same side of the vertical relation.
    line = next(
        line for line in scene.lines if line.source == "svc" and line.target == "fw"
    )
    x = line_points(line)[0][0]
    assert (icon.x > x) == (label[0] > x), (x, icon, label)


# Text size: the readability rules cost less than half of the 15a figure.


def _font(path: Path) -> float:
    diagram = parse_diagram(path.read_text(encoding="utf-8"))
    scene = build_scene(diagram, caption=False, region=REGION)
    return scene_slide_font_size(scene, REGION)


def test_a_dense_grid_gives_back_half_of_the_stroke_drop():
    # 15a printed 7.722 pt; 1d3ecfc 6.899. Half of the drop is back at 7.311.
    assert _font(PHASE14 / "r7-dense-grid.yaml") >= 7.30


def test_a_dense_flow_gives_back_half_of_the_stroke_drop():
    # 15a printed 5.635 pt; 1d3ecfc 5.241. Half of the drop is back at 5.438.
    assert _font(PHASE13 / "infrastructure-flow.yaml") >= 5.43
