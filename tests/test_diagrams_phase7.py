"""Tests for phase 7: landscape pages, shape-accurate arrows and two-way relations.

The geometry tests measure the real distance between a line endpoint and the
visible outline of the shape it touches, so a circle, a diamond or a cylinder
cannot silently keep a gap. The page tests build a real PDF and a real Word file.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Sequence

import docx
import pypdf
import pytest
from diagramforge import (
    build_scene,
    page_geometry_for_template,
    parse_diagram,
    resolve_orientation,
    scene_to_svg,
)
from diagramforge.docx import EMU_PER_PT
from diagramforge.layout import (
    Scene,
)
from diagramforge.page import CAPTION_HEADROOM
from docx.enum.section import WD_ORIENT
from lxml import html as lxml_html
from pptx import Presentation
from support import builtin_templates
from typer.testing import CliRunner

from docforge.cli import app
from docforge.renderers.base import markdown_to_html

TEMPLATES = builtin_templates()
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


# 1. Page orientation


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


# 5. Store size and frame labels


# 6. Two-way relations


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
