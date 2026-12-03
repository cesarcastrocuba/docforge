"""Tests for PDF OCR and structured extraction (Phase 8b Part A)."""

import shutil
import subprocess
from pathlib import Path

import pytest
import weasyprint
from PIL import Image, ImageDraw, ImageFont
from typer.testing import CliRunner

from docforge.cli import app
from docforge.doctor import check_environment
from docforge.ingest.extractors import extract_text_from_pdf, extract_to_markdown

runner = CliRunner()


def _create_scanned_pdf(output_path: Path, text: str = "ACME CORPORATION INVOICE 12345") -> Path:
    """Create a bitmap-only PDF with no text layer."""
    img = Image.new("RGB", (1600, 400), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", 48)
    except Exception:
        font = None
    draw.text((100, 150), text, fill=(0, 0, 0), font=font)
    img.save(str(output_path), "PDF")
    return output_path


def _create_text_pdf(output_path: Path, html_content: str) -> Path:
    """Create a PDF from HTML using WeasyPrint."""
    weasyprint.HTML(string=html_content).write_pdf(str(output_path))
    return output_path


def test_ocr_on_scanned_pdf(tmp_path):
    scanned_pdf = _create_scanned_pdf(tmp_path / "scanned.pdf", "ACME CORPORATION INVOICE 12345")

    # Without OCR, text extraction returns empty string
    without_ocr = extract_text_from_pdf(scanned_pdf, ocr=False)
    assert without_ocr == ""

    # With OCR, text is extracted
    with_ocr = extract_text_from_pdf(scanned_pdf, ocr=True, ocr_lang="eng")
    assert "ACME CORPORATION" in with_ocr
    assert "12345" in with_ocr


def test_ocr_mixed_pages_preserves_text_layer(tmp_path):
    # Page 1: pure digital text
    p1_pdf = tmp_path / "p1.pdf"
    _create_text_pdf(p1_pdf, "<html><body><p>Digital Page One Authentic Text</p></body></html>")

    # Page 2: scanned image
    p2_pdf = tmp_path / "p2.pdf"
    _create_scanned_pdf(p2_pdf, "SCANNED PAGE TWO 4567")

    # Merge into a 2-page PDF
    import pypdf
    merger = pypdf.PdfWriter()
    merger.append(str(p1_pdf))
    merger.append(str(p2_pdf))
    mixed_pdf = tmp_path / "mixed.pdf"
    with open(mixed_pdf, "wb") as f:
        merger.write(f)

    extracted = extract_text_from_pdf(mixed_pdf, ocr=True, ocr_lang="eng")
    assert "Digital Page One Authentic Text" in extracted
    assert "4567" in extracted


def test_tesseract_missing_reports_clean_error(tmp_path, monkeypatch):
    pdf = _create_scanned_pdf(tmp_path / "scan.pdf")
    monkeypatch.setattr(shutil, "which", lambda cmd: None if cmd == "tesseract" else "/bin/true")

    result = runner.invoke(app, ["convert", str(pdf), "--ocr"])
    assert result.exit_code == 1
    assert "Tesseract OCR is not installed" in result.output
    assert "Traceback" not in result.output


def test_tesseract_language_missing_reports_clean_error(tmp_path):
    pdf = _create_scanned_pdf(tmp_path / "scan.pdf")
    result = runner.invoke(app, ["convert", str(pdf), "--ocr", "--ocr-lang", "nonexistentlang999"])
    assert result.exit_code == 1
    assert "Tesseract language 'nonexistentlang999' is not installed" in result.output
    assert "Traceback" not in result.output


def test_without_options_output_is_identical(tmp_path):
    html = "<html><body><h1>Sample Title</h1><p>Deterministic paragraph body content.</p></body></html>"
    pdf = _create_text_pdf(tmp_path / "doc.pdf", html)

    plain_extract = extract_text_from_pdf(pdf)
    default_extract = extract_text_from_pdf(pdf, ocr=False, structured=False)
    assert plain_extract == default_extract
    assert "Sample Title" in plain_extract


def test_structured_extracts_headings_and_tables(tmp_path):
    html = """<html><body>
<h1>Main Report Title</h1>
<p>Introductory paragraph describing the scope.</p>
<h2>Quarterly Performance</h2>
<table style="width: 100%;">
  <tr><th style="width: 50%; text-align: left;">Quarter</th><th style="width: 50%; text-align: left;">Revenue</th></tr>
  <tr><td>Q1 2026</td><td>$10,000</td></tr>
  <tr><td>Q2 2026</td><td>$15,000</td></tr>
</table>
<p>Concluding remarks regarding future growth.</p>
</body></html>"""
    pdf = _create_text_pdf(tmp_path / "structured.pdf", html)

    md = extract_to_markdown(pdf, structured=True)
    assert "# Main Report Title" in md
    assert "## Quarterly Performance" in md
    assert "| Quarter | Revenue |" in md
    assert "| --- | --- |" in md
    assert "| Q1 2026 | $10,000 |" in md
    assert "| Q2 2026 | $15,000 |" in md
    assert "Introductory paragraph describing the scope." in md
    assert "Concluding remarks regarding future growth." in md


def test_structured_indeterminate_part_emitted_as_plain_text(tmp_path):
    html = """<html><body>
<p>A simple plain paragraph with <b>bold words</b> and <i>italic words</i> inline.</p>
<p>Another normal narrative sentence without tables or heading hierarchy.</p>
</body></html>"""
    pdf = _create_text_pdf(tmp_path / "plain.pdf", html)

    md = extract_to_markdown(pdf, structured=True)
    assert "#" not in md
    assert "|" not in md
    assert "A simple plain paragraph with bold words and italic words inline." in md
    assert "Another normal narrative sentence without tables or heading hierarchy." in md


def test_doctor_lists_tesseract_and_pdftohtml_as_optional():
    env = check_environment()
    binaries = env["system_binaries"]
    assert "tesseract" in binaries
    assert "pdftohtml" in binaries
    assert binaries["tesseract"]["installed"] is True
    assert binaries["pdftohtml"]["installed"] is True


def test_ocr_options_never_reach_other_extractors(tmp_path):
    from docforge.ingest.extractors import extract_to_markdown

    note = tmp_path / "note.txt"
    note.write_text("Hello", encoding="utf-8")
    assert extract_to_markdown(note, ocr=True, ocr_lang="eng", structured=True).strip() == "Hello"


def test_ocr_tool_failure_is_a_clean_error(tmp_path, monkeypatch):
    import subprocess
    from docforge.ingest import extractors

    def fail(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd="pdftoppm", timeout=1)

    monkeypatch.setattr(extractors.subprocess, "run", fail)
    monkeypatch.setattr(extractors.shutil, "which", lambda name: f"/usr/bin/{name}")
    with pytest.raises(RuntimeError, match="OCR failed on page 3"):
        extractors._ocr_page(tmp_path / "x.pdf", 3, "eng")


def _pdfhtml(monkeypatch, xml: str):
    import subprocess
    from docforge.ingest import extractors

    monkeypatch.setattr(extractors.shutil, "which", lambda name: f"/usr/bin/{name}")
    monkeypatch.setattr(
        extractors.subprocess, "run",
        lambda *a, **k: subprocess.CompletedProcess(a, 0, stdout=xml.encode("utf-8"), stderr=b""),
    )
    return extractors


def test_two_columns_of_prose_are_not_a_table(tmp_path, monkeypatch):
    left = "This is a long line of running prose in the left column"
    right = "And this is a long line of running prose in the right one"
    rows = "".join(
        f'<text top="{100 + 14 * i}" left="50" font="0">{left}</text><text top="{100 + 14 * i}" left="320" font="0">{right}</text>'
        for i in range(4)
    )
    xml = f'<pdf2xml><page number="1"><fontspec id="0" size="10"/>{rows}</page></pdf2xml>'
    assert "|" not in _pdfhtml(monkeypatch, xml)._extract_structured_from_pdf(tmp_path / "x.pdf")


def test_wrapped_lines_stay_in_one_paragraph(tmp_path, monkeypatch):
    xml = (
        '<pdf2xml><page number="1"><fontspec id="0" size="10"/>'
        '<text top="100" left="50" font="0">First line</text>'
        '<text top="112" left="50" font="0">second line</text>'
        '<text top="160" left="50" font="0">New paragraph</text>'
        "</page></pdf2xml>"
    )
    assert _pdfhtml(monkeypatch, xml)._extract_structured_from_pdf(tmp_path / "x.pdf") == (
        "First line\nsecond line\n\nNew paragraph"
    )


def test_unreadable_layout_falls_back_to_plain_text(tmp_path, monkeypatch):
    extractors = _pdfhtml(monkeypatch, "<pdf2xml><broken")
    monkeypatch.setattr(extractors, "extract_text_from_pdf", lambda *a, **k: "plain")
    assert extractors._extract_structured_from_pdf(tmp_path / "x.pdf") == "plain"
