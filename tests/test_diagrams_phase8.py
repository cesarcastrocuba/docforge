"""Tests for the phase 8 C4 notation: legend, captions, boundaries, shapes, warnings."""

from __future__ import annotations

import shutil
from pathlib import Path

import docx
import pypdf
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
    find_diagram_blocks,
    import_mermaid,
    parse_diagram,
    scene_to_svg,
)
from docforge.diagrams.docx import add_scene_paragraph
from docforge.diagrams.layout import (
    BOUNDARY_PAD,
    CAPTION_HEIGHT,
    LEGEND_SIZE,
    LEGEND_SWATCH_H,
    LEGEND_TOP_GAP,
    MARGIN,
    RELATION_SIZE,
    RELATION_TECHNOLOGY_SIZE,
    box_decorations,
    frame_edge_overlaps,
    frame_label_rect,
    label_overlaps,
    relation_label_lines,
)
from docforge.diagrams.model import diagram_caption
from docforge.diagrams.pptx import draw_scene_on_slide
from docforge.renderers.base import markdown_to_html
from docforge.validate.checker import DocumentValidator

from support import builtin_templates

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = builtin_templates()
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "diagrams"
GOLDEN = FIXTURES / "golden"
runner = CliRunner()

LEGEND_FIXTURES = (
    ("context.yaml", 0, "context.svg"),
    ("container.yaml", 0, "container.svg"),
    ("grid.yaml", 0, "grid.svg"),
    ("deck.md", 0, "deck-diagram-1.svg"),
    ("deck-parallel.md", 0, "deck-parallel-diagram-1.svg"),
    ("evidence.md", 0, "evidence-diagram-1.svg"),
    ("generic.md", 0, "generic-diagram-1.svg"),
    ("proposal.md", 0, "proposal-diagram-1.svg"),
    ("two-diagrams.md", 0, "two-diagrams-diagram-1.svg"),
    ("two-diagrams.md", 1, "two-diagrams-diagram-2.svg"),
    ("wide.md", 0, "wide-diagram-1.svg"),
)


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def diagram_of(name: str, index: int = 0):
    text = fixture(name)
    if name.endswith(".yaml"):
        return parse_diagram(text)
    return parse_diagram(find_diagram_blocks(text)[index].source)


def source(yaml: str):
    return parse_diagram(yaml)


def scene_of(yaml: str):
    return build_scene(source(yaml))


def clean_container(**overrides) -> str:
    """A c4-container source that raises no notation warning."""
    data = {
        "type": "c4-container",
        "elements": (
            "  - {id: user, kind: person, label: Customer, "
            "description: Opens the app, at: [0, 0]}\n"
            "  - {id: api, kind: container, label: API, technology: Go, "
            "description: Serves requests, at: [1, 0]}\n"
        ),
        "relations": (
            "  - {from: user, to: api, label: Sends requests to, technology: HTTPS}\n"
        ),
    }
    data.update(overrides)
    lines = [f"type: {data['type']}"]
    for key in ("title", "layout", "direction", "legend"):
        if key in data:
            lines.append(f"{key}: {data[key]}")
    lines.append("elements:")
    lines.append(data["elements"].rstrip("\n"))
    if "boundaries" in data:
        lines.append("boundaries:")
        lines.append(data["boundaries"].rstrip("\n"))
    relations = data["relations"].rstrip("\n")
    if relations:
        lines.append("relations:")
        lines.append(relations)
    return "\n".join(lines) + "\n"


# 1. Legend


def test_legend_lists_exactly_the_styles_the_diagram_uses():
    scene = scene_of(clean_container())
    assert scene.legend is not None
    assert [item.label for item in scene.legend.items] == ["Person", "Container", "Relationship"]


def test_legend_adds_a_boundary_entry_only_when_a_boundary_is_drawn():
    without = scene_of(clean_container())
    with_boundary = scene_of(
        clean_container(boundaries="  - {id: zone, label: Zone, contains: [api]}")
    )
    assert "Boundary" not in [item.label for item in without.legend.items]
    assert "Boundary" in [item.label for item in with_boundary.legend.items]


def test_legend_uses_the_real_fills_and_shapes():
    scene = scene_of(
        """
type: c4-container
elements:
  - id: db
    kind: database
    label: DB
    technology: PostgreSQL
    at: [0, 0]
  - id: web
    kind: container
    label: Web
    technology: React
    description: Operator UI
    shape: web-browser
    at: [1, 0]
"""
    )
    entries = {item.label: item for item in scene.legend.items}
    assert entries["Database"].swatch.shape == "can"
    assert entries["Database"].swatch.fill == "#438DD5"
    assert entries["Container (Web browser)"].swatch.shape == "web-browser"
    assert any(decoration.kind == "ellipse" for decoration in entries["Container (Web browser)"].swatch.decorations)


def test_legend_sits_below_the_diagram_and_above_the_caption():
    scene = scene_of(fixture("container.yaml"))
    legend = scene.legend
    assert legend is not None
    bottom = max(
        [frame.y + frame.h for frame in scene.frames] + [box.y + box.h for box in scene.boxes]
    )
    assert legend.y >= bottom
    assert legend.y + legend.h + CAPTION_HEIGHT <= scene.height
    assert legend.x >= MARGIN
    assert legend.w <= scene.width - 2 * MARGIN


def test_legend_wraps_into_rows_within_the_diagram_width():
    many = scene_of(
        """
type: c4-container
elements:
  - {id: a, kind: person, label: Customer, description: Opens the app, at: [0, 0]}
  - {id: b, kind: system, external: true, label: Billing, description: Bills, at: [1, 0]}
  - {id: c, kind: container, label: API, technology: Go, description: Serves, at: [2, 0]}
  - {id: d, kind: database, label: DB, technology: SQL, at: [3, 0]}
  - {id: e, kind: queue, label: Bus, technology: Kafka, at: [4, 0]}
  - {id: f, kind: system, label: Core, description: Holds data, at: [5, 0]}
relations:
  - {from: a, to: c, label: Sends requests to, technology: HTTPS}
  - {from: c, to: d, label: Reads from, technology: JDBC}
"""
    )
    assert many.legend.h > LEGEND_SWATCH_H, "the entries wrap into more than one row"
    assert many.legend.w <= many.width - 2 * MARGIN
    wide = build_scene(diagram_of("wide.md"))
    assert wide.legend.h == LEGEND_SWATCH_H, "four systems share one row"
    assert wide.legend.w <= wide.width - 2 * MARGIN


def test_the_legend_adds_height_and_never_moves_the_diagram():
    diagram = diagram_of("container.yaml")
    with_legend = build_scene(diagram)
    without = build_scene(diagram.model_copy(update={"legend": "none"}))
    assert without.legend is None
    assert with_legend.width == without.width
    assert with_legend.height == pytest.approx(
        without.height + LEGEND_TOP_GAP + with_legend.legend.h
    )
    assert with_legend.frames == without.frames
    assert with_legend.boxes == without.boxes
    assert with_legend.lines == without.lines
    assert with_legend.circles == without.circles


@pytest.mark.parametrize(("name", "index", "golden_name"), LEGEND_FIXTURES)
def test_legend_none_reproduces_the_saved_golden_bytes(name: str, index: int, golden_name: str):
    diagram = diagram_of(name, index)
    svg = scene_to_svg(build_scene(diagram.model_copy(update={"legend": "none"})))
    expected = (GOLDEN / "legend-none" / golden_name).read_text(encoding="utf-8")
    assert svg == expected


def test_a_diagram_without_a_legend_field_uses_the_type_default():
    document = build_scene(source(clean_container()))
    sequence = build_scene(
        source(
            """
type: sequence
participants:
  - {id: a, kind: person, label: A}
  - {id: b, kind: container, label: B}
messages:
  - {from: a, to: b, label: Sends}
"""
        )
    )
    assert document.legend is not None
    assert sequence.legend is None


def test_the_legend_is_drawn_by_every_emitter():
    scene = build_scene(source(clean_container()), caption=False)
    svg = scene_to_svg(scene)
    assert '<g class="diagram-legend">' in svg
    assert "[Person]" not in svg.split('<g class="diagram-legend">')[1]
    for item in scene.legend.items:
        assert f">{item.label}<" in svg

    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    draw_scene_on_slide(slide, scene, (0, 0, Pt(600), Pt(400)))
    names = {shape.name for shape in slide.shapes}
    assert any(name.startswith("Diagram legend 1 ") for name in names)
    labels = [shape for shape in slide.shapes if shape.name.startswith("Diagram legend") and shape.has_text_frame]
    assert any("Relationship" in shape.text_frame.text for shape in labels)

    document = docx.Document()
    add_scene_paragraph(document, document.add_paragraph(), scene, 500)
    names = document.element.body.xpath(".//*[local-name()='cNvPr']/@name")
    legend_names = [name for name in names if name.startswith("Diagram legend")]
    assert legend_names
    text = "".join(document.element.body.xpath(".//*[local-name()='t']/text()"))
    assert "Container" in text


def test_a_deployment_legend_uses_the_node_and_relationship_styles():
    scene = build_scene(
        source(
            """
type: deployment
nodes:
  - {id: node, label: Zone, technology: Region, contains: [api]}
elements:
  - {id: api, kind: container, label: API, technology: Java, description: Receives order payments, at: [0, 0]}
  - {id: db, kind: database, label: DB, technology: SQL, at: [0, 1]}
relations:
  - {from: api, to: db, label: Reads and writes, technology: JDBC}
"""
        )
    )
    labels = [item.label for item in scene.legend.items]
    assert "Deployment node" in labels
    assert "Container" in labels
    assert "Relationship" in labels


def test_a_dataflow_trust_boundary_is_named_in_its_legend():
    scene = build_scene(
        source(
            """
type: dataflow
legend: auto
elements:
  - {id: p, kind: process, label: Works, at: [0, 0]}
boundaries:
  - {id: trust, label: Company network, contains: [p]}
"""
        )
    )
    assert [item.label for item in scene.legend.items] == ["Process", "Trust boundary"]


def test_the_docx_boundary_label_carries_the_type_line():
    scene = build_scene(source(fixture("container.yaml")), caption=False)
    document = docx.Document()
    add_scene_paragraph(document, document.add_paragraph(), scene, 1000)
    texts = [
        "".join(node.text or "" for node in paragraph.xpath(".//*[local-name()='t']"))
        for paragraph in document.element.body.xpath(".//*[local-name()='p']")
    ]
    assert "Payments platform" in texts
    assert "[Software System]" in texts


def test_legend_swatches_and_labels_stay_inside_their_entries():
    scene = scene_of(
        """
type: c4-component
elements:
  - {id: web, kind: container, label: Web, technology: React, description: UI, shape: web-browser, at: [0, 0]}
  - {id: phone, kind: container, label: Phone, technology: Flutter, description: App, shape: mobile-app, at: [0, 1]}
  - {id: comp, kind: component, label: Component, technology: Go, description: Logic, at: [0, 2]}
boundaries:
  - {id: zone, label: Zone, contains: [comp]}
relations:
  - {from: web, to: comp, label: Sends requests to, technology: HTTPS}
"""
    )
    assert scene.legend is not None

    def union(rects):
        left = min(rect[0] for rect in rects)
        top = min(rect[1] for rect in rects)
        right = max(rect[0] + rect[2] for rect in rects)
        bottom = max(rect[1] + rect[3] for rect in rects)
        return (left, top, right - left, bottom - top)

    def intersects(first, second):
        return (
            first[0] < second[0] + second[2]
            and second[0] < first[0] + first[2]
            and first[1] < second[1] + second[3]
            and second[1] < first[1] + first[3]
        )

    boxes = []
    for item in scene.legend.items:
        parts = []
        if item.swatch is not None:
            swatch = item.swatch
            parts.append((swatch.x, swatch.y, swatch.w, swatch.h))
            for decoration in swatch.decorations:
                parts.append(
                    (decoration.x, decoration.y, decoration.w, decoration.h)
                )
        if item.head is not None:
            parts.append(
                (
                    item.head.cx - item.head.r,
                    item.head.cy - item.head.r,
                    2 * item.head.r,
                    2 * item.head.r,
                )
            )
        if item.frame is not None:
            parts.append(
                (item.frame.x, item.frame.y, item.frame.w, item.frame.h)
            )
        if item.line is not None:
            parts.append(
                (
                    min(item.line.x1, item.line.x2),
                    min(item.line.y1, item.line.y2) - 4.0,
                    abs(item.line.x2 - item.line.x1),
                    8.0,
                )
            )
        line_height = LEGEND_SIZE * 1.25
        parts.append(
            (
                item.text_x,
                item.text_y - line_height / 2,
                item.text_w,
                line_height,
            )
        )
        entry = union(parts)
        boxes.append(entry)
        if item.swatch is not None:
            swatch = item.swatch
            swatch_rect = (swatch.x, swatch.y, swatch.w, swatch.h)
            for decoration in swatch.decorations:
                rect = (decoration.x, decoration.y, decoration.w, decoration.h)
                assert (
                    rect[0] >= swatch_rect[0] - 0.01
                    and rect[1] >= swatch_rect[1] - 0.01
                    and rect[0] + rect[2] <= swatch_rect[0] + swatch_rect[2] + 0.01
                    and rect[1] + rect[3] <= swatch_rect[1] + swatch_rect[3] + 0.01
                ), f"{decoration} leaves the {swatch.shape} swatch"

    for index, first in enumerate(boxes):
        for second in boxes[index + 1 :]:
            assert not intersects(first, second), (first, second)


def test_a_relation_label_never_crosses_a_frame_border():
    scene = scene_of(fixture("nested-boundaries.yaml"))
    assert frame_edge_overlaps(scene.frames, scene.lines) == []
    assert label_overlaps(scene.frames, scene.lines) == []
    assert check_diagram_source(fixture("nested-boundaries.yaml")) == []


def test_a_label_with_no_clear_position_becomes_a_marker():
    problems = check_diagram_source(
        """
type: c4-container
elements:
  - {id: a, kind: container, label: A, technology: Go, description: A, at: [0, 0]}
  - {id: b, kind: container, label: B, technology: Go, description: B, at: [1, 0]}
boundaries:
  - {id: zone, label: Zone, contains: [a]}
relations:
  - from: a
    to: b
    label: Sends a long relation label that wraps
    technology: HTTPS/JSON
"""
    )
    rules = {problem.rule for problem in problems}
    assert "diagram_marker_used" in rules
    assert "diagram_label_overlap" not in rules
    assert all(problem.severity == "warning" for problem in problems)


# 2. Caption


@pytest.mark.parametrize(
    ("yaml", "expected"),
    [
        (
            "type: c4-context\ntitle: Online banking\nelements:\n"
            "  - {id: a, kind: system, label: A, at: [0, 0]}\n",
            "System Context diagram: Online banking",
        ),
        (
            "type: c4-context\nelements:\n"
            "  - {id: a, kind: system, label: A, at: [0, 0]}\n",
            "System Context diagram",
        ),
        (
            "type: c4-container\ntitle: Container diagram for the payments platform\n"
            "elements:\n  - {id: a, kind: container, label: A, at: [0, 0]}\n",
            "Container diagram for the payments platform",
        ),
        (
            "type: c4-component\ntitle: C4 Component view\nelements:\n"
            "  - {id: a, kind: component, label: A, at: [0, 0]}\n",
            "C4 Component view",
        ),
        (
            "type: c4-container\ntitle: Systems at Acme\nelements:\n"
            "  - {id: a, kind: container, label: A, at: [0, 0]}\n",
            "Container diagram: Systems at Acme",
        ),
    ],
)
def test_caption_names_the_type_and_the_scope(yaml: str, expected: str):
    diagram = source(yaml)
    assert diagram_caption(diagram) == expected
    assert build_scene(diagram, caption=False).caption is None
    assert build_scene(diagram).caption == expected


@pytest.mark.parametrize(
    ("yaml", "expected"),
    [
        (
            "type: deployment\nelements:\n  - {id: a, kind: container, label: A, "
            "at: [0, 0]}\n",
            "Deployment diagram",
        ),
        (
            "type: sequence\nparticipants:\n"
            "  - {id: a, kind: person, label: A}\n"
            "  - {id: b, kind: container, label: B}\n"
            "messages:\n  - {from: a, to: b, label: Sends}\n",
            "Sequence diagram",
        ),
        (
            "type: dataflow\nelements:\n  - {id: a, kind: process, label: Works, "
            "at: [0, 0]}\n",
            "Data flow diagram",
        ),
        (
            "type: swimlane\nlanes:\n  - {id: l, label: Lane}\n"
            "steps:\n  - {id: s, lane: l, kind: task, label: Works}\n",
            "Swimlane diagram",
        ),
    ],
)
def test_caption_covers_every_diagram_type(yaml: str, expected: str):
    assert diagram_caption(source(yaml)) == expected


def test_the_html_caption_uses_the_type_prefix():
    html = markdown_to_html("```diagram\n" + fixture("context.yaml") + "```\n")
    assert "<figcaption>System Context diagram: Online banking</figcaption>" in html


# 3. Boundaries


def test_a_container_boundary_shows_the_software_system_type_line():
    scene = scene_of(fixture("container.yaml"))
    frame = next(frame for frame in scene.frames if frame.id == "platform")
    assert frame.sublabel == "[Software System]"
    svg = scene_to_svg(scene_of(fixture("container.yaml")))
    assert "[Software System]" in svg


def test_a_component_boundary_defaults_to_the_container_type_line():
    scene = scene_of(fixture("phase4/component.yaml"))
    frame = next(frame for frame in scene.frames if frame.id == "api")
    assert frame.sublabel == "[Container]"


def test_an_explicit_enterprise_boundary_wins_over_the_default():
    scene = scene_of(
        clean_container(boundaries="  - {id: org, label: Acme, kind: enterprise, contains: [api]}")
    )
    frame = next(frame for frame in scene.frames if frame.id == "org")
    assert frame.sublabel == "[Enterprise]"


def test_nested_boundaries_keep_a_pad_per_level():
    scene = scene_of(fixture("nested-boundaries.yaml"))
    frames = {frame.id: frame for frame in scene.frames}
    boxes = {box.id: box for box in scene.boxes}
    assert frames["inner"].x == boxes["app"].x - BOUNDARY_PAD
    assert frames["outer"].x == frames["inner"].x - BOUNDARY_PAD
    assert frames["outer"].x < frames["inner"].x < boxes["app"].x
    assert check_diagram_source(fixture("nested-boundaries.yaml")) == []


def test_a_boundary_that_contains_another_boundary_defaults_to_software_system():
    scene = scene_of(fixture("nested-boundaries.yaml"))
    frames = {frame.id: frame for frame in scene.frames}
    assert frames["outer"].sublabel == "[Software System]"
    assert frames["inner"].sublabel == "[Container]", "a plain component boundary keeps its default"

    container = scene_of(
        """
type: c4-container
elements:
  - {id: a, kind: container, label: A, technology: Go, description: A, at: [0, 0]}
boundaries:
  - {id: outer, label: Outer, contains: [inner]}
  - {id: inner, label: Inner, contains: [a]}
"""
    )
    labels = {frame.id: frame.sublabel for frame in container.frames}
    assert labels == {"outer": "[Software System]", "inner": "[Software System]"}


def test_an_explicit_boundary_kind_beats_the_nested_default():
    scene = scene_of(
        """
type: c4-component
elements:
  - {id: a, kind: component, label: A, technology: Go, description: A, at: [0, 0]}
boundaries:
  - {id: outer, label: Outer, kind: enterprise, contains: [inner]}
  - {id: inner, label: Inner, contains: [a]}
"""
    )
    labels = {frame.id: frame.sublabel for frame in scene.frames}
    assert labels["outer"] == "[Enterprise]"
    assert labels["inner"] == "[Container]"


def test_the_canvas_holds_every_frame_and_frame_label():
    scene = scene_of(fixture("nested-boundaries.yaml"))
    assert scene.frames
    for frame in scene.frames:
        assert frame.x >= 0 and frame.y >= 0
        assert frame.x + frame.w <= scene.width
        assert frame.y + frame.h <= scene.height
        label = frame_label_rect(frame)
        assert label is not None
        assert label[0] >= 0
        assert label[1] >= 0
        assert label[0] + label[2] <= scene.width
        assert label[1] + label[3] <= scene.height
    svg = scene_to_svg(scene)
    assert "Payments platform" in svg
    assert "Payments API" in svg


def test_a_nested_boundary_is_reported_in_a_context_diagram():
    problems = check_diagram_source(
        """
type: c4-context
elements:
  - {id: a, kind: system, label: A, description: A, at: [0, 0]}
boundaries:
  - {id: outer, label: Outer, contains: [inner]}
  - {id: inner, label: Inner, contains: [a]}
"""
    )
    rule = next(problem for problem in problems if problem.rule == "diagram_boundary_nesting")
    assert "c4-container" in rule.message


def test_a_boundary_inside_two_parents_is_reported():
    problems = check_diagram_source(
        """
type: c4-container
elements:
  - {id: a, kind: container, label: A, technology: Go, description: A, at: [0, 0]}
boundaries:
  - {id: one, label: One, contains: [inner]}
  - {id: two, label: Two, contains: [inner]}
  - {id: inner, label: Inner, contains: [a]}
"""
    )
    assert "diagram_node_parent" in {problem.rule for problem in problems}


def test_a_boundary_that_contains_itself_is_reported():
    problems = check_diagram_source(
        """
type: c4-container
elements:
  - {id: a, kind: container, label: A, technology: Go, description: A, at: [0, 0]}
boundaries:
  - {id: outer, label: Outer, contains: [outer, a]}
"""
    )
    assert "diagram_node_cycle" in {problem.rule for problem in problems}


# 4. Container shapes


def test_a_shape_is_only_allowed_on_containers_and_components():
    problems = check_diagram_source(
        """
type: c4-container
elements:
  - {id: db, kind: database, label: DB, technology: SQL, shape: folder, at: [0, 0]}
"""
    )
    assert "diagram_syntax" in {problem.rule for problem in problems}


def test_every_container_shape_is_drawn_in_svg_pptx_and_docx(tmp_path: Path):
    shapes = ("web-browser", "mobile-app", "folder", "bucket", "terminal")
    elements = "\n".join(
        f"  - {{id: s{index}, kind: container, label: Shape {index}, "
        f"technology: T, description: D, shape: {shape}, at: [0, {index}]}}"
        for index, shape in enumerate(shapes)
    )
    scene = build_scene(source(f"type: c4-container\nelements:\n{elements}\n"))
    assert [box.shape for box in scene.boxes] == list(shapes)

    svg = scene_to_svg(scene)
    assert svg.count("<path") >= 2, "a folder and a bucket are paths"
    decorated = {box.shape: bool(box.decorations) for box in scene.boxes}
    assert decorated["web-browser"] and decorated["mobile-app"] and decorated["terminal"]
    assert not decorated["folder"] and not decorated["bucket"], "their shape is the cue"

    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    draw_scene_on_slide(slide, scene, (0, 0, Pt(900), Pt(400)))
    names = {shape.name for shape in slide.shapes}
    for box in scene.boxes:
        assert f"Diagram {box.id}" in names
    assert any(name.endswith("decoration 1") for name in names)
    assert any(name.endswith("glyph 1") for name in names), "the terminal draws >_"

    document = docx.Document()
    add_scene_paragraph(document, document.add_paragraph(), scene, 100000)
    names = document.element.body.xpath(".//*[local-name()='cNvPr']/@name")
    assert any("Element s0 decoration" in name for name in names)
    assert any(name.startswith("Element s4 glyph") for name in names)


def test_a_component_draws_the_uml_component_icon_by_default():
    scene = scene_of(fixture("phase4/component.yaml"))
    component = next(box for box in scene.boxes if box.kind == "component")
    rectangles = [item for item in component.decorations if item.kind == "rect"]
    assert len(rectangles) == 2
    assert all(item.fill == "#FFFFFF" for item in rectangles)


def test_full_size_decorations_keep_their_round_one_geometry():
    """A shifted canvas must not leave a box's chrome behind.

    The compact legend variant is the only place decorations are clamped; a
    full-size box keeps the round-one cues, drawn relative to the box itself.
    """
    scene = scene_of(
        """
type: c4-component
elements:
  - {id: web, kind: container, label: Web, technology: React, description: UI, shape: web-browser, at: [0, 0]}
  - {id: phone, kind: container, label: Phone, technology: Flutter, description: App, shape: mobile-app, at: [1, 0]}
  - {id: comp, kind: component, label: Component, technology: Go, description: Logic, at: [2, 0]}
  - {id: term, kind: container, label: Terminal, technology: Go, description: CLI, shape: terminal, at: [3, 0]}
boundaries:
  - {id: outer, label: Platform, contains: [inner]}
  - {id: inner, label: API, contains: [web, phone, comp, term]}
"""
    )
    boxes = {box.id: box for box in scene.boxes}
    assert min(frame.x for frame in scene.frames) == pytest.approx(1.0), (
        "the nested outer frame moved the canvas, so the shift path runs"
    )

    web = boxes["web"]
    bar = min(12.0, web.h * 0.18)
    dots = [item for item in web.decorations if item.kind == "ellipse"]
    assert len(dots) == 3
    for dot in dots:
        assert web.x <= dot.x and dot.x + dot.w <= web.x + web.w
        assert web.y <= dot.y and dot.y + dot.h <= web.y + bar + 0.01

    comp = boxes["comp"]
    icon = [item for item in comp.decorations if item.kind == "rect"]
    assert len(icon) == 2
    for rectangle in icon:
        assert rectangle.x < comp.x < rectangle.x + rectangle.w, (
            "the UML icon overlaps the left edge of the box"
        )
        assert comp.y <= rectangle.y
        assert rectangle.y + rectangle.h <= comp.y + comp.h

    term = boxes["term"]
    glyph = next(item for item in term.decorations if item.kind == "text")
    assert term.x <= glyph.x and glyph.x + glyph.w <= term.x + term.w
    assert term.y <= glyph.y and glyph.y + glyph.h <= term.y + term.h

    phone = boxes["phone"]
    speaker = next(item for item in phone.decorations if item.kind == "rect")
    assert speaker.x + speaker.w / 2 == pytest.approx(phone.x + phone.w / 2)
    assert phone.x <= speaker.x and speaker.x + speaker.w <= phone.x + phone.w
    button = next(item for item in phone.decorations if item.kind == "ellipse")
    assert phone.x <= button.x and button.x + button.w <= phone.x + phone.w
    assert phone.y <= button.y and button.y + button.h <= phone.y + phone.h


def test_the_folder_has_square_corners_in_every_emitter():
    scene = scene_of(
        """
type: c4-container
elements:
  - {id: files, kind: container, label: Files, technology: NFS,
     description: Holds reports, shape: folder, at: [0, 0]}
"""
    )
    svg = scene_to_svg(scene)
    folder = next(box for box in scene.boxes if box.shape == "folder")
    assert "<path" in svg
    path = svg.split("<path", 1)[1].split("/>", 1)[0]
    assert "Q" not in path and "A " not in path, "the folder is square, as in Word"

    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    draw_scene_on_slide(slide, scene, (0, 0, Pt(600), Pt(400)))
    shape = next(shape for shape in slide.shapes if shape.name == f"Diagram {folder.id}")
    assert shape._element.spPr.find(qn("a:prstGeom")) is None

    document = docx.Document()
    add_scene_paragraph(document, document.add_paragraph(), scene, 1000)
    assert document.element.body.xpath(
        ".//*[local-name()='spPr']/*[local-name()='custGeom']"
    ), "Word draws the folder with a custom geometry, like the other emitters"


def test_a_tall_drawing_is_scaled_to_the_docx_text_height():
    scene = build_scene(diagram_of("nested-boundaries.yaml"), caption=False)
    document = docx.Document()
    add_scene_paragraph(
        document, document.add_paragraph(), scene, 10000.0, max_height_pt=200.0
    )
    extent = document.element.body.xpath(".//wp:extent")[0]
    height_pt = int(extent.get("cy")) / 12700
    width_pt = int(extent.get("cx")) / 12700
    assert height_pt <= 200.0 + 0.5

    uncapped = docx.Document()
    add_scene_paragraph(uncapped, uncapped.add_paragraph(), scene, 10000.0)
    full = uncapped.element.body.xpath(".//wp:extent")[0]
    full_height = int(full.get("cy")) / 12700
    full_width = int(full.get("cx")) / 12700
    assert full_height > 200.0, "the sample is taller than the cap"
    assert width_pt / full_width == pytest.approx(height_pt / full_height, rel=0.001)


def test_the_chrome_height_counts_against_the_box_text():
    long_description = " ".join(["word"] * 40)
    problems = check_diagram_source(
        """
type: c4-container
elements:
  - id: web
    kind: container
    label: Web
    technology: React
    description: %s
    shape: web-browser
    at: [0, 0]
"""
        % long_description
    )
    assert "diagram_text_overflow" in {problem.rule for problem in problems}


def test_a_legend_swatch_reuses_the_shape_decorations():
    box = scene_of(clean_container()).boxes[1]
    decorations = box_decorations(box.kind, "mobile-app", box)
    assert [item.kind for item in decorations] == ["rect", "ellipse"]


# 5. Relation technology on its own smaller line


def test_the_relation_technology_is_smaller_than_its_label():
    lines = relation_label_lines(
        parse_diagram(
            "type: c4-context\nelements:\n"
            "  - {id: a, kind: system, label: A, description: A, at: [0, 0]}\n"
            "  - {id: b, kind: system, label: B, description: B, at: [0, 1]}\n"
            "relations:\n  - {from: a, to: b, label: Sends data, technology: HTTPS}\n"
        ).relations[0],
        0.0,
        1.0,
    )
    assert [line.text for line in lines] == ["Sends data", "[HTTPS]"]
    assert lines[0].size == RELATION_SIZE
    assert lines[1].size == pytest.approx(RELATION_TECHNOLOGY_SIZE)
    assert lines[1].size == pytest.approx(0.8 * RELATION_SIZE)


def test_the_technology_line_is_drawn_at_the_smaller_size_in_every_emitter():
    yaml = (
        "type: c4-context\nelements:\n"
        "  - {id: a, kind: person, label: A, description: A, at: [0, 0]}\n"
        "  - {id: b, kind: system, label: B, description: B, at: [0, 1]}\n"
        "relations:\n  - {from: a, to: b, label: Sends data, technology: HTTPS}\n"
    )
    scene = build_scene(source(yaml), caption=False)
    svg = scene_to_svg(scene)
    assert f'font-size="{RELATION_TECHNOLOGY_SIZE}"' in svg

    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    draw_scene_on_slide(slide, scene, (0, 0, Pt(600), Pt(400)))
    label = next(shape for shape in slide.shapes if shape.name == "Diagram relation 1 label")
    sizes = [run.font.size.pt for paragraph in label.text_frame.paragraphs for run in paragraph.runs]
    assert sizes[0] > sizes[-1]

    document = docx.Document()
    add_scene_paragraph(document, document.add_paragraph(), scene, 1000)
    sizes = document.element.body.xpath(".//*[local-name()='sz']/@w:val")
    assert str(int(round(RELATION_TECHNOLOGY_SIZE * 2))) in sizes


# 6. Notation warnings


def warning_rules(yaml: str) -> list[str]:
    return [
        problem.rule
        for problem in check_diagram_source(yaml)
        if problem.severity == "warning"
    ]


def test_a_vague_relation_label_is_a_warning():
    for label in ("Uses", "calls", "Connects to", "uses data"):
        problems = check_diagram_source(
            clean_container(
                relations=(
                    f"  - {{from: user, to: api, label: \"{label}\", technology: HTTPS}}\n"
                )
            )
        )
        assert "diagram_vague_label" in {problem.rule for problem in problems}, label
        problem = next(problem for problem in problems if problem.rule == "diagram_vague_label")
        assert problem.severity == "warning"
        assert "C4" in problem.message


def test_a_missing_description_is_a_warning_for_people_and_systems_only():
    problems = check_diagram_source(
        """
type: c4-container
elements:
  - {id: p, kind: person, label: P, at: [0, 0]}
  - {id: s, kind: system, label: S, at: [0, 1]}
  - {id: d, kind: database, label: D, technology: SQL, at: [0, 2]}
  - {id: q, kind: queue, label: Q, technology: Kafka, at: [0, 3]}
"""
    )
    missing = [
        problem.message
        for problem in problems
        if problem.rule == "diagram_missing_description"
    ]
    assert len(missing) == 2
    assert any("'p'" in message for message in missing)
    assert any("'s'" in message for message in missing)
    assert not any("'d'" in message or "'q'" in message for message in missing)


def test_a_missing_technology_is_a_warning_for_containers_and_relations():
    problems = check_diagram_source(
        """
type: c4-container
elements:
  - {id: a, kind: container, label: A, description: A, at: [0, 0]}
  - {id: b, kind: container, label: B, description: B, at: [1, 0]}
relations:
  - {from: a, to: b, label: Sends requests to}
"""
    )
    missing = [
        problem.message
        for problem in problems
        if problem.rule == "diagram_missing_technology"
    ]
    assert len(missing) == 3, missing
    assert any("joins two containers" in message for message in missing)


def test_a_component_to_component_relation_is_in_process_and_not_warned():
    problems = check_diagram_source(
        """
type: c4-component
elements:
  - {id: a, kind: component, label: A, technology: Go, description: A, at: [0, 0]}
  - {id: b, kind: component, label: B, technology: Go, description: B, at: [0, 1]}
relations:
  - {from: a, to: b, label: Calls in process}
"""
    )
    assert not any(
        problem.rule == "diagram_missing_technology" for problem in problems
    )


def test_notation_warnings_are_not_errors_and_do_not_fail_validation(tmp_path: Path, monkeypatch):
    root = tmp_path / "project"
    root.mkdir()
    (root / "workspace").mkdir()
    (root / "published").mkdir()
    (root / "resources").mkdir()
    shutil.copytree(TEMPLATES, root / "templates")
    monkeypatch.chdir(root)
    draft = root / "workspace" / "generic" / "sample" / "draft.md"
    draft.parent.mkdir(parents=True)
    draft.write_text(
        "---\ntitle: Notation\ndoc_type: generic\n---\n\n```diagram\n"
        + clean_container(
            elements=(
                "  - {id: api, kind: container, label: API, at: [0, 0]}\n"
                "  - {id: db, kind: database, label: DB, at: [1, 0]}\n"
            ),
            relations="  - {from: api, to: db, label: Uses}\n",
        )
        + "```\n",
        encoding="utf-8",
    )
    report = DocumentValidator().validate_package(
        draft, output_dir=draft.parent, generate_previews=False
    )
    diagram_issues = [issue for issue in report.issues if issue.rule.startswith("diagram_")]
    assert diagram_issues
    assert all(issue.level == "warning" for issue in diagram_issues)
    assert not any(
        issue.level == "error" and issue.rule.startswith("diagram_")
        for issue in report.issues
    )


def test_the_cli_check_prints_warnings_but_exits_zero(tmp_path: Path):
    warning_file = tmp_path / "warning.yaml"
    warning_file.write_text(
        clean_container(
            elements="  - {id: api, kind: container, label: API, at: [0, 0]}\n",
            relations="",
        ).replace("relations:\n", ""),
        encoding="utf-8",
    )
    result = runner.invoke(app, ["diagram", str(warning_file), "--check"])
    assert result.exit_code == 0, result.output
    assert "diagram_missing_description" in result.output

    error_file = tmp_path / "error.yaml"
    error_file.write_text(
        "type: c4-context\nelements:\n"
        "  - {id: a, kind: system, label: A, description: A, at: [0, 0]}\n"
        "relations:\n  - {from: a, to: missing, label: Sends}\n",
        encoding="utf-8",
    )
    result = runner.invoke(app, ["diagram", str(error_file), "--check"])
    assert result.exit_code == 1
    assert "diagram_unknown_reference" in result.output


def test_a_warning_does_not_stop_the_markdown_conversion():
    yaml = clean_container(
        elements="  - {id: api, kind: container, label: API, at: [0, 0]}\n",
        relations="",
    )
    html = markdown_to_html("```diagram\n" + yaml + "```\n")
    assert '<figure class="diagram"' in html
    assert "Container diagram" in html


def test_the_pdf_keeps_a_tall_diagram_and_its_caption_on_one_page(tmp_path: Path, monkeypatch):
    root = tmp_path / "project"
    root.mkdir()
    (root / "workspace").mkdir()
    (root / "published").mkdir()
    (root / "resources").mkdir()
    shutil.copytree(TEMPLATES, root / "templates")
    monkeypatch.chdir(root)
    draft = root / "workspace" / "generic" / "sample" / "draft.md"
    draft.parent.mkdir(parents=True)
    draft.write_text(
        "---\ntitle: Tall diagram\ndoc_type: generic\n---\n\n# Tall\n\n```diagram\n"
        + fixture("nested-boundaries.yaml")
        + "```\n",
        encoding="utf-8",
    )
    result = runner.invoke(
        app,
        [
            "build",
            str(draft.parent),
            "--templates",
            str(root / "templates"),
            "-f",
            "pdf",
        ],
    )
    assert result.exit_code == 0, result.output
    reader = pypdf.PdfReader(str(draft.with_suffix(".pdf")))
    pages = [page.extract_text() or "" for page in reader.pages]
    caption = "Component diagram: Nested boundaries"
    caption_pages = [index for index, text in enumerate(pages) if caption in text]
    assert caption_pages, pages
    page = pages[caption_pages[0]]
    assert "Operator UI" in page and "App" in page, "the drawing shares the caption's page"
    assert len(caption_pages) == 1, "the caption is not repeated"


# 7. Mermaid boundary kinds


def test_the_mermaid_importer_maps_the_boundary_kinds_and_nesting():
    imported = import_mermaid(
        """
C4Container
Enterprise_Boundary(org, "Acme") {
  System_Boundary(platform, "Payments platform") {
    Container_Boundary(api, "Payments API") {
      Container(app, "App", "Go", "Serves requests")
    }
    ContainerDb(db, "DB", "SQL", "Stores events")
  }
}
Rel(app, db, "Reads from", "JDBC")
"""
    )
    kinds = {boundary.id: boundary.kind for boundary in imported.diagram.boundaries}
    assert kinds == {"org": "enterprise", "platform": "system", "api": "container"}
    contains = {boundary.id: boundary.contains for boundary in imported.diagram.boundaries}
    assert contains["org"] == ["platform"]
    assert contains["platform"] == ["api", "db"]
    assert contains["api"] == ["app"]
    assert check_diagram_source(diagram_to_yaml(imported.diagram)) == []
