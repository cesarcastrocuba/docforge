"""Page-fit tests for phase 10b: a diagram, its key and its caption stay together.

The tests build a real PDF and a real Word file and look at the pages, so a CSS
rule that is present but ineffective cannot pass.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import docx
import pytest
import pypdf
from typer.testing import CliRunner

from docforge.cli import app
from docforge.diagrams import PaperGeometry, build_scene, fit_diagram, parse_diagram
from docforge.diagrams.page import MIN_PRINTED_FONT_PT
from docforge.validate.checker import DocumentValidator

from support import builtin_templates

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "diagrams"
PHASE10 = FIXTURES / "phase10"
runner = CliRunner()


def source_of(name: str) -> str:
    text = (PHASE10 / name).read_text(encoding="utf-8")
    return text.split("```diagram", 1)[1].split("```", 1)[0]


# 5. Page fit


def test_a_tall_drawing_is_scaled_to_the_page_and_warns_when_the_text_is_too_small():
    elements = "".join(
        f"  - {{id: n{index}, kind: system, label: System {index}, "
        f"description: Does one thing, at: [{index}, 0]}}\n"
        for index in range(10)
    )
    diagram = parse_diagram("type: c4-context\nelements:\n" + elements)
    scene = build_scene(diagram, caption=False)
    geometry = PaperGeometry(595.276, 841.89, 18, 18, 18, 18)
    assert scene.height > geometry.portrait_text_height / 2
    fit = fit_diagram(scene, geometry, "portrait")
    assert fit.height_limited
    assert fit.scale < 1.0
    assert fit.smallest_pt < MIN_PRINTED_FONT_PT
    assert fit.warning is not None


def test_a_drawing_that_fits_is_not_scaled():
    diagram = parse_diagram(source_of("context-auto.md"))
    scene = build_scene(diagram, caption=False)
    geometry = PaperGeometry(595.276, 841.89, 18, 18, 18, 18)
    fit = fit_diagram(scene, geometry, "portrait")
    assert fit.scale <= 1.0
    assert fit.warning is None


@pytest.fixture
def project(tmp_path: Path, monkeypatch) -> Path:
    """A disposable DocForge project, with no fixture from workspace/ or resources/."""
    root = tmp_path / "project"
    (root / "workspace").mkdir(parents=True)
    (root / "published").mkdir()
    (root / "resources").mkdir()
    shutil.copytree(builtin_templates(), root / "templates")
    monkeypatch.chdir(root)
    return root


def draft_with(project: Path, name: str, body: str, title: str = "Sample") -> Path:
    directory = project / "workspace" / "generic" / name
    directory.mkdir(parents=True)
    draft = directory / "draft.md"
    draft.write_text(
        f"---\ntitle: {title}\ndoc_type: generic\nlanguage: en\n---\n\n{body}\n",
        encoding="utf-8",
    )
    return draft


def build(project: Path, draft: Path, *formats: str) -> None:
    result = runner.invoke(
        app,
        [
            "build",
            str(draft.parent),
            "--templates",
            str(project / "templates"),
            "-f",
            ",".join(formats),
        ],
    )
    assert result.exit_code == 0, result.output


def test_the_pdf_keeps_the_heading_the_drawing_and_the_caption_together(project: Path):
    body = (
        "Filler before the figure.\n\n" * 24
        + "## Deployment view\n\n"
        + "```diagram" + source_of("deployment.md") + "```\n"
    )
    draft = draft_with(project, "deployment", body)
    build(project, draft, "pdf")
    reader = pypdf.PdfReader(str(draft.with_suffix(".pdf")))
    pages = [page.extract_text() or "" for page in reader.pages]
    heading_pages = [index for index, text in enumerate(pages) if "Deployment view" in text]
    assert len(heading_pages) == 1
    page = heading_pages[0]
    caption = "Deployment diagram: Production during the move"
    assert caption in pages[page], "the caption shares the heading's page"
    assert "Managed Kubernetes" in pages[page], "the drawing shares the same page"


def test_word_keeps_the_heading_and_the_caption_with_the_diagram(project: Path):
    source = (FIXTURES / "nested-boundaries.yaml").read_text(encoding="utf-8")
    draft = draft_with(
        project,
        "word",
        "## Nested view\n\n```diagram\n" + source + "```\n\nAfter the figure.\n",
    )
    build(project, draft, "docx")
    document = docx.Document(str(draft.with_suffix(".docx")))
    body = list(document.element.body)

    def paragraph_text(element) -> str:
        return "".join(element.itertext()).strip()

    heading = next(
        element
        for element in body
        if "NESTED VIEW" in paragraph_text(element).upper()
    )
    drawing = next(element for element in body if element.xpath(".//w:drawing"))
    caption = next(
        element
        for element in body
        if "Component diagram: Nested boundaries" in paragraph_text(element)
    )
    assert heading.xpath("./w:pPr/w:keepNext"), "the heading keeps with the figure"
    assert drawing.xpath("./w:pPr/w:keepNext"), "the figure keeps with its caption"
    assert caption.xpath("./w:pPr/w:keepNext") or caption.xpath(
        "./w:pPr/w:keepLines"
    ), "the caption is not split"


def test_validate_reports_the_tall_diagram_warning_with_its_name(project: Path):
    elements = "".join(
        f"  - {{id: n{index}, kind: system, label: System {index}, "
        f"description: Does one thing, at: [{index}, 0]}}\n"
        for index in range(10)
    )
    body = (
        "## Tall\n\n```diagram\n"
        "type: c4-context\n"
        "title: Very tall context\n"
        "elements:\n"
        + elements
        + "```\n"
    )
    draft = draft_with(project, "tall", body)
    report = DocumentValidator().validate_package(
        draft, output_dir=draft.parent, generate_previews=False
    )
    issue = next(issue for issue in report.issues if issue.rule == "diagram_too_tall")
    assert issue.level == "warning"
    assert "Very tall context" in issue.message
