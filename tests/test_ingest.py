"""Tests for deterministic ingestion and document extraction utilities."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from docx import Document

from docforge.ingest import extractors
from docforge.ingest.engine import ingest_domain
from docforge.ingest.extractors import (
    compute_file_sha256,
    extract_text_from_docx,
    extract_text_from_pdf,
    extract_text_from_txt,
    extract_to_markdown,
)
from docforge.models.document import IngestManifest


def _write_minimal_pdf(path: Path, text: str) -> None:
    """Create a tiny, valid single-page PDF without third-party PDF writers."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    content = f"BT /F1 14 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>"
        ),
        (
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
            b"/Encoding /WinAnsiEncoding >>"
        ),
        (
            b"<< /Length "
            + str(len(content)).encode()
            + b" >>\nstream\n"
            + content
            + b"\nendstream"
        ),
    ]

    output = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(output))
        output += f"{index} 0 obj\n".encode() + obj + b"\nendobj\n"

    xref_offset = len(output)
    output += f"xref\n0 {len(objects) + 1}\n".encode()
    output += b"0000000000 65535 f \n"
    for offset in offsets[1:]:
        output += f"{offset:010d} 00000 n \n".encode()
    output += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n"
    ).encode()
    path.write_bytes(bytes(output))


def _make_raw_dir(tmp_path: Path, files: dict[str, str]) -> Path:
    raw_dir = tmp_path / "resources" / "curriculum" / "raw"
    raw_dir.mkdir(parents=True)
    for name, content in files.items():
        (raw_dir / name).write_text(content, encoding="utf-8")
    return raw_dir


def test_pdf_extraction_with_cli_or_pypdf(tmp_path: Path):
    pdf_path = tmp_path / "sample.pdf"
    _write_minimal_pdf(pdf_path, "Hello DocForge PDF Extraction")

    text = extract_text_from_pdf(pdf_path)

    assert "Hello DocForge PDF Extraction" in text


def test_pdf_falls_back_to_pypdf_when_cli_is_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    pdf_path = tmp_path / "sample.pdf"
    _write_minimal_pdf(pdf_path, "Fallback PDF Text")
    monkeypatch.setattr(extractors.shutil, "which", lambda _name: None)

    text = extract_text_from_pdf(pdf_path)

    assert "Fallback PDF Text" in text


def test_pdf_cleans_form_feeds_and_excessive_blank_lines(
    monkeypatch: pytest.MonkeyPatch,
):
    class _FakeCompletedProcess:
        stdout = b"Page one\x0cPage two\n\n\n\nEnd   \n"

    monkeypatch.setattr(
        extractors.shutil,
        "which",
        lambda name: "/usr/bin/pdftotext" if name == "pdftotext" else None,
    )
    monkeypatch.setattr(
        extractors.subprocess,
        "run",
        lambda *args, **kwargs: _FakeCompletedProcess(),
    )

    text = extract_text_from_pdf(Path("ignored.pdf"))

    assert text == "Page one\n\nPage two\n\nEnd"
    assert "\x0c" not in text
    assert "\n\n\n" not in text


def test_docx_extracts_headings_lists_and_tables(tmp_path: Path):
    docx_path = tmp_path / "profile.docx"
    document = Document()
    document.add_heading("Candidate Profile", level=1)
    document.add_heading("Experience", level=2)
    document.add_paragraph("Senior solutions architect.")
    document.add_paragraph("Led migration", style="List Bullet")
    document.add_paragraph("Reduced costs", style="List Bullet")

    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Company"
    table.cell(0, 1).text = "Role"
    table.cell(1, 0).text = "Acme | Corp"
    table.cell(1, 1).text = "Architect"
    document.save(str(docx_path))

    markdown = extract_text_from_docx(docx_path)

    assert "# Candidate Profile" in markdown
    assert "## Experience" in markdown
    assert "Senior solutions architect." in markdown
    assert "- Led migration\n- Reduced costs" in markdown
    assert "| Company | Role |" in markdown
    assert "| --- | --- |" in markdown
    assert r"| Acme \| Corp | Architect |" in markdown
    assert (
        markdown.index("# Candidate Profile")
        < markdown.index("## Experience")
        < markdown.index("| Company | Role |")
    )


def test_txt_handles_utf8_bom_and_normalizes_whitespace(tmp_path: Path):
    txt_path = tmp_path / "notes.txt"
    txt_path.write_bytes(
        "\ufeffLine one  \r\n\r\n\r\nLine two\r\n".encode("utf-8")
    )

    text = extract_text_from_txt(txt_path)

    assert text == "Line one\n\nLine two"
    assert not text.startswith("\ufeff")
    assert "\r" not in text


def test_txt_falls_back_to_latin1(tmp_path: Path):
    txt_path = tmp_path / "latin.txt"
    txt_path.write_bytes("Café naïve".encode("latin-1"))

    assert extract_text_from_txt(txt_path) == "Café naïve"


def test_extract_to_markdown_routes_text_and_markdown(tmp_path: Path):
    md_path = tmp_path / "notes.md"
    md_path.write_text("# Title\n\nBody  \n", encoding="utf-8")
    txt_path = tmp_path / "notes.txt"
    txt_path.write_text("Plain text", encoding="utf-8")

    assert extract_to_markdown(md_path) == "# Title\n\nBody"
    assert extract_to_markdown(txt_path) == "Plain text"


def test_extract_to_markdown_rejects_unsupported_suffix(tmp_path: Path):
    csv_path = tmp_path / "data.csv"
    csv_path.write_text("a,b\n1,2\n", encoding="utf-8")

    with pytest.raises(ValueError, match="Unsupported file format"):
        extract_to_markdown(csv_path)


def test_ingest_creates_manifest_and_normalized_markdown(tmp_path: Path):
    raw_dir = _make_raw_dir(
        tmp_path,
        {
            "perfil.txt": "Perfil profesional\n\nExperiencia",
            "notas.md": "# Notas\n\nContenido",
        },
    )

    manifest = ingest_domain("curriculum", base_dir=tmp_path)

    normalized_dir = tmp_path / "resources" / "curriculum" / "normalized"
    manifest_path = normalized_dir / "manifest.json"
    perfil_md = normalized_dir / "perfil.md"
    notas_md = normalized_dir / "notas.md"

    assert manifest.domain == "curriculum"
    assert manifest_path.exists()
    assert perfil_md.exists()
    assert notas_md.exists()
    assert {source.relative_path for source in manifest.sources} == {
        "resources/curriculum/raw/perfil.txt",
        "resources/curriculum/raw/notas.md",
    }

    perfil_text = perfil_md.read_text(encoding="utf-8")
    assert perfil_text.startswith(
        "<!-- AUTO-GENERATED BY DOCFORGE DETERMINISTIC INGEST -->"
    )
    assert "Source: resources/curriculum/raw/perfil.txt" in perfil_text
    assert "Extracted:" in perfil_text
    assert perfil_text.endswith("Perfil profesional\n\nExperiencia\n")

    perfil_source = next(
        source
        for source in manifest.sources
        if source.relative_path.endswith("perfil.txt")
    )
    assert perfil_source.sha256 == compute_file_sha256(raw_dir / "perfil.txt")
    assert perfil_source.size_bytes == (raw_dir / "perfil.txt").stat().st_size
    assert perfil_source.source_format == "txt"
    assert (
        perfil_source.normalized_md_path
        == "resources/curriculum/normalized/perfil.md"
    )
    assert perfil_source.extracted_chars == len(
        "Perfil profesional\n\nExperiencia"
    )

    stored_manifest = IngestManifest.model_validate(
        json.loads(manifest_path.read_text(encoding="utf-8"))
    )
    assert stored_manifest.domain == "curriculum"
    assert len(stored_manifest.sources) == 2


def test_ingest_caches_unchanged_sources(tmp_path: Path):
    raw_dir = _make_raw_dir(tmp_path, {"perfil.txt": "Version one"})
    normalized_dir = tmp_path / "resources" / "curriculum" / "normalized"

    first = ingest_domain("curriculum", base_dir=tmp_path)
    normalized_file = normalized_dir / "perfil.md"
    first_content = normalized_file.read_text(encoding="utf-8")

    old_timestamp = 1_000_000_000
    os.utime(normalized_file, (old_timestamp, old_timestamp))

    second = ingest_domain("curriculum", base_dir=tmp_path)

    assert normalized_file.read_text(encoding="utf-8") == first_content
    assert int(normalized_file.stat().st_mtime) == old_timestamp
    assert second.sources[0].sha256 == first.sources[0].sha256
    assert second.sources[0].extracted_chars == first.sources[0].extracted_chars
    assert compute_file_sha256(raw_dir / "perfil.txt") == first.sources[0].sha256


def test_ingest_reextracts_changed_sources(tmp_path: Path):
    raw_dir = _make_raw_dir(tmp_path, {"perfil.txt": "Version one"})
    first = ingest_domain("curriculum", base_dir=tmp_path)

    (raw_dir / "perfil.txt").write_text(
        "Version two with more content", encoding="utf-8"
    )
    second = ingest_domain("curriculum", base_dir=tmp_path)

    normalized_file = (
        tmp_path / "resources" / "curriculum" / "normalized" / "perfil.md"
    )
    markdown = normalized_file.read_text(encoding="utf-8")

    assert "Version two with more content" in markdown
    assert "Version one" not in markdown
    assert second.sources[0].sha256 != first.sources[0].sha256
    assert second.sources[0].extracted_chars == len(
        "Version two with more content"
    )


def test_ingest_regenerates_missing_normalized_file(tmp_path: Path):
    _make_raw_dir(tmp_path, {"perfil.txt": "Recover me"})
    ingest_domain("curriculum", base_dir=tmp_path)

    normalized_file = (
        tmp_path / "resources" / "curriculum" / "normalized" / "perfil.md"
    )
    normalized_file.unlink()

    ingest_domain("curriculum", base_dir=tmp_path)

    assert normalized_file.exists()
    assert "Recover me" in normalized_file.read_text(encoding="utf-8")
