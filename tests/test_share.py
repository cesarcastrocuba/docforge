"""Clean delivery: honest build metadata, share copies and trace checks."""

from __future__ import annotations

import json
import shutil
import zipfile
from datetime import datetime
from pathlib import Path

import pytest
from docx import Document
from lxml import etree
from pptx import Presentation
from pypdf import PdfReader, PdfWriter
from pypdf.annotations import Text
from typer.testing import CliRunner

from docforge.cli import app
from docforge.delivery import ShareError, inspect_traces, share_copy
from docforge.provenance import verify_release
from docforge.renderers.base import parse_draft_markdown
from docforge.renderers.docx_renderer import DocxRenderer
from docforge.renderers.package_meta import read_package, write_package
from docforge.renderers.pdf_renderer import PdfRenderer
from docforge.renderers.pptx_renderer import PptxRenderer

from support import builtin_templates

runner = CliRunner()
DATE = datetime(2026, 3, 4)
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
REL = "http://schemas.openxmlformats.org/package/2006/relationships"
OFFICE_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
CT = "http://schemas.openxmlformats.org/package/2006/content-types"


def _draft(directory: Path, body: str = "## Context\n\nThe service moves.\n", **fields) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    frontmatter = {
        "title": "Order Service Brief",
        "doc_type": "generic",
        "language": "en",
        "date": "2026-03-04",
    }
    frontmatter.update(fields)
    lines = "\n".join(f"{key}: {value}" for key, value in frontmatter.items())
    draft = directory / "draft.md"
    draft.write_text(f"---\n{lines}\n---\n\n{body}", encoding="utf-8")
    return draft


def _add_relationship(files: dict[str, bytes], rels_name: str, rel_type: str, target: str) -> None:
    root = etree.fromstring(files[rels_name])
    ids = {item.get("Id") for item in root}
    part = Path(target).stem
    rel_id = f"rId{part}"
    while rel_id in ids:
        rel_id += "x"
    etree.SubElement(root, f"{{{REL}}}Relationship", Id=rel_id, Type=rel_type, Target=target)
    files[rels_name] = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def _add_content_type(files: dict[str, bytes], part: str, content_type: str) -> None:
    root = etree.fromstring(files["[Content_Types].xml"])
    etree.SubElement(root, f"{{{CT}}}Override", PartName=f"/{part}", ContentType=content_type)
    files["[Content_Types].xml"] = etree.tostring(
        root, xml_declaration=True, encoding="UTF-8", standalone=True
    )


def _docx_with_comments(path: Path) -> Path:
    Document().save(str(path))
    files = read_package(path)
    files["word/comments.xml"] = (
        f'<w:comments xmlns:w="{W}"><w:comment w:id="1" w:author="Reviewer">'
        "<w:p><w:r><w:t>A private note.</w:t></w:r></w:p></w:comment></w:comments>"
    ).encode("utf-8")
    _add_relationship(
        files,
        "word/_rels/document.xml.rels",
        f"{OFFICE_REL}/comments",
        "comments.xml",
    )
    _add_content_type(
        files,
        "word/comments.xml",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml",
    )
    write_package(path, files)
    return path


def _docx_with_tracked_changes(path: Path) -> Path:
    Document().save(str(path))
    files = read_package(path)
    root = etree.fromstring(files["word/document.xml"])
    body = root.find(f"{{{W}}}body")
    insertion = etree.Element(f"{{{W}}}ins")
    insertion.set(f"{{{W}}}id", "1")
    insertion.set(f"{{{W}}}author", "Reviewer")
    run = etree.SubElement(insertion, f"{{{W}}}r")
    text = etree.SubElement(run, f"{{{W}}}t")
    text.text = "Proposed sentence."
    section = body.find(f"{{{W}}}sectPr")
    body.insert(list(body).index(section) if section is not None else len(body), insertion)
    files["word/document.xml"] = etree.tostring(
        root, xml_declaration=True, encoding="UTF-8", standalone=True
    )
    write_package(path, files)
    return path


def _pptx_with_notes(path: Path) -> Path:
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[1])
    slide.shapes.title.text = "One"
    slide.notes_slide.notes_text_frame.text = "A spoken script that must not travel."
    presentation.save(str(path))
    return path


def _pdf_with_traces(path: Path) -> Path:
    writer = PdfWriter()
    writer.add_blank_page(width=300, height=300)
    writer.add_annotation(0, Text(rect=(10, 10, 80, 40), text="A comment"))
    writer.add_metadata(
        {
            "/Producer": "WeasyPrint 70.0",
            "/Creator": "LibreOffice 7.6",
            "/CreationDate": "D:20130127091416Z",
        }
    )
    xmp = (
        '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF '
        'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        '<rdf:Description xmlns:pdf="http://ns.adobe.com/pdf/1.3/">'
        "<pdf:Producer>WeasyPrint 70.0</pdf:Producer>"
        "</rdf:Description></rdf:RDF></x:xmpmeta>"
    ).encode("utf-8")
    from pypdf.generic import DecodedStreamObject, NameObject

    stream = DecodedStreamObject()
    stream.set_data(xmp)
    stream[NameObject("/Type")] = NameObject("/Metadata")
    stream[NameObject("/Subtype")] = NameObject("/XML")
    writer._root_object[NameObject("/Metadata")] = writer._add_object(stream)
    writer.write(str(path))
    return path


@pytest.fixture
def project(tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "workspace").mkdir()
    (tmp_path / "published").mkdir()
    shutil.copytree(builtin_templates(), tmp_path / "templates")
    return tmp_path


def test_build_writes_honest_office_and_pdf_metadata(project: Path):
    draft = _draft(project / "workspace" / "generic" / "order-brief")
    assert runner.invoke(app, ["build", str(draft.parent)]).exit_code == 0

    with zipfile.ZipFile(draft.parent / "draft.docx") as archive:
        app_xml = archive.read("docProps/app.xml").decode("utf-8")
        core_xml = archive.read("docProps/core.xml").decode("utf-8")
        names = archive.namelist()
    assert "<Application>" not in app_xml
    assert "<Template>" not in app_xml
    assert "<Company>" not in app_xml and "<Manager>" not in app_xml
    assert "<TotalTime>0</TotalTime>" in app_xml
    assert "<Pages>1</Pages>" in app_xml
    assert "python-docx" not in core_xml
    assert "customXml/" not in " ".join(names)
    assert "docProps/thumbnail.jpeg" not in names

    pdf = PdfReader(str(draft.parent / "draft.pdf"))
    assert "/Producer" not in pdf.metadata and "/Creator" not in pdf.metadata
    assert pdf.metadata.title and pdf.metadata.author is not None


def test_pdf_keeps_the_adr_title_the_template_wrote(tmp_path: Path):
    draft = tmp_path / "draft.md"
    draft.write_text(
        "---\n"
        "title: Keep the order broker\n"
        "doc_type: adr\n"
        "adr_id: 1\n"
        "status: accepted\n"
        "date: '2026-11-26'\n"
        "---\n\n"
        "# Context and Problem Statement\n\nA neutral context.\n\n"
        "# Considered Options\n\n- Keep the broker\n- Replace it\n\n"
        "# Decision Outcome\n\nChosen option: \"Keep the broker\".\n",
        encoding="utf-8",
    )
    ir = parse_draft_markdown(draft)
    output = tmp_path / "adr.pdf"
    result = PdfRenderer().render(ir, output, builtin_templates())
    assert result.success, result.error_message

    title = PdfReader(str(output)).metadata.title
    assert title.startswith("ADR-0001: ")
    assert "Architecture Decision Record" not in title


def test_frontmatter_application_is_the_only_writer_claim(project: Path):
    draft = _draft(
        project / "workspace" / "generic" / "written-by",
        application="Acme Authoring Suite",
    )
    assert runner.invoke(app, ["build", str(draft.parent)]).exit_code == 0

    with zipfile.ZipFile(draft.parent / "draft.docx") as archive:
        assert "<Application>Acme Authoring Suite</Application>" in archive.read(
            "docProps/app.xml"
        ).decode("utf-8")
    pdf = PdfReader(str(draft.parent / "draft.pdf"))
    assert pdf.metadata.producer == "Acme Authoring Suite"
    assert pdf.metadata.creator == "Acme Authoring Suite"


def test_deck_build_counts_slides_notes_and_drops_the_thumbnail(project: Path):
    draft = _draft(
        project / "workspace" / "presentation" / "deck",
        doc_type="presentation",
        **{"output_name": '"Neutral_Deck"'},
    )
    draft.write_text(
        draft.read_text(encoding="utf-8")
        + "\n# One\n- A\n\nNote:\nA script.\n\n---\n\n# Two\n- B\n",
        encoding="utf-8",
    )
    assert runner.invoke(app, ["build", str(draft.parent)]).exit_code == 0

    with zipfile.ZipFile(draft.parent / "draft.pptx") as archive:
        app_xml = archive.read("docProps/app.xml").decode("utf-8")
        assert "docProps/thumbnail.jpeg" not in archive.namelist()
    assert "<Slides>2</Slides>" in app_xml
    assert "<Notes>1</Notes>" in app_xml
    assert "<Application>" not in app_xml


def test_deck_thumbnail_uses_the_first_slide_preview(project: Path):
    from PIL import Image

    draft = _draft(project / "workspace" / "presentation" / "thumb", doc_type="presentation")
    draft.write_text(draft.read_text(encoding="utf-8") + "\n# One\n- A\n", encoding="utf-8")
    previews = draft.parent / "previews"
    previews.mkdir()
    Image.new("RGB", (640, 360), "navy").save(previews / "draft_slide-1.png")

    assert runner.invoke(app, ["build", str(draft.parent)]).exit_code == 0
    with zipfile.ZipFile(draft.parent / "draft.pptx") as archive:
        thumbnail = archive.read("docProps/thumbnail.jpeg")
    assert thumbnail.startswith(b"\xff\xd8")


def test_check_detects_every_trace_and_share_copy_removes_them(tmp_path: Path):
    docx = _docx_with_comments(tmp_path / "traced.docx")
    pptx = _pptx_with_notes(tmp_path / "traced.pptx")
    pdf = _pdf_with_traces(tmp_path / "traced.pdf")

    docx_traces = inspect_traces(docx)
    assert any("app.xml names a tool" in trace for trace in docx_traces)
    assert any("template path" in trace for trace in docx_traces)
    assert any("default author" in trace for trace in docx_traces)
    assert any("template dates" in trace for trace in docx_traces)
    assert any("template thumbnail" in trace for trace in docx_traces)
    assert any("comments" in trace for trace in docx_traces)
    assert any("custom XML properties" in trace for trace in docx_traces)

    pptx_traces = inspect_traces(pptx)
    assert any("app.xml names a tool" in trace for trace in pptx_traces)
    assert any("speaker notes" in trace for trace in pptx_traces)
    assert any("template thumbnail" in trace for trace in pptx_traces)

    pdf_traces = inspect_traces(pdf)
    assert any("Producer names a tool" in trace for trace in pdf_traces)
    assert any("Creator names a tool" in trace for trace in pdf_traces)
    assert any("XMP names a tool" in trace for trace in pdf_traces)
    assert any("comment annotations" in trace for trace in pdf_traces)
    assert any("template dates" in trace for trace in pdf_traces)

    for source, suffix in ((docx, "docx"), (pptx, "pptx"), (pdf, "pdf")):
        report = share_copy(
            source,
            tmp_path / f"clean.{suffix}",
            author="A. Architect",
            title="Order Service Brief",
            date=DATE,
        )
        assert report.format == suffix
        assert report.metadata["title"] == "Order Service Brief"
        assert inspect_traces(report.output) == [], report.removed


def test_share_copy_keeps_notes_when_asked(tmp_path: Path):
    source = _pptx_with_notes(tmp_path / "notes.pptx")
    report = share_copy(
        source,
        tmp_path / "shared.pptx",
        author="A. Architect",
        title="Deck",
        date=DATE,
        keep_notes=True,
    )
    assert not any("speaker notes" in item for item in report.removed)
    assert inspect_traces(report.output) == ["speaker notes (1 slide)"]
    assert "spoken script" in Presentation(str(report.output)).slides[0].notes_slide.notes_text_frame.text


def test_share_copy_refuses_tracked_changes(tmp_path: Path):
    source = _docx_with_tracked_changes(tmp_path / "changes.docx")
    assert "tracked changes present" in inspect_traces(source)
    with pytest.raises(ShareError) as error:
        share_copy(
            source,
            tmp_path / "clean.docx",
            author="A. Architect",
            title="Brief",
            date=DATE,
        )
    assert error.value.code == "share_tracked_changes"
    assert "tracked changes" in str(error.value)
    assert not (tmp_path / "clean.docx").exists()


def test_clean_copies_open_and_a_deck_pdf_keeps_its_pages(tmp_path: Path):
    docx_source = _docx_with_comments(tmp_path / "source.docx")
    docx_report = share_copy(
        docx_source, tmp_path / "source-clean.docx", author="A", title="T", date=DATE
    )
    assert Document(str(docx_report.output)).paragraphs is not None

    deck = _draft(tmp_path / "deck", doc_type="presentation")
    deck.write_text(
        deck.read_text(encoding="utf-8") + "\n# One\n- A\n\n---\n\n# Two\n- B\n",
        encoding="utf-8",
    )
    ir = parse_draft_markdown(deck)
    assert PptxRenderer().render(ir, tmp_path / "deck.pptx", builtin_templates()).success
    assert PdfRenderer().render(ir, tmp_path / "deck.pdf", builtin_templates()).success
    pages = len(PdfReader(str(tmp_path / "deck.pdf")).pages)

    pptx_report = share_copy(
        tmp_path / "deck.pptx", tmp_path / "deck-clean.pptx", author="A", title="Deck", date=DATE
    )
    pdf_report = share_copy(
        tmp_path / "deck.pdf", tmp_path / "deck-clean.pdf", author="A", title="Deck", date=DATE
    )
    assert len(Presentation(str(pptx_report.output)).slides) == 2
    assert len(PdfReader(str(pdf_report.output)).pages) == pages


def test_share_copy_is_deterministic(tmp_path: Path):
    docx = _docx_with_comments(tmp_path / "source.docx")
    pptx = _pptx_with_notes(tmp_path / "source.pptx")
    pdf = _pdf_with_traces(tmp_path / "source.pdf")
    for source in (docx, pptx, pdf):
        first = share_copy(source, tmp_path / f"a{source.suffix}", author="A", title="T", date=DATE)
        second = share_copy(source, tmp_path / f"b{source.suffix}", author="A", title="T", date=DATE)
        assert first.output.read_bytes() == second.output.read_bytes()


def test_share_refuses_a_stale_build(project: Path):
    draft = _draft(project / "workspace" / "generic" / "order-brief")
    directory = draft.parent
    assert runner.invoke(app, ["build", str(directory)]).exit_code == 0
    draft.write_text(draft.read_text(encoding="utf-8") + "\nA later edit.\n", encoding="utf-8")

    result = runner.invoke(app, ["share", str(directory)])
    assert result.exit_code == 1
    assert "older than" in result.output
    assert not (directory / "share").exists()


def test_share_cli_writes_clean_copies_with_json(project: Path):
    draft = _draft(
        project / "workspace" / "generic" / "order-brief",
        **{"output_name": '"Neutral_Brief"'},
    )
    assert runner.invoke(app, ["build", str(draft.parent)]).exit_code == 0

    result = runner.invoke(app, ["share", str(draft.parent), "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["command"] == "share"
    assert payload["ok"] is True
    assert payload["data"]["output"] == "workspace/generic/order-brief/share"
    names = {item["output"].rsplit("/", 1)[-1] for item in payload["data"]["files"]}
    assert names == {"Neutral_Brief.docx", "Neutral_Brief.pdf"}
    assert (draft.parent / "share" / "Neutral_Brief.docx").is_file()
    assert inspect_traces(draft.parent / "share" / "Neutral_Brief.docx") == []


def test_share_check_json_reports_traces_without_changing_the_file(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    source = _docx_with_comments(tmp_path / "traced.docx")
    before = source.read_bytes()

    result = runner.invoke(app, ["share", "--check", str(source), "--json"])
    assert result.exit_code == 1
    payload = json.loads(result.output)
    assert payload["command"] == "share"
    assert payload["ok"] is False
    assert payload["data"]["clean"] is False
    assert payload["data"]["traces"]
    assert all(item["code"] == "share_trace" for item in payload["problems"])
    assert source.read_bytes() == before

    clean = tmp_path / "clean.docx"
    share_copy(source, clean, author="A", title="T", date=DATE)
    checked = runner.invoke(app, ["share", "--check", str(clean), "--json"])
    assert checked.exit_code == 0
    assert json.loads(checked.output)["data"] == {
        "file": "clean.docx",
        "traces": [],
        "clean": True,
    }


def test_publish_share_writes_and_lists_clean_copies(project: Path):
    draft = _draft(
        project / "workspace" / "generic" / "order-brief",
        body=(
            "## Context\n\nThe order service moves from virtual machines to a managed "
            "container platform. The change keeps the same public contract and adds a "
            "rollout plan with a reversible step for every phase.\n"
        ),
        **{"output_name": '"Neutral_Brief"'},
    )
    assert runner.invoke(app, ["build", str(draft.parent)]).exit_code == 0

    result = runner.invoke(app, ["publish", str(draft.parent), "--share", "--json"])
    assert result.exit_code == 0, result.output
    release = project / "published" / "generic" / "order-brief" / "v1"
    assert (release / "share" / "Neutral_Brief.docx").is_file()
    assert (release / "share" / "Neutral_Brief.pdf").is_file()

    metadata = json.loads((release / "release.json").read_text(encoding="utf-8"))
    assert metadata["share"] == [
        "share/Neutral_Brief.docx",
        "share/Neutral_Brief.pdf",
    ]
    manifest = json.loads((release / "manifest.json").read_text(encoding="utf-8"))
    assert "share/Neutral_Brief.docx" in manifest["outputs"]
    sums = (release / "SHA256SUMS.txt").read_text(encoding="utf-8")
    assert "  share/Neutral_Brief.docx" in sums
    assert verify_release(release, root=project).is_valid
