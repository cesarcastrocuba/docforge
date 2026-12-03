"""Diagrams phase 13b: the flow arrangement."""

from __future__ import annotations

import math
from pathlib import Path

import pytest
from typer.testing import CliRunner

from docforge.cli import app
from docforge.diagrams import (
    auto_positions,
    build_scene,
    check_diagram,
    check_diagram_source,
    diagram_to_yaml,
    parse_diagram,
    scene_min_font_size,
    scene_to_svg,
)
from docforge.diagrams.autolayout import placement_score
from docforge.diagrams.cloud import CLOUD_ICON_GAP, _group_rect
from docforge.diagrams.deployment import (
    translated_diagram,
    deployment_positions,
    node_element_ids,
)
from docforge.diagrams.layout import (
    PARALLEL_SAME_LINE,
    boundary_element_ids,
    element_shape,
    element_size,
    element_span,
    has_diagonal_segment,
    line_points,
)
from docforge.diagrams.model import element_block, find_diagram_blocks

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "diagrams"
PHASE13 = FIXTURES / "phase13"
APPLICATION = PHASE13 / "application-flow.yaml"
INFRASTRUCTURE = PHASE13 / "infrastructure-flow.yaml"
SLIDE_REGION = (864.0, 356.4)


def fixture(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _source(path: Path) -> str:
    return find_diagram_blocks(fixture(path))[0].source


def _positions(path: Path):
    diagram = parse_diagram(fixture(path))
    if hasattr(diagram, "nodes"):
        return diagram, deployment_positions(diagram)
    return diagram, auto_positions(diagram)


def _intersects(first, second) -> bool:
    return (
        first[0] < second[0] + second[2]
        and second[0] < first[0] + first[2]
        and first[1] < second[1] + second[3]
        and second[1] < first[1] + first[3]
    )


def _contains(outer, inner, tolerance: float = 0.01) -> bool:
    return (
        outer[0] <= inner[0] + tolerance
        and outer[1] <= inner[1] + tolerance
        and outer[0] + outer[2] >= inner[0] + inner[2] - tolerance
        and outer[1] + outer[3] >= inner[1] + inner[3] - tolerance
    )


def _members(diagram):
    if hasattr(diagram, "nodes"):
        return node_element_ids(diagram)
    return boundary_element_ids(diagram)


def _content_font_size(scene) -> float:
    return scene_min_font_size(scene) * min(
        SLIDE_REGION[0] / scene.width, SLIDE_REGION[1] / scene.height
    )


def _expected_box(element, cloud: bool):
    if cloud:
        from docforge.diagrams.cloud import cloud_element_size

        return cloud_element_size(element, compact=True)
    return element_size(element)


def _bend_count(line) -> int:
    return max(0, len(line_points(line)) - 2)


def _on_border(point, rect, tolerance: float = 1.0) -> bool:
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


def _attachment_rects(box, cloud: bool):
    if not cloud:
        return [(box.x, box.y, box.w, box.h)]
    from docforge.diagrams.cloud import _label_rect, _padded_icon_frame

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


# Parsing and geometry


@pytest.mark.parametrize("path", [APPLICATION, INFRASTRUCTURE])
def test_flow_fixtures_parse_and_check_without_errors(path: Path):
    problems = check_diagram_source(fixture(path))
    errors = [problem for problem in problems if problem.severity == "error"]
    assert errors == [], errors


@pytest.mark.parametrize("path", [APPLICATION, INFRASTRUCTURE])
def test_flow_fixtures_have_no_overlapping_boxes(path: Path):
    scene = build_scene(parse_diagram(fixture(path)), caption=False)
    for index, first in enumerate(scene.boxes):
        for second in scene.boxes[index + 1 :]:
            assert not _intersects(
                (first.x, first.y, first.w, first.h),
                (second.x, second.y, second.w, second.h),
            ), f"{first.id} and {second.id} overlap"


@pytest.mark.parametrize("path", [APPLICATION, INFRASTRUCTURE])
def test_flow_frames_contain_their_members_and_no_foreign_box(path: Path):
    diagram = parse_diagram(fixture(path))
    scene = build_scene(diagram, caption=False)
    members = _members(diagram)
    boxes = {box.id: box for box in scene.boxes}
    for frame in scene.frames:
        rect = (frame.x, frame.y, frame.w, frame.h)
        contained = set(members.get(frame.id, ()))
        for element_id in contained:
            box = boxes[element_id]
            assert _contains(rect, (box.x, box.y, box.w, box.h)), (
                f"frame {frame.id} does not contain {element_id}"
            )
        for box in scene.boxes:
            if box.id in contained:
                continue
            assert not _intersects(rect, (box.x, box.y, box.w, box.h)), (
                f"frame {frame.id} covers foreign box {box.id}"
            )


@pytest.mark.parametrize("path", [APPLICATION, INFRASTRUCTURE])
def test_flow_relations_do_not_cross_boxes_or_foreign_frames(path: Path):
    problems = check_diagram(parse_diagram(fixture(path)))
    errors = [problem for problem in problems if problem.severity == "error"]
    assert errors == [], errors


@pytest.mark.parametrize(
    "path",
    [
        PHASE13 / "application-grid.yaml",
        PHASE13 / "infrastructure-grid.yaml",
        APPLICATION,
        INFRASTRUCTURE,
    ],
)
def test_non_spanned_boxes_keep_their_element_size(path: Path):
    diagram = parse_diagram(fixture(path))
    scene = build_scene(diagram, caption=False)
    boxes = {box.id: box for box in scene.boxes}
    cloud = hasattr(diagram, "nodes")
    for element in diagram.elements:
        if element_span(element) != (1, 1):
            continue
        width, height = _expected_box(element, cloud)
        assert boxes[element.id].w == pytest.approx(width), element.id
        assert boxes[element.id].h == pytest.approx(height), element.id


@pytest.mark.parametrize("path", [APPLICATION, INFRASTRUCTURE])
def test_flow_lines_attach_to_the_drawn_boxes(path: Path):
    diagram = parse_diagram(fixture(path))
    scene = build_scene(diagram, caption=False)
    cloud = hasattr(diagram, "nodes")
    boxes = {box.id: box for box in scene.boxes}
    by_id = {element.id: element for element in diagram.elements}
    for line in scene.lines:
        points = line_points(line)
        for point, element_id in (
            (points[0], line.source),
            (points[-1], line.target),
        ):
            box = boxes[element_id]
            if not cloud and element_shape(by_id[element_id]) == "can":
                # A cylinder's cap is inset from the bounding box; the line
                # meets the drawn cap just inside the rectangle.
                assert (
                    box.x - 1.0 <= point[0] <= box.x + box.w + 1.0
                    and box.y - 1.0 <= point[1] <= box.y + box.h + 1.0
                ), f"{line.source} -> {line.target} ends outside {element_id}"
                continue
            rects = _attachment_rects(box, cloud)
            assert any(_on_border(point, rect) for rect in rects), (
                f"{line.source} -> {line.target} ends at {point}, "
                f"not on {element_id}'s border {rects}"
            )


@pytest.mark.parametrize("path", [APPLICATION, INFRASTRUCTURE])
def test_long_diagonals_are_routed_orthogonally_in_the_flow_fixtures(path: Path):
    from docforge.diagrams import place_diagram

    diagram = place_diagram(parse_diagram(fixture(path)))
    scene = build_scene(diagram, caption=False)
    by_id = {element.id: element for element in diagram.elements}
    cloud = hasattr(diagram, "nodes")
    for line in scene.lines:
        source = element_block(by_id[line.source])
        target = element_block(by_id[line.target])
        row_gap = max(source[0] - target[2], target[0] - source[2], 0)
        column_gap = max(source[1] - target[3], target[1] - source[3], 0)
        points = line_points(line)
        length = math.dist(points[0], points[-1])
        largest = max(
            *_expected_box(by_id[line.source], cloud),
            *_expected_box(by_id[line.target], cloud),
        )
        if row_gap <= 1 and column_gap <= 1 and length <= largest + 24.0:
            continue
        assert not has_diagonal_segment(line), (
            f"{line.source} -> {line.target} is still a long diagonal"
        )

    named = {
        APPLICATION: [("lookup_response", "planner"), ("route_request", "planner")],
        INFRASTRUCTURE: [
            ("network_peering", "cluster"),
            ("cluster", "private_dns"),
            ("internal_lb", "key_vault"),
        ],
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


# Reading order: inputs left, main line right, extras below


def test_application_sources_sit_in_the_first_column():
    diagram, positions = _positions(APPLICATION)
    first_column = min(column for _, column in positions.values())
    for source in ("shops", "carriers"):
        assert positions[source][1] == first_column, source


def test_application_main_line_runs_left_to_right():
    diagram, positions = _positions(APPLICATION)
    main = [
        "shops",
        "shop_source",
        "scan_events",
        "normaliser",
        "route_request",
        "planner",
        "route_response",
    ]
    columns = [positions[element_id][1] for element_id in main]
    assert columns == sorted(columns)
    assert len(set(columns)) == len(columns), columns


def test_application_extras_sit_below_the_element_they_connect_to():
    diagram, positions = _positions(APPLICATION)
    # The provider handler hangs under the lookup request that calls it, and
    # its two external services hang under the handler.
    assert positions["gateway"][0] > positions["lookup_request"][0]
    assert positions["gateway"][1] == positions["lookup_request"][1]
    for external in ("address_registry", "geocoding_api"):
        assert positions[external][0] > positions["gateway"][0], external
    # The stores hang under the planner that writes them.
    for store in ("shipment_state", "task_queue_state"):
        assert positions[store][0] > positions["planner"][0], store


def test_application_boundaries_stay_one_column():
    diagram, positions = _positions(APPLICATION)
    assert positions["shop_source"][1] == positions["shop_sink"][1]
    assert positions["shop_sink"][0] == positions["shop_source"][0] + 1
    assert positions["carrier_source"][1] == positions["carrier_sink"][1]
    assert positions["carrier_sink"][0] == positions["carrier_source"][0] + 1


def test_deployment_sources_and_main_platform_read_left_to_right():
    diagram, positions = _positions(INFRASTRUCTURE)
    assert positions["operators"][1] == positions["laptops"][1]
    first_column = min(column for _, column in positions.values())
    assert positions["operators"][1] == first_column
    # The hub sits left of the application network, which holds the cluster.
    assert positions["egress_firewall"][1] < positions["cluster"][1]
    assert positions["operators"][1] < positions["egress_firewall"][1]


def test_deployment_event_broker_and_third_party_services_sit_under_their_anchor():
    diagram, positions = _positions(INFRASTRUCTURE)
    # The event platform hangs under the application network that reaches it,
    # at the bottom right.
    assert positions["broker_cluster"][0] > positions["private_endpoint"][0]
    assert positions["broker_cluster"][1] > positions["cluster"][1]
    # The managed services sit under the application network.
    for service in ("identity", "key_vault", "registry"):
        assert positions[service][0] > positions["cluster"][0], service
    # The third-party services sit below the whole public cloud.
    cloud_bottom = max(
        positions[element][0]
        for element in ("egress_firewall", "cluster", "broker_connectors")
    )
    for external in ("address_registry", "geocoding_api"):
        assert positions[external][0] > cloud_bottom, external


def test_tb_flow_puts_sources_in_the_first_row_and_extras_in_the_next_column():
    diagram = parse_diagram(
        "type: c4-context\n"
        "arrange: flow\n"
        "elements:\n"
        "  - {id: a, kind: system, external: true, label: A}\n"
        "  - {id: b, kind: system, label: B}\n"
        "  - {id: c, kind: system, label: C}\n"
        "  - {id: d, kind: system, label: D}\n"
        "relations:\n"
        "  - {from: a, to: b, label: Sends data to}\n"
        "  - {from: b, to: c, label: Sends data to}\n"
        "  - {from: a, to: d, label: Sends data to}\n"
    )
    positions = auto_positions(diagram)
    assert positions["a"] == (0, 0)
    assert positions["b"] == (1, 0)
    assert positions["c"] == (2, 0)
    assert positions["d"] == (0, 1)


def test_tb_flow_on_a_deployment_reads_top_to_bottom():
    diagram = parse_diagram(
        "type: deployment\n"
        "arrange: flow\n"
        "elements:\n"
        "  - {id: operator, kind: person, label: Operator}\n"
        "  - {id: api, kind: container, label: API}\n"
        "  - {id: db, kind: database, label: Database}\n"
        "nodes:\n"
        "  - {id: office, label: Office, contains: [operator]}\n"
        "  - {id: cloud, label: Cloud, contains: [api, db]}\n"
        "relations:\n"
        "  - {from: operator, to: api, label: Calls}\n"
        "  - {from: api, to: db, label: Writes to}\n"
    )
    positions = deployment_positions(diagram)
    # The inputs are in the first row; the cloud starts on the next row. In TB
    # an element that only serves one block sits in the next column beside it,
    # which is the transposed form of "underneath" in LR.
    assert positions["operator"] == (0, 0)
    assert positions["api"] == (1, 0)
    assert positions["db"] == (1, 1)


# Score: flow is never meaningfully worse than layers


def _layers_positions(diagram):
    layered = diagram.model_copy(update={"arrange": "layers"})
    if hasattr(layered, "nodes"):
        return deployment_positions(layered)
    return auto_positions(layered)


@pytest.mark.parametrize(
    "path", [APPLICATION, INFRASTRUCTURE]
)
def test_flow_score_is_not_worse_than_layers(path: Path):
    diagram, positions = _positions(path)
    layers = _layers_positions(diagram)
    scored = translated_diagram(diagram) if hasattr(diagram, "nodes") else diagram
    flow_score = placement_score(scored, positions)
    layers_score = placement_score(scored, layers)
    margin = max(10, layers_score // 20)
    assert flow_score <= layers_score + margin, (
        f"flow {flow_score} vs layers {layers_score} on {path.name}"
    )


@pytest.mark.parametrize(
    "fixture_name", ["context-auto.md", "container-auto.md"]
)
def test_flow_score_on_the_existing_auto_layout_fixtures(fixture_name: str):
    source = _source(FIXTURES / "phase10" / fixture_name)
    diagram = parse_diagram(source)
    flow_diagram = diagram.model_copy(update={"arrange": "flow"})
    flow = auto_positions(flow_diagram)
    layers = auto_positions(diagram)
    flow_score = placement_score(flow_diagram, flow)
    layers_score = placement_score(diagram, layers)
    assert flow_score <= layers_score + max(10, layers_score // 20), (
        f"flow {flow_score} vs layers {layers_score} on {fixture_name}"
    )


# Defaults and serialisation


def test_layers_is_the_default_and_keeps_the_existing_output():
    source = _source(FIXTURES / "phase10" / "context-auto.md")
    diagram = parse_diagram(source)
    explicit = diagram.model_copy(update={"arrange": "layers"})
    assert auto_positions(diagram) == auto_positions(explicit)
    assert scene_to_svg(build_scene(diagram)) == scene_to_svg(build_scene(explicit))
    assert "arrange:" not in diagram_to_yaml(diagram)


def test_flow_survives_serialisation():
    diagram = parse_diagram(fixture(APPLICATION))
    text = diagram_to_yaml(diagram)
    assert "arrange: flow" in text
    assert parse_diagram(text).arrange == "flow"


def test_a_frozen_layout_drops_the_arrangement():
    from docforge.diagrams import place_diagram

    placed = place_diagram(parse_diagram(fixture(APPLICATION)))
    text = diagram_to_yaml(placed, include_layout=False)
    assert "at:" in text
    assert "arrange:" not in text


# Printing size on the deck content region


@pytest.mark.parametrize("path", [APPLICATION, INFRASTRUCTURE])
def test_flow_prints_larger_than_the_layered_placement(path: Path):
    diagram = parse_diagram(fixture(path))
    flow_scene = build_scene(diagram, caption=False)
    layers_diagram = diagram.model_copy(update={"arrange": "layers"})
    layers_scene = build_scene(layers_diagram, caption=False)
    assert _content_font_size(flow_scene) > _content_font_size(layers_scene)
    # A floor so a regression that halves the figure is caught; the exact
    # numbers are recorded in the phase 13b report.
    assert _content_font_size(flow_scene) >= 4.5, path.name


def test_diagram_check_accepts_a_flow_diagram(tmp_path: Path):
    draft = tmp_path / "draft.md"
    draft.write_text(
        "Intro\n\n```diagram\n" + fixture(APPLICATION) + "```\n",
        encoding="utf-8",
    )
    result = CliRunner().invoke(app, ["diagram", str(draft), "--check"])
    assert result.exit_code == 0, result.output


# Review 2: no two relations share a corridor, and a spanned cloud element
# attaches its lines to its icon + label group.


def _shared_corridor(first, second, same_line: float = PARALLEL_SAME_LINE) -> float:
    """The longest collinear stretch two relations draw as one segment."""
    longest = 0.0

    def segments(line):
        points = line_points(line)
        return list(zip(points, points[1:]))

    for a1, a2 in segments(first):
        for b1, b2 in segments(second):
            if (
                abs(a1[1] - a2[1]) < 0.1
                and abs(b1[1] - b2[1]) < 0.1
                and abs(a1[1] - b1[1]) < same_line
            ):
                low = max(min(a1[0], a2[0]), min(b1[0], b2[0]))
                high = min(max(a1[0], a2[0]), max(b1[0], b2[0]))
                longest = max(longest, high - low)
            elif (
                abs(a1[0] - a2[0]) < 0.1
                and abs(b1[0] - b2[0]) < 0.1
                and abs(a1[0] - b1[0]) < same_line
            ):
                low = max(min(a1[1], a2[1]), min(b1[1], b2[1]))
                high = min(max(a1[1], a2[1]), max(b1[1], b2[1]))
                longest = max(longest, high - low)
    return longest


@pytest.mark.parametrize(
    "path",
    [
        PHASE13 / "application-grid.yaml",
        PHASE13 / "infrastructure-grid.yaml",
        APPLICATION,
        INFRASTRUCTURE,
    ],
)
def test_no_two_relations_share_a_collinear_corridor(path: Path):
    scene = build_scene(parse_diagram(fixture(path)), caption=False)
    for index, first in enumerate(scene.lines):
        for second in scene.lines[index + 1 :]:
            shared = _shared_corridor(first, second)
            assert shared <= 8.0, (
                f"{first.source} -> {first.target} and "
                f"{second.source} -> {second.target} share {shared:.1f} pt "
                f"of one corridor in {path.name}"
            )


REVIEW_CORRIDORS = """
type: c4-container
style: classic
layout: grid
relation_labels: hidden
elements:
  - {id: source, kind: system, external: true, label: Source, size: small, at: [3, 0]}
  - {id: topic_top, kind: queue, label: Top topic, technology: Kafka, size: small, at: [2, 1]}
  - {id: service, kind: container, label: Handler, technology: Kotlin, at: [0, 2], span: [2, 1]}
  - {id: topic_low, kind: queue, label: Low topic, technology: Kafka, size: small, at: [3, 1]}
  - {id: topic_bottom, kind: queue, label: Bottom topic, technology: Kafka, size: small, at: [4, 1]}
  - {id: wide_handler, kind: container, label: Wide handler, technology: Kotlin, size: wide, at: [2, 4]}
relations:
  - {from: source, to: service, label: Calls}
  - {from: service, to: topic_top, label: Publishes}
  - {from: service, to: topic_low, label: Publishes}
  - {from: service, to: topic_bottom, label: Publishes}
  - {from: topic_top, to: service, label: Replies}
  - {from: wide_handler, to: topic_top, label: Sends back}
"""


def test_the_review_corridors_are_separated():
    """A fan-out and a return run must not print as one line (review 2)."""
    scene = build_scene(parse_diagram(REVIEW_CORRIDORS), caption=False)
    assert len(scene.lines) == 6
    for index, first in enumerate(scene.lines):
        for second in scene.lines[index + 1 :]:
            assert _shared_corridor(first, second) <= 8.0, (
                f"{first.source} -> {first.target} and "
                f"{second.source} -> {second.target} overlap"
            )


SPANNED_CLOUD = """
type: deployment
style: cloud
layout: grid
elements:
  - {id: consumer, kind: container, label: Consumer, technology: Kotlin, at: [0, 2]}
  - {id: hub, kind: container, label: Tracking hub, technology: Kotlin, at: [1, 2], span: [3, 1]}
  - {id: store, kind: database, label: Data store, technology: SQL, at: [5, 0]}
  - {id: other, kind: container, label: Other, technology: Go, at: [1, 0]}
nodes:
  - {id: subnet, label: Private subnet, contains: [hub, other]}
  - {id: cloud, label: Public cloud, contains: [subnet, consumer, store]}
relations:
  - {from: consumer, to: hub, label: Calls}
  - {from: hub, to: store, label: Writes to}
"""


def _group_contains(rect, point, margin: float = CLOUD_ICON_GAP + 1.0) -> bool:
    return (
        rect[0] - margin <= point[0] <= rect[0] + rect[2] + margin
        and rect[1] - margin <= point[1] <= rect[1] + rect[3] + margin
    )


@pytest.mark.parametrize(
    "source, element_id",
    [
        (SPANNED_CLOUD, "hub"),
        (fixture(PHASE13 / "infrastructure-grid.yaml"), "cluster"),
    ],
)
def test_a_spanned_cloud_element_attaches_lines_to_its_group(
    source: str, element_id: str
):
    scene = build_scene(parse_diagram(source), caption=False)
    boxes = {box.id: box for box in scene.boxes}
    spanned = boxes[element_id]
    group = _group_rect(spanned)
    assert spanned.h > CLOUD_ICON_GAP + group[3] + 20.0, "the fixture spans rows"
    checked = 0
    for line in scene.lines:
        if line.source != element_id:
            continue
        checked += 1
        start = line_points(line)[0]
        assert _group_contains(group, start), (
            f"{line.source} -> {line.target} starts at {start}, outside the "
            f"icon + label group {group} of the block {spanned.h:.0f} pt tall"
        )
        # The block's bottom border is well below the group and must not be the
        # attachment point; that is what made the line start from nowhere.
        assert start[1] < spanned.y + spanned.h - 10.0
    assert checked

