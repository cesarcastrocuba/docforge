"""Tests for phase 4: C4 component, deployment and sequence diagrams."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Sequence

import docx
import pytest
from lxml import etree
from pptx import Presentation
from pptx.oxml.ns import qn
from pptx.util import Pt

from docforge.diagrams import (
    DeploymentDiagram,
    build_scene,
    check_diagram_source,
    diagram_to_yaml,
    import_file,
    parse_diagram,
    place_diagram,
    scene_to_svg,
)
from docforge.diagrams.docx import add_scene_paragraph
from docforge.diagrams.layout import (
    CHAR_WIDTH_FACTOR,
    LINE_HEIGHT,
    Scene,
    frame_label_rect,
    label_overlaps,
    line_label_center,
    line_label_rect,
)
from docforge.diagrams.pptx import draw_scene_on_slide
from docforge.diagrams.sequence import SELF_LOOP_H, SELF_LOOP_W
from docforge.validate.checker import DocumentValidator

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "diagrams"
PHASE4 = FIXTURES / "phase4"
EXAMPLES = ("component.yaml", "deployment.yaml", "sequence.yaml")


def source(name: str) -> str:
    return (PHASE4 / name).read_text(encoding="utf-8")


def diagram(name: str):
    return parse_diagram(source(name))


def rules(text: str) -> set[str]:
    return {problem.rule for problem in check_diagram_source(text)}


def scene_of(name: str) -> Scene:
    return build_scene(diagram(name))


def svg_tree(one_scene: Scene) -> etree._Element:
    return etree.fromstring(scene_to_svg(one_scene).encode("utf-8"))


def pptx_shapes(one_scene: Scene) -> dict[str, object]:
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    draw_scene_on_slide(slide, one_scene, (0, 0, int(Pt(1000)), int(Pt(600))))
    return {shape.name: shape for shape in slide.shapes}


def docx_shapes(one_scene: Scene) -> list[etree._Element]:
    document = docx.Document()
    paragraph = document.add_paragraph()
    add_scene_paragraph(document, paragraph, one_scene, 100000)
    group = document.element.body.xpath(".//*[local-name()='wpc']")[0]
    return group.xpath("./*[local-name()='wsp']")


def docx_shape(shapes: Sequence[etree._Element], name: str) -> etree._Element:
    for shape in shapes:
        if shape.xpath("./*[local-name()='cNvPr']")[0].get("name") == name:
            return shape
    raise AssertionError(f"shape {name!r} not found")


def child(element: etree._Element, local: str):
    found = element.xpath(f"./*[local-name()='{local}']")
    return found[0] if found else None


def text_of(element: etree._Element) -> str:
    return "".join(node.text or "" for node in element.xpath(".//*[local-name()='t']"))


def intersects(first: tuple[float, float, float, float], second: tuple[float, float, float, float]) -> bool:
    return (
        first[0] < second[0] + second[2]
        and second[0] < first[0] + first[2]
        and first[1] < second[1] + second[3]
        and second[1] < first[1] + first[3]
    )


def segment_intersects_rect(
    x1: float, y1: float, x2: float, y2: float,
    rect: tuple[float, float, float, float],
) -> bool:
    """Liang-Barsky: does a segment enter the rectangle's interior or edge?"""
    left, top, width, height = rect
    right, bottom = left + width, top + height
    dx, dy = x2 - x1, y2 - y1
    low, high = 0.0, 1.0
    for direction, distance in (
        (-dx, x1 - left),
        (dx, right - x1),
        (-dy, y1 - top),
        (dy, bottom - y1),
    ):
        if direction == 0:
            if distance < 0:
                return False
            continue
        ratio = distance / direction
        if direction < 0:
            low = max(low, ratio)
        else:
            high = min(high, ratio)
        if low > high:
            return False
    return True


def message_label_rect(line) -> tuple[float, float, float, float]:
    """The white label rectangle an emitter draws for one message."""
    widest = max(
        (len(text.text) * text.size * CHAR_WIDTH_FACTOR for text in line.label),
        default=0.0,
    )
    height = sum(text.size * LINE_HEIGHT for text in line.label)
    centre_x, centre_y = line_label_center(line)
    return (centre_x - widest / 2 - 2, centre_y - height / 2 - 1, widest + 4, height + 2)


def contains(outer: tuple[float, float, float, float], inner: tuple[float, float, float, float]) -> bool:
    return (
        inner[0] > outer[0]
        and inner[1] > outer[1]
        and inner[0] + inner[2] < outer[0] + outer[2]
        and inner[1] + inner[3] < outer[1] + outer[3]
    )


def assert_message_labels_clear(one_scene: Scene, fragments) -> None:
    """No label covers a lifeline, a frame border or a fragment tag."""
    lifelines = [line.x1 for line in one_scene.lines if line.arrow == "none"]
    tags = [
        (label.x, label.y, label.w, label.h)
        for label in one_scene.labels
        if label.id.endswith(("-tag", "-guard"))
    ]
    messages = [line for line in one_scene.lines if line.arrow != "none"]
    for index, line in enumerate(messages, start=1):
        rect = message_label_rect(line)
        for x in lifelines:
            assert rect[0] > x or rect[0] + rect[2] < x, "message label covers a lifeline"
        for tag in tags:
            assert not intersects(rect, tag), "message label covers a fragment tag"
        for frame, fragment in zip(one_scene.frames, fragments):
            rect_of_frame = (frame.x, frame.y, frame.w, frame.h)
            if fragment.first <= index <= fragment.last:
                assert contains(rect_of_frame, rect), (
                    f"message {index} label is not inside '{fragment.kind}'"
                )
            else:
                assert not intersects(rect, rect_of_frame), (
                    f"message {index} label crosses the fragment it is not in"
                )


# Examples and rendering


@pytest.mark.parametrize(("name", "diagram_type"), [
    ("component.yaml", "c4-component"),
    ("deployment.yaml", "deployment"),
    ("sequence.yaml", "sequence"),
])
def test_one_valid_example_per_type(name: str, diagram_type: str):
    parsed = diagram(name)
    assert parsed.type == diagram_type
    problems = check_diagram_source(source(name))
    assert [problem for problem in problems if problem.severity == "error"] == []
    # A relation label that cannot fit a nested gap becomes a marker with a key;
    # that is a warning, never an overlap that hides a frame border.
    assert not any(
        problem.rule in ("diagram_label_overlap", "diagram_line_crosses_header")
        for problem in problems
    )


@pytest.mark.parametrize("name", EXAMPLES)
def test_examples_render_in_svg_with_their_labels(name: str):
    one_scene = scene_of(name)
    svg = scene_to_svg(one_scene)
    tree = svg_tree(one_scene)
    assert tree.tag.endswith("svg")
    labels = {
        "component.yaml": ("HTTP gateway", "[Component: Spring MVC]", "Payments API", "Event bus"),
        "deployment.yaml": (
            "Microsoft Azure",
            "[Deployment Node: West Europe]",
            "AKS cluster",
            "Payments API",
            "Transactions DB",
        ),
        "sequence.yaml": (
            "Online shopper",
            "Payments API",
            "Pays at checkout",
            "Settle the order",
            "loop",
            "[every order]",
        ),
    }[name]
    for label in labels:
        assert label in svg
    assert "<desc>" in svg


@pytest.mark.parametrize("name", EXAMPLES)
def test_examples_draw_native_pptx_shapes(name: str):
    one_scene = scene_of(name)
    shapes = pptx_shapes(one_scene)
    if name == "component.yaml":
        gateway = shapes["Diagram gateway"]
        assert gateway.text_frame.text.startswith("HTTP gateway")
        assert "[Component: Spring MVC]" in gateway.text_frame.text
        assert str(gateway.fill.fore_color.rgb) == "85BBF0"
        assert shapes["Diagram boundary api"] is not None
    elif name == "deployment.yaml":
        aks = shapes["Diagram boundary aks"]
        line = aks._element.spPr.find(qn("a:ln"))
        dash = line.find(qn("a:prstDash"))
        assert dash is None or dash.get("val") != "dash"
        label = shapes["Diagram boundary aks label"]
        assert "AKS cluster" in label.text_frame.text
        assert "[Deployment Node: Kubernetes 1.29]" in label.text_frame.text
        assert "Diagram api" in shapes
    else:
        assert "Diagram shopper" in shapes
        assert "Diagram api" in shapes
        assert "Diagram boundary fragment-1" in shapes
        assert shapes["Diagram label fragment-1-tag"].text_frame.text == "loop"
        assert shapes["Diagram label fragment-1-guard"].text_frame.text == "[every order]"
        assert "Diagram boundary fragment-1 label" not in shapes
        labelled = [
            shape
            for shape in shapes.values()
            if shape.has_text_frame and shape.text_frame.text == "Event id"
        ]
        assert labelled
        reply = shapes["Diagram relation 7"]
        line = reply._element.spPr.find(qn("a:ln"))
        assert line.find(qn("a:prstDash")).get("val") == "dash"
        assert line.find(qn("a:tailEnd")).get("type") == "arrow"
        assert reply._element.find(".//" + qn("a:stCxn")) is None


@pytest.mark.parametrize("name", EXAMPLES)
def test_examples_draw_native_docx_shapes(name: str):
    one_scene = scene_of(name)
    shapes = docx_shapes(one_scene)
    if name == "component.yaml":
        gateway = docx_shape(shapes, "Element gateway")
        assert "HTTP gateway" in text_of(gateway)
        assert "[Component: Spring MVC]" in text_of(gateway)
        assert child(child(gateway, "spPr"), "prstGeom").get("prst") == "roundRect"
    elif name == "deployment.yaml":
        aks = docx_shape(shapes, "Boundary aks")
        assert child(child(aks, "spPr"), "ln").xpath(
            "./*[local-name()='prstDash']"
        ) == []
        labels = [shape for shape in shapes if text_of(shape).startswith("AKS cluster")]
        assert labels and "[Deployment Node: Kubernetes 1.29]" in text_of(labels[0])
        assert docx_shape(shapes, "Element api") is not None
    else:
        assert docx_shape(shapes, "Element shopper") is not None
        assert docx_shape(shapes, "Boundary fragment-1") is not None
        tag = docx_shape(shapes, "Label fragment-1-tag")
        guard = docx_shape(shapes, "Label fragment-1-guard")
        assert "loop" in text_of(docx_shape(shapes, "Label fragment-1-tag text"))
        assert "[every order]" in text_of(docx_shape(shapes, "Label fragment-1-guard text"))
        relation = docx_shape(shapes, "Relation")
        assert child(child(relation, "spPr"), "prstGeom").get("prst") == "straightConnector1"


@pytest.mark.parametrize("name", EXAMPLES)
def test_every_type_is_deterministic(name: str):
    first = scene_to_svg(build_scene(diagram(name)))
    second = scene_to_svg(build_scene(diagram(name)))
    assert first == second
    assert diagram_to_yaml(diagram(name)) == diagram_to_yaml(diagram(name))


# Validation


def test_component_kind_is_only_allowed_in_a_component_diagram():
    component = source("component.yaml")
    assert "diagram_kind" not in rules(component)
    container = component.replace("type: c4-component", "type: c4-container")
    assert "diagram_kind" in rules(container)


def test_deployment_rejects_boundaries_and_other_types_reject_nodes():
    assert "diagram_syntax" in rules(
        """
type: deployment
elements:
  - {id: api, kind: container, label: API, at: [0, 0]}
boundaries:
  - {id: zone, label: Zone, contains: [api]}
"""
    )
    assert "diagram_syntax" in rules(
        """
type: c4-container
nodes:
  - {id: zone, label: Zone, contains: [api]}
elements:
  - {id: api, kind: container, label: API, at: [0, 0]}
"""
    )


def test_deployment_unknown_reference():
    assert "diagram_unknown_reference" in rules(
        """
type: deployment
nodes:
  - {id: zone, label: Zone, contains: [missing]}
elements:
  - {id: api, kind: container, label: API, at: [0, 0]}
"""
    )


def test_deployment_node_cycles_and_direct_self_containment():
    assert "diagram_node_cycle" in rules(
        """
type: deployment
nodes:
  - {id: outer, label: Outer, contains: [inner]}
  - {id: inner, label: Inner, contains: [outer]}
elements:
  - {id: api, kind: container, label: API, at: [0, 0]}
"""
    )
    assert "diagram_node_cycle" in rules(
        """
type: deployment
nodes:
  - {id: outer, label: Outer, contains: [outer]}
elements:
  - {id: api, kind: container, label: API, at: [0, 0]}
"""
    )


def test_deployment_member_in_two_parents():
    assert "diagram_node_parent" in rules(
        """
type: deployment
nodes:
  - {id: first, label: First, contains: [api]}
  - {id: second, label: Second, contains: [api]}
elements:
  - {id: api, kind: container, label: API, at: [0, 0]}
"""
    )


def test_deployment_frame_may_not_cover_a_foreign_element():
    assert "diagram_boundary_overlap" in rules(
        """
type: deployment
nodes:
  - {id: zone, label: Zone, contains: [api, db]}
elements:
  - {id: api, kind: container, label: API, at: [0, 0]}
  - {id: foreign, kind: container, label: Foreign, at: [0, 1]}
  - {id: db, kind: database, label: DB, at: [0, 2]}
"""
    )


def test_deployment_kinds_are_limited():
    assert "diagram_kind" in rules(
        """
type: deployment
elements:
  - {id: api, kind: component, label: API, at: [0, 0]}
"""
    )


def test_sequence_unknown_and_duplicate_participants():
    assert "diagram_unknown_reference" in rules(
        """
type: sequence
participants:
  - {id: a, kind: container, label: A}
  - {id: b, kind: container, label: B}
messages:
  - {from: a, to: missing, label: Calls}
"""
    )
    assert "diagram_duplicate_id" in rules(
        """
type: sequence
participants:
  - {id: a, kind: container, label: A}
  - {id: a, kind: container, label: Again}
messages:
  - {from: a, to: a, label: Self}
"""
    )


def test_sequence_kind_and_message_label_overflow():
    assert "diagram_kind" in rules(
        """
type: sequence
participants:
  - {id: a, kind: actor, label: A}
  - {id: b, kind: container, label: B}
messages:
  - {from: a, to: b, label: Calls}
"""
    )
    long_label = "A label that does not stop " * 6
    text = f"""
type: sequence
participants:
  - {{id: a, kind: container, label: A}}
  - {{id: b, kind: container, label: B}}
messages:
  - {{from: a, to: b, label: "{long_label.strip()}"}}
"""
    assert "diagram_text_overflow" in rules(text)


def test_sequence_fragment_range_and_partial_overlap():
    base = """
type: sequence
participants:
  - {id: a, kind: container, label: A}
  - {id: b, kind: container, label: B}
messages:
  - {from: a, to: b, label: One}
  - {from: b, to: a, label: Two}
  - {from: a, to: b, label: Three}
  - {from: b, to: a, label: Four}
fragments:
"""
    assert "diagram_fragment" in rules(
        base + "  - {kind: loop, label: Out of range, first: 3, last: 9}\n"
    )
    assert "diagram_fragment" in rules(
        base
        + "  - {kind: loop, label: First, first: 1, last: 3}\n"
        + "  - {kind: alt, label: Second, first: 2, last: 4}\n"
    )


def test_sequence_rejects_at_on_a_message():
    assert "diagram_syntax" in rules(
        """
type: sequence
participants:
  - {id: a, kind: container, label: A}
  - {id: b, kind: container, label: B}
messages:
  - {from: a, to: b, label: Calls, at: [0, 0]}
"""
    )


# Geometry


def test_a_stacked_deployment_header_reserves_room_for_the_relation_label():
    text = """
type: deployment
nodes:
  - {id: zone, label: Zone, technology: Region, contains: [aks, sql]}
  - {id: aks, label: AKS, technology: One, contains: [api]}
  - {id: sql, label: SQL, technology: Two, contains: [db]}
elements:
  - {id: api, kind: container, label: API, technology: Java, description: Receives order payments, at: [0, 0]}
  - {id: db, kind: database, label: DB, technology: SQL, at: [1, 0]}
relations:
  - {from: api, to: db, label: Reads and writes, technology: JDBC}
"""
    assert check_diagram_source(text) == []
    one_scene = build_scene(parse_diagram(text), caption=False)
    frame = next(frame for frame in one_scene.frames if frame.id == "sql")
    line = one_scene.lines[0]
    label = line_label_rect(line)
    header = frame_label_rect(frame)
    assert label[1] + label[3] <= header[1]
    assert label_overlaps(one_scene.frames, one_scene.lines) == []


def test_a_relation_label_that_cannot_fit_becomes_a_marker_with_a_key():
    text = """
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
"""
    problems = check_diagram_source(text)
    rules = {problem.rule for problem in problems}
    assert "diagram_marker_used" in rules
    assert "diagram_label_overlap" not in rules
    marker = next(p for p in problems if p.rule == "diagram_marker_used")
    assert marker.severity == "warning"
    assert marker.ids == ("api", "db")
    scene = build_scene(parse_diagram(text), caption=False)
    assert scene.lines[0].marker == 1
    assert scene.key is not None
    assert scene.key.lines[0].text.startswith("1  Sends every shipment event")


def test_a_stacked_deployment_label_avoids_borders_and_headers():
    text = """
type: deployment
nodes:
  - {id: zone, label: Zone, technology: Region, contains: [aks, sql]}
  - {id: aks, label: AKS, technology: One, contains: [api]}
  - {id: sql, label: SQL, technology: Two, contains: [db]}
elements:
  - {id: api, kind: container, label: API, at: [0, 0]}
  - {id: db, kind: database, label: DB, at: [1, 0]}
relations:
  - {from: api, to: db, label: Reads and writes, technology: JDBC}
"""
    one_scene = build_scene(parse_diagram(text), caption=False)
    line = one_scene.lines[0]
    label = line_label_rect(line)
    assert label is not None
    for frame in one_scene.frames:
        edges = (
            (frame.x, frame.y, frame.x + frame.w, frame.y),
            (frame.x + frame.w, frame.y, frame.x + frame.w, frame.y + frame.h),
            (frame.x + frame.w, frame.y + frame.h, frame.x, frame.y + frame.h),
            (frame.x, frame.y + frame.h, frame.x, frame.y),
        )
        for x1, y1, x2, y2 in edges:
            assert not segment_intersects_rect(x1, y1, x2, y2, label), frame.id
        header = frame_label_rect(frame)
        assert header is None or not intersects(label, header), frame.id


def test_nested_deployment_frames_contain_their_members_and_do_not_intersect():
    one_scene = scene_of("deployment.yaml")
    frames = {frame.id: frame for frame in one_scene.frames}
    boxes = {box.id: box for box in one_scene.boxes}
    expected = {"aks": ["api"], "sql": ["db"], "azure": ["api", "db"]}
    for frame_id, members in expected.items():
        frame = frames[frame_id]
        for member in members:
            box = boxes[member]
            assert frame.x < box.x and frame.y < box.y
            assert frame.x + frame.w > box.x + box.w
            assert frame.y + frame.h > box.y + box.h
    assert not intersects(
        (frames["aks"].x, frames["aks"].y, frames["aks"].w, frames["aks"].h),
        (frames["sql"].x, frames["sql"].y, frames["sql"].w, frames["sql"].h),
    )
    for inner in ("aks", "sql"):
        assert (
            frames["azure"].x < frames[inner].x
            and frames["azure"].y < frames[inner].y
            and frames["azure"].x + frames["azure"].w
            > frames[inner].x + frames[inner].w
            and frames["azure"].y + frames["azure"].h
            > frames[inner].y + frames[inner].h
        )


def test_sequence_lifelines_start_at_the_box_centres_and_messages_descend():
    one_scene = scene_of("sequence.yaml")
    boxes = one_scene.boxes[:4]
    lifelines = one_scene.lines[:4]
    for box, lifeline in zip(boxes, lifelines):
        assert lifeline.x1 == box.x + box.w / 2
        assert lifeline.x2 == lifeline.x1
        assert lifeline.dashed and lifeline.arrow == "none"

    messages = one_scene.lines[4:]
    rows = [line.y1 for line in messages]
    assert rows == sorted(rows) and len(set(rows)) == len(rows)
    assert all(line.source and line.target and not line.glued for line in messages)

    self_message = next(line for line in messages if line.points)
    assert len(self_message.points) == 2
    assert self_message.points[0][0] == self_message.x1 + 30.0
    assert self_message.points[1] == (self_message.x1 + 30.0, self_message.y1 + 22.0)
    assert self_message.x2 == self_message.x1


def test_sequence_fragment_encloses_its_messages():
    one_scene = scene_of("sequence.yaml")
    frame = one_scene.frames[0]
    messages = one_scene.lines[4:][1:4]
    for message in messages:
        bottom = message.y1 + (22.0 if message.points else 0.0)
        assert frame.x < min(message.x1, message.x2)
        assert frame.x + frame.w > max(message.x1, message.x2)
        assert frame.y < message.y1
        assert frame.y + frame.h > bottom


def test_sequence_fragment_draws_an_operator_tag_and_a_guard():
    one_scene = scene_of("sequence.yaml")
    labels = {label.id: label for label in one_scene.labels}
    tag = labels["fragment-1-tag"]
    guard = labels["fragment-1-guard"]
    assert [line.text for line in tag.text] == ["loop"]
    assert [line.text for line in guard.text] == ["[every order]"]
    assert tag.fill == "#FFFFFF" and tag.stroke is not None
    assert guard.fill == "#FFFFFF"
    assert tag.y < one_scene.frames[0].y + 24
    svg = scene_to_svg(one_scene)
    assert svg.index(">loop<") > svg.index('<line x1="100.0"')


def test_sequence_message_labels_stay_clear_of_frames_tags_and_lifelines():
    one_scene = scene_of("sequence.yaml")
    assert_message_labels_clear(one_scene, diagram("sequence.yaml").fragments)


def test_sequence_self_label_sits_right_of_the_loop_and_is_centred_on_it():
    one_scene = scene_of("sequence.yaml")
    line = next(line for line in one_scene.lines if line.points)
    widest = max(len(text.text) * text.size * CHAR_WIDTH_FACTOR for text in line.label)
    left = line.label_x - widest / 2 - 2
    assert left >= line.x1 + SELF_LOOP_W + 6
    assert line.label_x > line.x1 + SELF_LOOP_W
    assert line.label_y == line.y1 + SELF_LOOP_H / 2


def test_sequence_fragments_can_nest_without_intersecting_each_other():
    text = """
type: sequence
participants:
  - {id: a, kind: container, label: A}
  - {id: b, kind: container, label: B}
messages:
  - {from: a, to: b, label: One}
  - {from: b, to: a, label: Two}
  - {from: a, to: b, label: Three}
  - {from: b, to: a, label: Four}
fragments:
  - {kind: alt, label: Outer, first: 1, last: 4}
  - {kind: opt, label: Inner, first: 2, last: 3}
"""
    assert check_diagram_source(text) == []
    parsed = parse_diagram(text)
    one_scene = build_scene(parsed)
    outer, inner = one_scene.frames
    assert outer.x < inner.x and outer.y < inner.y
    assert outer.x + outer.w > inner.x + inner.w
    assert outer.y + outer.h > inner.y + inner.h
    assert_message_labels_clear(one_scene, parsed.fragments)


def test_sequence_repeats_participants_only_after_eight_messages():
    messages = "\n".join(
        f"  - {{from: a, to: b, label: Message {index}}}" for index in range(1, 10)
    )
    text = f"""
type: sequence
participants:
  - {{id: a, kind: container, label: A}}
  - {{id: b, kind: container, label: B}}
messages:
{messages}
"""
    one_scene = build_scene(parse_diagram(text))
    assert len(one_scene.boxes) == 4
    assert one_scene.boxes[2].y > one_scene.boxes[0].y

    short = text.replace("  - {from: a, to: b, label: Message 9}\n", "")
    assert len(build_scene(parse_diagram(short)).boxes) == 2


def test_deployment_auto_layout_reports_bad_ids_instead_of_crashing():
    text = """
type: deployment
layout: auto
nodes:
  - {id: zone, label: Zone, contains: [missing]}
elements:
  - {id: api, kind: container, label: API}
"""
    assert "diagram_unknown_reference" in rules(text)


def test_deployment_auto_layout_keeps_each_node_together():
    text = """
type: deployment
layout: auto
nodes:
  - {id: cloud, label: Cloud, technology: AWS, contains: [zone, db]}
  - {id: zone, label: Zone, technology: Region, contains: [api]}
elements:
  - {id: api, kind: container, label: API}
  - {id: db, kind: database, label: DB}
relations:
  - {from: api, to: db, label: Reads}
"""
    placed = place_diagram(parse_diagram(text))
    assert isinstance(placed, DeploymentDiagram)
    assert all(element.at is not None for element in placed.elements)
    one_scene = build_scene(placed)
    frames = {frame.id: frame for frame in one_scene.frames}
    boxes = {box.id: box for box in one_scene.boxes}
    for frame_id, members in {"zone": ["api"], "cloud": ["api", "db"]}.items():
        for member in members:
            assert frames[frame_id].x < boxes[member].x
            assert frames[frame_id].x + frames[frame_id].w > boxes[member].x + boxes[member].w
    assert "layout: grid" not in diagram_to_yaml(placed, include_layout=False)


# Evidence and imports


def test_evidence_sees_a_technology_only_in_a_deployment_node(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "published").mkdir()
    (tmp_path / "resources" / "curriculum").mkdir(parents=True)
    shutil.copyfile(FIXTURES / "profile.md", tmp_path / "resources" / "curriculum" / "profile.md")
    draft = tmp_path / "workspace" / "curriculum" / "sample" / "draft.md"
    draft.parent.mkdir(parents=True)
    draft.write_text(
        "---\ntitle: Deployment evidence\ndoc_type: curriculum\nlanguage: en\n---\n\n"
        "## Experience\n\nDesigned the payments platform.\n\n"
        "```diagram\n"
        "type: deployment\n"
        "nodes:\n"
        "  - {id: cloud, label: Cloud, technology: Kubernetes, contains: [api]}\n"
        "elements:\n"
        "  - {id: api, kind: container, label: API, at: [0, 0]}\n"
        "```\n",
        encoding="utf-8",
    )
    report = DocumentValidator().validate_package(
        draft, output_dir=draft.parent, generate_previews=False
    )
    issue = next(issue for issue in report.issues if issue.rule == "evidence_name")
    assert "Kubernetes" in issue.message


IMPORT_CASES = (
    ("mermaid-sequence.mmd", "mermaid-sequence.yaml"),
    ("mermaid-c4deployment.mmd", "mermaid-c4deployment.yaml"),
)


@pytest.mark.parametrize(("source_name", "yaml_name"), IMPORT_CASES)
def test_imports_match_their_golden_yaml(source_name: str, yaml_name: str):
    imported = import_file(PHASE4 / source_name)
    assert diagram_to_yaml(imported.diagram) == (PHASE4 / yaml_name).read_text(encoding="utf-8")


@pytest.mark.parametrize(("_source_name", "yaml_name"), IMPORT_CASES)
def test_imported_diagrams_validate_and_build(_source_name: str, yaml_name: str):
    text = (PHASE4 / yaml_name).read_text(encoding="utf-8")
    assert check_diagram_source(text) == []
    assert "<svg" in scene_to_svg(build_scene(parse_diagram(text)))
