"""Diagrams phase 13a: sized grid tracks, spans, hidden labels and line kinds."""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from docforge.cli import app
from docforge.diagrams import (
    DiagramError,
    build_scene,
    check_diagram,
    check_diagram_source,
    parse_diagram,
    scene_to_svg,
)
from docforge.diagrams.deployment import node_element_ids
from docforge.diagrams.layout import (
    CELL_H,
    CELL_W,
    GAP_X,
    HIDDEN_GAP_X,
    HIDDEN_GAP_Y,
    LEGEND_ENTRY_GAP,
    LEGEND_TOP_GAP,
    LINE_HEIGHT,
    SMALL_CELL_H,
    SMALL_CELL_W,
    TEXT_PAD,
    boundary_element_ids,
    box_text_center,
    can_cap_height,
    can_radius,
    element_cells,
    frame_label_rect,
    has_diagonal_segment,
    line_label_rect,
    line_points,
    scene_min_font_size,
    segment_rect_interval,
)
from docforge.diagrams.model import diagram_to_yaml, element_block
from docforge.diagrams.pptx import _shift_text_below_icon
from docforge.diagrams.routing import frame_crossings
from docforge.diagrams.svg import scene_description
from docforge.diagrams.cloud import _label_rect, _padded_icon_frame
from docforge.diagrams.theme import line_tone_stroke

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "diagrams"
PHASE13 = FIXTURES / "phase13"
APPLICATION = PHASE13 / "application-grid.yaml"
INFRASTRUCTURE = PHASE13 / "infrastructure-grid.yaml"
SLIDE_REGION = (864.0, 356.4)


def fixture(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _intersects(
    first: tuple[float, float, float, float],
    second: tuple[float, float, float, float],
) -> bool:
    return (
        first[0] < second[0] + second[2]
        and second[0] < first[0] + first[2]
        and first[1] < second[1] + second[3]
        and second[1] < first[1] + first[3]
    )


def _contains(
    outer: tuple[float, float, float, float],
    inner: tuple[float, float, float, float],
    tolerance: float = 0.01,
) -> bool:
    return (
        outer[0] <= inner[0] + tolerance
        and outer[1] <= inner[1] + tolerance
        and outer[0] + outer[2] >= inner[0] + inner[2] - tolerance
        and outer[1] + outer[3] >= inner[1] + inner[3] - tolerance
    )


def _members(diagram) -> dict[str, tuple[str, ...]]:
    if hasattr(diagram, "nodes"):
        return node_element_ids(diagram)
    return boundary_element_ids(diagram)


def _inside_frame(frame, box) -> bool:
    return (
        frame.x <= box.x + box.w / 2 <= frame.x + frame.w
        and frame.y <= box.y + box.h / 2 <= frame.y + frame.h
    )


def _bend_count(line) -> int:
    return max(0, len(line_points(line)) - 2)


def _border_shadow_violations(scene):
    """Segments parallel to a frame border and closer than 4 pt."""
    violations = []
    for line in scene.lines:
        points = line_points(line)
        for start, end in zip(points, points[1:]):
            for frame in scene.frames:
                if abs(start[1] - end[1]) < 0.01:
                    y = start[1]
                    low, high = sorted((start[0], end[0]))
                    if low < frame.x + frame.w and high > frame.x:
                        distance = min(abs(y - frame.y), abs(y - (frame.y + frame.h)))
                        if distance < 4.0:
                            violations.append((line.source, line.target, frame.id, distance))
                elif abs(start[0] - end[0]) < 0.01:
                    x = start[0]
                    low, high = sorted((start[1], end[1]))
                    if low < frame.y + frame.h and high > frame.y:
                        distance = min(abs(x - frame.x), abs(x - (frame.x + frame.w)))
                        if distance < 4.0:
                            violations.append((line.source, line.target, frame.id, distance))
    return violations


def _foreign_frame_crossings(scene):
    boxes = {box.id: box for box in scene.boxes}
    violations = []
    for line in scene.lines:
        source = boxes.get(line.source)
        target = boxes.get(line.target)
        if source is None or target is None:
            continue
        for frame in scene.frames:
            if _inside_frame(frame, source) or _inside_frame(frame, target):
                continue
            crossings = frame_crossings(frame, line)
            if crossings:
                violations.append((line.source, line.target, frame.id, crossings))
    return violations


@pytest.mark.parametrize("path", [APPLICATION, INFRASTRUCTURE])
def test_fixture_parses_without_errors(path: Path):
    problems = check_diagram_source(fixture(path))
    errors = [problem for problem in problems if problem.severity == "error"]
    assert errors == [], errors


@pytest.mark.parametrize("path", [APPLICATION, INFRASTRUCTURE])
def test_no_two_boxes_overlap(path: Path):
    scene = build_scene(parse_diagram(fixture(path)), caption=False)
    for index, first in enumerate(scene.boxes):
        for second in scene.boxes[index + 1 :]:
            assert not _intersects(
                (first.x, first.y, first.w, first.h),
                (second.x, second.y, second.w, second.h),
            ), f"{first.id} and {second.id} overlap"


@pytest.mark.parametrize("path", [APPLICATION, INFRASTRUCTURE])
def test_every_frame_contains_its_members_and_no_foreign_box(path: Path):
    diagram = parse_diagram(fixture(path))
    scene = build_scene(diagram, caption=False)
    members = _members(diagram)
    boxes = {box.id: box for box in scene.boxes}
    for frame in scene.frames:
        frame_rect = (frame.x, frame.y, frame.w, frame.h)
        contained = set(members.get(frame.id, ()))
        for element_id in contained:
            box = boxes[element_id]
            assert _contains(frame_rect, (box.x, box.y, box.w, box.h)), (
                f"frame {frame.id} does not contain {element_id}"
            )
        for box in scene.boxes:
            if box.id in contained:
                continue
            assert not _intersects(
                frame_rect, (box.x, box.y, box.w, box.h)
            ), f"frame {frame.id} covers foreign box {box.id}"


@pytest.mark.parametrize("path", [APPLICATION, INFRASTRUCTURE])
def test_no_line_crosses_a_foreign_box(path: Path):
    problems = check_diagram(parse_diagram(fixture(path)))
    crossings = [
        problem
        for problem in problems
        if problem.rule == "diagram_line_crosses_element"
    ]
    assert crossings == [], crossings


def test_spanned_boxes_fill_their_block():
    diagram = parse_diagram(fixture(APPLICATION))
    cells = element_cells(diagram)
    gateway = cells["gateway"]
    assert gateway[2] > 2 * SMALL_CELL_W
    normaliser = cells["normaliser"]
    assert normaliser[3] > 2 * SMALL_CELL_H
    scene = build_scene(diagram, caption=False)
    boxes = {box.id: box for box in scene.boxes}
    assert boxes["gateway"].w == pytest.approx(gateway[2])
    assert boxes["normaliser"].h == pytest.approx(normaliser[3])


@pytest.mark.parametrize("style", ["classic", "outline"])
@pytest.mark.parametrize("kind", ["database", "queue"])
def test_a_compact_cylinder_fits_a_label_and_a_short_technology(style: str, kind: str):
    """Review 2: the cap must not eat a small database's one-line label + tech."""
    diagram = parse_diagram(
        "type: c4-container\n"
        f"style: {style}\n"
        "layout: grid\n"
        "elements:\n"
        "  - id: client\n"
        f"    kind: {kind}\n"
        "    size: small\n"
        "    label: Client state\n"
        "    technology: Compacted\n"
        "    at: [0, 0]\n"
        "  - {id: app, kind: container, label: App, technology: Kotlin, at: [0, 1]}\n"
        "relations:\n"
        "  - {from: app, to: client, label: Reads from}\n"
    )
    errors = [
        problem for problem in check_diagram(diagram) if problem.severity == "error"
    ]
    assert errors == [], errors
    if kind == "database":
        # A compact cylinder keeps a flatter cap so the text area grows; the
        # normal 100 pt cylinder keeps its historical 12 pt radius.
        assert can_cap_height(SMALL_CELL_H, compact=True) <= 9.0
        assert can_radius(SMALL_CELL_H, compact=True) < can_radius(CELL_H)


def test_hidden_labels_are_kept_for_alt_text_but_not_drawn():
    diagram = parse_diagram(fixture(APPLICATION))
    scene = build_scene(diagram, caption=False)
    assert scene.lines
    for line in scene.lines:
        assert line.label == ()
        assert line.label_text
        assert line_label_rect(line) is None
    description = scene_description(scene)
    assert "Sends scan events to" in description


def test_hidden_labels_shrink_the_gaps_to_the_routing_minimum():
    visible = parse_diagram(
        "type: c4-context\n"
        "layout: grid\n"
        "elements:\n"
        "  - {id: a, kind: system, label: A, at: [0, 0]}\n"
        "  - {id: b, kind: system, label: B, at: [0, 1]}\n"
        "relations:\n"
        "  - {from: a, to: b, label: Sends data to}\n"
    )
    hidden = parse_diagram(
        "type: c4-context\n"
        "layout: grid\n"
        "relation_labels: hidden\n"
        "elements:\n"
        "  - {id: a, kind: system, label: A, at: [0, 0]}\n"
        "  - {id: b, kind: system, label: B, at: [0, 1]}\n"
        "relations:\n"
        "  - {from: a, to: b, label: Sends data to}\n"
    )
    visible_cells = element_cells(visible)
    hidden_cells = element_cells(hidden)
    assert visible_cells["b"][0] - visible_cells["a"][0] == pytest.approx(CELL_W + GAP_X)
    assert hidden_cells["b"][0] - hidden_cells["a"][0] == pytest.approx(
        CELL_W + HIDDEN_GAP_X
    )
    assert hidden_cells["b"][1] - hidden_cells["a"][1] == pytest.approx(0.0)
    # The vertical gap is the hidden one as well.
    stacked = parse_diagram(
        "type: c4-context\n"
        "layout: grid\n"
        "relation_labels: hidden\n"
        "elements:\n"
        "  - {id: a, kind: system, label: A, at: [0, 0]}\n"
        "  - {id: b, kind: system, label: B, at: [1, 0]}\n"
    )
    assert element_cells(stacked)["b"][1] - element_cells(stacked)["a"][1] == pytest.approx(
        CELL_H + HIDDEN_GAP_Y
    )


@pytest.mark.parametrize(
    ("size", "expected_width", "expected_height"),
    [
        ("small", SMALL_CELL_W, SMALL_CELL_H),
        ("normal", CELL_W, CELL_H),
        ("wide", CELL_W * 1.5, CELL_H),
    ],
)
def test_element_size_picks_the_cell(size: str, expected_width: float, expected_height: float):
    diagram = parse_diagram(
        "type: c4-context\n"
        "layout: grid\n"
        f"elements:\n  - {{id: a, kind: system, label: A, at: [0, 0], size: {size}}}\n"
    )
    cell = element_cells(diagram)["a"]
    assert cell[2] == pytest.approx(expected_width)
    assert cell[3] == pytest.approx(expected_height)


def test_overlapping_spans_are_a_diagram_error_naming_both_ids_and_cells():
    with pytest.raises(DiagramError) as error:
        parse_diagram(
            "type: c4-context\n"
            "layout: grid\n"
            "elements:\n"
            "  - {id: first, kind: system, label: First, at: [0, 0], span: [2, 1]}\n"
            "  - {id: second, kind: system, label: Second, at: [1, 0]}\n"
        )
    message = str(error.value)
    assert "first" in message and "second" in message
    assert "[0, 0] to [1, 0]" in message
    assert "[1, 0]" in message


def test_a_span_that_crosses_a_foreign_frame_is_a_diagram_error():
    with pytest.raises(DiagramError) as error:
        parse_diagram(
            "type: c4-context\n"
            "layout: grid\n"
            "elements:\n"
            "  - {id: corner_a, kind: system, label: A, at: [0, 0]}\n"
            "  - {id: corner_b, kind: system, label: B, at: [2, 2]}\n"
            "  - {id: intruder, kind: system, label: I, at: [1, 1], span: [1, 2]}\n"
            "boundaries:\n"
            "  - {id: frame, label: Frame, contains: [corner_a, corner_b]}\n"
        )
    message = str(error.value)
    assert "intruder" in message and "frame" in message
    assert "[1, 1] to [1, 2]" in message


def test_unknown_line_key_is_a_diagram_error_with_the_relation():
    with pytest.raises(DiagramError) as error:
        parse_diagram(
            "type: c4-context\n"
            "layout: grid\n"
            "elements:\n"
            "  - {id: a, kind: system, label: A, at: [0, 0]}\n"
            "  - {id: b, kind: system, label: B, at: [0, 1]}\n"
            "relations:\n"
            "  - {from: a, to: b, label: Sends data to, line: missing}\n"
        )
    message = str(error.value)
    assert "a" in message and "b" in message
    assert "missing" in message


def test_line_kinds_draw_their_tone_and_dash_and_enter_the_key_once():
    diagram = parse_diagram(
        "type: c4-context\n"
        "layout: grid\n"
        "legend: none\n"
        "lines:\n"
        "  egress: {label: Internet egress, tone: warning}\n"
        "  private: {label: Kafka over private link, tone: accent, dashed: true}\n"
        "elements:\n"
        "  - {id: a, kind: system, label: A, at: [0, 0]}\n"
        "  - {id: b, kind: system, label: B, at: [0, 1]}\n"
        "  - {id: c, kind: system, label: C, at: [1, 0]}\n"
        "relations:\n"
        "  - {from: a, to: b, label: Sends data to, line: egress}\n"
        "  - {from: a, to: c, label: Sends data to, line: private}\n"
        "  - {from: b, to: c, label: Sends data to, line: egress}\n"
    )
    scene = build_scene(diagram, caption=False)
    strokes = {line.source + line.target: (line.stroke, line.dashed) for line in scene.lines}
    assert strokes["ab"][0] != strokes["ac"][0]
    assert strokes["ac"][1] is True
    assert strokes["ab"][1] is False
    # legend: none still keeps the line kinds, and each appears exactly once.
    labels = [item.label for item in scene.legend.items]
    assert labels == ["Internet egress", "Kafka over private link"]
    samples = [item.line for item in scene.legend.items]
    assert samples[0].dashed is False
    assert samples[1].dashed is True
    assert samples[1].stroke == strokes["ac"][0]


def test_step_marker_still_draws_when_labels_are_hidden():
    diagram = parse_diagram(
        "type: deployment\n"
        "style: cloud\n"
        "layout: grid\n"
        "relation_labels: hidden\n"
        "elements:\n"
        "  - {id: a, kind: container, label: A, at: [0, 0]}\n"
        "  - {id: b, kind: container, label: B, at: [0, 1]}\n"
        "relations:\n"
        "  - {from: a, to: b, label: Sends events to, step: 1}\n"
    )
    scene = build_scene(diagram, caption=False)
    line = scene.lines[0]
    assert line.label == ()
    assert line.marker == 1
    assert line.step is True


def test_defaults_do_not_change_the_serialised_diagram():
    source = fixture(FIXTURES / "grid.yaml")
    text = diagram_to_yaml(parse_diagram(source))
    for field in ("size:", "span:", "relation_labels:", "lines:"):
        assert field not in text


@pytest.mark.parametrize("path", [APPLICATION, INFRASTRUCTURE])
def test_fixtures_print_at_least_7pt_on_the_content_region(path: Path):
    scene = build_scene(parse_diagram(fixture(path)), caption=False)
    scale = min(SLIDE_REGION[0] / scene.width, SLIDE_REGION[1] / scene.height)
    printed = scene_min_font_size(scene) * scale
    assert printed >= 7.0, f"{path.name} prints at {printed:.2f} pt"
    # The SVG is deterministic for the same input.
    assert scene_to_svg(scene) == scene_to_svg(
        build_scene(parse_diagram(fixture(path)), caption=False)
    )


def test_a_spanned_cloud_element_centres_its_icon_and_label():
    scene = build_scene(parse_diagram(fixture(INFRASTRUCTURE)), caption=False)
    box = next(box for box in scene.boxes if box.id == "cluster")
    assert box.icon is not None
    label = _label_rect(box)
    assert label is not None
    # The label sits just under the icon, and the whole group is centred.
    assert 0.0 <= label[1] - (box.icon.y + box.icon.height) <= 8.0
    icon_centre = box.icon.x + box.icon.width / 2
    label_centre = label[0] + label[2] / 2
    box_centre = box.x + box.w / 2
    assert abs(icon_centre - box_centre) < 0.5
    assert abs(label_centre - box_centre) < 0.5
    group_top = box.icon.y
    group_bottom = label[1] + label[3]
    assert abs(
        (group_top + group_bottom) / 2 - (box.y + box.h / 2)
    ) < 1.0


@pytest.mark.parametrize("path", [APPLICATION, INFRASTRUCTURE])
def test_compact_routes_do_not_shadow_or_cross_foreign_frames(path: Path):
    scene = build_scene(parse_diagram(fixture(path)), caption=False)
    assert _border_shadow_violations(scene) == []
    assert _foreign_frame_crossings(scene) == []


@pytest.mark.parametrize("path", [APPLICATION, INFRASTRUCTURE])
def test_compact_routes_prefer_at_most_two_bends(path: Path):
    scene = build_scene(parse_diagram(fixture(path)), caption=False)
    bends = [_bend_count(line) for line in scene.lines]
    assert bends
    assert max(bends) <= 6
    # Most lines are direct or have one corner; a handful of unavoidable
    # detours may add a bend or two. Phase 15 review 1 draws every relation
    # orthogonally, so the long diagonals the figure used to allow now take a
    # deeper detour around the nested frames (4 of the 12 lines in the
    # infrastructure grid).
    assert sum(1 for count in bends if count > 2) <= max(4, len(bends) // 3)


def test_diagram_check_reports_the_unknown_line_with_its_line_number(tmp_path: Path):
    draft = tmp_path / "draft.md"
    draft.write_text(
        "Intro\n\n```diagram\n"
        "type: c4-context\n"
        "layout: grid\n"
        "elements:\n"
        "  - {id: a, kind: system, label: A, at: [0, 0]}\n"
        "  - {id: b, kind: system, label: B, at: [0, 1]}\n"
        "relations:\n"
        "  - {from: a, to: b, label: Sends data to, line: missing}\n"
        "```\n",
        encoding="utf-8",
    )
    result = CliRunner().invoke(app, ["diagram", str(draft), "--check"])
    assert result.exit_code == 1
    assert "line 3" in result.output
    assert "diagram_syntax" in result.output
    assert "missing" in result.output


def _on_border(
    point: tuple[float, float],
    rect: tuple[float, float, float, float],
    tolerance: float = 1.0,
) -> bool:
    x, y = point
    left, top, width, height = rect
    right, bottom = left + width, top + height
    if abs(x - left) <= tolerance and top - tolerance <= y <= bottom + tolerance:
        return True
    if abs(x - right) <= tolerance and top - tolerance <= y <= bottom + tolerance:
        return True
    if abs(y - top) <= tolerance and left - tolerance <= x <= right + tolerance:
        return True
    if abs(y - bottom) <= tolerance and left - tolerance <= x <= right + tolerance:
        return True
    return False


def _segment_through(start, end, rect) -> bool:
    shrunk = (rect[0] + 0.5, rect[1] + 0.5, rect[2] - 1.0, rect[3] - 1.0)
    if shrunk[2] <= 0 or shrunk[3] <= 0:
        return False
    return segment_rect_interval(start, end, shrunk) is not None


def _attachment_rects(box, cloud: bool):
    """The visible outline(s) a line may attach to for one element."""
    if not cloud:
        return [(box.x, box.y, box.w, box.h)]
    rects = [_padded_icon_frame(box)]
    label = _label_rect(box)
    if label is not None:
        rects.append(
            (
                label[0] - 6.0,
                label[1] - 6.0,
                label[2] + 12.0,
                label[3] + 12.0,
            )
        )
    return rects


@pytest.mark.parametrize("path", [APPLICATION, INFRASTRUCTURE])
def test_no_segment_passes_through_a_text_label(path: Path):
    scene = build_scene(parse_diagram(fixture(path)), caption=False)
    labels = [rect for box in scene.boxes for rect in (_label_rect(box),) if rect]
    labels.extend(
        rect for frame in scene.frames for rect in (frame_label_rect(frame),) if rect
    )
    for line in scene.lines:
        points = line_points(line)
        for start, end in zip(points, points[1:]):
            for rect in labels:
                assert not _segment_through(start, end, rect), (
                    f"{line.source} -> {line.target} strikes a label at {rect}"
                )


@pytest.mark.parametrize("path", [APPLICATION, INFRASTRUCTURE])
def test_every_line_starts_and_ends_on_an_element_border(path: Path):
    cloud = path is INFRASTRUCTURE
    scene = build_scene(parse_diagram(fixture(path)), caption=False)
    boxes = {box.id: box for box in scene.boxes}
    for line in scene.lines:
        points = line_points(line)
        for point, element_id in ((points[0], line.source), (points[-1], line.target)):
            rects = _attachment_rects(boxes[element_id], cloud)
            assert any(_on_border(point, rect) for rect in rects), (
                f"{line.source} -> {line.target} ends at {point}, "
                f"not on {element_id}'s border {rects}"
            )


def test_line_kind_key_matches_the_drawn_lines_and_sits_below_the_frames():
    diagram = parse_diagram(fixture(INFRASTRUCTURE))
    scene = build_scene(diagram, caption=False)
    by_label = {item.label: item for item in scene.legend.items}
    for key, kind in diagram.lines.items():
        item = by_label[kind.label]
        expected = line_tone_stroke(diagram, kind.tone)
        assert item.line is not None
        assert item.line.stroke == expected
        assert item.line.dashed == bool(kind.dashed)
        used = [line for line in scene.lines if line.tone == key]
        assert used, f"no drawn line uses {key}"
        assert used[0].stroke == item.line.stroke
        assert used[0].dashed == item.line.dashed

    # The key sits under the lowest frame, with a gap, and never on a border.
    lowest = max(frame.y + frame.h for frame in scene.frames)
    assert scene.legend is not None
    assert scene.legend.y >= lowest + LEGEND_TOP_GAP - 0.01
    key_rect = (scene.legend.x, scene.legend.y, scene.legend.w, scene.legend.h)
    for frame in scene.frames:
        assert not _intersects(
            key_rect, (frame.x, frame.y, frame.w, frame.h)
        ), f"key overlaps {frame.id}"

    # Entries keep their measured text width, so one label never reaches the
    # next sample.
    items = scene.legend.items
    for first, second in zip(items, items[1:]):
        if first.line is None or second.line is None:
            continue
        assert second.line.x1 >= first.text_x + first.text_w + LEGEND_ENTRY_GAP - 0.01


@pytest.mark.parametrize("path", [APPLICATION, INFRASTRUCTURE])
def test_long_diagonals_are_routed_orthogonally(path: Path):
    diagram = parse_diagram(fixture(path))
    scene = build_scene(diagram, caption=False)
    by_id = {element.id: element for element in diagram.elements}
    for line in scene.lines:
        source = element_block(by_id[line.source])
        target = element_block(by_id[line.target])
        row_gap = max(source[0] - target[2], target[0] - source[2], 0)
        column_gap = max(source[1] - target[3], target[1] - source[3], 0)
        if row_gap > 1 or column_gap > 1:
            assert not has_diagonal_segment(line), (
                f"{line.source} -> {line.target} is still a long diagonal"
            )

    # The relations review 2 names have at most two bends.
    named = {
        APPLICATION: [("lookup_response", "planner"), ("route_request", "planner")],
        INFRASTRUCTURE: [("internal_lb", "key_vault")],
    }[path]
    for source_id, target_id in named:
        line = next(
            item
            for item in scene.lines
            if item.source == source_id and item.target == target_id
        )
        assert _bend_count(line) <= 2, (
            f"{source_id} -> {target_id} has {_bend_count(line)} bends"
        )


def test_pptx_places_a_spanned_cloud_label_where_the_scene_does():
    scene = build_scene(parse_diagram(fixture(INFRASTRUCTURE)), caption=False)
    box = next(item for item in scene.boxes if item.id == "cluster")

    class _TextFrame:
        margin_top = None

    class _Shape:
        text_frame = _TextFrame()

    shape = _Shape()
    _shift_text_below_icon(shape, box, 1.0)
    block_height = sum(line.size * LINE_HEIGHT for line in box.text)
    shift = box_text_center(box, block_height) - (box.y + box.h / 2)
    assert shape.text_frame.margin_top.pt == pytest.approx(
        TEXT_PAD + 2 * shift
    )


