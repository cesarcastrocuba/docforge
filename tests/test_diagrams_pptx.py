"""Tests for drawing diagrams as native PowerPoint shapes (phase 2)."""

from __future__ import annotations

import math
import shutil
from pathlib import Path

import pypdf
import pytest
from pptx import Presentation
from pptx.oxml.ns import qn
from pptx.util import Pt
from pypdf.generic import ContentStream

from docforge.diagrams import build_scene, parse_diagram
from docforge.diagrams.layout import line_label_center
from docforge.diagrams.pptx import draw_scene_on_slide, fit_scale
from docforge.ingest.extractors import compute_file_sha256
from docforge.renderers.base import parse_draft_markdown
from docforge.renderers.pptx_renderer import PptxRenderer, render_pdf_from_pptx
from docforge.validate.checker import DocumentValidator

from support import builtin_templates

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = builtin_templates()
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "diagrams"
EMU_PER_PT = 12700
FRONTMATTER = (
    "---\n"
    "title: 'Diagram review'\n"
    "doc_type: 'presentation'\n"
    "language: 'en'\n"
    "template: 'modern'\n"
    "---\n\n"
)
SIMPLE_DIAGRAM = (
    "```diagram\n"
    "type: c4-context\n"
    "elements:\n"
    "  - id: a\n"
    "    kind: system\n"
    "    label: Alpha\n"
    "    at: [0, 0]\n"
    "```\n"
)


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


@pytest.fixture
def project(tmp_path: Path, monkeypatch) -> Path:
    """A disposable DocForge project, with no fixtures from workspace/ or resources/."""
    root = tmp_path / "project"
    root.mkdir()
    (root / "workspace").mkdir()
    (root / "published").mkdir()
    (root / "resources").mkdir()
    shutil.copytree(TEMPLATES, root / "templates")
    monkeypatch.chdir(root)
    return root


def place_draft(project: Path, body: str, name: str = "sample") -> Path:
    directory = project / "workspace" / "presentation" / name
    directory.mkdir(parents=True, exist_ok=True)
    draft = directory / "draft.md"
    draft.write_text(FRONTMATTER + body, encoding="utf-8")
    return draft


def diagram_slide_body() -> str:
    return fixture("deck.md").split("---\n", 2)[-1]


def parallel_slide_body() -> str:
    return fixture("deck-parallel.md").split("---\n", 2)[-1]


def diagram_source(name: str) -> str:
    return fixture(name).split("```diagram\n", 1)[1].split("```", 1)[0]


def site_point(shape, index: str) -> tuple[float, float]:
    """The connection site point of a drawn shape, in EMU."""
    if index == "0":
        return shape.left + shape.width / 2, shape.top
    if index == "1":
        return shape.left, shape.top + shape.height / 2
    if index == "2":
        return shape.left + shape.width / 2, shape.top + shape.height
    return shape.left + shape.width, shape.top + shape.height / 2


def connector_sites(connector, slide) -> tuple[object, object, str, str]:
    """The source shape, target shape and site indexes of a glued connector."""
    properties = connector._element.nvCxnSpPr.cNvCxnSpPr
    start = properties.find(qn("a:stCxn"))
    end = properties.find(qn("a:endCxn"))
    by_id = {shape.shape_id: shape for shape in slide.shapes}
    return by_id[int(start.get("id"))], by_id[int(end.get("id"))], start.get("idx"), end.get("idx")


def render(project: Path, draft: Path) -> Path:
    ir = parse_draft_markdown(draft, root=project)
    output = draft.parent / "draft.pptx"
    result = PptxRenderer().render(ir, output, project / "templates")
    assert result.success, result.error_message
    return output


def diagram_shapes(slide) -> dict[str, object]:
    """The diagram's own shapes; the legend key has its own phase 8 tests."""
    return {
        shape.name: shape
        for shape in slide.shapes
        if shape.name.startswith("Diagram ") and "legend" not in shape.name
    }


def rules(project: Path, body: str, name: str) -> dict[str, object]:
    draft = place_draft(project, body, name)
    report = DocumentValidator().validate_package(
        draft, output_dir=draft.parent, generate_previews=False
    )
    return {issue.rule: issue for issue in report.issues}


def pdf_straight_segments(path: Path) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    """Every two-point stroked path on the first page: the connector shafts."""
    reader = pypdf.PdfReader(str(path))
    content = ContentStream(reader.pages[0].get_contents(), reader)
    segments: list[tuple[tuple[float, float], tuple[float, float]]] = []
    current: list[tuple[float, float]] = []
    for operands, operator in content.operations:
        name = operator.decode()
        if name in ("m", "l"):
            current.append((round(float(operands[0]), 2), round(float(operands[1]), 2)))
        elif name == "S":
            if len(current) == 2:
                # Queue markers are short (8 pt) strokes; keep the relation shafts.
                length = math.hypot(
                    current[1][0] - current[0][0], current[1][1] - current[0][1]
                )
                if length >= 20:
                    segments.append((current[0], current[1]))
            current = []
        elif name in ("c", "v", "y", "re", "h"):
            current = []
    return segments


def test_one_diagram_slide_draws_every_element_head_boundary_and_label(project: Path):
    draft = place_draft(project, diagram_slide_body())
    prs = Presentation(str(render(project, draft)))
    slide = prs.slides[1]

    shapes = diagram_shapes(slide)
    assert set(shapes) == {
        "Diagram shopper",
        "Diagram api",
        "Diagram db",
        "Diagram merchant",
        "Diagram shopper head",
        "Diagram boundary platform",
        "Diagram boundary platform label",
        "Diagram relation 1",
        "Diagram relation 2",
        "Diagram relation 3",
        "Diagram relation 1 label",
        "Diagram relation 2 label",
        "Diagram relation 3 label",
    }
    assert "Online shopper" in shapes["Diagram shopper"].text_frame.text
    assert "[Person]" in shapes["Diagram shopper"].text_frame.text
    assert "[Container: Java, Spring Boot]" in shapes["Diagram api"].text_frame.text
    assert "[Database: Azure SQL]" in shapes["Diagram db"].text_frame.text
    assert "[Software System]" in shapes["Diagram merchant"].text_frame.text
    assert shapes["Diagram boundary platform label"].text_frame.text == (
        "Payments platform\n[Software System]"
    )
    assert "Sends order payments to" in shapes["Diagram relation 1 label"].text_frame.text
    assert "HTTPS/JSON" in shapes["Diagram relation 3 label"].text_frame.text

    # The slide keeps its title and speaker notes.
    assert slide.shapes.title.text_frame.text == "The platform at a glance"
    assert "customer to the invoice" in slide.notes_slide.notes_text_frame.text


def test_glued_connectors_name_their_source_and_target_shapes(project: Path):
    draft = place_draft(project, diagram_slide_body())
    prs = Presentation(str(render(project, draft)))
    shapes = diagram_shapes(prs.slides[1])
    expected = {
        "Diagram relation 1": ("Diagram shopper", "Diagram api", "2", "0"),
        "Diagram relation 2": ("Diagram api", "Diagram db", "2", "0"),
        "Diagram relation 3": ("Diagram api", "Diagram merchant", "3", "1"),
    }
    for name, (source, target, start_site, end_site) in expected.items():
        properties = shapes[name]._element.nvCxnSpPr.cNvCxnSpPr
        start = properties.find(qn("a:stCxn"))
        end = properties.find(qn("a:endCxn"))
        assert start is not None and end is not None, name
        assert start.get("id") == str(shapes[source].shape_id)
        assert end.get("id") == str(shapes[target].shape_id)
        assert (start.get("idx"), end.get("idx")) == (start_site, end_site)


def test_glued_connectors_run_from_site_to_site(project: Path):
    draft = place_draft(project, diagram_slide_body())
    prs = Presentation(str(render(project, draft)))
    slide = prs.slides[1]
    shapes = diagram_shapes(slide)
    for name in ("Diagram relation 1", "Diagram relation 2", "Diagram relation 3"):
        connector = shapes[name]
        source, target, start_site, end_site = connector_sites(connector, slide)
        expected_start = site_point(source, start_site)
        expected_end = site_point(target, end_site)
        assert connector.begin_x == pytest.approx(expected_start[0], abs=1), name
        assert connector.begin_y == pytest.approx(expected_start[1], abs=1), name
        assert connector.end_x == pytest.approx(expected_end[0], abs=1), name
        assert connector.end_y == pytest.approx(expected_end[1], abs=1), name


def test_parallel_relations_are_drawn_apart_and_stay_unglued(project: Path):
    draft = place_draft(project, parallel_slide_body())
    prs = Presentation(str(render(project, draft)))
    slide = prs.slides[0]
    shapes = diagram_shapes(slide)
    first = shapes["Diagram relation 1"]
    second = shapes["Diagram relation 2"]
    for connector in (first, second):
        properties = connector._element.nvCxnSpPr.cNvCxnSpPr
        assert properties.find(qn("a:stCxn")) is None
        assert properties.find(qn("a:endCxn")) is None
    assert first.begin_y != second.begin_y
    assert abs(first.begin_y - second.begin_y) > 0

    first_label = shapes["Diagram relation 1 label"]
    second_label = shapes["Diagram relation 2 label"]
    first_center = first_label.top + first_label.height / 2
    second_center = second_label.top + second_label.height / 2
    assert first_center != second_center

    # The other relation is alone with its pair, so it stays glued.
    assert shapes["Diagram relation 3"]._element.nvCxnSpPr.cNvCxnSpPr.find(qn("a:stCxn")) is not None


def test_a_repositioned_relation_label_uses_the_shared_clear_centre(project: Path):
    draft = place_draft(project, parallel_slide_body())
    prs = Presentation(str(render(project, draft)))
    shapes = diagram_shapes(prs.slides[0])
    scene = build_scene(parse_diagram(diagram_source("deck-parallel.md")), caption=False)
    frame = next(frame for frame in scene.frames if frame.id == "platform")
    line = next(
        line for line in scene.lines if (line.source, line.target) == ("api", "bus")
    )
    centre_x, centre_y = line_label_center(line)
    boundary = shapes["Diagram boundary platform"]
    scale = boundary.width / (frame.w * EMU_PER_PT)
    origin_x = boundary.left - frame.x * scale * EMU_PER_PT
    origin_y = boundary.top - frame.y * scale * EMU_PER_PT
    label = shapes["Diagram relation 3 label"]
    assert label.left + label.width / 2 == pytest.approx(
        origin_x + centre_x * scale * EMU_PER_PT, abs=2
    )
    assert label.top + label.height / 2 == pytest.approx(
        origin_y + centre_y * scale * EMU_PER_PT, abs=2
    )


def test_diagram_shapes_do_not_inherit_a_theme_shadow(project: Path):
    draft = place_draft(project, parallel_slide_body())
    prs = Presentation(str(render(project, draft)))
    shapes = diagram_shapes(prs.slides[0])
    for name, shape in shapes.items():
        assert shape._element.find(qn("p:style")) is None, name
        if name.endswith(" label"):
            continue
        effects = shape._element.spPr.find(qn("a:effectLst"))
        assert effects is not None and len(effects) == 0, name


def test_scene_lines_carry_their_source_target_and_parallel_flag():
    scene = build_scene(parse_diagram(diagram_source("deck-parallel.md")))
    assert [(line.source, line.target, line.parallel) for line in scene.lines] == [
        ("api", "merchant", True),
        ("merchant", "api", True),
        ("api", "bus", False),
    ]


def test_connectors_end_with_a_triangle_arrow(project: Path):
    draft = place_draft(project, diagram_slide_body())
    prs = Presentation(str(render(project, draft)))
    connectors = [
        shape
        for shape in prs.slides[1].shapes
        if shape.name.startswith("Diagram relation") and not shape.name.endswith("label")
    ]
    assert len(connectors) == 3
    for connector in connectors:
        tail = connector.line._get_or_add_ln().find(qn("a:tailEnd"))
        assert tail is not None
        assert tail.get("type") == "triangle"


def test_a_wide_scene_is_scaled_down_inside_the_region():
    source = "type: c4-context\nelements:\n" + "".join(
        f"  - id: e{column}\n    kind: system\n    label: Box {column}\n    at: [0, {column}]\n"
        for column in range(5)
    )
    scene = build_scene(parse_diagram(source), caption=False)
    region = (0, 0, Pt(600), Pt(300))
    scale = fit_scale(scene, region)
    assert scale < 1.0

    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    draw_scene_on_slide(slide, scene, region)
    tolerance = EMU_PER_PT
    for shape in slide.shapes:
        assert 0 <= shape.left <= region[2]
        assert 0 <= shape.top <= region[3]
        assert shape.left + shape.width <= region[2] + tolerance
        assert shape.top + shape.height <= region[3] + tolerance

    box = slide.shapes[0]
    run = box.text_frame.paragraphs[0].runs[0]
    assert run.font.size.pt == pytest.approx(11.0 * scale, abs=0.01)


@pytest.mark.parametrize(
    ("body", "rule"),
    [
        (
            "<!-- layout: content -->\n# Two diagrams\n\n"
            + SIMPLE_DIAGRAM
            + "\n"
            + SIMPLE_DIAGRAM,
            "deck_diagram_count",
        ),
        (
            "<!-- layout: content -->\n# Mixed\n\n" + SIMPLE_DIAGRAM + "\n| A | B |\n| - | - |\n| 1 | 2 |\n",
            "deck_diagram_mixed",
        ),
        (
            "<!-- layout: two-column -->\n# Wrong layout\n\n" + SIMPLE_DIAGRAM,
            "deck_diagram_layout",
        ),
        (
            "<!-- layout: content -->\n# Too wide\n\n"
            "```diagram\n"
            "type: c4-context\n"
            "elements:\n"
            + "".join(
                f"  - id: e{column}\n    kind: system\n    label: Box {column}\n    at: [0, {column}]\n"
                for column in range(6)
            )
            + "```\n",
            "deck_diagram_small",
        ),
    ],
)
def test_each_deck_diagram_rule(project: Path, body: str, rule: str):
    issues = rules(project, body, rule)
    assert rule in issues
    assert "Slide 1" in issues[rule].message
    assert "deck_diagram_pending" not in issues


def test_the_small_diagram_warning_is_not_an_error(project: Path):
    body = (
        "<!-- layout: content -->\n# Too wide\n\n"
        "```diagram\n"
        "type: c4-context\n"
        "elements:\n"
        + "".join(
            f"  - id: e{column}\n    kind: system\n    label: Box {column}\n    at: [0, {column}]\n"
            for column in range(6)
        )
        + "```\n"
    )
    warning = rules(project, body, "small")["deck_diagram_small"]
    assert warning.level == "warning"


def test_the_same_deck_builds_to_identical_bytes(project: Path):
    draft = place_draft(project, diagram_slide_body())
    first = render(project, draft)
    second = draft.parent / "second.pptx"
    ir = parse_draft_markdown(draft, root=project)
    assert PptxRenderer().render(ir, second, project / "templates").success
    assert compute_file_sha256(first) == compute_file_sha256(second)


@pytest.mark.skipif(shutil.which("soffice") is None, reason="LibreOffice is required to build the PDF")
def test_pdf_contains_the_diagram_labels(project: Path):
    draft = place_draft(project, diagram_slide_body())
    pdf = draft.parent / "draft.pdf"
    result = render_pdf_from_pptx(parse_draft_markdown(draft, root=project), pdf, project / "templates")
    assert result.success, result.error_message
    text = "".join(page.extract_text() or "" for page in pypdf.PdfReader(str(pdf)).pages)
    for label in (
        "Online shopper",
        "Payments API",
        "Transactions DB",
        "Merchant systems",
        "Payments platform",
        "Sends",
        "HTTPS/JSON",
    ):
        assert label in text


@pytest.mark.skipif(shutil.which("soffice") is None, reason="LibreOffice is required to build the PDF")
def test_pdf_keeps_the_parallel_relations_apart(project: Path):
    draft = place_draft(project, parallel_slide_body())
    pdf = draft.parent / "draft.pdf"
    result = render_pdf_from_pptx(parse_draft_markdown(draft, root=project), pdf, project / "templates")
    assert result.success, result.error_message
    segments = pdf_straight_segments(pdf)
    # Three relations plus the legend's straight relationship swatch.
    assert len(segments) == 3 + 1
    horizontal = [segment for segment in segments if abs(segment[0][1] - segment[1][1]) < 0.5]
    assert len(horizontal) == 2 + 1
    assert horizontal[0][0][1] != horizontal[1][0][1]
