"""Diagrams phase 15a: technology pills, key position and line-kind ink (R1-R3)."""

from __future__ import annotations

from pathlib import Path

import pytest

from docforge.diagrams import (
    DiagramError,
    build_scene,
    check_diagram_source,
    parse_diagram,
    scene_to_svg,
)
from docforge.diagrams.layout import (
    PILL_TEXT_COLOR,
    frame_label_rect,
    line_dash,
    line_points,
    marker_rect,
    place_pills,
    rects_intersect,
    scene_content_bounds,
    scene_slide_font_size,
    segment_crosses_rect,
)
from docforge.diagrams.model import LineKind, diagram_to_yaml
from docforge.diagrams.theme import line_tone_stroke
from docforge.diagrams.validate import pill_problems

FIXTURES = Path(__file__).parent / "fixtures" / "diagrams" / "phase15"
REGION = (864.0, 356.4)


def _fixture(name: str):
    return parse_diagram((FIXTURES / name).read_text(encoding="utf-8"))


def _source(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def _rules(source: str) -> list[str]:
    return [problem.rule for problem in check_diagram_source(source)]


def _intersects(
    first: tuple[float, float, float, float],
    second: tuple[float, float, float, float],
) -> bool:
    return rects_intersect(first, second)


# R1: protocol and port pills on lines.


def test_r1_every_repro_relation_shows_its_technology_in_a_pill():
    diagram = _fixture("r1-technology-pills.yaml")
    scene = build_scene(diagram, caption=False)
    pills = {(pill.source, pill.target): pill for pill in scene.pills}
    assert set(pills) == {
        (relation.from_, relation.to) for relation in diagram.relations
    }
    assert all(pill.placed for pill in scene.pills)
    expected = {
        "office": "HTTPS 443",
        "gate": None,
    }
    assert pills[("office", "gate")].text.text == expected["office"]
    assert pills[("gate", "pump")].text.text == "MQTT 8883"
    assert pills[("gate", "valve")].text.text == "Modbus 502"
    assert pills[("gate", "weather")].text.text == "HTTPS 443"
    # The relation label is not drawn anywhere on the figure; only the pill text.
    assert all(not line.label and not line.marker for line in scene.lines)
    assert "diagram_label_overlap" not in _rules(_source("r1-technology-pills.yaml"))


@pytest.mark.parametrize("style", ["classic", "outline", "cloud"])
def test_r1_pills_touch_no_box_header_badge_pill_or_line(style: str):
    source = _source("r1-technology-pills.yaml")
    diagram = parse_diagram(source).model_copy(update={"style": style})
    scene = build_scene(diagram, caption=False)
    assert scene.pills, "the mode must draw at least one pill"
    if style == "cloud":
        from docforge.diagrams.cloud import cloud_element_obstacles

        boxes = [rect for box in scene.boxes for rect in cloud_element_obstacles(box)]
    else:
        boxes = [(box.x, box.y, box.w, box.h) for box in scene.boxes]
    headers = [
        rect
        for frame in scene.frames
        for rect in (frame_label_rect(frame),)
        if rect is not None
    ]
    badges = [
        rect
        for line in scene.lines
        for rect in (marker_rect(line),)
        if rect is not None
    ]
    for pill in scene.pills:
        rect = (pill.x, pill.y, pill.w, pill.h)
        assert not any(_intersects(rect, other) for other in boxes + headers + badges)
        for other in scene.pills:
            if other is pill:
                continue
            assert not _intersects(rect, (other.x, other.y, other.w, other.h))
        for line in scene.lines:
            if (line.source, line.target) == (pill.source, pill.target):
                continue
            points = line_points(line)
            assert not any(
                segment_crosses_rect(start, end, rect)
                for start, end in zip(points, points[1:])
            ), (pill.source, pill.target, line.source, line.target)


def test_r1_the_pill_uses_the_diagrams_smallest_text_size():
    from docforge.diagrams.layout import frame_label_lines

    diagram = _fixture("r1-technology-pills.yaml")
    scene = build_scene(diagram, caption=False)
    sizes = [line.size for box in scene.boxes for line in box.text]
    sizes += [
        line.size for frame in scene.frames for line in frame_label_lines(frame)
    ]
    if scene.key is not None:
        sizes += [line.size for line in scene.key.lines]
    if scene.legend is not None:
        sizes += [line.size for item in scene.legend.items for line in item.text]
    assert scene.pills
    assert {pill.text.size for pill in scene.pills} == {min(sizes)}


def test_r1_a_pill_can_be_suppressed_or_carry_its_own_text():
    diagram = _fixture("r1-technology-overrides.yaml")
    scene = build_scene(diagram, caption=False)
    pills = {(pill.source, pill.target): pill for pill in scene.pills}
    assert pills[("browser", "gateway")].text.text == "TLS 1.3"
    assert pills[("gateway", "origin")].text.text == "h2 :443"
    assert ("gateway", "cache") not in pills, "pill: false draws no pill"
    assert all(pill.placed for pill in scene.pills)


def test_r1_a_relation_without_a_technology_draws_no_pill():
    source = """
type: c4-container
layout: grid
relation_labels: technology
elements:
  - {id: a, kind: container, label: A, technology: Go, at: [0, 0], size: small}
  - {id: b, kind: container, label: B, technology: Rust, at: [0, 1], size: small}
relations:
  - {from: a, to: b, label: Calls}
"""
    scene = build_scene(parse_diagram(source), caption=False)
    assert scene.pills == []


def test_r1_step_markers_and_their_key_survive_the_technology_mode():
    source = _source("r1-technology-steps.yaml")
    scene = build_scene(_fixture("r1-technology-steps.yaml"), caption=False)
    badges = [line for line in scene.lines if line.marker]
    assert [line.marker for line in badges] == [1, 2]
    assert all(line.step for line in badges)
    assert scene.key is not None
    key = " ".join(line.text for line in scene.key.lines)
    assert "Sends scans" in key and "Notifies dispatch" in key
    assert "diagram_label_overlap" not in _rules(source)
    assert all(pill.placed for pill in scene.pills)


def test_r1_frame_headers_are_compact_as_with_hidden_labels():
    source = _source("r1-technology-pills.yaml")
    technology = build_scene(parse_diagram(source), caption=False)
    hidden = build_scene(
        parse_diagram(source).model_copy(update={"relation_labels": "hidden"}),
        caption=False,
    )
    assert [(frame.id, frame.label, frame.sublabel) for frame in technology.frames] == [
        (frame.id, frame.label, frame.sublabel) for frame in hidden.frames
    ]


def test_r1_an_unplaceable_pill_is_drawn_and_reported():
    diagram = _fixture("r1-technology-pills.yaml")
    scene = build_scene(diagram, caption=False)
    walls = [
        (
            min(box.x for box in scene.boxes) - 50,
            min(box.y for box in scene.boxes) - 50,
            max(box.x + box.w for box in scene.boxes)
            - min(box.x for box in scene.boxes)
            + 100,
            max(box.y + box.h for box in scene.boxes)
            - min(box.y for box in scene.boxes)
            + 100,
        )
    ]
    scene.pills = place_pills(scene, diagram, 8.0, boxes=walls)
    assert scene.pills and not any(pill.placed for pill in scene.pills)
    problems = pill_problems(scene)
    assert len(problems) == len(scene.pills)
    assert all(problem.rule == "diagram_label_overlap" for problem in problems)
    assert all("technology pill" in problem.message for problem in problems)
    names = {f"'{pill.source}' -> '{pill.target}'" for pill in scene.pills}
    assert all(any(name in problem.message for name in names) for problem in problems)


@pytest.mark.parametrize("style", ["classic", "outline", "cloud"])
def test_r1_the_svg_draws_each_pill_once(style: str):
    diagram = parse_diagram(_source("r1-technology-pills.yaml")).model_copy(
        update={"style": style}
    )
    scene = build_scene(diagram, caption=False)
    svg = scene_to_svg(scene)
    for pill in scene.pills:
        assert f">{pill.text.text}<" in svg
        assert f'rx="{pill.radius:g}"' in svg or f'rx="{pill.radius:.1f}"' in svg
    assert svg.count('stroke-width="1"/>') >= len(scene.pills)


def test_r1_powerpoint_draws_the_pill_as_a_rounded_rectangle_with_text():
    from pptx import Presentation

    from docforge.diagrams.pptx import _emu, _origin, draw_scene_on_slide, fit_scale

    scene = build_scene(_fixture("r1-technology-pills.yaml"), caption=False)
    region = (0, 0, 12192000, 6858000)
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    draw_scene_on_slide(slide, scene, region)
    scale = fit_scale(scene, region)
    left, top = _origin(scene, region, scale)
    shapes = {
        shape.name: shape
        for shape in slide.shapes
        if shape.name.endswith("pill") and shape.name.startswith("Diagram relation")
    }
    assert len(shapes) == len(scene.pills)
    for number, pill in enumerate(scene.pills, start=1):
        shape = shapes[f"Diagram relation {number} pill"]
        assert shape.shape_type is not None
        assert shape.has_text_frame
        assert shape.text_frame.text == pill.text.text
        assert int(shape.width) == _emu(pill.w * scale)
        assert int(shape.height) == _emu(pill.h * scale)
        assert int(shape.left) == left + _emu(pill.x * scale)


def test_r1_word_draws_the_pill_as_a_rounded_rectangle_with_text():
    import docx

    from docforge.diagrams.docx import add_scene_paragraph

    scene = build_scene(_fixture("r1-technology-pills.yaml"), caption=False)
    document = docx.Document()
    paragraph = document.add_paragraph()
    add_scene_paragraph(document, paragraph, scene, 640.0)
    xml = document.element.body.xml
    assert xml.count('name="Technology pill"') == len(scene.pills)
    for pill in scene.pills:
        assert pill.text.text in xml
    assert 'prst="roundRect"' in xml

    offsets = []
    for shape in document.element.body.iter():
        if shape.tag.endswith("}wsp"):
            name = shape.find(".//{*}cNvPr")
            if name is not None and name.get("name") == "Technology pill":
                offset = shape.find(".//{*}spPr/{*}xfrm/{*}off")
                extent = shape.find(".//{*}spPr/{*}xfrm/{*}ext")
                offsets.append(
                    (
                        int(offset.get("x")),
                        int(offset.get("y")),
                        int(extent.get("cx")),
                        int(extent.get("cy")),
                    )
                )
    assert len(offsets) == len(scene.pills)
    for offset, pill in zip(offsets, scene.pills):
        assert abs(offset[2] - round(pill.w * 12700)) <= 1
        assert abs(offset[3] - round(pill.h * 12700)) <= 1
    # Word normalises the canvas to 0,0; the pills keep their relative places.
    for index in range(1, len(offsets)):
        first, second = offsets[index - 1], offsets[index]
        assert abs(
            (second[0] - first[0])
            - (scene.pills[index].x - scene.pills[index - 1].x) * 12700
        ) <= 2
        assert abs(
            (second[1] - first[1])
            - (scene.pills[index].y - scene.pills[index - 1].y) * 12700
        ) <= 2


# R2: key position.


def test_r2_the_default_key_stays_under_the_drawing():
    source = _source("r2-key-right.yaml").replace("key: right\n", "")
    diagram = parse_diagram(source)
    assert diagram.key == "bottom"
    scene = build_scene(diagram, caption=False)
    _, _, _, content_bottom = scene_content_bounds(
        scene.frames, scene.boxes, scene.circles, scene.lines, scene.pills
    )
    assert scene.key is not None
    assert scene.key.y >= content_bottom
    assert scene.legend is None or scene.legend.y > scene.key.y


def test_r2_top_left_sits_above_the_first_row_and_moves_the_drawing_down():
    top_left = build_scene(_fixture("r2-key-top-left.yaml"), caption=False)
    bottom = build_scene(
        _fixture("r2-key-top-left.yaml").model_copy(update={"key": "bottom"}),
        caption=False,
    )
    assert top_left.key is None, "the numbered key belongs to the block"
    block = top_left.legend
    assert block is not None
    content_top = min(
        [frame.y for frame in top_left.frames] + [box.y for box in top_left.boxes]
    )
    assert block.y + block.h <= content_top + 0.5
    assert block.x <= min(box.x for box in top_left.boxes)
    drawn_top = min(
        [frame.y for frame in bottom.frames] + [box.y for box in bottom.boxes]
    )
    assert content_top - drawn_top == pytest.approx(block.h + 8.0)


def test_r2_right_keeps_a_height_limited_diagram_larger_on_a_content_slide():
    right = build_scene(_fixture("r2-key-right.yaml"), caption=False, region=REGION)
    bottom = build_scene(
        _fixture("r2-key-right.yaml").model_copy(update={"key": "bottom"}),
        caption=False,
        region=REGION,
    )
    assert scene_slide_font_size(right, REGION) > scene_slide_font_size(bottom, REGION)
    right_stacked = build_scene(_fixture("r2-key-right.yaml"), caption=False)
    bottom_stacked = build_scene(
        _fixture("r2-key-right.yaml").model_copy(update={"key": "bottom"}),
        caption=False,
    )
    assert right_stacked.height < bottom_stacked.height
    assert right_stacked.width > bottom_stacked.width


def test_r2_right_block_is_top_aligned_beside_the_drawing_and_wraps_to_its_height():
    scene = build_scene(_fixture("r2-key-right.yaml"), caption=False)
    block = scene.legend
    assert block is not None and scene.key is None
    _, top, right, bottom = scene_content_bounds(
        scene.frames, scene.boxes, scene.circles, scene.lines, scene.pills
    )
    assert block.x >= right
    assert block.y == pytest.approx(top)
    assert block.h <= bottom - top + 1.0


def test_r2_the_key_block_survives_a_yaml_round_trip():
    diagram = _fixture("r2-key-top-left.yaml")
    again = parse_diagram(diagram_to_yaml(diagram))
    assert again.key == "top-left"
    assert diagram_to_yaml(again) == diagram_to_yaml(diagram)


def test_r2_powerpoint_and_word_place_the_block_with_the_svg_geometry():
    import docx
    from pptx import Presentation

    from docforge.diagrams.docx import add_scene_paragraph
    from docforge.diagrams.pptx import _origin, draw_scene_on_slide, fit_scale

    scene = build_scene(_fixture("r2-key-right.yaml"), caption=False)
    region = (0, 0, 12192000, 6858000)
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    draw_scene_on_slide(slide, scene, region)
    scale = fit_scale(scene, region)
    left, top = _origin(scene, region, scale)
    labels = [
        shape
        for shape in slide.shapes
        if shape.name.startswith("Diagram legend") and shape.name.endswith("label")
    ]
    assert labels
    assert min(shape.left for shape in labels) >= int(
        left + round(scene.legend.x * scale * 12700)
    ) - 1
    assert min(shape.top for shape in labels) >= int(
        top + round(scene.legend.y * scale * 12700)
    ) - 1

    document = docx.Document()
    paragraph = document.add_paragraph()
    add_scene_paragraph(document, paragraph, scene, 640.0)
    xml = document.element.body.xml
    assert "Diagram legend" in xml
    for item in scene.legend.items:
        for line in item.text:
            assert line.text in xml


# R3: line kinds as in a hand-drawn key.


def test_r3_the_four_kinds_are_distinct_in_every_style():
    source = _source("r3-four-line-kinds.yaml")
    for style in ("classic", "outline", "cloud"):
        diagram = parse_diagram(source).model_copy(update={"style": style})
        scene = build_scene(diagram, caption=False)
        drawn = {
            line.tone: (line.stroke, line_dash(line))
            for line in scene.lines
            if line.tone
        }
        assert set(drawn) == {
            "internet-egress",
            "internet-ingress",
            "internal-egress",
            "internal-ingress",
        }
        assert len(set(drawn.values())) == 4, (style, drawn)


def test_r3_no_indistinct_warning_for_ink_solid():
    source = _source("r3-four-line-kinds.yaml")
    problems = check_diagram_source(source)
    assert not [
        problem
        for problem in problems
        if problem.rule == "diagram_line_kind_indistinct"
    ]


def test_r3_a_muted_solid_kind_is_still_reported():
    source = """
type: deployment
style: cloud
layout: grid
relation_labels: hidden
lines:
  plain: {label: Plain, tone: muted}
elements:
  - {id: a, kind: container, label: A, technology: T, at: [0, 0], size: small}
  - {id: b, kind: container, label: B, technology: T, at: [0, 1], size: small}
relations:
  - {from: a, to: b, label: Sends, technology: HTTPS, line: plain}
"""
    assert "diagram_line_kind_indistinct" in _rules(source)


def test_r3_ink_is_near_black_and_distinct_from_the_relation_line():
    diagram = _fixture("r3-four-line-kinds.yaml")
    ink = line_tone_stroke(diagram, "ink")
    assert ink.lower() in ("#1a1a1a", "#111111", "#202020", "#000000")
    scene = build_scene(diagram, caption=False)
    solid = next(line for line in scene.lines if line.tone == "internal-egress")
    assert solid.stroke.lower() == ink.lower()
    assert line_dash(solid) == "solid"


def test_r3_dashed_true_still_means_dashed():
    dashed = LineKind(label="Async", tone="muted", dashed=True)
    explicit = LineKind(label="Async", tone="muted", dash="dashed")
    assert dashed.dash == explicit.dash == "dashed"
    assert dashed.line_dash == explicit.line_dash == "dashed"
    assert diagram_to_yaml(
        parse_diagram(
            "type: deployment\n"
            "layout: grid\n"
            "lines:\n"
            "  async: {label: Async, tone: muted, dashed: true}\n"
            "elements:\n"
            "  - {id: a, kind: container, label: A, technology: T, at: [0, 0]}\n"
            "  - {id: b, kind: container, label: B, technology: T, at: [0, 1]}\n"
            "relations:\n"
            "  - {from: a, to: b, label: Calls, technology: T, line: async}\n"
        )
    ).count("dashed: true") == 1


def test_r3_a_kind_cannot_say_dashed_and_a_different_dash():
    with pytest.raises(DiagramError):
        parse_diagram(
            "type: deployment\n"
            "layout: grid\n"
            "lines:\n"
            "  odd: {label: Odd, tone: ink, dashed: true, dash: dotted}\n"
            "elements:\n"
            "  - {id: a, kind: container, label: A, technology: T, at: [0, 0]}\n"
        )


def test_r3_the_emitters_draw_a_dotted_kind():
    from pptx import Presentation
    from pptx.enum.dml import MSO_LINE

    from docforge.diagrams.docx import add_scene_paragraph
    from docforge.diagrams.pptx import draw_scene_on_slide

    diagram = _fixture("r3-four-line-kinds.yaml")
    scene = build_scene(diagram, caption=False)
    dotted = next(line for line in scene.lines if line.tone == "internet-ingress")
    assert line_dash(dotted) == "dotted"
    svg = scene_to_svg(scene)
    assert 'stroke-dasharray="1 2"' in svg

    import docx

    document = docx.Document()
    add_scene_paragraph(document, document.add_paragraph(), scene, 640.0)
    assert 'val="sysDot"' in document.element.body.xml

    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    draw_scene_on_slide(slide, scene, (0, 0, 12192000, 6858000))
    connectors = [
        shape for shape in slide.shapes if shape.name.startswith("Diagram relation")
    ]
    assert any(
        shape.line.dash_style == MSO_LINE.ROUND_DOT for shape in connectors
    )


def test_r3_the_pill_text_is_dark_on_a_white_fill():
    scene = build_scene(_fixture("r1-technology-pills.yaml"), caption=False)
    svg = scene_to_svg(scene)
    assert PILL_TEXT_COLOR in svg
    for pill in scene.pills:
        assert pill.fill == "#FFFFFF"


def test_r1_the_pill_text_reaches_the_alt_text_and_the_evidence():
    from docforge.diagrams.model import diagram_visible_text
    from docforge.diagrams.svg import scene_description

    scene = build_scene(_fixture("r1-technology-overrides.yaml"), caption=False)
    description = scene_description(scene)
    assert "TLS 1.3" in description and "h2 :443" in description
    visible = diagram_visible_text(_source("r1-technology-overrides.yaml"))
    assert "TLS 1.3" in visible and "h2 :443" in visible


def test_r2_the_condensed_panel_measures_the_real_block():
    from types import SimpleNamespace

    from docforge.renderers.pptx_renderer import _condensed_diagram_required

    source = _source("r2-key-right.yaml")
    width = 5000000
    right = _condensed_diagram_required(
        SimpleNamespace(diagram_source=source, diagram_style=None), width
    )
    bottom = _condensed_diagram_required(
        SimpleNamespace(
            diagram_source=source.replace("key: right\n", ""), diagram_style=None
        ),
        width,
    )
    assert right != bottom
    scene = build_scene(
        _fixture("r2-key-right.yaml"), caption=False, region=REGION
    )
    expected = scene.height * min(1.0, width / 12700 / scene.width)
    assert right >= round(expected) - 1
