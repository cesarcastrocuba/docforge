"""Tests for native Word shapes generated from a laid-out diagram scene."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

import docx
import pypdf
import pytest
from diagramforge import build_scene, find_diagram_blocks, parse_diagram
from diagramforge.docx import EMU_PER_PT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from support import builtin_templates
from typer.testing import CliRunner

from docforge.cli import app

TEMPLATES = builtin_templates()
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "diagrams"
runner = CliRunner()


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


def place_draft(project: Path, domain: str, fixture_name: str) -> Path:
    directory = project / "workspace" / domain / "sample"
    directory.mkdir(parents=True, exist_ok=True)
    draft = directory / "draft.md"
    draft.write_text(fixture(fixture_name), encoding="utf-8")
    return draft


def run_build(project: Path, directory: Path, formats: str = "docx") -> None:
    result = runner.invoke(
        app,
        ["build", str(directory), "--templates", str(project / "templates"), "-f", formats],
    )
    assert result.exit_code == 0, result.output


def build_draft(project: Path, domain: str, fixture_name: str, formats: str = "docx") -> Path:
    draft = place_draft(project, domain, fixture_name)
    run_build(project, draft.parent, formats)
    return draft.with_suffix(".docx")


def diagrams_of(markdown: str):
    return [parse_diagram(block.source) for block in find_diagram_blocks(markdown)]


def shape_count(diagram) -> int:
    scene = build_scene(diagram, caption=False)
    return (
        len(scene.boxes)
        + len(scene.circles)
        + len(scene.frames)
        + len(scene.lines)
        + sum(1 for line in scene.lines if line.label)
        + len(scene.frames)  # one label per boundary
        + 3 * sum(1 for box in scene.boxes if box.kind == "queue")  # queue marker strokes
        # A scene label's text is its own text box; box text sits in its box.
        + sum(1 for label in scene.labels if label.text)
    )


def shapes_of(document) -> list:
    return document.element.body.xpath(".//*[local-name()='wsp']")


def shape_name(shape) -> str:
    names = shape.xpath("./*[local-name()='cNvPr']/@name")
    return names[0] if names else ""


def content_shapes(document) -> list:
    """The drawing's own shapes, without the ones that draw the legend key."""
    return [shape for shape in shapes_of(document) if not shape_name(shape).startswith("Diagram legend")]


def text_box_lines(document) -> list[str]:
    paragraphs = document.element.body.xpath(".//*[local-name()='txbxContent']//*[local-name()='p']")
    return [
        "".join(node.text or "" for node in paragraph.xpath(".//*[local-name()='t']"))
        for paragraph in paragraphs
    ]


def drawing_paragraphs(document) -> list:
    return [p for p in document.paragraphs if p._p.xpath(".//w:drawing")]


def test_generic_draft_draws_one_native_drawing(project: Path):
    output = build_draft(project, "generic", "generic.md")
    document = docx.Document(str(output))

    drawings = document.element.body.xpath(".//w:drawing")
    assert len(drawings) == 1
    groups = drawings[0].xpath(".//*[local-name()='wpc']")
    assert len(groups) == 1

    diagram = diagrams_of(fixture("generic.md"))[0]
    shapes = [
        shape
        for shape in groups[0].xpath("./*[local-name()='wsp']")
        if not shape_name(shape).startswith("Diagram legend")
    ]
    assert len(shapes) == shape_count(diagram)

    lines = text_box_lines(document)
    for expected in (
        "Online shopper",
        "[Person]",
        "Payments API",
        "[Container: Java, Spring Boot]",
        "Transactions DB",
        "[Database: Azure SQL]",
        "Payments platform",
        "Sends",
        "[HTTPS/JSON]",
    ):
        assert expected in lines

    paragraph = drawing_paragraphs(document)[0]
    assert paragraph.alignment == WD_ALIGN_PARAGRAPH.CENTER
    assert paragraph.paragraph_format.keep_with_next is True

    captions = [p for p in document.paragraphs if p.text == "Container diagram: Online shop payments platform"]
    assert len(captions) == 1
    assert all(run.font.italic for run in captions[0].runs)
    assert captions[0].alignment == WD_ALIGN_PARAGRAPH.CENTER
    assert captions[0].paragraph_format.space_before.pt == 6
    assert captions[0].paragraph_format.space_after.pt == 2.5


def test_proposal_draft_draws_native_shapes(project: Path):
    output = build_draft(project, "proposal", "proposal.md")
    document = docx.Document(str(output))
    drawings = document.element.body.xpath(".//w:drawing")
    assert len(drawings) == 1

    diagram = diagrams_of(fixture("proposal.md"))[0]
    shapes = [
        shape
        for shape in drawings[0].xpath(".//*[local-name()='wpc']")[0].xpath("./*[local-name()='wsp']")
        if not shape_name(shape).startswith("Diagram legend")
    ]
    assert len(shapes) == shape_count(diagram)

    lines = text_box_lines(document)
    assert "Payments platform" in lines
    assert "Merchant systems" in lines


def test_no_placeholder_paragraph_or_pending_warning(project: Path):
    output = build_draft(project, "generic", "generic.md")
    document = docx.Document(str(output))
    assert not any(p.text.startswith("[Diagram:") for p in document.paragraphs)

    report = runner.invoke(
        app,
        [
            "build",
            str(project / "workspace" / "generic" / "sample"),
            "--templates",
            str(project / "templates"),
            "-f",
            "docx",
        ],
    )
    assert report.exit_code == 0, report.output
    assert "diagram_docx_pending" not in report.output


def test_wide_diagram_is_scaled_to_the_text_width(project: Path):
    output = build_draft(project, "generic", "wide.md")
    document = docx.Document(str(output))

    # Since phase 7 a wide diagram gets its own landscape section, so the text
    # width it is scaled to is that section's, not the first one's.
    section = document.sections[1]
    text_width_pt = (
        section.page_width - section.left_margin - section.right_margin
    ) / EMU_PER_PT
    extent = document.element.body.xpath(".//wp:extent")[0]
    width_pt = int(extent.get("cx")) / EMU_PER_PT

    scene = build_scene(diagrams_of(fixture("wide.md"))[0], caption=False)
    assert scene.width > text_width_pt
    assert width_pt <= text_width_pt
    assert width_pt < scene.width


def test_two_builds_give_identical_bytes(project: Path):
    draft = place_draft(project, "generic", "generic.md")
    output = draft.with_suffix(".docx")
    run_build(project, draft.parent)
    first = output.read_bytes()
    run_build(project, draft.parent)
    assert output.read_bytes() == first


def test_docpr_ids_are_unique_across_two_diagrams(project: Path):
    output = build_draft(project, "generic", "two-diagrams.md")
    document = docx.Document(str(output))
    drawings = document.element.body.xpath(".//w:drawing")
    assert len(drawings) == 2

    ids = [node.get("id") for node in document.element.body.xpath(".//wp:docPr")]
    assert len(ids) == 2
    assert len(set(ids)) == 2
    names = [node.get("name") for node in document.element.body.xpath(".//wp:docPr")]
    assert names == ["Diagram 1", "Diagram 2"]

    for drawing, expected in zip(drawings, diagrams_of(fixture("two-diagrams.md")), strict=False):
        shapes = [
            shape
            for shape in drawing.xpath(".//*[local-name()='wpc']")[0].xpath("./*[local-name()='wsp']")
            if not shape_name(shape).startswith("Diagram legend")
        ]
        assert len(shapes) == shape_count(expected)


def test_every_drawing_id_is_unique_in_the_whole_document(project: Path):
    output = build_draft(project, "generic", "two-diagrams.md")
    document = docx.Document(str(output))

    document_ids = [
        node.get("id") for node in document.element.body.xpath(".//wp:docPr")
    ]
    shape_ids = [
        node.get("id")
        for node in document.element.body.xpath(".//*[local-name()='cNvPr']")
    ]
    all_ids = document_ids + shape_ids
    assert len(all_ids) == len(set(all_ids))
    assert all(value and value.isdigit() for value in all_ids)


def test_every_shape_has_body_pr_and_the_schema_child_order(project: Path):
    output = build_draft(project, "generic", "generic.md")
    document = docx.Document(str(output))

    shapes = shapes_of(document)
    assert shapes
    for shape in shapes:
        names = [
            child.tag.split("}")[-1]
            for child in shape
            if isinstance(child.tag, str)
        ]
        assert names[0] == "cNvPr", names
        assert names[1] in ("cNvSpPr", "cNvCnPr"), names
        assert names[2] == "spPr", names
        assert names[-1] == "bodyPr", names
        assert names.count("bodyPr") == 1, names
        assert all(name in ("style", "txbx") for name in names[3:-1]), names


def test_relation_lines_are_straight_connectors(project: Path):
    output = build_draft(project, "generic", "generic.md")
    document = docx.Document(str(output))

    connectors = [
        shape
        for shape in content_shapes(document)
        if shape.xpath("./*[local-name()='cNvCnPr']")
    ]
    relation_lines = build_scene(diagrams_of(fixture("generic.md"))[0], caption=False).lines
    assert len(connectors) == len(relation_lines)

    for connector in connectors:
        geometry = connector.xpath("./*[local-name()='spPr']/*[local-name()='prstGeom']")[0]
        assert geometry.get("prst") == "straightConnector1"
        assert connector.xpath("./*[local-name()='cNvSpPr']") == []


def test_text_shapes_never_autofit(project: Path):
    """Word shrinks a text shape to its unwrapped text unless autofit is off.

    Seen in Word (not LibreOffice): every box kept its top-left corner but
    shrank to the width of its longest line, so arrows ended in empty space.
    """
    output = build_draft(project, "generic", "generic.md")
    document = docx.Document(str(output))
    text_shapes = [shape for shape in shapes_of(document) if shape.xpath("./*[local-name()='txbx']")]
    assert text_shapes
    for shape in text_shapes:
        body = shape.xpath("./*[local-name()='bodyPr']")[0]
        assert [child.tag.split("}")[-1] for child in body] == ["noAutofit"], shape_name(shape)


@pytest.mark.skipif(shutil.which("soffice") is None, reason="LibreOffice is required for the PDF conversion")
def test_libreoffice_converts_the_drawing_and_keeps_the_labels(project: Path):
    output = build_draft(project, "generic", "generic.md")
    with tempfile.TemporaryDirectory(prefix="docforge-diagram-docx-") as tmp:
        workdir = Path(tmp)
        subprocess.run(
            [
                shutil.which("soffice"),
                f"-env:UserInstallation={(workdir / 'profile').as_uri()}",
                "--headless",
                "--convert-to",
                "pdf",
                "--outdir",
                str(workdir),
                str(output),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
            timeout=180,
        )
        pdf = workdir / "draft.pdf"
        assert pdf.is_file()
        text = "".join(page.extract_text() or "" for page in pypdf.PdfReader(str(pdf)).pages)

    for label in ("Online shopper", "Payments API", "Transactions DB", "Payments platform"):
        assert label in text


# Canvas and glued connectors
