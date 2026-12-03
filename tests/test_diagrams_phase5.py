"""Tests for phase 5: swimlane and data flow diagrams.

Each type is parsed, validated, laid out, and drawn by all three emitters. The
fixtures live in ``tests/fixtures/diagrams/`` and the Mermaid import golden was
generated from the same public serializer the CLI uses.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Iterable, Sequence

import docx
import pytest
from lxml import etree
from pptx import Presentation
from pptx.oxml.ns import qn
from pptx.util import Pt
from typer.testing import CliRunner

from docforge.cli import app
from docforge.diagrams import (
    build_scene,
    check_diagram_source,
    diagram_to_yaml,
    diagram_visible_text,
    import_mermaid,
    parse_diagram,
    place_diagram,
    scene_to_svg,
)
from docforge.diagrams.docx import EMU_PER_PT, add_scene_paragraph
from docforge.diagrams.layout import (
    CELL_H,
    CELL_W,
    GAP_X,
    GAP_Y,
    MARGIN,
    Scene,
)
from docforge.diagrams.pptx import draw_scene_on_slide
from docforge.diagrams.swimlane import swimlane_columns

from support import builtin_templates

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = builtin_templates()
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "diagrams"
GOLDEN = FIXTURES / "golden"
runner = CliRunner()


@pytest.fixture
def project(tmp_path: Path, monkeypatch) -> Path:
    """A disposable DocForge project, with no fixtures from workspace/ or resources/."""
    root = tmp_path / "project"
    (root / "workspace").mkdir(parents=True)
    (root / "published").mkdir()
    (root / "resources").mkdir()
    shutil.copytree(TEMPLATES, root / "templates")
    monkeypatch.chdir(root)
    return root


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def one_scene(source: str, caption: bool = True) -> Scene:
    return build_scene(parse_diagram(source), caption=caption)


def svg_tree(one: Scene) -> etree._Element:
    return etree.fromstring(scene_to_svg(one).encode("utf-8"))


def svg_texts(tree: etree._Element) -> list[str]:
    return [node.text or "" for node in tree.xpath(".//*[local-name()='text']")]


def pptx_shapes(one: Scene) -> dict[str, object]:
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    draw_scene_on_slide(
        slide, one, (0, 0, int(Pt(13.333 * 72)), int(Pt(7.5 * 72)))
    )
    return {shape.name: shape for shape in slide.shapes}


def docx_shapes(one: Scene) -> list[etree._Element]:
    document = docx.Document()
    paragraph = document.add_paragraph()
    add_scene_paragraph(document, paragraph, one, 100000)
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


# Parsing and validation


@pytest.mark.parametrize(
    ("name", "diagram_type"),
    [
        ("swimlane.yaml", "swimlane"),
        ("swimlane-tb.yaml", "swimlane"),
        ("dataflow.yaml", "dataflow"),
    ],
)
def test_valid_examples_parse_and_check(name: str, diagram_type: str):
    diagram = parse_diagram(fixture(name))
    assert diagram.type == diagram_type
    assert check_diagram_source(fixture(name)) == []


@pytest.mark.parametrize(
    ("name", "rule"),
    [
        ("bad-swimlane-kind.yaml", "diagram_kind"),
        ("bad-swimlane-duplicate.yaml", "diagram_duplicate_id"),
        ("bad-swimlane-reference.yaml", "diagram_unknown_reference"),
        ("bad-swimlane-overlap.yaml", "diagram_overlap"),
        ("bad-swimlane-direction.yaml", "diagram_flow_direction"),
        ("bad-swimlane-decision.yaml", "diagram_decision"),
        ("bad-swimlane-crossing.yaml", "diagram_line_crosses_element"),
        ("bad-swimlane-overflow.yaml", "diagram_text_overflow"),
        ("bad-dataflow-kind.yaml", "diagram_kind"),
        ("bad-dataflow-reference.yaml", "diagram_unknown_reference"),
        ("bad-dataflow-overlap.yaml", "diagram_overlap"),
        ("bad-dataflow-crossing.yaml", "diagram_line_crosses_element"),
        ("bad-dataflow-store.yaml", "diagram_dataflow_rule"),
        ("bad-dataflow-process.yaml", "diagram_dataflow_rule"),
    ],
)
def test_each_phase_five_rule_is_reported(name: str, rule: str):
    problems = check_diagram_source(fixture(name))
    assert rule in {problem.rule for problem in problems}


def test_a_step_label_is_required_for_the_labelled_kinds():
    source = """
type: swimlane
lanes:
  - {id: a, label: Alpha}
steps:
  - {id: work, lane: a, kind: task}
"""
    problems = check_diagram_source(source)
    assert problems and problems[0].rule == "diagram_syntax"
    assert "task" in problems[0].message and "label" in problems[0].message


# Columns and routing


def test_columns_come_from_the_longest_path_in_yaml_order():
    diagram = parse_diagram(fixture("swimlane.yaml"))
    expected = {
        "s": 0,
        "open": 1,
        "check": 2,
        "valid": 3,
        "refund": 4,
        "close": 5,
        "e": 6,
    }
    assert swimlane_columns(diagram) == expected
    assert swimlane_columns(diagram) == swimlane_columns(
        parse_diagram(fixture("swimlane.yaml"))
    )


def test_a_pinned_column_is_kept_and_empty_columns_are_compacted():
    source = """
type: swimlane
lanes:
  - {id: a, label: Alpha}
steps:
  - {id: one, lane: a, kind: task, label: One}
  - {id: two, lane: a, kind: task, label: Two, at: 5}
flows:
  - {from: one, to: two}
"""
    assert swimlane_columns(parse_diagram(source)) == {"one": 0, "two": 1}


def test_print_layout_freezes_the_columns_on_every_step():
    placed = place_diagram(parse_diagram(fixture("swimlane.yaml")))
    assert all(step.at is not None for step in placed.steps)
    assert check_diagram_source(diagram_to_yaml(placed, include_layout=False)) == []


def test_a_cross_lane_flow_enters_the_target_top_edge():
    scene = one_scene(fixture("swimlane.yaml"))
    boxes = {box.id: box for box in scene.boxes}
    line = next(
        line for line in scene.lines if line.source == "valid" and line.target == "refund"
    )
    assert line.points
    assert line.x2 == boxes["refund"].x + boxes["refund"].w / 2
    assert line.y2 == boxes["refund"].y
    diamond = boxes["valid"]
    assert diamond.y + diamond.h / 2 < line.y1 <= diamond.y + diamond.h
    rules = {problem.rule for problem in check_diagram_source(fixture("swimlane.yaml"))}
    assert "diagram_line_crosses_element" not in rules


def test_a_same_lane_flow_is_straight_and_enters_the_left_edge():
    scene = one_scene(fixture("swimlane.yaml"))
    boxes = {box.id: box for box in scene.boxes}
    line = next(
        line for line in scene.lines if line.source == "check" and line.target == "valid"
    )
    assert line.points == ()
    assert line.x2 == boxes["valid"].x
    assert line.y1 == line.y2 == boxes["check"].y + boxes["check"].h / 2
    no = next(
        line for line in scene.lines if line.source == "valid" and line.target == "close"
    )
    assert no.x2 == boxes["close"].x


def _segments(line):
    points = [(line.x1, line.y1), *line.points, (line.x2, line.y2)]
    return list(zip(points, points[1:]))


def _collinear_overlap(first, second) -> float:
    (a, b), (c, d) = first, second
    if abs(a[1] - b[1]) < 0.01 and abs(c[1] - d[1]) < 0.01 and abs(a[1] - c[1]) < 0.01:
        low = max(min(a[0], b[0]), min(c[0], d[0]))
        high = min(max(a[0], b[0]), max(c[0], d[0]))
        return max(0.0, high - low)
    if abs(a[0] - b[0]) < 0.01 and abs(c[0] - d[0]) < 0.01 and abs(a[0] - c[0]) < 0.01:
        low = max(min(a[1], b[1]), min(c[1], d[1]))
        high = min(max(a[1], b[1]), max(c[1], d[1]))
        return max(0.0, high - low)
    return 0.0


def test_no_two_flows_share_a_collinear_segment():
    scene = one_scene(fixture("swimlane.yaml"))
    segments = [
        (line.source, line.target, segment)
        for line in scene.lines
        for segment in _segments(line)
    ]
    for index, (source, target, segment) in enumerate(segments):
        for other_source, other_target, other in segments[index + 1 :]:
            if (source, target) == (other_source, other_target):
                continue
            assert _collinear_overlap(segment, other) <= 4.0


def test_decision_branch_labels_sit_on_the_first_segment():
    scene = one_scene(fixture("swimlane.yaml"))
    boxes = {box.id: box for box in scene.boxes}
    diamond = boxes["valid"]
    support = next(frame for frame in scene.frames if frame.id == "support")
    yes = next(
        line for line in scene.lines if line.source == "valid" and line.target == "refund"
    )
    no = next(
        line for line in scene.lines if line.source == "valid" and line.target == "close"
    )
    assert yes.label_x is not None and yes.label_y is not None
    assert diamond.y + diamond.h - 25 < yes.label_y < diamond.y + diamond.h
    assert diamond.x + diamond.w / 2 < yes.label_x < diamond.x + diamond.w + 40
    assert yes.label_y + 6 < support.y + support.h
    assert diamond.x + diamond.w < no.label_x < diamond.x + diamond.w + 40
    assert no.label_y > diamond.y + diamond.h / 2


# Scene shapes


def test_svg_has_the_decision_diamond_and_the_bold_end_circle():
    tree = svg_tree(one_scene(fixture("swimlane.yaml")))
    diamonds = [
        polygon
        for polygon in tree.xpath(".//*[local-name()='polygon']")
        if len(polygon.get("points").split()) == 4
    ]
    assert len(diamonds) == 1
    assert diamonds[0].get("stroke") == "#1168BD"
    ellipses = tree.xpath(".//*[local-name()='ellipse']")
    widths = {ellipse.get("stroke-width") for ellipse in ellipses}
    assert widths == {"1", "2"}
    texts = svg_texts(tree)
    for label in ("Customer", "Support", "Billing", "Opens a dispute", "yes", "no"):
        assert label in texts
    assert "Valid claim?" in " ".join(texts)


def test_an_event_label_is_drawn_below_its_circle():
    scene = one_scene(fixture("swimlane-tb.yaml"))
    box = next(box for box in scene.boxes if box.id == "order")
    assert box.label_below is True
    tree = svg_tree(scene)
    label = tree.xpath(".//*[local-name()='text' and text()='Order placed']")[0]
    assert float(label.get("y")) > box.y + box.h


def test_vertical_lanes_are_tall_bands_with_a_header_column():
    scene = one_scene(fixture("swimlane-tb.yaml"))
    assert len(scene.frames) == 2
    assert all(frame.h > frame.w for frame in scene.frames)
    assert scene.frames[0].x < scene.frames[1].x
    tree = svg_tree(scene)
    dividers = tree.xpath(".//*[local-name()='line']")
    assert len(dividers) >= 2


def test_lane_bands_alternate_their_fill():
    scene = one_scene(fixture("swimlane.yaml"))
    fills = [frame.fill for frame in scene.frames]
    assert fills == ["#F5F7FA", "#FFFFFF", "#F5F7FA"]
    assert all(frame.label_position == "left-header" for frame in scene.frames)


def test_every_frame_keeps_a_margin_on_all_four_sides():
    for name in ("swimlane.yaml", "swimlane-tb.yaml", "dataflow.yaml"):
        scene = one_scene(fixture(name), caption=False)
        frames = [
            (frame.x, frame.y, frame.x + frame.w, frame.y + frame.h)
            for frame in scene.frames
        ]
        boxes = [
            (box.x, box.y, box.x + box.w, box.y + box.h) for box in scene.boxes
        ]
        assert frames and boxes
        assert min(rect[0] for rect in frames + boxes) >= MARGIN - 0.01
        assert min(rect[1] for rect in frames + boxes) >= MARGIN - 0.01
        assert max(rect[2] for rect in frames + boxes) <= scene.width - MARGIN + 0.01
        assert max(rect[3] for rect in frames + boxes) <= scene.height - MARGIN + 0.01


def test_svg_output_is_byte_stable():
    first = scene_to_svg(one_scene(fixture("dataflow.yaml")))
    second = scene_to_svg(one_scene(fixture("dataflow.yaml")))
    assert first == second
    assert etree.fromstring(first.encode("utf-8")).tag.endswith("svg")


def test_dataflow_reuses_the_grid_and_auto_layout():
    scene = one_scene(fixture("dataflow.yaml"))
    boxes = {box.id: box for box in scene.boxes}
    assert boxes["p1"].x == (
        boxes["d1"].x + CELL_W + GAP_X + (CELL_W - boxes["p1"].w) / 2
    )
    assert boxes["p2"].y - boxes["p1"].y == CELL_H + GAP_Y
    assert boxes["p1"].h == CELL_H
    assert scene.frames[0].x == MARGIN

    automatic = """
type: dataflow
elements:
  - {id: e1, kind: external, label: Caller}
  - {id: p1, kind: process, label: 1. Works}
  - {id: d1, kind: store, label: D1 Rows}
relations:
  - {from: e1, to: p1, label: input}
  - {from: p1, to: d1, label: rows}
"""
    assert check_diagram_source(automatic) == []
    placed = place_diagram(parse_diagram(automatic))
    assert all(element.at is not None for element in placed.elements)
    assert scene_to_svg(one_scene(automatic)) == scene_to_svg(one_scene(automatic))


def test_a_caption_band_can_be_left_to_the_caller():
    for name in ("swimlane.yaml", "dataflow.yaml"):
        diagram = parse_diagram(fixture(name))
        assert build_scene(diagram).caption
        assert build_scene(diagram, caption=False).caption is None


# PowerPoint


def test_pptx_draws_the_swimlane_shapes_and_keeps_elbows_unglued():
    scene = one_scene(fixture("swimlane.yaml"), caption=False)
    shapes = pptx_shapes(scene)
    assert shapes["Diagram valid"]._element.spPr.find(qn("a:prstGeom")).get("prst") == "diamond"
    assert shapes["Diagram e"]._element.spPr.find(qn("a:prstGeom")).get("prst") == "ellipse"
    assert shapes["Diagram boundary customer"]._element.spPr.find(qn("a:solidFill")) is not None
    assert shapes["Diagram boundary customer header"] is not None

    elbow = next(
        shapes[name]
        for name in shapes
        if name.startswith("Diagram relation")
        and shapes[name]._element.spPr.find(qn("a:custGeom")) is not None
    )
    assert elbow._element.find(".//" + qn("a:stCxn")) is None


def test_pptx_draws_the_dataflow_shapes_without_snapping_the_lines():
    scene = one_scene(fixture("dataflow.yaml"), caption=False)
    shapes = pptx_shapes(scene)
    assert shapes["Diagram p1"]._element.spPr.find(qn("a:prstGeom")).get("prst") == "ellipse"
    assert shapes["Diagram merchant"]._element.spPr.find(qn("a:prstGeom")).get("prst") == "rect"
    assert shapes["Diagram d1"]._element.spPr.find(qn("a:ln")).find(qn("a:noFill")) is not None
    edges = [name for name in shapes if name.startswith("Diagram d1 edge")]
    assert len(edges) == 3
    boundary = shapes["Diagram boundary trust"]._element.spPr.find(qn("a:ln"))
    assert boundary.find(qn("a:solidFill")).find(qn("a:srgbClr")).get("val") == "C0392B"

    connectors = [shape for name, shape in shapes.items() if name.startswith("Diagram relation")]
    assert connectors
    assert all(shape._element.find(".//" + qn("a:stCxn")) is None for shape in connectors)


# Word


def test_docx_draws_the_swimlane_shapes():
    shapes = docx_shapes(one_scene(fixture("swimlane.yaml"), caption=False))
    valid = shape_named(shapes, "Element valid")
    assert child(child(valid, "spPr"), "prstGeom").get("prst") == "diamond"
    end = shape_named(shapes, "Element e")
    assert child(child(end, "spPr"), "prstGeom").get("prst") == "ellipse"
    customer = shape_named(shapes, "Boundary customer")
    fill = child(child(customer, "spPr"), "solidFill")
    assert child(fill, "srgbClr").get("val") == "F5F7FA"
    assert shape_named(shapes, "Boundary customer header") is not None


def test_a_wide_swimlane_docx_is_scaled_to_the_generic_text_width(project: Path):
    directory = project / "workspace" / "generic" / "sample"
    directory.mkdir(parents=True)
    draft = directory / "draft.md"
    draft.write_text(
        "---\ntitle: Wide swimlane\n---\n\n```diagram\n"
        + fixture("swimlane.yaml")
        + "```\n",
        encoding="utf-8",
    )
    result = runner.invoke(
        app,
        ["build", str(directory), "--templates", str(project / "templates"), "-f", "docx"],
    )
    assert result.exit_code == 0, result.output

    document = docx.Document(str(draft.with_suffix(".docx")))
    # A wide swimlane now prints on its own landscape page.
    section = document.sections[1] if len(document.sections) > 1 else document.sections[0]
    text_width = section.page_width - section.left_margin - section.right_margin
    extent = document.element.body.xpath(".//wp:extent")[0]
    assert int(extent.get("cx")) <= text_width
    # The scene margins are not part of the drawn group, so the drawing stops a
    # little short of the text width; it still uses most of it.
    assert int(extent.get("cx")) >= text_width - 40 * EMU_PER_PT
    assert one_scene(fixture("swimlane.yaml"), caption=False).width * EMU_PER_PT > text_width


def test_docx_draws_the_dataflow_store_open_and_the_red_trust_boundary():
    shapes = docx_shapes(one_scene(fixture("dataflow.yaml"), caption=False))
    store = shape_named(shapes, "Element d1")
    geometry = child(child(store, "spPr"), "custGeom")
    assert geometry is not None
    assert len(descendants(geometry, "lnTo")) == 3
    assert descendants(geometry, "close") == []

    boundary = shape_named(shapes, "Boundary trust")
    outline = child(child(boundary, "spPr"), "ln")
    assert child(outline, "prstDash").get("val") == "dash"
    assert child(child(outline, "solidFill"), "srgbClr").get("val") == "C0392B"
    assert child(child(boundary, "spPr"), "xfrm") is not None

    process = shape_named(shapes, "Element p1")
    assert child(child(process, "spPr"), "prstGeom").get("prst") == "ellipse"


def test_the_store_is_open_on_the_right_in_svg_and_pptx():
    svg = scene_to_svg(one_scene(fixture("dataflow.yaml")))
    tree = etree.fromstring(svg.encode("utf-8"))
    paths = tree.xpath(".//*[local-name()='path']")
    store_path = next(path for path in paths if "Z" not in path.get("d"))
    assert store_path.get("d").count("L") == 3

    shapes = pptx_shapes(one_scene(fixture("dataflow.yaml"), caption=False))
    assert shapes["Diagram d1"]._element.spPr.find(qn("a:ln")).find(qn("a:noFill")) is not None
    assert len([name for name in shapes if name.startswith("Diagram d1 edge")]) == 3


# Evidence and import


def test_evidence_sees_lane_step_and_flow_labels():
    texts = diagram_visible_text(fixture("swimlane.yaml"))
    for text in ("Payment dispute handling", "Customer", "Support", "Opens a dispute", "yes", "no"):
        assert text in texts

    dataflow_texts = diagram_visible_text(fixture("dataflow.yaml"))
    for text in ("Merchant", "Company network", "settlement file", "invoice"):
        assert text in dataflow_texts


def test_mermaid_swimlane_import_matches_the_golden_file():
    imported = import_mermaid(fixture("swimlane.mmd"), diagram_type="swimlane")
    assert imported.notes == ()
    assert diagram_to_yaml(imported.diagram) == (GOLDEN / "swimlane-import.yaml").read_text(
        encoding="utf-8"
    )


def test_mermaid_swimlane_import_reports_the_line_of_an_unknown_step():
    source = """flowchart LR
subgraph a [Alpha]
  one[One]
end
one --> two
"""
    with pytest.raises(Exception) as error:
        import_mermaid(source, diagram_type="swimlane")
    assert "line 5" in str(error.value)
    assert "two" in str(error.value)
