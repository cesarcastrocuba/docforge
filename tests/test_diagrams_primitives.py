"""Tests for the shared drawing primitives added in phase 4a.

Every new feature is drawn from a hand-made ``Scene``, so no diagram model is
needed, and each of the three emitters is inspected in its own markup. The
phase 1 fixtures keep their byte-identical SVG through the golden files in
``tests/fixtures/diagrams/golden/``, generated before the primitives landed.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, Sequence, Tuple

import docx
import pytest
from lxml import etree
from pptx import Presentation
from pptx.enum.text import PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Pt

from docforge.diagrams import build_scene, find_diagram_blocks, parse_diagram, scene_to_svg
from docforge.diagrams.docx import EMU_PER_PT, add_scene_paragraph
from docforge.diagrams.layout import (
    BOUNDARY_PAD,
    CELL_W,
    GAP_X,
    FRAME_GAP_PAD,
    Scene,
    SceneBox,
    SceneFrame,
    SceneLine,
    SceneText,
    gap_size,
)
from docforge.diagrams.pptx import draw_scene_on_slide

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "diagrams"
GOLDEN = FIXTURES / "golden"

YAML_FIXTURES = ("context.yaml", "container.yaml", "grid.yaml")
MD_FIXTURES = (
    "deck.md",
    "deck-parallel.md",
    "evidence.md",
    "generic.md",
    "proposal.md",
    "two-diagrams.md",
    "wide.md",
)


def box(
    identifier: str = "a",
    shape: str = "rect",
    *,
    text_color: str | None = None,
    stroke_width: float = 1.0,
    text: Sequence[SceneText] = (),
) -> SceneBox:
    return SceneBox(
        id=identifier,
        kind="container",
        x=20,
        y=20,
        w=80,
        h=50,
        fill="#438DD5",
        stroke="#438DD5",
        text=tuple(text),
        shape=shape,
        text_color=text_color,
        stroke_width=stroke_width,
    )


def scene(
    *,
    boxes: Iterable[SceneBox] = (),
    lines: Iterable[SceneLine] = (),
    frames: Iterable[SceneFrame] = (),
    width: float = 300,
    height: float = 200,
    caption: str | None = None,
) -> Scene:
    return Scene(
        width=width,
        height=height,
        boxes=list(boxes),
        lines=list(lines),
        frames=list(frames),
        caption=caption,
    )


def svg_tree(one_scene: Scene) -> etree._Element:
    return etree.fromstring(scene_to_svg(one_scene).encode("utf-8"))


def svg_texts(tree: etree._Element) -> list[str]:
    return [node.text or "" for node in tree.xpath(".//*[local-name()='text']")]


def pptx_slide(one_scene: Scene):
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    region = (0, 0, int(Pt(one_scene.width)), int(Pt(one_scene.height)))
    draw_scene_on_slide(slide, one_scene, region)
    return slide


def pptx_shapes(one_scene: Scene) -> dict[str, object]:
    return {shape.name: shape for shape in pptx_slide(one_scene).shapes}


def docx_shapes(one_scene: Scene) -> list[etree._Element]:
    document = docx.Document()
    paragraph = document.add_paragraph()
    add_scene_paragraph(document, paragraph, one_scene, 100000)
    group = document.element.body.xpath(".//*[local-name()='wpc']")[0]
    return group.xpath("./*[local-name()='wsp']")


def shape_named(shapes: Sequence[etree._Element], name: str) -> etree._Element:
    for shape in shapes:
        if shape.xpath("./*[local-name()='cNvPr']")[0].get("name") == name:
            return shape
    raise AssertionError(f"shape {name!r} not found")


def child(element: etree._Element, local: str):
    found = element.xpath(f"./*[local-name()='{local}']")
    return found[0] if found else None


def descendants(element: etree._Element, local: str) -> list[etree._Element]:
    return element.xpath(f".//*[local-name()='{local}']")


# Scene defaults and compatibility


def test_scene_line_accepts_the_phase_one_boolean_arrow():
    assert SceneLine(0, 0, 10, 0).arrow == "filled"
    assert SceneLine(0, 0, 10, 0, arrow=True).arrow == "filled"
    assert SceneLine(0, 0, 10, 0, arrow=False).arrow == "none"
    assert SceneLine(0, 0, 10, 0, arrow="open").arrow == "open"


def test_a_box_shape_defaults_to_the_phase_one_shape():
    assert SceneBox("a", "database", 0, 0, 10, 10, "#fff", "#000").shape == "can"
    assert SceneBox("a", "queue", 0, 0, 10, 10, "#fff", "#000").shape == "queue"
    assert SceneBox("a", "container", 0, 0, 10, 10, "#fff", "#000").shape == "round"


def test_a_frame_defaults_to_the_phase_one_dashed_bottom_label():
    frame = SceneFrame("b", "Boundary", 0, 0, 10, 10)
    assert (frame.style, frame.label_position, frame.fill, frame.sublabel) == (
        "dashed",
        "bottom-left",
        None,
        None,
    )


# SVG


def test_svg_dashed_line_uses_the_dash_array():
    tree = svg_tree(scene(lines=(SceneLine(10, 10, 100, 10, dashed=True),)))
    author = tree.xpath(".//*[local-name()='line']")[0]
    assert author.get("stroke-dasharray") == "4 3"


def test_svg_open_arrow_is_two_strokes_and_none_has_no_head():
    open_tree = svg_tree(scene(lines=(SceneLine(10, 10, 100, 10, arrow="open"),)))
    open_arrow = [
        node
        for node in open_tree.xpath(".//*[local-name()='polyline']")
        if len(node.get("points").split()) == 3
    ]
    assert open_arrow and open_arrow[0].get("fill") == "none"
    assert open_tree.xpath(".//*[local-name()='polygon']") == []

    none_tree = svg_tree(scene(lines=(SceneLine(10, 10, 100, 10, arrow="none"),)))
    assert none_tree.xpath(".//*[local-name()='polygon']") == []
    assert none_tree.xpath(".//*[local-name()='polyline']") == []


def test_svg_polyline_draws_every_segment_and_uses_the_explicit_label_centre():
    line = SceneLine(
        10,
        40,
        200,
        40,
        label=(SceneText("Reply", 8.0),),
        points=((100, 10), (100, 40)),
        label_x=150,
        label_y=120,
    )
    tree = svg_tree(scene(lines=(line,)))
    polyline = tree.xpath(".//*[local-name()='polyline']")[0]
    assert polyline.get("points") == "10.0,40.0 100.0,10.0 100.0,40.0 200.0,40.0"
    label = tree.xpath(".//*[local-name()='text' and text()='Reply']")[0]
    assert float(label.get("x")) == pytest.approx(150.0)
    assert float(label.get("y")) == pytest.approx(123.0)


def test_svg_draws_every_shape_with_its_stroke_width_and_text_colour():
    tree = svg_tree(
        scene(
            boxes=(
                box("round", "round"),
                box("rect", "rect"),
                box("node", "node"),
                box("ellipse", "ellipse"),
                box("circle", "circle"),
                box("diamond", "diamond"),
                box("store", "store", stroke_width=2.5, text_color="#112233", text=(SceneText("Store", 9.0),)),
            )
        )
    )
    assert tree.xpath(".//*[local-name()='ellipse']")
    assert len(tree.xpath(".//*[local-name()='polygon']")) == 1
    store = tree.xpath(".//*[local-name()='path']")[0]
    assert store.get("d") == "M 100.0,20.0 L 20.0,20.0 L 20.0,70.0 L 100.0,70.0"
    assert "Z" not in store.get("d")
    assert store.get("stroke-width") == "2.5"
    texts = tree.xpath(".//*[local-name()='text' and text()='Store']")
    assert texts[0].get("fill") == "#112233"
    rects = tree.xpath(".//*[local-name()='rect']")
    assert any(rect.get("rx") is None for rect in rects)


def test_svg_solid_frame_has_no_dash_and_a_top_left_label_with_sublabel():
    frame = SceneFrame(
        "node1",
        "Kubernetes",
        10,
        10,
        200,
        120,
        style="solid",
        label_position="top-left",
        sublabel="Azure AKS",
    )
    tree = svg_tree(scene(frames=(frame,)))
    rect = tree.xpath(".//*[local-name()='rect']")[0]
    assert rect.get("stroke-dasharray") is None
    labels = {text: node for text, node in zip(svg_texts(tree), tree.xpath(".//*[local-name()='text']"))}
    assert float(labels["Kubernetes"].get("y")) == pytest.approx(25.0)
    assert float(labels["Azure AKS"].get("y")) > float(labels["Kubernetes"].get("y"))


def test_every_frame_label_position_draws_its_background_box():
    for position in ("top-left", "bottom-left", "left-header"):
        frame = SceneFrame(
            "node1",
            "Deployment node",
            10,
            10,
            220,
            120,
            style="solid",
            label_position=position,
            sublabel="Azure AKS",
        )
        line = SceneLine(10, 10, 210, 110, label=(SceneText("Crosses", 8),))
        one_scene = scene(frames=(frame,), lines=(line,))
        svg = scene_to_svg(one_scene)
        background = svg.index('fill="#FFFFFF"')
        assert svg.index('stroke="#707070"') < background < svg.index(">Deployment node</text>")

        pptx = pptx_shapes(one_scene)
        label = pptx[f"Diagram boundary {frame.id} label"]
        assert str(label.fill.fore_color.rgb) == "FFFFFF"

        docx_label = next(
            shape
            for shape in docx_shapes(one_scene)
            if shape.xpath("./*[local-name()='cNvPr']")[0].get("name") == "Label"
        )
        assert child(child(docx_label, "spPr"), "solidFill") is not None


def test_svg_lane_frame_has_a_fill_a_header_column_and_a_wrapped_label():
    frame = SceneFrame(
        "lane1",
        "Customer onboarding lane",
        10,
        10,
        200,
        120,
        style="lane",
        label_position="left-header",
        fill="#F5F5F5",
    )
    tree = svg_tree(scene(frames=(frame,)))
    rect = tree.xpath(".//*[local-name()='rect']")[0]
    assert rect.get("fill") == "#F5F5F5"
    divider = tree.xpath(".//*[local-name()='line']")[0]
    assert float(divider.get("x1")) == 100.0
    assert tree.xpath(".//*[local-name()='g' and @transform]") == []
    labels = tree.xpath(".//*[local-name()='text']")
    assert [node.text for node in labels] == ["Customer", "onboarding lane"]
    assert all(node.get("x") == "14.0" for node in labels)
    assert all(node.get("text-anchor") == "start" for node in labels)


# PowerPoint


def test_pptx_dashed_line_and_arrow_kinds():
    dashed = pptx_shapes(scene(lines=(SceneLine(10, 10, 100, 10, dashed=True, arrow="open"),)))
    line = dashed["Diagram relation 1"]
    line_xml = line._element.spPr.find(qn("a:ln"))
    assert line_xml.find(qn("a:prstDash")).get("val") == "dash"
    assert line_xml.find(qn("a:tailEnd")).get("type") == "arrow"

    none = pptx_shapes(scene(lines=(SceneLine(10, 10, 100, 10, arrow="none"),)))
    line_xml = none["Diagram relation 1"]._element.spPr.find(qn("a:ln"))
    assert line_xml.find(qn("a:tailEnd")) is None
    assert line_xml.find(qn("a:prstDash")) is None


def test_pptx_polyline_is_a_freeform_never_glued():
    line = SceneLine(
        10,
        40,
        200,
        40,
        points=((100, 10), (100, 40)),
        label=(SceneText("Reply", 8.0),),
    )
    shapes = pptx_shapes(scene(boxes=(box(),), lines=(line,)))
    connector = shapes["Diagram relation 1"]
    geometry = connector._element.spPr.find(qn("a:custGeom"))
    assert geometry is not None
    assert len(descendants(connector._element, "lnTo")) == 3
    assert connector._element.find(".//" + qn("a:stCxn")) is None


def test_pptx_draws_the_new_shapes_and_store_edges():
    shapes = pptx_shapes(
        scene(
            boxes=(
                box("ellipse", "ellipse"),
                box("circle", "circle"),
                box("diamond", "diamond"),
                box("node", "node"),
                box("store", "store", stroke_width=2.5),
            )
        )
    )
    presets = {
        name: shape._element.spPr.find(qn("a:prstGeom")).get("prst")
        for name, shape in shapes.items()
        if not name.startswith("Diagram store edge")
    }
    assert presets["Diagram ellipse"] == "ellipse"
    assert presets["Diagram circle"] == "ellipse"
    assert presets["Diagram diamond"] == "diamond"
    assert presets["Diagram node"] == "rect"
    assert presets["Diagram store"] == "rect"
    edges = [name for name in shapes if name.startswith("Diagram store edge")]
    assert len(edges) == 3
    assert shapes["Diagram store"]._element.spPr.find(qn("a:ln")).find(qn("a:noFill")) is not None
    width = shapes["Diagram store edge 1"]._element.spPr.find(qn("a:ln")).get("w")
    assert width == str(int(2.5 * EMU_PER_PT))


def test_pptx_box_text_colour_is_used():
    shapes = pptx_shapes(
        scene(boxes=(box(text=(SceneText("Coloured", 9.0),), text_color="#112233"),))
    )
    run = shapes["Diagram a"].text_frame.paragraphs[0].runs[0]
    assert str(run.font.color.rgb) == "112233"


def test_pptx_queue_draws_three_unglued_white_markers():
    shapes = pptx_shapes(scene(boxes=(box("events", "queue"),)))
    markers = [
        shape for name, shape in shapes.items() if name.startswith("Diagram events marker")
    ]
    assert [shape.name for shape in markers] == [
        "Diagram events marker 1",
        "Diagram events marker 2",
        "Diagram events marker 3",
    ]
    for marker in markers:
        assert marker._element.spPr.find(qn("a:prstGeom")).get("prst") == "line"
        assert marker._element.find(".//" + qn("a:stCxn")) is None
        colour = marker._element.spPr.find(qn("a:ln")).find(qn("a:solidFill"))
        assert colour.find(qn("a:srgbClr")).get("val") == "FFFFFF"


def test_pptx_solid_lane_frame_has_fill_header_and_a_horizontal_label():
    frame = SceneFrame(
        "lane1",
        "Customer",
        10,
        10,
        200,
        120,
        style="lane",
        label_position="left-header",
        fill="#F5F5F5",
        sublabel="Web",
    )
    shapes = pptx_shapes(scene(frames=(frame,)))
    boundary = shapes["Diagram boundary lane1"]
    line_xml = boundary._element.spPr.find(qn("a:ln"))
    dash = line_xml.find(qn("a:prstDash"))
    assert dash is None or dash.get("val") != "dash"
    assert boundary._element.spPr.find(qn("a:solidFill")) is not None
    assert shapes["Diagram boundary lane1 header"] is not None
    label = shapes["Diagram boundary lane1 label"]
    assert label.text_frame.text == "Customer\nWeb"
    assert label.text_frame._bodyPr.get("vert") is None
    assert all(
        paragraph.alignment == PP_ALIGN.LEFT
        for paragraph in label.text_frame.paragraphs
    )


# Word


def test_docx_dashed_line_and_arrow_kinds():
    shapes = docx_shapes(scene(lines=(SceneLine(10, 10, 100, 10, dashed=True, arrow="open"),)))
    line = shape_named(shapes, "Relation")
    outline = child(child(line, "spPr"), "ln")
    assert child(outline, "prstDash").get("val") == "dash"
    assert child(outline, "tailEnd").get("type") == "arrow"

    none = docx_shapes(scene(lines=(SceneLine(10, 10, 100, 10, arrow="none"),)))
    outline = child(child(shape_named(none, "Relation"), "spPr"), "ln")
    assert child(outline, "tailEnd") is None
    assert child(outline, "prstDash") is None


def test_docx_polyline_is_one_custom_geometry_path():
    line = SceneLine(10, 40, 200, 40, points=((100, 10), (100, 40)))
    shapes = docx_shapes(scene(lines=(line,)))
    relation = shape_named(shapes, "Relation")
    assert child(relation, "cNvCnPr") is None
    geometry = child(child(relation, "spPr"), "custGeom")
    assert geometry is not None
    assert len(descendants(geometry, "lnTo")) == 3
    outline = child(child(relation, "spPr"), "ln")
    assert child(outline, "tailEnd").get("type") == "triangle"


def test_docx_draws_the_new_shapes_with_stroke_width_and_text_colour():
    shapes = docx_shapes(
        scene(
            boxes=(
                box("ellipse", "ellipse"),
                box("circle", "circle"),
                box("diamond", "diamond"),
                box("node", "node"),
                box("store", "store", stroke_width=2.5, text_color="#112233", text=(SceneText("Store", 9.0),)),
            )
        )
    )
    presets = {}
    for name in ("Element ellipse", "Element circle", "Element diamond", "Element node"):
        shape = shape_named(shapes, name)
        presets[name] = child(child(shape, "spPr"), "prstGeom").get("prst")
    assert presets["Element ellipse"] == "ellipse"
    assert presets["Element circle"] == "ellipse"
    assert presets["Element diamond"] == "diamond"
    assert presets["Element node"] == "rect"

    store = shape_named(shapes, "Element store")
    assert child(child(store, "spPr"), "custGeom") is not None
    outline = child(child(store, "spPr"), "ln")
    assert outline.get("w") == str(int(2.5 * EMU_PER_PT))
    run_properties = store.xpath(".//*[local-name()='rPr']")[0]
    colour = child(run_properties, "color")
    assert colour.get("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val") == "112233"


def test_docx_solid_lane_frame_has_a_divider_and_a_horizontal_label():
    frame = SceneFrame(
        "lane1",
        "Customer",
        10,
        10,
        200,
        120,
        style="lane",
        label_position="left-header",
        fill="#F5F5F5",
        sublabel="Web",
    )
    shapes = docx_shapes(scene(frames=(frame,)))
    boundary = shape_named(shapes, "Boundary lane1")
    outline = child(child(boundary, "spPr"), "ln")
    assert child(outline, "prstDash") is None
    assert child(child(boundary, "spPr"), "solidFill") is not None
    divider = shape_named(shapes, "Boundary lane1 header")
    assert child(child(divider, "spPr"), "prstGeom").get("prst") == "straightConnector1"
    offset = child(child(divider, "spPr"), "xfrm").xpath("./*[local-name()='off']")[0]
    frame_offset = child(child(boundary, "spPr"), "xfrm").xpath("./*[local-name()='off']")[0]
    # Canvas positions start at the drawing's top-left corner (the frame at x=10).
    assert int(offset.get("x")) - int(frame_offset.get("x")) == (100 - 10) * EMU_PER_PT
    label = shape_named(shapes, "Label")
    assert child(label, "bodyPr").get("vert") is None
    text = "".join(node.text or "" for node in descendants(label, "t"))
    assert "Customer" in text and "Web" in text
    for justification in label.xpath(".//*[local-name()='jc']"):
        assert justification.get("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val") == "left"


def test_docx_circle_has_equal_extents():
    shapes = docx_shapes(scene(boxes=(box("circle", "circle"),)))
    shape = shape_named(shapes, "Element circle")
    extent = child(child(shape, "spPr"), "xfrm").xpath("./*[local-name()='ext']")[0]
    assert extent.get("cx") == extent.get("cy")


def test_docx_frame_sublabel_is_left_aligned_with_the_label():
    frame = SceneFrame(
        "node1",
        "Deployment node",
        10,
        10,
        220,
        120,
        style="solid",
        label_position="top-left",
        sublabel="Azure AKS",
    )
    shapes = docx_shapes(scene(frames=(frame,)))
    label = shape_named(shapes, "Label")
    justifications = label.xpath(".//*[local-name()='jc']")
    assert len(justifications) == 2
    assert all(
        node.get("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val") == "left"
        for node in justifications
    )


# Golden regression


def _golden_cases() -> list[tuple[str, int]]:
    cases: list[tuple[str, int]] = [(name, 0) for name in YAML_FIXTURES]
    for name in MD_FIXTURES:
        markdown = (FIXTURES / name).read_text(encoding="utf-8")
        cases.extend((name, index) for index in range(len(find_diagram_blocks(markdown))))
    return cases


@pytest.mark.parametrize(("fixture_name", "index"), _golden_cases())
def test_phase_one_svg_is_byte_identical(fixture_name: str, index: int):
    markdown = (FIXTURES / fixture_name).read_text(encoding="utf-8")
    if fixture_name.endswith(".yaml"):
        diagram = parse_diagram(markdown)
        golden_name = f"{Path(fixture_name).stem}.svg"
    else:
        block = find_diagram_blocks(markdown)[index]
        diagram = parse_diagram(block.source)
        golden_name = f"{Path(fixture_name).stem}-diagram-{index + 1}.svg"
    assert scene_to_svg(build_scene(diagram)) == (GOLDEN / golden_name).read_text(
        encoding="utf-8"
    )


def _element_xml(element) -> str:
    return etree.tostring(element, pretty_print=False).decode("utf-8")


def _pptx_summary(one_scene: Scene) -> list[str]:
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    draw_scene_on_slide(slide, one_scene, (0, 0, Pt(600), Pt(400)))
    lines = []
    for shape in slide.shapes:
        geometry = shape._element.spPr.find(qn("a:prstGeom"))
        preset = geometry.get("prst") if geometry is not None else "custGeom"
        line = shape._element.spPr.find(qn("a:ln"))
        lines.append(
            f"{shape.shape_type}|{shape.name}|{preset}|{shape.left},{shape.top},"
            f"{shape.width},{shape.height}|"
            f"{(shape.text_frame.text if shape.has_text_frame else '')!r}|"
            f"{_element_xml(line) if line is not None else ''}"
        )
    return lines


def _docx_summary(one_scene: Scene) -> list[str]:
    document = docx.Document()
    paragraph = document.add_paragraph()
    add_scene_paragraph(document, paragraph, one_scene, 100000)
    group = document.element.body.xpath(".//*[local-name()='wpc']")[0]
    lines = []
    for shape in group.xpath("./*[local-name()='wsp']"):
        name = shape.xpath("./*[local-name()='cNvPr']")[0].get("name")
        geometry = shape.xpath("./*[local-name()='spPr']/*[local-name()='prstGeom']")
        preset = geometry[0].get("prst") if geometry else "custGeom"
        line = shape.xpath("./*[local-name()='spPr']/*[local-name()='ln']")
        text = "".join(
            node.text or ""
            for node in shape.xpath(".//*[local-name()='txbxContent']//*[local-name()='t']")
        )
        lines.append(f"{name}|{preset}|{text!r}|{_element_xml(line[0]) if line else ''}")
    return lines


def test_pptx_and_docx_keep_the_phase_one_shape_summary():
    expected = (GOLDEN / "shapes.txt").read_text(encoding="utf-8")
    lines: list[str] = []
    for name in ("container.yaml", "deck-parallel.md"):
        markdown = (FIXTURES / name).read_text(encoding="utf-8")
        if name.endswith(".yaml"):
            diagrams = [parse_diagram(markdown)]
            stem = Path(name).stem
        else:
            diagrams = [
                parse_diagram(block.source) for block in find_diagram_blocks(markdown)
            ]
            stem = Path(name).stem
        for index, diagram in enumerate(diagrams, start=1):
            one_scene = build_scene(diagram, caption=False)
            lines.append(f"## {stem}-diagram-{index} pptx")
            lines.extend(_pptx_summary(one_scene))
            lines.append(f"## {stem}-diagram-{index} docx")
            lines.extend(_docx_summary(one_scene))
    assert "\n".join(lines) + "\n" == expected


# Variable gutters


def nested_layout_diagram():
    return parse_diagram(
        """
type: c4-container
elements:
  - id: b
    kind: container
    label: Bravo
    at: [0, 1]
  - id: f
    kind: container
    label: Foxtrot
    at: [1, 1]
  - id: c
    kind: container
    label: Charlie
    at: [0, 2]
  - id: g
    kind: container
    label: Golf
    at: [1, 2]
boundaries:
  - id: left_outer
    label: Left outer
    contains: [left_top]
  - id: left_top
    label: Left top
    contains: [b]
  - id: left_bottom
    label: Left bottom
    contains: [f]
  - id: right_outer
    label: Right outer
    contains: [right_top]
  - id: right_top
    label: Right top
    contains: [c]
  - id: right_bottom
    label: Right bottom
    contains: [g]
"""
    )


def test_nested_frames_widen_the_gap_they_need():
    one_scene = build_scene(nested_layout_diagram())
    boxes = {box.id: box for box in one_scene.boxes}
    gap = boxes["c"].x - (boxes["b"].x + boxes["b"].w)
    assert gap == gap_size(GAP_X, 2, 2)
    assert gap == 2 * FRAME_GAP_PAD + BOUNDARY_PAD * 4

    frames = {frame.id: frame for frame in one_scene.frames}
    for left in ("left_outer", "left_top", "left_bottom"):
        assert frames[left].x + frames[left].w <= boxes["c"].x
    for right in ("right_outer", "right_top", "right_bottom"):
        assert frames[right].x >= boxes["b"].x + boxes["b"].w
    nested = {frozenset(pair) for pair in (
        ("left_outer", "left_top"),
        ("right_outer", "right_top"),
    )}
    for first, frame in enumerate(one_scene.frames):
        for other in one_scene.frames[first + 1 :]:
            if frozenset((frame.id, other.id)) in nested:
                continue
            assert not (
                frame.x < other.x + other.w
                and other.x < frame.x + frame.w
                and frame.y < other.y + other.h
                and other.y < frame.y + frame.h
            )


def test_without_nesting_the_cells_keep_the_phase_one_arithmetic():
    diagram = parse_diagram(
        """
type: c4-context
elements:
  - id: a
    kind: system
    label: Alpha
    at: [0, 0]
  - id: b
    kind: system
    label: Beta
    at: [1, 1]
boundaries:
  - id: zone
    label: Zone
    contains: [a, b]
"""
    )
    boxes = {box.id: box for box in build_scene(diagram).boxes}
    assert (boxes["a"].x, boxes["a"].y) == (20.0, 20.0)
    assert (boxes["b"].x, boxes["b"].y) == (20.0 + CELL_W + GAP_X, 20.0 + 100.0 + 50.0)


def test_an_outer_boundary_resolves_the_boundaries_it_names():
    diagram = parse_diagram(
        """
type: c4-container
elements:
  - id: b
    kind: container
    label: Bravo
    at: [0, 1]
  - id: c
    kind: container
    label: Charlie
    at: [0, 2]
boundaries:
  - id: left
    label: Left
    contains: [b]
  - id: right
    label: Right
    contains: [c]
  - id: outer
    label: Outer
    contains: [left, right]
"""
    )
    frames = {frame.id: frame for frame in build_scene(diagram).frames}
    boxes = {box.id: box for box in build_scene(diagram).boxes}
    # Each nesting level adds its own BOUNDARY_PAD, so the outer frame wraps
    # the inner frames instead of the elements directly.
    assert frames["left"].x == boxes["b"].x - BOUNDARY_PAD
    assert frames["right"].x + frames["right"].w == boxes["c"].x + boxes["c"].w + BOUNDARY_PAD
    assert frames["outer"].x == frames["left"].x - BOUNDARY_PAD
    assert (
        frames["outer"].x + frames["outer"].w
        == frames["right"].x + frames["right"].w + BOUNDARY_PAD
    )
