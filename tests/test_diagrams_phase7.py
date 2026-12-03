"""Tests for phase 7: landscape pages, shape-accurate arrows and two-way relations.

The geometry tests measure the real distance between a line endpoint and the
visible outline of the shape it touches, so a circle, a diamond or a cylinder
cannot silently keep a gap. The page tests build a real PDF and a real Word file.
"""

from __future__ import annotations

import math
import shutil
from pathlib import Path
from typing import Sequence, Tuple

import docx
import pytest
import pypdf
from docx.enum.section import WD_ORIENT
from lxml import etree, html as lxml_html
from pptx import Presentation
from pptx.oxml.ns import qn
from pptx.util import Pt
from typer.testing import CliRunner

from docforge.cli import app
from docforge.diagrams import (
    PaperGeometry,
    build_scene,
    check_diagram_source,
    diagram_page_orientation,
    diagram_to_yaml,
    frame_label_box_problems,
    import_mermaid,
    outline_point,
    page_geometry_for_template,
    parse_diagram,
    place_diagram,
    resolve_orientation,
    scene_to_svg,
)
from docforge.diagrams.docx import EMU_PER_PT, add_scene_paragraph
from docforge.diagrams.page import CAPTION_HEADROOM
from docforge.diagrams.layout import (
    BOX_SHAPES,
    CELL_H,
    CELL_W,
    CAN_CAP_RY,
    PERSON_HEAD_DIAMETER,
    BoxOutline,
    Scene,
    SceneBox,
    SceneFrame,
    frame_label_box_overlaps,
    clip_to_outline,
    frame_label_rect,
    segment_between,
)
from docforge.diagrams.pptx import draw_scene_on_slide
from docforge.renderers.base import markdown_to_html

from support import builtin_templates

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = builtin_templates()
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "diagrams"
runner = CliRunner()

WIDE_DIAGRAM = """
type: c4-context
title: Four columns
elements:
  - {id: a, kind: system, label: Alpha, at: [0, 0]}
  - {id: b, kind: system, label: Beta, at: [0, 1]}
  - {id: c, kind: system, label: Gamma, at: [0, 2]}
  - {id: d, kind: system, label: Delta, at: [0, 3]}
relations:
  - {from: a, to: b, label: Calls}
  - {from: b, to: c, label: Calls}
  - {from: c, to: d, label: Calls}
"""

NARROW_DIAGRAM = """
type: c4-context
elements:
  - {id: x, kind: system, label: Xray, at: [0, 0]}
  - {id: y, kind: system, label: Yankee, at: [0, 1]}
relations:
  - {from: x, to: y, label: Uses}
"""

INVALID_DIAGRAM = """
type: c4-context
elements:
  - {id: a, kind: system, label: Alpha, at: [0, 0]}
  - {id: b, kind: system, label: Beta, at: [0, 1]}
relations:
  - from: a
    to: b
    label: Sends a very long label that certainly needs more than three wrapped lines
    technology: HTTPS/JSON with a long technology name
"""

TWO_WAY_DIAGRAM = """
type: c4-container
elements:
  - {id: primary, kind: container, label: Primary, at: [0, 0]}
  - {id: replica, kind: database, label: Replica, at: [0, 1]}
relations:
  - {from: primary, to: replica, label: Replicates to, bidirectional: true}
"""


@pytest.fixture
def project(tmp_path: Path, monkeypatch) -> Path:
    """A disposable DocForge project, with no fixture from workspace/ or resources/."""
    root = tmp_path / "project"
    (root / "workspace").mkdir(parents=True)
    (root / "published").mkdir()
    (root / "resources").mkdir()
    shutil.copytree(TEMPLATES, root / "templates")
    monkeypatch.chdir(root)
    return root


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def scene_of(source: str, caption: bool = False) -> Scene:
    return build_scene(parse_diagram(source), caption=caption)


def draft_with(project: Path, name: str, diagrams: Sequence[str], title: str = "Sample") -> Path:
    directory = project / "workspace" / "generic" / name
    directory.mkdir(parents=True)
    draft = directory / "draft.md"
    body = "\n\n".join(f"```diagram{diagram}```" for diagram in diagrams)
    draft.write_text(
        f"---\ntitle: {title}\ndoc_type: generic\nlanguage: en\n---\n\n"
        f"Before the diagrams.\n\n{body}\n\nAfter the diagrams.\n",
        encoding="utf-8",
    )
    return draft


def build(project: Path, draft: Path, *formats: str) -> None:
    result = runner.invoke(
        app,
        ["build", str(draft.parent), "--templates", str(project / "templates"), "-f", ",".join(formats)],
    )
    assert result.exit_code == 0, result.output


# Outline distance, for the geometry assertions


def _rect_distance(point: Tuple[float, float], box: Tuple[float, float, float, float]) -> float:
    x, y, w, h = box
    inside_x = min(max(point[0], x), x + w)
    inside_y = min(max(point[1], y), y + h)
    if inside_x != point[0]:
        return abs(inside_x - point[0])
    if inside_y != point[1]:
        return abs(inside_y - point[1])
    return min(point[0] - x, x + w - point[0], point[1] - y, y + h - point[1])


def _ellipse_distance(
    point: Tuple[float, float], centre: Tuple[float, float], rx: float, ry: float
) -> float:
    """First-order distance to the ellipse: |f| / |gradient of f|."""
    x, y = (point[0] - centre[0]) / rx, (point[1] - centre[1]) / ry
    value = abs(x * x + y * y - 1)
    gradient = 2 * math.hypot(x / rx, y / ry)
    return value / gradient if gradient else 0.0


def _segment_distance(
    point: Tuple[float, float], start: Tuple[float, float], end: Tuple[float, float]
) -> float:
    ex, ey = end[0] - start[0], end[1] - start[1]
    length_squared = ex * ex + ey * ey
    if length_squared == 0:
        return math.hypot(point[0] - start[0], point[1] - start[1])
    ratio = max(
        0.0,
        min(1.0, ((point[0] - start[0]) * ex + (point[1] - start[1]) * ey) / length_squared),
    )
    nearest = (start[0] + ex * ratio, start[1] + ey * ratio)
    return math.hypot(point[0] - nearest[0], point[1] - nearest[1])


def _polygon_distance(point: Tuple[float, float], points: Sequence[Tuple[float, float]]) -> float:
    return min(
        _segment_distance(point, points[index], points[(index + 1) % len(points)])
        for index in range(len(points))
    )


def _bucket_distance(point: Tuple[float, float], box: Tuple[float, float, float, float]) -> float:
    """The trapezoid body plus the two rims, as the bucket shape draws them."""
    x, y, w, h = box
    radius = min(10.0, h * 0.2)
    inset = min(10.0, w * 0.12)
    body = (
        (x, y + radius),
        (x + w, y + radius),
        (x + w - inset, y + h - radius),
        (x + inset, y + h - radius),
    )
    return min(
        _polygon_distance(point, body),
        _ellipse_distance(point, (x + w / 2, y + radius), w / 2, radius),
        _ellipse_distance(point, (x + w / 2, y + h - radius), w / 2 - inset, radius),
    )


def outline_distance(
    box: Tuple[float, float, float, float], shape: str, point: Tuple[float, float], head: bool = False
) -> float:
    """Distance from a point to the visible outline of a drawn box, in points."""
    if shape == "bucket":
        return _bucket_distance(point, box)
    x, y, w, h = box
    if shape in ("ellipse", "circle"):
        rx, ry = (w / 2, h / 2) if shape == "ellipse" else (min(w, h) / 2, min(w, h) / 2)
        return _ellipse_distance(point, (x + w / 2, y + h / 2), rx, ry)
    if shape == "diamond":
        cx, cy = x + w / 2, y + h / 2
        value = abs((point[0] - cx) / (w / 2)) + abs((point[1] - cy) / (h / 2))
        gradient = math.hypot(1 / (w / 2), 1 / (h / 2))
        return abs(value - 1) / gradient
    distance = _rect_distance(point, box)
    if shape == "can":
        distance = min(
            distance,
            _ellipse_distance(point, (x + w / 2, y + CAN_CAP_RY), w / 2, CAN_CAP_RY),
            _ellipse_distance(point, (x + w / 2, y + h - CAN_CAP_RY), w / 2, CAN_CAP_RY),
        )
    if head:
        radius = PERSON_HEAD_DIAMETER / 2
        distance = min(
            distance, _ellipse_distance(point, (x + w / 2, y - radius), radius, radius)
        )
    return distance


# 1. Page orientation


def test_a_narrow_diagram_stays_on_a_portrait_page():
    scene = scene_of(fixture("container.yaml"))
    assert diagram_page_orientation(scene, 493.2, 739.8) == "portrait"


def test_a_wide_diagram_asks_for_a_landscape_page():
    scene = scene_of(WIDE_DIAGRAM)
    assert scene.width > 493.2
    assert diagram_page_orientation(scene, 493.2, 739.8) == "landscape"


def test_three_columns_stay_portrait_and_five_go_landscape():
    three = scene_of(
        """
type: c4-container
elements:
  - {id: a, kind: container, label: Alpha, description: First service, at: [0, 0]}
  - {id: b, kind: container, label: Beta, description: Second service, at: [0, 1]}
  - {id: c, kind: container, label: Gamma, description: Third service, at: [0, 2]}
relations:
  - {from: a, to: b, label: Calls}
  - {from: b, to: c, label: Calls}
"""
    )
    five = scene_of(
        "type: c4-container\nelements:\n"
        + "".join(
            f"  - {{id: c{index}, kind: container, label: Service {index}, at: [0, {index}]}}\n"
            for index in range(5)
        )
    )
    geometry = page_geometry_for_template(TEMPLATES / "generic" / "modern.html")
    assert three.width <= 660.0
    assert resolve_orientation("auto", three, geometry) == "portrait"
    assert five.width > 660.0
    assert resolve_orientation("auto", five, geometry) == "landscape"


def test_landscape_is_only_chosen_when_it_prints_larger():
    scene = scene_of(WIDE_DIAGRAM)
    assert diagram_page_orientation(scene, 500.0, 500.0) == "portrait"


def test_a_forced_orientation_wins_over_the_decision():
    geometry = PaperGeometry(595.276, 841.89, 18, 18, 18, 18)
    assert resolve_orientation("portrait", scene_of(WIDE_DIAGRAM), geometry) == "portrait"
    assert resolve_orientation("landscape", scene_of(NARROW_DIAGRAM), geometry) == "landscape"
    assert resolve_orientation("auto", scene_of(WIDE_DIAGRAM), geometry) == "landscape"


@pytest.mark.parametrize(
    "source",
    [
        fixture("container.yaml"),
        fixture("phase4/deployment.yaml"),
        fixture("phase4/sequence.yaml"),
        fixture("swimlane.yaml"),
        fixture("dataflow.yaml"),
    ],
)
def test_every_diagram_type_accepts_the_orientation_field(source: str):
    without = parse_diagram(source)
    assert without.orientation == "auto"
    assert "orientation" not in diagram_to_yaml(without)
    with_field = parse_diagram(source.replace("type:", "orientation: landscape\ntype:", 1))
    assert with_field.orientation == "landscape"
    assert "orientation: landscape" in diagram_to_yaml(with_field)


def test_a_forced_portrait_page_is_told_that_landscape_would_help(project: Path):
    from docforge.validate.checker import DocumentValidator

    draft = draft_with(project, "forced", [WIDE_DIAGRAM.replace(
        "type: c4-context", "type: c4-context\norientation: portrait")])
    report = DocumentValidator().validate_package(
        draft, output_dir=draft.parent, generate_previews=False
    )
    warning = next(issue for issue in report.issues if issue.rule == "diagram_too_wide")
    assert "portrait page" in warning.message
    assert "Set orientation: landscape" in warning.message


def test_a_presentation_ignores_the_orientation_field(project: Path):
    forced = WIDE_DIAGRAM.replace("type: c4-context", "orientation: landscape\ntype: c4-context")
    deck = project / "workspace" / "presentation" / "forced"
    deck.mkdir(parents=True)
    draft = deck / "draft.md"
    draft.write_text(
        "---\ntitle: Deck\ndoc_type: presentation\nlanguage: en\n---\n\n"
        "<!-- layout: content -->\n# One slide\n\n```diagram" + forced + "```\n",
        encoding="utf-8",
    )
    build(project, draft, "pptx")
    presentation = Presentation(str(draft.with_suffix(".pptx")))
    assert len(presentation.slides) == 1
    assert round(presentation.slide_width / 12700) == 960
    # The page hint only moves the figure in a document: the slide is the same.
    assert scene_to_svg(scene_of(forced)) == scene_to_svg(scene_of(WIDE_DIAGRAM))


def test_the_validator_uses_the_same_decision(project: Path):
    from docforge.validate.checker import DocumentValidator

    wide = draft_with(project, "wide", [WIDE_DIAGRAM])
    report = DocumentValidator().validate_package(
        wide, output_dir=wide.parent, generate_previews=False
    )
    # The landscape page prints it large enough, so there is nothing to warn about.
    assert "diagram_too_wide" not in {issue.rule for issue in report.issues}


# 2. PDF landscape pages


def test_the_figure_class_follows_the_orientation():
    geometry = page_geometry_for_template(TEMPLATES / "generic" / "modern.html")
    wide_html = markdown_to_html("```diagram" + WIDE_DIAGRAM + "```\n", geometry)
    narrow_html = markdown_to_html("```diagram" + NARROW_DIAGRAM + "```\n", geometry)
    assert 'class="diagram landscape"' in wide_html
    assert 'class="diagram"' in narrow_html
    assert "landscape" not in narrow_html


def test_every_template_declares_the_landscape_page():
    for template in sorted(TEMPLATES.rglob("*.html")):
        css = template.read_text(encoding="utf-8")
        assert "@page diagram-landscape" in css, template
        # The size comes from the renderer, which reads this template's own paper.
        assert "size: {{ landscape_page_size }};" in css, template
        assert "page: diagram-landscape" in css, template
        assert ".landscape-block" in css, template


def test_the_landscape_paper_is_the_template_paper_turned(project: Path):
    template = project / "templates" / "generic" / "modern.html"
    template.write_text(
        template.read_text(encoding="utf-8").replace("size: A4;", "size: Letter;"),
        encoding="utf-8",
    )
    draft = draft_with(project, "letter", [WIDE_DIAGRAM])
    build(project, draft, "pdf")
    reader = pypdf.PdfReader(str(draft.with_suffix(".pdf")))
    sizes = [
        (round(float(page.mediabox.width), 1), round(float(page.mediabox.height), 1))
        for page in reader.pages
    ]
    assert sizes == [(612.0, 792.0), (792.0, 612.0), (612.0, 792.0)]


def test_a_wide_diagram_prints_on_its_own_landscape_page(project: Path):
    draft = draft_with(project, "wide", [WIDE_DIAGRAM, NARROW_DIAGRAM])
    build(project, draft, "pdf")
    reader = pypdf.PdfReader(str(draft.with_suffix(".pdf")))
    sizes = [(round(float(page.mediabox.width)), round(float(page.mediabox.height))) for page in reader.pages]
    assert sizes == [(595, 842), (842, 595), (595, 842)]
    text = [page.extract_text() or "" for page in reader.pages]
    assert "Delta" in text[1]
    assert "Yankee" in text[2]


def test_a_narrow_diagram_keeps_every_page_portrait(project: Path):
    draft = draft_with(project, "narrow", [NARROW_DIAGRAM])
    build(project, draft, "pdf")
    reader = pypdf.PdfReader(str(draft.with_suffix(".pdf")))
    assert all(round(float(page.mediabox.width)) == 595 for page in reader.pages)


def test_a_two_column_proposal_still_gets_its_landscape_page(project: Path):
    directory = project / "workspace" / "proposal" / "columned"
    directory.mkdir(parents=True)
    draft = directory / "draft.md"
    draft.write_text(
        "---\ntitle: Columned proposal\ndoc_type: proposal\ntemplate: two-column\n"
        "language: en\nclient: Acme\nreference: R-1\ndate: 2026-07-01\n"
        "valid_until: 2026-08-01\n---\n\n# Architecture\n\n"
        "```diagram" + WIDE_DIAGRAM + "```\n\n# Cost\n\nText after the diagram.\n",
        encoding="utf-8",
    )
    build(project, draft, "pdf")
    reader = pypdf.PdfReader(str(draft.with_suffix(".pdf")))
    widths = [round(float(page.mediabox.width)) for page in reader.pages]
    assert 842 in widths
    page = next(page for page in reader.pages if round(float(page.mediabox.width)) == 842)
    assert "Delta" in (page.extract_text() or "")


def test_a_heading_before_a_wide_diagram_moves_to_its_page():
    geometry = page_geometry_for_template(TEMPLATES / "proposal" / "modern.html")
    markdown = (
        "# Introduction\n\nBody text.\n\n## Wide\n\n"
        "The diagram below shows the four systems.\n\n```diagram" + WIDE_DIAGRAM + "```\n"
    )
    rendered = markdown_to_html(markdown, geometry)
    tree = lxml_html.fragment_fromstring(rendered, create_parent="div")
    block = tree.xpath(".//*[contains(concat(' ', @class, ' '), ' landscape-block ')]")
    assert len(block) == 1
    texts = [" ".join(element.itertext()).strip() for element in block[0]]
    assert texts[0] == "Wide"
    assert texts[1] == "The diagram below shows the four systems."
    figure = block[0].xpath("./figure")[0]
    assert figure.get("class") == "diagram landscape"
    # The heading and the figure share one block, and the block is the page.
    assert block[0].xpath("./h2")
    assert block[0].getparent() is tree


def test_a_word_of_section_body_stays_with_its_heading():
    geometry = page_geometry_for_template(TEMPLATES / "generic" / "modern.html")
    markdown = "## Profile\n\nArchitect.\n\n```diagram" + WIDE_DIAGRAM + "```\n"
    rendered = markdown_to_html(markdown, geometry)
    tree = lxml_html.fragment_fromstring(rendered, create_parent="div")
    block = tree.xpath(".//*[contains(concat(' ', @class, ' '), ' landscape-block ')]")[0]
    # The figure travels alone; the heading keeps the one word that belongs to it.
    assert [child.tag for child in block] == ["figure"]
    assert tree.xpath("./h2") and tree.xpath("./p")


def test_a_portrait_diagram_keeps_its_heading_in_the_flow():
    geometry = page_geometry_for_template(TEMPLATES / "generic" / "modern.html")
    rendered = markdown_to_html("## Narrow\n\n```diagram" + NARROW_DIAGRAM + "```\n", geometry)
    assert "landscape-block" not in rendered


def test_the_heading_and_figure_share_the_landscape_page(project: Path):
    draft = draft_with(project, "heading", [WIDE_DIAGRAM], title="Heading page")
    draft.write_text(
        draft.read_text(encoding="utf-8").replace(
            "Before the diagrams.", "## A heading that introduces it"
        ),
        encoding="utf-8",
    )
    build(project, draft, "pdf", "docx")
    reader = pypdf.PdfReader(str(draft.with_suffix(".pdf")))
    landscape = next(
        page for page in reader.pages if round(float(page.mediabox.width)) == 842
    )
    text = landscape.extract_text() or ""
    assert "A heading that introduces it" in text
    assert "Delta" in text

    document = docx.Document(str(draft.with_suffix(".docx")))
    assert len(document.sections) == 3
    body = list(document.element.body)
    heading_index = next(
        index
        for index, element in enumerate(body)
        if "A HEADING THAT INTRODUCES IT" in "".join(element.itertext()).upper()
    )
    drawing_index = next(
        index
        for index, element in enumerate(body)
        if element.xpath(".//w:drawing")
    )
    # The section break is before the heading, so the heading is on the
    # landscape page with the drawing.
    break_index = next(
        index
        for index, element in enumerate(body)
        if element.xpath("./w:pPr/w:sectPr")
    )
    assert heading_index > break_index
    assert drawing_index > heading_index


# 3. Word landscape sections


def test_a_wide_diagram_gets_a_landscape_word_section(project: Path):
    draft = draft_with(project, "wide-docx", [WIDE_DIAGRAM, NARROW_DIAGRAM])
    build(project, draft, "docx")
    document = docx.Document(str(draft.with_suffix(".docx")))
    assert len(document.sections) == 3

    portrait, landscape, restored = document.sections
    assert portrait.orientation == WD_ORIENT.PORTRAIT
    assert landscape.orientation == WD_ORIENT.LANDSCAPE
    assert landscape.page_width == portrait.page_height
    assert landscape.page_height == portrait.page_width
    assert landscape.left_margin == portrait.left_margin
    assert landscape.right_margin == portrait.right_margin
    assert restored.orientation == WD_ORIENT.PORTRAIT
    assert restored.page_width == portrait.page_width
    assert restored.page_height == portrait.page_height

    scene = scene_of(WIDE_DIAGRAM)
    landscape_width = (landscape.page_width - landscape.left_margin - landscape.right_margin) / EMU_PER_PT
    extent = document.element.body.xpath(".//wp:extent")[0]
    assert int(extent.get("cx")) / EMU_PER_PT <= landscape_width
    assert scene.width > (portrait.page_width - portrait.left_margin - portrait.right_margin) / EMU_PER_PT


def test_a_landscape_figure_is_fitted_to_the_landscape_text_height(project: Path):
    # A tall four-column diagram: wide enough for landscape, taller than the
    # landscape page once scaled to its width.
    tall = """
type: c4-context
elements:
  - {id: a, kind: system, label: Alpha, at: [0, 0]}
  - {id: b, kind: system, label: Beta, at: [0, 1]}
  - {id: c, kind: system, label: Gamma, at: [0, 2]}
  - {id: d, kind: system, label: Delta, at: [0, 3]}
  - {id: e, kind: system, label: Epsilon, at: [1, 0]}
  - {id: f, kind: system, label: Zeta, at: [2, 0]}
  - {id: g, kind: system, label: Eta, at: [3, 0]}
relations:
  - {from: a, to: b, label: Calls}
  - {from: b, to: c, label: Calls}
  - {from: c, to: d, label: Calls}
  - {from: a, to: e, label: Drives}
  - {from: e, to: f, label: Drives}
  - {from: f, to: g, label: Drives}
"""
    geometry = page_geometry_for_template(project / "templates" / "generic" / "modern.html")
    scene = scene_of(tall)
    assert resolve_orientation("auto", scene, geometry) == "landscape"
    assert scene.height > geometry.landscape_text_height - CAPTION_HEADROOM

    # The template caps the drawing at the landscape text height, minus the
    # caption's room; the DOCX fits the same drawing to the same height.
    template = (project / "templates" / "generic" / "modern.html").read_text(encoding="utf-8")
    assert ".landscape-block figure.diagram svg { max-height: {{ landscape_figure_height }}; }" in template

    draft = draft_with(project, "tall", [tall])
    build(project, draft, "pdf", "docx")
    reader = pypdf.PdfReader(str(draft.with_suffix(".pdf")))
    assert any(round(float(page.mediabox.width)) == 842 for page in reader.pages)

    document = docx.Document(str(draft.with_suffix(".docx")))
    landscape = next(
        section for section in document.sections if section.orientation == WD_ORIENT.LANDSCAPE
    )
    extent = document.element.body.xpath(".//wp:extent")[0]
    drawn_height = int(extent.get("cy")) / EMU_PER_PT
    available = (
        landscape.page_height - landscape.top_margin - landscape.bottom_margin
    ) / EMU_PER_PT
    assert drawn_height <= available - CAPTION_HEADROOM + 0.5


def test_a_narrow_diagram_adds_no_word_section(project: Path):
    draft = draft_with(project, "narrow-docx", [NARROW_DIAGRAM])
    build(project, draft, "docx")
    document = docx.Document(str(draft.with_suffix(".docx")))
    assert len(document.sections) == 1


def test_the_landscape_section_keeps_the_running_footer(project: Path):
    directory = project / "workspace" / "proposal" / "footed"
    directory.mkdir(parents=True)
    draft = directory / "draft.md"
    draft.write_text(
        "---\ntitle: Footed proposal\ndoc_type: proposal\nlanguage: en\n"
        "client: Acme\nreference: R-2\ndate: 2026-07-01\nvalid_until: 2026-08-01\n---\n\n"
        "# Architecture\n\n```diagram" + WIDE_DIAGRAM + "```\n\n# Cost\n\nText.\n",
        encoding="utf-8",
    )
    build(project, draft, "docx")
    document = docx.Document(str(draft.with_suffix(".docx")))
    landscape = next(
        section for section in document.sections if section.orientation == WD_ORIENT.LANDSCAPE
    )
    first = document.sections[0]
    # The same footer part as the first section: the page numbers continue.
    assert landscape.footer.part is first.footer.part
    assert [p.text for p in landscape.footer.paragraphs] == [
        p.text for p in first.footer.paragraphs
    ]
    after = document.sections[-1]
    assert after.orientation == WD_ORIENT.PORTRAIT
    assert after.footer.part is first.footer.part


# 3b. A draft the renderers refuse


def test_build_prints_one_line_and_exits_one_for_a_broken_diagram(project: Path):
    draft = draft_with(project, "broken-build", [INVALID_DIAGRAM])
    result = runner.invoke(
        app,
        ["build", str(draft.parent), "--templates", str(project / "templates")],
    )
    assert result.exit_code == 1
    assert "Diagram 1" in result.output
    assert "needs 7 lines" in result.output or "lines, but at most" in result.output
    assert "Traceback" not in result.output


def test_validate_reports_a_broken_diagram_without_a_traceback(project: Path):
    from docforge.validate.checker import DocumentValidator

    directory = project / "workspace" / "curriculum" / "broken"
    directory.mkdir(parents=True)
    draft = directory / "draft.md"
    head = (
        "---\ntitle: Jane Doe\ndoc_type: curriculum\nlanguage: en\ncontact:\n"
        '  email: jane@example.com\n  phone: "+34 600 000 000"\n---\n\n'
        "## Profile\n\nArchitect.\n\n"
    )
    draft.write_text(head + "```diagram" + NARROW_DIAGRAM + "```\n", encoding="utf-8")
    build(project, draft, "docx", "pdf")
    draft.write_text(head + "```diagram" + INVALID_DIAGRAM + "```\n", encoding="utf-8")

    # The ATS pass re-renders the draft as HTML; it must report, not raise.
    report = DocumentValidator().validate_package(
        draft, output_dir=draft.parent, generate_previews=False
    )
    assert not report.is_valid
    assert any(issue.rule == "diagram_text_overflow" for issue in report.issues)

    result = runner.invoke(app, ["validate", str(draft.parent)])
    assert result.exit_code == 1
    assert "Traceback" not in result.output
    assert "DraftError" not in result.output


def test_ats_check_reports_a_broken_diagram_without_a_traceback(project: Path):
    directory = project / "workspace" / "curriculum" / "broken-ats"
    directory.mkdir(parents=True)
    draft = directory / "draft.md"
    draft.write_text(
        "---\ntitle: Jane Doe\ndoc_type: curriculum\nlanguage: en\ncontact:\n"
        '  email: jane@example.com\n  phone: "+34 600 000 000"\n---\n\n'
        "## Profile\n\nArchitect.\n\n```diagram" + INVALID_DIAGRAM + "```\n",
        encoding="utf-8",
    )
    result = runner.invoke(app, ["ats-check", str(directory)])
    assert result.exit_code == 1
    assert "Traceback" not in result.output
    assert "Diagram 1" in result.output


# 4. Arrows end on the visible outline


@pytest.mark.parametrize("shape", sorted(BOX_SHAPES))
def test_a_line_between_any_two_shapes_ends_on_their_outlines(shape: str):
    source = (0.0, 0.0, 160.0, 100.0)
    target = (300.0, 40.0, 160.0, 100.0)
    for first, second in ((shape, "rect"), ("rect", shape)):
        x1, y1, x2, y2 = segment_between(
            source, target, BoxOutline(shape=first), BoxOutline(shape=second)
        )
        assert outline_distance(source, first, (x1, y1)) <= 1.0
        assert outline_distance(target, second, (x2, y2)) <= 1.0


def test_the_person_head_is_part_of_the_outline():
    body = (0.0, PERSON_HEAD_DIAMETER, CELL_W, CELL_H - PERSON_HEAD_DIAMETER)
    # A line leaving the body upwards must reach the top of the head, not stop
    # under it, and a line arriving from above must touch the head too.
    top = outline_point(body, CELL_W / 2, -100.0, "round", head=True)
    assert top[1] == pytest.approx(0.0, abs=1e-6)
    arriving = clip_to_outline(body, CELL_W / 2, -100.0, CELL_W / 2, 100.0, "round", head=True)
    assert arriving[1] == pytest.approx(0.0, abs=1e-6)
    side = outline_point(body, 1000.0, body[1] + body[3] / 2, "round", head=True)
    assert side == (CELL_W, body[1] + body[3] / 2)


def test_a_cylinder_keeps_the_phase_one_cap_endpoint():
    box = (0.0, 0.0, 160.0, 100.0)
    # Straight up into the top cap: the topmost point is the same as before.
    top = outline_point(box, 80.0, -100.0, "can")
    assert top[1] == pytest.approx(0.0, abs=1e-6)
    # A side hit below the cap is the rectangle edge.
    assert outline_point(box, 1000.0, 50.0, "can") == (160.0, 50.0)
    # A horizontal line in the cap band stops on the ellipse, inside the box.
    x, y = clip_to_outline(box, 1000.0, 6.0, 80.0, 6.0, "can")
    assert 0 < x < 160
    assert y == pytest.approx(6.0)
    assert x == pytest.approx(80 + 80 * math.sqrt(1 - (6 - CAN_CAP_RY) ** 2 / CAN_CAP_RY ** 2))


def test_rectangles_keep_their_phase_one_segment():
    source = (20.0, 20.0, 160.0, 100.0)
    target = (250.0, 20.0, 160.0, 100.0)
    assert segment_between(source, target) == (180.0, 70.0, 250.0, 70.0)


def test_parallel_relations_still_end_on_the_outline():
    source = """
type: c4-container
elements:
  - {id: api, kind: container, label: API, at: [0, 0]}
  - {id: user, kind: person, label: User, at: [1, 0]}
relations:
  - {from: api, to: user, label: Reaches}
  - {from: user, to: api, label: Answers}
"""
    scene = scene_of(source)
    assert len(scene.lines) == 2
    assert scene.lines[0].x1 != scene.lines[1].x1, "the pair is offset apart"
    user = next(box for box in scene.boxes if box.id == "user")
    rect = (user.x, user.y, user.w, user.h)
    for line in scene.lines:
        touching = [
            (line.x1, line.y1) if line.source == "user" else None,
            (line.x2, line.y2) if line.target == "user" else None,
        ]
        for point in filter(None, touching):
            assert outline_distance(rect, "round", point, head=True) <= 1.0


def test_the_dataflow_arrows_touch_the_shapes_they_join():
    scene = scene_of(fixture("dataflow.yaml"))
    boxes = {box.id: box for box in scene.boxes}
    assert scene.lines
    for line in scene.lines:
        source = boxes[line.source]
        target = boxes[line.target]
        assert outline_distance(
            (source.x, source.y, source.w, source.h), source.shape, (line.x1, line.y1)
        ) <= 1.0
        assert outline_distance(
            (target.x, target.y, target.w, target.h), target.shape, (line.x2, line.y2)
        ) <= 1.0


# 5. Store size and frame labels


def test_the_dataflow_store_is_sized_to_its_text():
    scene = scene_of(fixture("dataflow.yaml"))
    store = next(box for box in scene.boxes if box.id == "d1")
    assert store.shape == "store"
    assert store.h < CELL_H
    # Cell-centred: the same middle as a full cell, without filling it.
    cell_top = store.y - (CELL_H - store.h) / 2
    assert abs(store.y + store.h / 2 - (cell_top + CELL_H / 2)) < 0.01


def test_the_store_no_longer_runs_into_the_trust_boundary_label():
    scene = scene_of(fixture("dataflow.yaml"))
    frame = scene.frames[0]
    label = frame_label_rect(frame)
    store = next(box for box in scene.boxes if box.id == "d1")
    assert label is not None
    assert label[1] > store.y + store.h, "the label starts below the store"
    assert frame_label_box_overlaps(scene.frames, scene.boxes) == []


def test_every_fixture_reserves_room_for_its_frame_labels():
    for name in (
        "container.yaml",
        "phase4/deployment.yaml",
        "phase4/component.yaml",
        "swimlane.yaml",
        "swimlane-tb.yaml",
        "dataflow.yaml",
    ):
        scene = scene_of(fixture(name))
        assert frame_label_box_overlaps(scene.frames, scene.boxes) == [], name


def test_a_frame_label_over_a_box_is_reported():
    frame = SceneFrame(
        id="trust", label="Company network", x=20, y=20, w=300, h=200, style="dashed"
    )
    box = SceneBox(
        id="store",
        kind="store",
        x=30,
        y=150,
        w=160,
        h=60,
        fill="none",
        stroke="#444444",
        shape="store",
    )
    overlaps = frame_label_box_overlaps([frame], [box])
    assert [(one.id, other.id) for one, other in overlaps] == [("trust", "store")]
    problems = frame_label_box_problems(Scene(width=340, height=240, frames=[frame], boxes=[box]))
    assert problems and problems[0].rule == "diagram_label_overlap"
    assert "Company network" not in problems[0].message
    assert "store" in problems[0].message


def test_the_deliberate_label_padding_is_not_an_overlap():
    frame = SceneFrame(
        id="trust", label="Company network", x=20, y=20, w=300, h=200, style="dashed"
    )
    # A box ending a quarter point above the label rectangle is the padding the
    # emitters always draw, not a defect.
    label = frame_label_rect(frame)
    box = SceneBox(
        id="edge",
        kind="store",
        x=30,
        y=label[1] - 40,
        w=160,
        h=40 - 0.25,
        fill="none",
        stroke="#444444",
        shape="store",
    )
    assert frame_label_box_overlaps([frame], [box]) == []


# 6. Two-way relations


def test_a_bidirectional_relation_round_trips_through_yaml():
    diagram = parse_diagram(TWO_WAY_DIAGRAM)
    relation = diagram.relations[0]
    assert relation.bidirectional is True
    text = diagram_to_yaml(diagram)
    assert "bidirectional: true" in text
    assert parse_diagram(text).relations[0].bidirectional is True
    plain = parse_diagram(NARROW_DIAGRAM)
    assert "bidirectional" not in diagram_to_yaml(plain)


@pytest.mark.parametrize(
    ("source", "hint"),
    [
        (
            "type: dataflow\nelements:\n"
            "  - {id: a, kind: process, label: A, at: [0, 0]}\n"
            "  - {id: b, kind: process, label: B, at: [0, 1]}\n"
            "relations:\n  - {from: a, to: b, label: rows, bidirectional: true}\n",
            "second flow",
        ),
        (
            "type: swimlane\nlanes:\n  - {id: l1, label: One}\n  - {id: l2, label: Two}\n"
            "steps:\n  - {id: a, lane: l1, kind: task, label: A}\n"
            "  - {id: b, lane: l2, kind: task, label: B}\n"
            "flows:\n  - {from: a, to: b, label: hands off, bidirectional: true}\n",
            "second flow",
        ),
        (
            "type: sequence\nparticipants:\n"
            "  - {id: a, kind: system, label: A}\n  - {id: b, kind: system, label: B}\n"
            "messages:\n  - {from: a, to: b, label: ping, bidirectional: true}\n",
            "reply",
        ),
    ],
)
def test_bidirectional_is_a_syntax_error_where_it_has_no_meaning(source: str, hint: str):
    problems = check_diagram_source(source)
    assert [problem.rule for problem in problems] == ["diagram_syntax"]
    assert hint in problems[0].message


def test_a_two_way_relation_plus_the_opposite_one_is_a_syntax_error():
    source = (
        TWO_WAY_DIAGRAM
        + "  - {from: replica, to: primary, label: Replicates to}\n"
    )
    problems = [p for p in check_diagram_source(source) if p.severity == "error"]
    assert [problem.rule for problem in problems] == ["diagram_syntax"]
    assert "already bidirectional" in problems[0].message


def test_the_mermaid_birel_imports_as_one_two_way_relation():
    imported = import_mermaid('C4Container\nPerson(a, "A")\nSystem(b, "B")\nBiRel(a, b, "Sync")\n')
    relations = imported.diagram.relations
    assert len(relations) == 1
    assert (relations[0].from_, relations[0].to) == ("a", "b")
    assert relations[0].bidirectional is True
    assert [
        problem
        for problem in check_diagram_source(diagram_to_yaml(imported.diagram))
        if problem.severity == "error"
    ] == []


def test_the_legend_gets_a_bidirectional_entry():
    scene = scene_of(
        """
type: c4-container
elements:
  - {id: a, kind: database, label: Primary, technology: Azure SQL, description: Holds the records, at: [0, 0]}
  - {id: b, kind: database, label: Replica, technology: Azure SQL, description: Mirrors them, at: [1, 0]}
relations:
  - {from: a, to: b, label: Replicates with, technology: Geo-replication, bidirectional: true}
"""
    )
    entries = {item.label: item for item in scene.legend.items}
    assert "Bidirectional relationship" in entries
    swatch = entries["Bidirectional relationship"].line
    assert swatch is not None and swatch.bidirectional
    # The swatch shows both heads, and there is no plain "Relationship" entry.
    assert "Relationship" not in entries
    svg = scene_to_svg(scene)
    assert svg.count("<polygon") == 4


def test_the_legend_keeps_a_plain_relationship_entry():
    scene = scene_of(NARROW_DIAGRAM)
    assert [item.label for item in scene.legend.items if item.line] == ["Relationship"]


def _svg_heads(source: str) -> int:
    """Arrowheads in the drawing itself, not in the key drawn under it."""
    scene = scene_of(source)
    scene.legend = None
    tree = etree.fromstring(scene_to_svg(scene).encode("utf-8"))
    return len(tree.xpath(".//*[local-name()='polygon']"))


def test_svg_draws_one_line_with_two_arrowheads():
    scene = scene_of(TWO_WAY_DIAGRAM)
    assert len(scene.lines) == 1 and scene.lines[0].bidirectional
    assert _svg_heads(TWO_WAY_DIAGRAM) == 2
    plain = scene_of(TWO_WAY_DIAGRAM)
    plain.legend = None
    tree = etree.fromstring(scene_to_svg(plain).encode("utf-8"))
    assert len(tree.xpath(".//*[local-name()='line' and @stroke='#707070']")) == 1
    assert _svg_heads(NARROW_DIAGRAM) == 1


def test_pptx_and_docx_draw_head_and_tail_arrows():
    scene = scene_of(TWO_WAY_DIAGRAM)
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    draw_scene_on_slide(slide, scene, (0, 0, int(Pt(13.333 * 72)), int(Pt(7.5 * 72))))
    connector = next(shape for shape in slide.shapes if shape.name == "Diagram relation 1")
    line = connector._element.spPr.find(
        "{http://schemas.openxmlformats.org/drawingml/2006/main}ln"
    )
    tags = [child.tag.split("}")[1] for child in line]
    assert "headEnd" in tags and "tailEnd" in tags
    assert tags.index("headEnd") < tags.index("tailEnd")
    # Still glued like any ordinary straight relation.
    assert connector._element.find(".//" + qn("a:stCxn")) is not None
    assert connector._element.find(".//" + qn("a:endCxn")) is not None

    document = docx.Document()
    paragraph = document.add_paragraph()
    add_scene_paragraph(document, paragraph, scene, 100000)
    line = document.element.body.xpath(".//*[local-name()='ln']")[0]
    tags = [child.tag.split("}")[1] for child in line]
    assert "headEnd" in tags and "tailEnd" in tags
    assert tags.index("headEnd") < tags.index("tailEnd")


AUTO_WIDE_DIAGRAM = """
type: c4-context
layout: auto
orientation: portrait
elements:
  - {id: a, kind: system, label: Alpha}
  - {id: b, kind: system, label: Beta}
  - {id: c, kind: system, label: Gamma}
  - {id: d, kind: system, label: Delta}
relations:
  - {from: a, to: b, label: Calls}
  - {from: b, to: c, label: Calls}
  - {from: c, to: d, label: Calls}
"""


def test_print_layout_keeps_the_forced_orientation(tmp_path: Path):
    path = tmp_path / "wide.yaml"
    path.write_text(AUTO_WIDE_DIAGRAM, encoding="utf-8")
    result = runner.invoke(app, ["diagram", str(path), "--print-layout"])
    assert result.exit_code == 0, result.output
    assert "orientation: portrait" in result.output
    # Notation warnings go to stderr and the YAML to stdout; keep the YAML.
    printed = parse_diagram(result.output[result.output.index("type: c4-context"):])
    assert printed.orientation == "portrait"
    assert all(element.at is not None for element in printed.elements)


def test_an_automatic_layout_keeps_the_default_orientation():
    diagram = parse_diagram(AUTO_WIDE_DIAGRAM.replace("\norientation: portrait", ""))
    placed = place_diagram(diagram)
    assert placed.orientation == "auto"
    assert all(element.at is not None for element in placed.elements)
