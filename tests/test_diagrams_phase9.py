"""Tests for the phase 9 outline theme: palette, front-matter default, emitters."""

from __future__ import annotations

import shutil
from pathlib import Path

import docx
import pytest
from pptx import Presentation
from pptx.util import Pt
from typer.testing import CliRunner

from docforge.cli import app
from docforge.diagrams import (
    build_scene,
    check_diagram_source,
    diagram_to_yaml,
    draft_diagram_style,
    parse_diagram,
    scene_to_svg,
)
from docforge.diagrams.docx import add_scene_paragraph
from docforge.diagrams.layout import LINE_HEIGHT, box_text_center, can_cap_height
from docforge.diagrams.pptx import draw_scene_on_slide
from docforge.diagrams.theme import (
    OUTLINE_FILL,
    OUTLINE_FRAME,
    OUTLINE_FRAME_WIDTH,
    OUTLINE_PALETTE,
    OUTLINE_RELATION,
    OUTLINE_STROKE_WIDTH,
)
from docforge.models.document import DocumentFrontmatter
from docforge.renderers.base import DraftError, markdown_to_html, parse_draft_markdown

from support import builtin_templates

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = builtin_templates()
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "diagrams"
GOLDEN = FIXTURES / "golden"
runner = CliRunner()


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def diagram_of(name: str, index: int = 0):
    text = fixture(name)
    if name.endswith(".yaml"):
        return parse_diagram(text)
    from docforge.diagrams import find_diagram_blocks

    return parse_diagram(find_diagram_blocks(text)[index].source)


def scene_of(yaml: str, style: str | None = None):
    return build_scene(parse_diagram(yaml), style=style)


CONTAINER = """
type: c4-component
style: outline
elements:
  - {id: user, kind: person, label: Customer, description: Opens the app, at: [0, 0]}
  - {id: api, kind: container, label: API, technology: Go, description: Serves requests, at: [1, 0]}
  - {id: comp, kind: component, label: Pricing, technology: Go, description: Prices, at: [1, 1]}
  - {id: db, kind: database, label: DB, technology: SQL, at: [2, 0]}
  - {id: bus, kind: queue, label: Bus, technology: Kafka, at: [2, 1]}
  - {id: bank, kind: system, external: true, label: Bank, description: Settles, at: [0, 1]}
boundaries:
  - {id: platform, label: Platform, contains: [api, comp]}
relations:
  - {from: user, to: api, label: Sends requests to, technology: HTTPS}
  - {from: api, to: db, label: Reads and writes, technology: JDBC}
"""


# 1. Classic stays byte-identical


@pytest.mark.parametrize(
    ("fixture_name", "golden_name"),
    [
        ("context.yaml", "context.svg"),
        ("container.yaml", "container.svg"),
        ("generic.md", "generic-diagram-1.svg"),
    ],
)
def test_classic_is_the_default_and_reproduces_the_phase_8_golden(
    fixture_name: str, golden_name: str
):
    diagram = diagram_of(fixture_name)
    expected = (GOLDEN / golden_name).read_text(encoding="utf-8")
    assert scene_to_svg(build_scene(diagram)) == expected
    explicit = diagram.model_copy(update={"style": "classic"})
    assert scene_to_svg(build_scene(explicit)) == expected
    assert scene_to_svg(build_scene(diagram, style="classic")) == expected


def test_a_classic_scene_keeps_its_fills_and_solid_relations():
    scene = build_scene(diagram_of("container.yaml"))
    api = next(box for box in scene.boxes if box.id == "api")
    assert api.fill == "#438DD5"
    assert api.stroke_width == 1.0
    assert api.chrome_color is None
    assert all(line.dashed is False for line in scene.lines)
    boundary = next(frame for frame in scene.frames if frame.id == "platform")
    assert boundary.stroke is None
    assert boundary.stroke_width == 1.0


# 2. Outline palette


def test_outline_elements_use_white_fill_and_the_palette_per_kind():
    scene = scene_of(CONTAINER)
    colours = {box.kind: (box.fill, box.stroke, box.text_color) for box in scene.boxes}
    assert colours == {
        "person": (OUTLINE_FILL, OUTLINE_PALETTE["person"], OUTLINE_PALETTE["person"]),
        "container": (OUTLINE_FILL, OUTLINE_PALETTE["container"], OUTLINE_PALETTE["container"]),
        "component": (OUTLINE_FILL, OUTLINE_PALETTE["component"], OUTLINE_PALETTE["component"]),
        "database": (OUTLINE_FILL, OUTLINE_PALETTE["database"], OUTLINE_PALETTE["database"]),
        "queue": (OUTLINE_FILL, OUTLINE_PALETTE["queue"], OUTLINE_PALETTE["queue"]),
        "system": (OUTLINE_FILL, OUTLINE_PALETTE["external"], OUTLINE_PALETTE["external"]),
    }
    assert {box.stroke_width for box in scene.boxes} == {OUTLINE_STROKE_WIDTH}


def test_outline_svg_draws_white_fills_and_the_palette():
    svg = scene_to_svg(scene_of(CONTAINER))
    assert f'fill="{OUTLINE_FILL}"' in svg
    for colour in (
        OUTLINE_PALETTE["person"],
        OUTLINE_PALETTE["container"],
        OUTLINE_PALETTE["component"],
        OUTLINE_PALETTE["external"],
        OUTLINE_RELATION,
        OUTLINE_FRAME,
    ):
        assert f'stroke="{colour}"' in svg
    assert f'stroke-width="{OUTLINE_STROKE_WIDTH:g}"' in svg
    person = OUTLINE_PALETTE["person"]
    assert f'fill="{person}">Customer<' in svg, "text takes the outline colour"


def test_outline_frames_are_blue_dashed_and_thin():
    scene = scene_of(CONTAINER)
    boundary = next(frame for frame in scene.frames if frame.id == "platform")
    assert boundary.stroke == OUTLINE_FRAME
    assert boundary.style == "dashed"
    assert boundary.stroke_width == OUTLINE_FRAME_WIDTH
    svg = scene_to_svg(scene)
    frame_line = next(line for line in svg.splitlines() if f'stroke="{OUTLINE_FRAME}"' in line)
    assert 'stroke-dasharray="5 3"' in frame_line
    assert f'stroke-width="{OUTLINE_FRAME_WIDTH:g}"' in frame_line


def test_a_deployment_node_frame_stays_neutral_and_solid():
    scene = scene_of(
        """
type: deployment
style: outline
elements:
  - {id: api, kind: container, label: API, technology: Java, description: Serves, at: [0, 0]}
nodes:
  - {id: region, label: Region, technology: Azure, contains: [api]}
"""
    )
    node = next(frame for frame in scene.frames if frame.id == "region")
    assert node.stroke == "#424242"
    assert node.style == "solid"


def test_the_theme_never_moves_the_drawing():
    classic = build_scene(diagram_of("container.yaml"))
    outline = build_scene(diagram_of("container.yaml"), style="outline")
    assert (classic.width, classic.height) == (outline.width, outline.height)
    assert [
        (box.id, box.x, box.y, box.w, box.h, box.shape) for box in classic.boxes
    ] == [(box.id, box.x, box.y, box.w, box.h, box.shape) for box in outline.boxes]
    assert [
        (frame.id, frame.x, frame.y, frame.w, frame.h, frame.style, frame.label_position)
        for frame in classic.frames
    ] == [
        (frame.id, frame.x, frame.y, frame.w, frame.h, frame.style, frame.label_position)
        for frame in outline.frames
    ]
    assert [
        (line.x1, line.y1, line.x2, line.y2, line.arrow) for line in classic.lines
    ] == [(line.x1, line.y1, line.x2, line.y2, line.arrow) for line in outline.lines]
    assert [(circle.cx, circle.cy, circle.r) for circle in classic.circles] == [
        (circle.cx, circle.cy, circle.r) for circle in outline.circles
    ]
    assert [
        (item.label, item.text_x, item.text_y) for item in classic.legend.items
    ] == [(item.label, item.text_x, item.text_y) for item in outline.legend.items]


def test_outline_relations_are_graphite_and_dashed():
    scene = scene_of(CONTAINER)
    assert scene.lines
    for line in scene.lines:
        assert line.stroke == OUTLINE_RELATION
        assert line.dashed is True
        assert line.arrow == "filled"


def test_outline_chrome_and_queue_markers_take_the_outline_colour():
    scene = scene_of(
        """
type: c4-container
style: outline
elements:
  - {id: web, kind: container, label: Web, technology: React, description: UI,
     shape: web-browser, at: [0, 0]}
  - {id: term, kind: container, label: CLI, technology: Go, description: Runs,
     shape: terminal, at: [1, 0]}
  - {id: bus, kind: queue, label: Bus, technology: Kafka, at: [2, 0]}
  - {id: comp, kind: component, label: Comp, technology: Go, description: Logic, at: [3, 0]}
"""
    )
    boxes = {box.id: box for box in scene.boxes}
    assert all(
        decoration.stroke != "#FFFFFF" and decoration.fill != "#FFFFFF"
        for decoration in boxes["web"].decorations
        if decoration.kind in ("line", "ellipse")
    )
    glyph = next(item for item in boxes["term"].decorations if item.kind == "text")
    assert glyph.fill == OUTLINE_PALETTE["container"]
    assert boxes["bus"].chrome_color == OUTLINE_PALETTE["queue"]
    icon = [item for item in boxes["comp"].decorations if item.kind == "rect"]
    assert len(icon) == 2
    assert all(item.fill == OUTLINE_FILL for item in icon)
    assert all(item.stroke == OUTLINE_PALETTE["component"] for item in icon)

    svg = scene_to_svg(scene)
    assert 'stroke="#FFFFFF"' not in svg, (
        "the white chrome of round 8 would be invisible on a white fill"
    )


def test_an_outline_person_keeps_its_head_and_a_database_its_cap():
    scene = scene_of(CONTAINER)
    head = scene.circles[0]
    assert (head.fill, head.stroke, head.stroke_width) == (
        OUTLINE_FILL,
        OUTLINE_PALETTE["person"],
        OUTLINE_STROKE_WIDTH,
    )
    db = next(box for box in scene.boxes if box.id == "db")
    assert db.shape == "can"
    svg = scene_to_svg(scene)
    assert "<ellipse" in svg, "the database top cap is drawn as an outline"


def test_a_data_flow_keeps_its_trust_boundary_red():
    scene = scene_of(
        """
type: dataflow
style: outline
elements:
  - {id: customer, kind: external, label: Customer, at: [0, 0]}
  - {id: price, kind: process, label: Prices, at: [1, 0]}
  - {id: store, kind: store, label: DB, at: [2, 0]}
boundaries:
  - {id: trust, label: Company network, contains: [price, store]}
relations:
  - {from: customer, to: price, label: Sends an event}
  - {from: price, to: store, label: Stores}
"""
    )
    colours = {box.kind: box.stroke for box in scene.boxes}
    assert colours["external"] == OUTLINE_PALETTE["external"]
    assert colours["process"] == OUTLINE_PALETTE["container"]
    assert colours["store"] == OUTLINE_PALETTE["container"]
    trust = next(frame for frame in scene.frames if frame.id == "trust")
    assert trust.stroke == "#C0392B"
    assert trust.style == "dashed"
    assert trust.stroke_width == OUTLINE_FRAME_WIDTH


def test_sequence_participants_are_outlined_and_only_a_reply_is_dashed():
    scene = scene_of(
        """
type: sequence
style: outline
participants:
  - {id: user, kind: person, label: User}
  - {id: api, kind: container, label: API, technology: Go}
  - {id: bank, kind: system, external: true, label: Bank}
messages:
  - {from: user, to: api, label: Sends}
  - {from: api, to: bank, label: Asks, kind: async}
  - {from: bank, to: api, label: Replies, kind: reply}
"""
    )
    boxes = {box.id: box for box in scene.boxes}
    assert boxes["user"].fill == OUTLINE_FILL
    assert boxes["user"].stroke == OUTLINE_PALETTE["person"]
    assert boxes["bank"].stroke == OUTLINE_PALETTE["external"]
    messages = [line for line in scene.lines if line.label]
    assert [line.dashed for line in messages] == [False, False, True]
    assert all(line.stroke == OUTLINE_RELATION for line in scene.lines)


def test_swimlane_tasks_decisions_and_terminals_are_outlined():
    scene = scene_of(
        """
type: swimlane
style: outline
lanes:
  - {id: customer, label: Customer}
steps:
  - {id: start, lane: customer, kind: start}
  - {id: work, lane: customer, kind: task, label: Works}
  - {id: choice, lane: customer, kind: decision, label: "Done?"}
  - {id: done, lane: customer, kind: end}
flows:
  - {from: start, to: work}
  - {from: work, to: choice}
  - {from: choice, to: done, label: "yes"}
  - {from: choice, to: start, label: "no"}
"""
    )
    boxes = {box.id: box for box in scene.boxes}
    assert boxes["work"].stroke == OUTLINE_PALETTE["task"]
    assert boxes["work"].fill == OUTLINE_FILL
    assert boxes["choice"].shape == "diamond"
    assert boxes["choice"].stroke == OUTLINE_PALETTE["decision"]
    assert boxes["start"].shape == "circle"
    assert boxes["start"].stroke == OUTLINE_PALETTE["start"]
    assert all(line.dashed for line in scene.lines)


# 3. The legend follows the theme


def test_outline_legend_swatches_use_the_themed_shapes():
    scene = scene_of(CONTAINER)
    items = {item.label: item for item in scene.legend.items}
    person = items["Person"]
    assert (person.swatch.fill, person.swatch.stroke) == (
        OUTLINE_FILL,
        OUTLINE_PALETTE["person"],
    )
    assert (person.head.fill, person.head.stroke) == (
        OUTLINE_FILL,
        OUTLINE_PALETTE["person"],
    )
    external = items["External Software System"]
    assert external.swatch.stroke == OUTLINE_PALETTE["external"]
    boundary = items["Boundary"]
    assert boundary.frame.stroke == OUTLINE_FRAME
    assert boundary.frame.style == "dashed"
    relation = items["Relationship"]
    assert relation.line.stroke == OUTLINE_RELATION
    assert relation.line.dashed is True


def test_an_outline_legend_keeps_its_swatch_decorations_inside_the_swatch():
    scene = scene_of(
        """
type: c4-component
style: outline
elements:
  - {id: web, kind: container, label: Web, technology: React, description: UI,
     shape: web-browser, at: [0, 0]}
  - {id: comp, kind: component, label: Comp, technology: Go, description: Logic, at: [1, 0]}
"""
    )
    for item in scene.legend.items:
        if item.swatch is None:
            continue
        swatch = item.swatch
        for decoration in swatch.decorations:
            assert swatch.x - 0.01 <= decoration.x
            assert decoration.x + decoration.w <= swatch.x + swatch.w + 0.01
            assert swatch.y - 0.01 <= decoration.y
            assert decoration.y + decoration.h <= swatch.y + swatch.h + 0.01


# 4. Document default and per-diagram override


def test_the_diagram_style_wins_over_the_document_default():
    source = CONTAINER.replace("style: outline\n", "")
    outline = build_scene(parse_diagram(source), style="outline")
    assert outline.boxes[1].fill == OUTLINE_FILL
    classic = build_scene(parse_diagram(source), style=None)
    assert classic.boxes[1].fill == "#438DD5"

    own_classic = build_scene(
        parse_diagram(source.replace("type: c4-component", "type: c4-component\nstyle: classic")),
        style="outline",
    )
    assert own_classic.boxes[1].fill == "#438DD5"


def test_markdown_to_html_applies_the_document_default_and_the_override():
    source = CONTAINER.replace("style: outline\n", "")
    container = OUTLINE_PALETTE["container"]
    default = markdown_to_html(f"```diagram\n{source}```\n", diagram_style="outline")
    assert f'fill="{OUTLINE_FILL}"' in default
    assert f'stroke="{container}"' in default
    plain = markdown_to_html(f"```diagram\n{source}```\n")
    assert 'fill="#438DD5"' in plain
    forced = markdown_to_html(
        "```diagram\n" + CONTAINER + "```\n", diagram_style="classic"
    )
    assert f'fill="{OUTLINE_FILL}"' in forced


def test_frontmatter_accepts_diagram_style():
    frontmatter = DocumentFrontmatter.model_validate(
        {"title": "A", "diagram_style": "outline"}
    )
    assert frontmatter.diagram_style == "outline"


def test_an_unknown_frontmatter_style_is_rejected_with_the_allowed_values(tmp_path: Path):
    draft = tmp_path / "draft.md"
    draft.write_text(
        "---\ntitle: A\ndoc_type: generic\ndiagram_style: neon\n---\n\nBody\n",
        encoding="utf-8",
    )
    with pytest.raises(DraftError) as error:
        parse_draft_markdown(draft, root=tmp_path)
    assert "diagram_style: Input should be 'classic', 'outline' or 'cloud'" in str(error.value)


@pytest.mark.parametrize(
    "source",
    [
        "type: c4-context\nstyle: neon\nelements:\n  - {id: a, kind: system, label: A, at: [0, 0]}\n",
        "type: deployment\nstyle: neon\nelements:\n  - {id: a, kind: container, label: A, at: [0, 0]}\n",
        "type: sequence\nstyle: neon\nparticipants:\n  - {id: a, kind: person, label: A}\n"
        "  - {id: b, kind: container, label: B}\nmessages:\n  - {from: a, to: b, label: Sends}\n",
        "type: swimlane\nstyle: neon\nlanes:\n  - {id: l, label: L}\n"
        "steps:\n  - {id: s, lane: l, kind: task, label: Works}\n",
        "type: dataflow\nstyle: neon\nelements:\n  - {id: p, kind: process, label: P, at: [0, 0]}\n",
    ],
)
def test_an_unknown_diagram_style_is_a_syntax_problem(source: str):
    problems = check_diagram_source(source)
    syntax = next(problem for problem in problems if problem.rule == "diagram_syntax")
    assert "style" in syntax.message
    assert "'classic', 'outline' or 'cloud'" in syntax.message


def test_draft_diagram_style_reads_only_the_frontmatter():
    assert draft_diagram_style("---\ndiagram_style: outline\n---\n\nBody\n") == "outline"
    assert draft_diagram_style("---\ntitle: A\n---\n\nBody\n") is None
    assert draft_diagram_style("No frontmatter\n") is None
    assert draft_diagram_style("---\ndiagram_style: outline\n---\n") == "outline"


def test_yaml_round_trips_an_explicit_style():
    for source in (
        CONTAINER,
        """
type: deployment
style: outline
elements:
  - {id: a, kind: container, label: A, technology: Go, description: B, at: [0, 0]}
""",
        """
type: sequence
style: outline
participants:
  - {id: a, kind: person, label: A}
  - {id: b, kind: container, label: B}
messages:
  - {from: a, to: b, label: Sends}
""",
        """
type: dataflow
style: outline
elements:
  - {id: p, kind: process, label: P, at: [0, 0]}
""",
    ):
        diagram = parse_diagram(source)
        assert "style: outline" in diagram_to_yaml(diagram)


# 5. Native emitters


def pptx_shapes(scene):
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    draw_scene_on_slide(slide, scene, (0, 0, Pt(600), Pt(400)))
    return {shape.name: shape for shape in slide.shapes}


def test_pptx_outline_shapes_have_white_fill_coloured_line_and_text():
    scene = scene_of(CONTAINER, style=None)
    scale = min(Pt(600) / 12700 / scene.width, Pt(400) / 12700 / scene.height)
    shapes = pptx_shapes(scene)

    api = shapes["Diagram api"]
    assert str(api.fill.fore_color.rgb) == "FFFFFF"
    assert str(api.line.color.rgb) == OUTLINE_PALETTE["container"].lstrip("#")
    assert api.line.width == Pt(OUTLINE_STROKE_WIDTH * scale)
    assert str(api.text_frame.paragraphs[0].runs[0].font.color.rgb) == "1565C0"

    boundary = shapes["Diagram boundary platform"]
    assert str(boundary.line.color.rgb) == OUTLINE_FRAME.lstrip("#")
    assert boundary.line.dash_style is not None
    assert boundary.line.width == Pt(OUTLINE_FRAME_WIDTH * scale)

    legend_swatch = shapes["Diagram legend 1 swatch"]
    assert str(legend_swatch.fill.fore_color.rgb) == "FFFFFF"
    assert str(legend_swatch.line.color.rgb) == OUTLINE_PALETTE["person"].lstrip("#")


def test_docx_outline_shapes_have_white_fill_coloured_line_and_text():
    scene = scene_of(CONTAINER)
    document = docx.Document()
    add_scene_paragraph(document, document.add_paragraph(), scene, 100000)
    names = {
        element.get("name"): element
        for element in document.element.body.xpath(".//*[local-name()='cNvPr']")
    }

    api = names["Element api"].getparent()
    sp_pr = api.xpath("./*[local-name()='spPr']")[0]
    fill = sp_pr.xpath("./*[local-name()='solidFill']/*[local-name()='srgbClr']")[0]
    assert fill.get("val") == "FFFFFF"
    line = sp_pr.xpath("./*[local-name()='ln']")[0]
    assert int(line.get("w")) == round(OUTLINE_STROKE_WIDTH * 12700)
    stroke = line.xpath("./*[local-name()='solidFill']/*[local-name()='srgbClr']")[0]
    assert stroke.get("val") == "1565C0"

    boundary = names["Boundary platform"].getparent()
    frame_line = boundary.xpath(".//*[local-name()='ln']")[0]
    assert int(frame_line.get("w")) == round(OUTLINE_FRAME_WIDTH * 12700)
    assert frame_line.xpath(".//*[local-name()='prstDash']")[0].get("val") == "dash"

    colours = set(
        document.element.body.xpath(
            ".//*[local-name()='rPr']/*[local-name()='color']/@*[local-name()='val']"
        )
    )
    assert "2E7D32" in colours
    assert "1565C0" in colours


# 6. CLI and integration


def test_the_cli_uses_the_draft_default_and_writes_outline_svg(tmp_path: Path):
    draft = tmp_path / "draft.md"
    draft.write_text(
        "---\ntitle: A\ndoc_type: generic\ndiagram_style: outline\n---\n\n"
        "```diagram\n" + CONTAINER.replace("style: outline\n", "") + "```\n",
        encoding="utf-8",
    )
    result = runner.invoke(
        app, ["diagram", str(draft), "-o", str(tmp_path / "out")]
    )
    assert result.exit_code == 0, result.output
    svg = (tmp_path / "out" / "draft-diagram-1.svg").read_text(encoding="utf-8")
    assert f'fill="{OUTLINE_FILL}"' in svg
    container = OUTLINE_PALETTE["container"]
    assert f'stroke="{container}"' in svg


def test_the_cli_rejects_an_unknown_draft_default(tmp_path: Path):
    draft = tmp_path / "draft.md"
    draft.write_text(
        "---\ntitle: A\ndoc_type: generic\ndiagram_style: neon\n---\n\n"
        "```diagram\n" + CONTAINER + "```\n",
        encoding="utf-8",
    )
    result = runner.invoke(app, ["diagram", str(draft)])
    assert result.exit_code == 1
    assert "Input should be 'classic', 'outline' or 'cloud'" in result.output


def test_a_draft_with_an_outline_diagram_builds_pdf_and_docx(tmp_path: Path, monkeypatch):
    root = tmp_path / "project"
    root.mkdir()
    (root / "workspace").mkdir()
    (root / "published").mkdir()
    (root / "resources").mkdir()
    shutil.copytree(TEMPLATES, root / "templates")
    monkeypatch.chdir(root)
    directory = root / "workspace" / "generic" / "sample"
    directory.mkdir(parents=True)
    draft = directory / "draft.md"
    draft.write_text(
        "---\ntitle: Outline note\ndoc_type: generic\ntemplate: modern\n"
        "language: en\ndiagram_style: outline\n---\n\n# Architecture\n\n"
        "```diagram\n" + CONTAINER.replace("style: outline\n", "") + "```\n",
        encoding="utf-8",
    )
    result = runner.invoke(
        app, ["build", str(directory), "--templates", str(root / "templates")]
    )
    assert result.exit_code == 0, result.output
    assert draft.with_suffix(".pdf").is_file()
    assert draft.with_suffix(".docx").is_file()
    import pypdf

    text = "".join(
        page.extract_text() or ""
        for page in pypdf.PdfReader(str(draft.with_suffix(".pdf"))).pages
    )
    assert "API" in text
    assert "Platform" in text


# 7. Review fixes


SEQUENCE_DATABASE = """
type: sequence
participants:
  - {id: shopper, kind: person, label: Online shopper}
  - {id: api, kind: container, label: Payments API}
  - {id: db, kind: database, label: Transactions DB}
messages:
  - {from: shopper, to: api, label: Pays at checkout}
  - {from: api, to: db, label: Store event, technology: JDBC}
"""


@pytest.mark.parametrize(
    "source",
    [
        SEQUENCE_DATABASE,
        """
type: c4-container
elements:
  - {id: db, kind: database, label: Transactions DB,
     technology: Azure SQL, at: [0, 0]}
""",
        """
type: deployment
elements:
  - {id: db, kind: database, label: Transactions DB,
     technology: Azure SQL, at: [0, 0]}
""",
    ],
)
def test_a_can_box_keeps_its_text_below_the_cap(source: str):
    scene = build_scene(parse_diagram(source))
    cans = [box for box in scene.boxes if box.shape == "can"]
    assert cans, "the fixture must draw a cylinder"
    for box in cans:
        cap_bottom = box.y + can_cap_height(box.h)
        block_height = sum(line.size * LINE_HEIGHT for line in box.text)
        centre = box_text_center(box, block_height)
        first = box.text[0]
        baseline = centre - block_height / 2 + first.size
        assert baseline - first.size >= cap_bottom, (
            f"the text of '{box.id}' starts at {baseline - first.size:.1f} pt, "
            f"inside the cap that ends at {cap_bottom:.1f} pt"
        )


def test_a_short_can_participant_measures_its_overflow_below_the_cap():
    problems = check_diagram_source(
        SEQUENCE_DATABASE.replace(
            "label: Transactions DB",
            "label: Transactions database of the payments platform",
        )
    )
    overflow = [
        problem for problem in problems if problem.rule == "diagram_text_overflow"
    ]
    assert overflow
    assert "pt fit in the box" in overflow[0].message


# 8. Phase 7 interactions


BIDIRECTIONAL = """
type: c4-container
style: outline
orientation: landscape
elements:
  - {id: a, kind: container, label: Replica A, technology: Go, description: Serves, at: [0, 0]}
  - {id: b, kind: container, label: Replica B, technology: Go, description: Mirrors, at: [0, 1]}
relations:
  - {from: a, to: b, label: Replicates with, technology: TLS, bidirectional: true}
"""


def test_an_outline_bidirectional_relation_keeps_both_heads_and_its_legend_entry():
    scene = build_scene(parse_diagram(BIDIRECTIONAL))
    relation = scene.lines[0]
    assert relation.bidirectional is True
    assert relation.stroke == OUTLINE_RELATION
    assert relation.dashed is True

    legend = {item.label: item for item in scene.legend.items}
    entry = legend["Bidirectional relationship"]
    assert entry.line is not None
    assert entry.line.bidirectional is True
    assert entry.line.stroke == OUTLINE_RELATION
    assert entry.line.dashed is True

    svg = scene_to_svg(scene)
    # The relation and its legend swatch: two filled heads each, in the outline
    # relation colour.
    assert svg.count('<polygon points=') == 4
    assert f'fill="{OUTLINE_RELATION}"' in svg


def test_a_landscape_figure_keeps_the_outline_theme():
    from docforge.diagrams.page import page_geometry_for_template

    geometry = page_geometry_for_template(TEMPLATES / "generic" / "modern.html")
    wide = "type: c4-container\nelements:\n" + "".join(
        f"  - {{id: c{i}, kind: container, label: Service {i}, at: [0, {i}]}}\n"
        for i in range(5)
    )
    html = markdown_to_html(
        "```diagram\n" + wide + "```\n", geometry, diagram_style="outline"
    )
    assert 'class="diagram landscape"' in html
    assert f'fill="{OUTLINE_FILL}"' in html
    container = OUTLINE_PALETTE["container"]
    assert f'stroke="{container}"' in html


def test_the_text_sized_data_flow_store_keeps_the_outline_theme():
    from docforge.diagrams.layout import CELL_H

    source = """
type: dataflow
style: outline
elements:
  - {id: customer, kind: external, label: Customer, at: [0, 0]}
  - {id: price, kind: process, label: Prices, at: [1, 0]}
  - {id: store, kind: store, label: Payments database, at: [2, 0]}
relations:
  - {from: customer, to: price, label: Sends an event}
  - {from: price, to: store, label: Stores}
"""
    scene = build_scene(parse_diagram(source))
    store = next(box for box in scene.boxes if box.id == "store")
    assert store.shape == "store"
    assert store.h < CELL_H, "phase 7 sizes a store to its text, not to the cell"
    assert (store.fill, store.stroke, store.text_color) == (
        OUTLINE_FILL,
        OUTLINE_PALETTE["container"],
        OUTLINE_PALETTE["container"],
    )
    block = sum(line.size * LINE_HEIGHT for line in store.text)
    centre = box_text_center(store, block)
    assert store.y <= centre - block / 2
    assert centre + block / 2 <= store.y + store.h
    svg = scene_to_svg(scene)
    assert "Payments database" in svg


def test_style_orientation_and_bidirectional_share_the_yaml_dump():
    text = diagram_to_yaml(parse_diagram(BIDIRECTIONAL))
    assert "style: outline" in text
    assert "orientation: landscape" in text
    assert "bidirectional: true" in text
