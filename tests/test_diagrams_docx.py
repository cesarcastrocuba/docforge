"""Tests for native Word shapes generated from a laid-out diagram scene."""

from __future__ import annotations

import dataclasses
import shutil
import subprocess
import tempfile
from pathlib import Path

import docx
import pypdf
import pytest
from diagramforge import build_scene, find_diagram_blocks, parse_diagram
from diagramforge.docx import EMU_PER_PT, add_scene_paragraph
from docx.enum.text import WD_ALIGN_PARAGRAPH
from support import builtin_templates
from typer.testing import CliRunner

from docforge.cli import app

REPO_ROOT = Path(__file__).resolve().parent.parent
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


def test_custom_geometry_text_rectangle_is_the_whole_shape():
    """A zero text rectangle squeezes a folder's or store's text into a corner in Word."""
    source = """
type: c4-container
elements:
  - id: files
    kind: container
    shape: folder
    label: Settlement files
    at: [0, 0]
  - id: blobs
    kind: container
    shape: bucket
    label: Invoices
    at: [1, 0]
"""
    scene = build_scene(parse_diagram(source), caption=False)
    document = docx.Document()
    add_scene_paragraph(document, document.add_paragraph(), scene, 500)
    rects = document.element.body.xpath(".//*[local-name()='custGeom']/*[local-name()='rect']")
    assert rects
    for rect in rects:
        assert (rect.get("l"), rect.get("t"), rect.get("r"), rect.get("b")) == ("l", "t", "r", "b")


def test_queue_marker_is_drawn_as_three_white_strokes():
    source = """
type: c4-container
elements:
  - id: events
    kind: queue
    label: Order payments
    at: [0, 0]
"""
    scene = build_scene(parse_diagram(source), caption=False)
    document = docx.Document()
    paragraph = document.add_paragraph()
    add_scene_paragraph(document, paragraph, scene, 500)

    shapes = content_shapes(document)
    assert len(shapes) == 1 + 3  # the box (with its text) and three strokes
    markers = [shape for shape in shapes if shape.xpath("./*[local-name()='cNvCnPr']")]
    assert len(markers) == 3

    # Canvas positions start at the drawing's top-left corner, which is the
    # queue box here; compare the markers with the box's own coordinates.
    queue = dataclasses.replace(scene.boxes[0], x=0.0, y=0.0)
    for marker in markers:
        geometry = marker.xpath("./*[local-name()='spPr']/*[local-name()='prstGeom']")[0]
        assert geometry.get("prst") == "straightConnector1"
        line = marker.xpath("./*[local-name()='spPr']/*[local-name()='ln']")[0]
        colour = line.xpath(".//*[local-name()='srgbClr']")[0]
        assert colour.get("val") == "FFFFFF"
        offset = min(
            float(off.get("y"))
            for off in marker.xpath("./*[local-name()='spPr']/*[local-name()='xfrm']/*[local-name()='off']")
        ) / EMU_PER_PT
        assert queue.y + queue.h / 2 - 5 <= offset <= queue.y + queue.h / 2 + 5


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


GLUE_SOURCE = """
type: c4-container
legend: none
elements:
  - {id: user, kind: person, label: Customer, at: [0, 0]}
  - {id: a, kind: container, label: Alpha, technology: Java, at: [1, 0]}
  - {id: c, kind: database, label: Charlie, technology: SQL, at: [1, 1]}
  - {id: d, kind: container, label: Delta, technology: Go, at: [2, 1]}
relations:
  - {from: user, to: a, label: Opens, technology: HTTPS}
  - {from: a, to: c, label: Writes, technology: JDBC}
  - {from: a, to: d, label: Calls, technology: gRPC}
"""


def _xfrm_box(shape) -> tuple:
    """A shape's position and size in points, from its xfrm."""
    off = shape.xpath("./*[local-name()='spPr']/*[local-name()='xfrm']/*[local-name()='off']")[0]
    ext = shape.xpath("./*[local-name()='spPr']/*[local-name()='xfrm']/*[local-name()='ext']")[0]
    return (
        int(off.get("x")) / EMU_PER_PT,
        int(off.get("y")) / EMU_PER_PT,
        int(ext.get("cx")) / EMU_PER_PT,
        int(ext.get("cy")) / EMU_PER_PT,
    )


def _glue_document():
    scene = build_scene(parse_diagram(GLUE_SOURCE), caption=False)
    document = docx.Document()
    add_scene_paragraph(document, document.add_paragraph(), scene, 100000)
    return scene, document


def _ids_by_name(document) -> dict:
    return {
        shape_name(shape): shape.xpath("./*[local-name()='cNvPr']/@id")[0]
        for shape in shapes_of(document)
    }


def test_diagram_is_a_canvas_with_glued_connectors():
    """Word keeps connectors glued only inside a drawing canvas."""
    scene, document = _glue_document()
    assert document.element.body.xpath(".//*[local-name()='wpc']")
    assert not document.element.body.xpath(".//*[local-name()='wgp']")
    ids = _ids_by_name(document)
    connectors = [
        shape for shape in shapes_of(document) if shape.xpath("./*[local-name()='cNvCnPr']")
    ]
    glued = {}
    for connector in connectors:
        start = connector.xpath(".//*[local-name()='stCxn']")
        end = connector.xpath(".//*[local-name()='endCxn']")
        assert bool(start) == bool(end)
        if start:
            glued[(start[0].get("id"), end[0].get("id"))] = (start[0].get("idx"), end[0].get("idx"))
    # Charlie sits beside Alpha: Alpha's right site (3) to Charlie's left (1).
    assert glued[(ids["Element a"], ids["Element c"])] == ("3", "1")
    assert (ids["Element a"], ids["Element d"]) in glued
    assert len(glued) == len(scene.lines)


def test_cylinder_lists_its_connection_sites_as_guides():
    """The preset can numbers its sites differently; the freeform lists them."""
    _, document = _glue_document()
    cylinder = next(shape for shape in shapes_of(document) if shape_name(shape) == "Element c")
    sites = cylinder.xpath(".//*[local-name()='cxnLst']/*[local-name()='cxn']/*[local-name()='pos']")
    assert [(site.get("x"), site.get("y")) for site in sites] == [
        ("hc", "t"),
        ("l", "vc"),
        ("hc", "b"),
        ("r", "vc"),
    ]
    assert not cylinder.xpath(".//*[local-name()='prstGeom']")


def test_glued_connector_runs_site_to_site():
    """A diagonal ends on the facing sides' midpoints, as in PowerPoint."""
    _, document = _glue_document()
    shapes = {shape_name(shape): shape for shape in shapes_of(document)}
    alpha = _xfrm_box(shapes["Element a"])
    delta = _xfrm_box(shapes["Element d"])
    connector = next(
        shape
        for shape in shapes_of(document)
        if shape.xpath(".//*[local-name()='endCxn'][@id=$id]", id=shapes["Element d"].xpath("./*[local-name()='cNvPr']/@id")[0])
    )
    x, y, w, h = _xfrm_box(connector)
    xfrm = connector.xpath("./*[local-name()='spPr']/*[local-name()='xfrm']")[0]
    flip_v = xfrm.get("flipV") == "1"
    start = (x, y + h if flip_v else y)
    end = (x + w, y if flip_v else y + h)
    sites_alpha = {(alpha[0] + alpha[2], alpha[1] + alpha[3] / 2), (alpha[0] + alpha[2] / 2, alpha[1] + alpha[3])}
    sites_delta = {(delta[0], delta[1] + delta[3] / 2), (delta[0] + delta[2] / 2, delta[1])}
    assert any(abs(start[0] - sx) < 0.01 and abs(start[1] - sy) < 0.01 for sx, sy in sites_alpha)
    assert any(abs(end[0] - ex) < 0.01 and abs(end[1] - ey) < 0.01 for ex, ey in sites_delta)


def test_box_text_stays_inside_the_box_and_wraps():
    """Text inside the box moves with it; wrapping stops Word shrinking the box."""
    _, document = _glue_document()
    alpha = next(shape for shape in shapes_of(document) if shape_name(shape) == "Element a")
    assert "Alpha" in "".join(alpha.xpath(".//*[local-name()='t']/text()"))
    body = alpha.xpath("./*[local-name()='bodyPr']")[0]
    assert body.get("wrap") == "square"


def _glued_connectors(document) -> list:
    return [
        shape
        for shape in shapes_of(document)
        if shape.xpath(".//*[local-name()='stCxn']")
    ]


def test_dataflow_lines_glue_to_the_ellipse_diagonal_sites():
    """Word's ellipse has eight sites, so a data flow's diagonals glue too."""
    diagram = parse_diagram((FIXTURES / "dataflow.yaml").read_text(encoding="utf-8"))
    scene = build_scene(diagram, caption=False)
    document = docx.Document()
    add_scene_paragraph(document, document.add_paragraph(), scene, 100000)
    glued = _glued_connectors(document)
    assert len(glued) == len(scene.lines)
    indices = {
        int(index)
        for shape in glued
        for index in shape.xpath(".//*[local-name()='stCxn' or local-name()='endCxn']/@idx")
    }
    assert indices <= set(range(8))


def test_swimlane_elbows_are_glued_elbow_connectors():
    """One-bend flows become Word elbow connectors glued at both ends."""
    diagram = parse_diagram((FIXTURES / "swimlane.yaml").read_text(encoding="utf-8"))
    scene = build_scene(diagram, caption=False)
    document = docx.Document()
    add_scene_paragraph(document, document.add_paragraph(), scene, 100000)
    glued = _glued_connectors(document)
    elbows = [
        shape for shape in glued
        if shape.xpath(".//*[local-name()='prstGeom'][@prst='bentConnector2']")
    ]
    assert elbows
    assert len(elbows) == sum(1 for line in scene.lines if len(line.points) == 1)
    assert len(glued) == len(scene.lines)
