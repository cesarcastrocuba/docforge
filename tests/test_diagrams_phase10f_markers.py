"""Diagrams phase 10f (R3 and R4): clear step markers and cloud obstacle routing."""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from docforge.diagrams import (
    build_scene,
    check_diagram,
    check_diagram_source,
    find_diagram_blocks,
    parse_diagram,
)
from docforge.diagrams.cloud import CLOUD_ICON_GAP, CLOUD_ICON_SIZE
from docforge.diagrams.layout import (
    LINE_HEIGHT,
    MARKER_RADIUS,
    SceneBox,
    SceneLine,
    box_text_center,
    frame_label_rect,
    line_label_center,
    line_label_rect,
    line_points,
    marker_rect,
    rects_intersect,
    segment_rect_interval,
    text_width,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "diagrams" / "phase10f"


@pytest.fixture(autouse=True)
def _isolated_icon_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Run deterministically without relying on synced vendor icon packs."""
    from docforge.diagrams.icons import clear_caches

    monkeypatch.setenv("DOCFORGE_ICON_DIR", str(tmp_path / "empty-icons"))
    clear_caches()
    yield
    clear_caches()


def _cloud_diagram(fixture_name: str):
    text = (FIXTURES / fixture_name).read_text(encoding="utf-8")
    blocks = find_diagram_blocks(text)
    return parse_diagram(blocks[1].source)


def _icon_frame_of(box: SceneBox) -> tuple[float, float, float, float]:
    if box.icon is None:
        return (box.x, box.y, box.w, box.h)
    width = box.icon.box_width or CLOUD_ICON_SIZE
    height = box.icon.box_height or CLOUD_ICON_SIZE
    return (
        box.x + (box.w - width) / 2,
        box.y,
        width,
        height,
    )


def _label_rect_of(box: SceneBox) -> tuple[float, float, float, float] | None:
    if not box.text:
        return None
    widest = max(text_width(item.text, item.size) for item in box.text)
    height = sum(item.size * LINE_HEIGHT for item in box.text)
    centre_y = box_text_center(box, height)
    return (
        box.x + (box.w - widest) / 2,
        centre_y - height / 2,
        widest,
        height,
    )


def _segment_hits(
    start: tuple[float, float],
    end: tuple[float, float],
    rect: tuple[float, float, float, float],
    tolerance: float = 1.0,
) -> bool:
    shrunk = (
        rect[0] + tolerance,
        rect[1] + tolerance,
        rect[2] - 2 * tolerance,
        rect[3] - 2 * tolerance,
    )
    if shrunk[2] <= 0 or shrunk[3] <= 0:
        return False
    return segment_rect_interval(start, end, shrunk) is not None


def _point_on_line_visible_segment(
    centre: tuple[float, float], line: SceneLine
) -> bool:
    points = line_points(line)
    for start, end in zip(points, points[1:]):
        length = math.hypot(end[0] - start[0], end[1] - start[1])
        if length < 2 * MARKER_RADIUS + 2.0:
            continue
        dx, dy = end[0] - start[0], end[1] - start[1]
        proj = ((centre[0] - start[0]) * dx + (centre[1] - start[1]) * dy) / (
            length * length
        )
        if not (0.0 <= proj <= 1.0):
            continue
        px = start[0] + proj * dx
        py = start[1] + proj * dy
        if math.hypot(centre[0] - px, centre[1] - py) <= 0.6:
            return True
    return False


# --- R3: Step markers and auto-numbered markers stay clear ---


def test_markers_never_overlap_each_other_on_network_cloud():
    scene = build_scene(_cloud_diagram("network.md"), caption=False)
    markers = [(line, marker_rect(line)) for line in scene.lines if line.marker]
    assert markers, "network cloud fixture exercises auto-numbered markers"
    for index, (first_line, first_rect) in enumerate(markers):
        assert first_rect is not None
        for second_line, second_rect in markers[index + 1 :]:
            assert second_rect is not None
            assert not rects_intersect(first_rect, second_rect), (
                f"marker {first_line.marker} ({first_line.source}->{first_line.target}) "
                f"overlaps marker {second_line.marker} ({second_line.source}->{second_line.target})"
            )


def test_step_marker_avoids_later_relation_label():
    # Step 1 appears before the unnumbered relation in YAML order and runs
    # across the same corridor where the unnumbered label sits; the step marker
    # must slide away from the drawn label even though the label comes later.
    source = """
type: c4-container
style: cloud
elements:
  - {id: a, kind: container, label: "Alpha", technology: "Go", description: "One", at: [0, 1]}
  - {id: b, kind: container, label: "Beta", technology: "Go", description: "Two", at: [2, 1]}
  - {id: c, kind: container, label: "Gamma", technology: "Go", description: "Three", at: [1, 0]}
  - {id: d, kind: container, label: "Delta", technology: "Go", description: "Four", at: [1, 2]}
relations:
  - {from: a, to: b, label: "Primary flow", technology: "HTTPS", step: 1}
  - {from: c, to: d, label: "Same consumer group", technology: "Kafka"}
"""
    scene = build_scene(parse_diagram(source), caption=False)
    step_line = next(line for line in scene.lines if line.step)
    label_line = next(line for line in scene.lines if not line.step)
    assert not label_line.marker, "the wide horizontal corridor fits the drawn label"
    m_rect = marker_rect(step_line)
    l_rect = line_label_rect(label_line)
    assert m_rect is not None and l_rect is not None
    assert not rects_intersect(m_rect, l_rect)

    # Also verify on two-roots.md cloud: step 4 ("Events") never overlaps
    # "Same consumer group" on standby -> broker.
    two_roots = build_scene(_cloud_diagram("two-roots.md"), caption=False)
    step4 = next(line for line in two_roots.lines if line.marker == 4)
    standby = next(
        line
        for line in two_roots.lines
        if (line.source, line.target) == ("standby", "broker")
    )
    step4_rect = marker_rect(step4)
    standby_rect = marker_rect(standby) if standby.marker else line_label_rect(standby)
    assert step4_rect is not None and standby_rect is not None
    assert not rects_intersect(step4_rect, standby_rect)


def test_markers_stay_clear_of_element_icons_and_labels():
    scene = build_scene(_cloud_diagram("network.md"), caption=False)
    for line in scene.lines:
        m_rect = marker_rect(line)
        if m_rect is None:
            continue
        for box in scene.boxes:
            icon_rect = _icon_frame_of(box)
            shrunk_icon = (
                icon_rect[0] + 0.5,
                icon_rect[1] + 0.5,
                icon_rect[2] - 1.0,
                icon_rect[3] - 1.0,
            )
            assert not rects_intersect(m_rect, shrunk_icon), (
                f"marker {line.marker} overlaps icon of '{box.id}'"
            )
            lbl = _label_rect_of(box)
            if lbl is not None:
                shrunk_lbl = (lbl[0] + 0.5, lbl[1] + 0.5, lbl[2] - 1.0, lbl[3] - 1.0)
                assert not rects_intersect(m_rect, shrunk_lbl), (
                    f"marker {line.marker} overlaps label of '{box.id}'"
                )


def test_marker_stays_on_its_own_line_and_clear_of_frame_headers():
    # A step relation routed into a subnet with a top-left header icon and text
    # must stay on a visible segment of its own polyline (never detached off-line
    # below a header band) and avoid both the header icon and header text.
    source = """
type: deployment
style: cloud
layout: grid
nodes:
  - {id: sub, label: "Shared routing subnet", technology: "10.0.1.0/24", icon: azure/subnet, contains: [c, b]}
elements:
  - {id: a, kind: container, label: "Ingress", technology: "Envoy", description: "Entry", at: [0, 0]}
  - {id: c, kind: container, label: "Filter", technology: "Envoy", description: "Sidecar", at: [1, 0]}
  - {id: b, kind: container, label: "Worker", technology: "Go", description: "App", at: [1, 1]}
relations:
  - {from: a, to: b, label: "Forwards", technology: "gRPC", step: 1}
"""
    scene = build_scene(parse_diagram(source), caption=False)
    line = scene.lines[0]
    m_rect = marker_rect(line)
    assert m_rect is not None
    centre = line_label_center(line)
    assert _point_on_line_visible_segment(centre, line)
    for frame in scene.frames:
        header = frame_label_rect(frame)
        if header is not None:
            assert not rects_intersect(m_rect, header)
        if frame.icon is not None:
            icon_box = (
                frame.icon.x,
                frame.icon.y,
                frame.icon.width,
                frame.icon.height,
            )
            assert not rects_intersect(m_rect, icon_box)

    # Also test direct collision detection when a marker is forced onto a zero-length
    # segment, onto another marker, onto a relation label, onto an icon/label, or
    # onto a frame header.
    from docforge.diagrams.cloud import cloud_marker_collision_problems

    zero_line = SceneLine(
        50.0, 50.0, 50.0, 50.0, marker=1, step=True, source="a", target="b"
    )
    problems = cloud_marker_collision_problems(
        scene.__class__(width=200, height=200, lines=[zero_line])
    )
    assert [p.rule for p in problems] == ["diagram_marker_collision"]
    assert problems[0].severity == "warning"
    assert problems[0].ids == ("a", "b")


def test_step_marker_on_the_label_attachment_run_is_clear():
    # Two stacked elements in the same subnet used to leave a 14 pt run. Review
    # 3 starts a downward line at the source label bottom, so the run is now
    # 23 pt and visibly holds the 16 pt circle; the warning is not expected.
    # The zero-length case above still covers the collision warning.
    source = """
type: deployment
style: cloud
layout: grid
nodes:
  - {id: sub, label: "App subnet", technology: "10.0.0.0/24", contains: [top, bottom]}
elements:
  - {id: top, kind: container, label: "Ingress", technology: "Envoy", description: "Top", at: [0, 0]}
  - {id: bottom, kind: database, label: "Store", technology: "PostgreSQL", description: "Bottom", at: [1, 0]}
relations:
  - {from: top, to: bottom, label: "Writes", technology: "TCP", step: 1}
"""
    problems = check_diagram_source(source)
    assert not [p for p in problems if p.rule == "diagram_marker_collision"]


def test_auto_numbered_fallback_marker_follows_the_same_collision_rule():
    # An unnumbered relation whose long label cannot fit becomes an auto-numbered
    # fallback marker. R1 widened the row gap this fixture used to squeeze to
    # 14 pt, so the marker now has a visible 22 pt run and must NOT warn; the
    # collision side of the same rule is covered by
    # test_unplaceable_marker_on_hidden_or_crowded_segment_warns_marker_collision.
    source = """
type: deployment
style: cloud
layout: grid
nodes:
  - {id: sub, label: "Cluster", technology: "Private", contains: [top]}
elements:
  - {id: top, kind: container, label: "Workers", technology: "Containers", description: "Top", at: [0, 0]}
  - {id: bottom, kind: container, label: "Registry", technology: "Images", description: "Bottom", at: [1, 0]}
relations:
  - {from: top, to: bottom, label: "Pulls signed container images on startup", technology: "HTTPS"}
"""
    problems = check_diagram_source(source)
    rules = {p.rule for p in problems}
    assert "diagram_marker_used" in rules
    assert "diagram_marker_collision" not in rules


# --- R4: Cloud obstacle routing, icon-frame arrowheads, and crossing check ---


@pytest.mark.parametrize("fixture_name", ["two-roots.md", "network.md", "process.md"])
def test_cloud_routing_keeps_lines_off_icons_and_labels(fixture_name: str):
    diagram = _cloud_diagram(fixture_name)
    scene = build_scene(diagram, caption=False)
    for line in scene.lines:
        points = line_points(line)
        for box in scene.boxes:
            lbl = _label_rect_of(box)
            if box.id in (line.source, line.target):
                if lbl is not None:
                    for start, end in zip(points, points[1:]):
                        assert not _segment_hits(start, end, lbl, tolerance=0.5), (
                            f"{fixture_name}: {line.source}->{line.target} strikes "
                            f"own label of '{box.id}'"
                        )
                continue
            icon_rect = _icon_frame_of(box)
            for start, end in zip(points, points[1:]):
                assert not _segment_hits(start, end, icon_rect, tolerance=1.0), (
                    f"{fixture_name}: {line.source}->{line.target} crosses "
                    f"icon of '{box.id}'"
                )
                if lbl is not None:
                    assert not _segment_hits(start, end, lbl, tolerance=1.0), (
                        f"{fixture_name}: {line.source}->{line.target} crosses "
                        f"label of '{box.id}'"
                    )


@pytest.mark.parametrize("fixture_name", ["two-roots.md", "network.md"])
def test_cloud_routed_arrowheads_end_on_the_icon_frame_edge(fixture_name: str):
    scene = build_scene(_cloud_diagram(fixture_name), caption=False)
    boxes = {box.id: box for box in scene.boxes}
    routed = [line for line in scene.lines if line.points]
    assert routed, f"{fixture_name} must exercise cloud routing"
    for line in scene.lines:
        target = boxes[line.target]
        pts = line_points(line)
        prev, tip = pts[-2], pts[-1]
        # Straight vertical upward lines between stacked elements stop below the
        # target's label block; every other line ends on the padded icon frame.
        if (
            not line.points
            and abs(tip[0] - prev[0]) < 1e-6
            and tip[1] < prev[1]
            and target.text
        ):
            continue
        left, top, width, height = _icon_frame_of(target)
        pad_l = left - CLOUD_ICON_GAP
        pad_r = left + width + CLOUD_ICON_GAP
        pad_t = top - CLOUD_ICON_GAP
        pad_b = top + height + CLOUD_ICON_GAP
        on_x = (
            abs(tip[0] - pad_l) <= 0.6 or abs(tip[0] - pad_r) <= 0.6
        ) and pad_t - 0.6 <= tip[1] <= pad_b + 0.6
        on_y = (
            abs(tip[1] - pad_t) <= 0.6 or abs(tip[1] - pad_b) <= 0.6
        ) and pad_l - 0.6 <= tip[0] <= pad_r + 0.6
        assert on_x or on_y, (
            f"{fixture_name}: {line.source}->{line.target} arrowhead {tip} "
            f"missed padded icon frame {(pad_l, pad_t, pad_r - pad_l, pad_b - pad_t)}"
        )


def test_cloud_crossing_check_uses_icon_and_label_obstacle():
    # 1. On process.md cloud, diagonal lines pass through empty corners of the
    #    124x84 cells without touching any icon or label, and gateway->t-reply
    #    routes around t-call: zero diagram_line_crosses_element errors.
    process_problems = check_diagram(_cloud_diagram("process.md"))
    assert [
        p for p in process_problems if p.rule == "diagram_line_crosses_element"
    ] == []

    # 2. When a cloud scene has a line crossing a foreign element's icon or
    #    label block (e.g. a boxed-in unroutable crossing or check_cloud_scene),
    #    diagram_line_crosses_element is reported as an error.
    from docforge.diagrams.cloud import cloud_line_crossing_problems

    scene = build_scene(
        parse_diagram(
            """
type: c4-container
style: cloud
elements:
  - {id: a, kind: container, label: "Alpha", technology: "Go", description: "One", at: [0, 0]}
  - {id: mid, kind: container, label: "Wide middle service", technology: "Java", description: "Two", at: [0, 1]}
  - {id: b, kind: container, label: "Beta", technology: "Go", description: "Three", at: [0, 2]}
relations:
  - {from: a, to: b, label: "Calls", technology: "HTTP"}
"""
        ),
        caption=False,
    )
    # Routed scene itself is clean:
    assert cloud_line_crossing_problems(scene) == []

    # Forcing a line through mid's icon and through mid's label block both trigger
    # diagram_line_crossing_problems, while a line in the empty outer cell margin
    # above the label and left of the icon does not.
    mid = next(box for box in scene.boxes if box.id == "mid")
    icon_rect = _icon_frame_of(mid)
    lbl_rect = _label_rect_of(mid)
    assert lbl_rect is not None

    through_icon = SceneLine(
        scene.boxes[0].x,
        icon_rect[1] + icon_rect[3] / 2,
        scene.boxes[2].x,
        icon_rect[1] + icon_rect[3] / 2,
        source="a",
        target="b",
    )
    icon_hits = cloud_line_crossing_problems(
        scene.__class__(width=scene.width, height=scene.height, boxes=scene.boxes, lines=[through_icon])
    )
    assert [p.rule for p in icon_hits] == ["diagram_line_crosses_element"]
    assert icon_hits[0].severity == "error"

    through_label = SceneLine(
        scene.boxes[0].x + scene.boxes[0].w,
        lbl_rect[1] + lbl_rect[3] / 2,
        scene.boxes[2].x,
        lbl_rect[1] + lbl_rect[3] / 2,
        source="a",
        target="b",
    )
    label_hits = cloud_line_crossing_problems(
        scene.__class__(width=scene.width, height=scene.height, boxes=scene.boxes, lines=[through_label])
    )
    assert [p.rule for p in label_hits] == ["diagram_line_crosses_element"]

    # Vertical line inside mid's 124x84 cell (mid.x + 2) when mid has a short
    # label narrower than the cell: outside both icon_rect and lbl_rect -> clean!
    narrow_scene = build_scene(
        parse_diagram(
            """
type: c4-container
style: cloud
elements:
  - {id: top, kind: container, label: "Top", technology: "Go", description: "One", at: [0, 0]}
  - {id: mid, kind: container, label: "Mid", technology: "Go", description: "Two", at: [1, 0]}
  - {id: bot, kind: container, label: "Bot", technology: "Go", description: "Three", at: [2, 0]}
"""
        ),
        caption=False,
    )
    narrow_mid = next(box for box in narrow_scene.boxes if box.id == "mid")
    empty_margin_line = SceneLine(
        narrow_mid.x + 4.0,
        narrow_scene.boxes[0].y,
        narrow_mid.x + 4.0,
        narrow_scene.boxes[2].y,
        source="top",
        target="bot",
    )
    assert (
        cloud_line_crossing_problems(
            narrow_scene.__class__(
                width=narrow_scene.width,
                height=narrow_scene.height,
                boxes=narrow_scene.boxes,
                lines=[empty_margin_line],
            )
        )
        == []
    )
