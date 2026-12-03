"""Unit and integration tests for DocForge."""

import pytest
from pathlib import Path
from docforge.models.document import DocumentFrontmatter
from docforge.renderers.base import parse_draft_markdown
from docforge.ingest.extractors import compute_file_sha256, extract_to_markdown
from docforge.ingest.engine import ingest_domain
from docforge.renderers.docx_renderer import DocxRenderer
from docforge.renderers.pdf_renderer import PdfRenderer
from docforge.validate.checker import DocumentValidator
from docforge.publish.manager import ReleaseManager

from support import builtin_templates
from docx import Document

from support import builtin_templates


def test_compute_sha256(tmp_path: Path):
    sample = tmp_path / "sample.txt"
    sample.write_text("Hello DocForge", encoding="utf-8")
    h = compute_file_sha256(sample)
    assert len(h) == 64
    assert h == compute_file_sha256(sample)


def test_docx_extractor_and_builder(tmp_path: Path):
    # 1. Create a minimal docx file
    doc = Document()
    doc.add_heading("Juan Perez", level=1)
    doc.add_paragraph("Senior Solutions Architect")
    p_bullet = doc.add_paragraph(style='List Bullet')
    p_bullet.add_run("15+ years experience")
    
    test_docx = tmp_path / "cv.docx"
    doc.save(str(test_docx))

    # 2. Extract to markdown
    extracted_md = extract_to_markdown(test_docx)
    assert "Juan Perez" in extracted_md
    assert "15+ years experience" in extracted_md

    # 3. Test draft parsing
    draft_md = tmp_path / "draft.md"
    draft_md.write_text(
        "---\n"
        "title: Juan Perez\n"
        "subtitle: Senior Solutions Architect\n"
        "doc_type: curriculum\n"
        "contact:\n"
        "  email: juan@example.com\n"
        "---\n\n"
        "## Resumen Profesional\n\n"
        "Arquitecto con amplia trayectoria en diseño de sistemas.\n\n"
        "- Liderazgo técnico\n"
        "- Optimización de costos\n",
        encoding="utf-8"
    )

    ir = parse_draft_markdown(draft_md)
    assert ir.frontmatter.title == "Juan Perez"
    assert ir.frontmatter.doc_type == "curriculum"

    # 4. Render back to DOCX
    out_docx = tmp_path / "output.docx"
    renderer = DocxRenderer()
    res = renderer.render(ir, out_docx, tmp_path)
    assert res.success is True
    assert out_docx.exists()

    # 5. Render to PDF
    templates_dir = builtin_templates()
    pdf_renderer = PdfRenderer()
    out_pdf = tmp_path / "output.pdf"
    pdf_res = pdf_renderer.render(ir, out_pdf, templates_dir)
    assert pdf_res.success is True
    assert pdf_res.page_count >= 1
    assert out_pdf.exists()


def test_validator_detects_placeholders(tmp_path: Path):
    draft_md = tmp_path / "draft.md"
    draft_md.write_text(
        "---\n"
        "title: Candidate Name\n"
        "doc_type: cover_letter\n"
        "---\n\n"
        "Estimado equipo de [TODO: Empresa],\n\n"
        "Me pongo en contacto con ustedes {{fecha}}.\n",
        encoding="utf-8"
    )

    validator = DocumentValidator()
    report = validator.validate_package(draft_md)
    assert report.is_valid is False
    assert any(issue.rule == "unresolved_placeholders" for issue in report.issues)


def test_publishing_versioning(tmp_path: Path):
    draft_md = tmp_path / "workspace" / "curriculum" / "acme-corp" / "draft.md"
    draft_md.parent.mkdir(parents=True, exist_ok=True)
    draft_md.write_text(
        "---\n"
        "title: Carlos Tevez\n"
        "doc_type: curriculum\n"
        "version_notes: Initial version\n"
        "---\n\n"
        "## Experiencia\n\n"
        "Arquitecto de Software.\n",
        encoding="utf-8"
    )

    # Render files in place
    templates_dir = builtin_templates()
    ir = parse_draft_markdown(draft_md)
    DocxRenderer().render(ir, draft_md.parent / "draft.docx", templates_dir)
    PdfRenderer().render(ir, draft_md.parent / "draft.pdf", templates_dir)

    manager = ReleaseManager(base_dir=tmp_path)
    rel1 = manager.publish_release(draft_md, domain="curriculum")
    assert rel1.name == "v1"
    assert (rel1 / "Carlos_Tevez_CV.docx").exists()
    assert (rel1 / "Carlos_Tevez_CV.pdf").exists()
    assert (rel1 / "release.json").exists()

    # Second release, after a real change
    draft_md.write_text(draft_md.read_text(encoding="utf-8") + "\nNueva experiencia.\n", encoding="utf-8")
    rel2 = manager.publish_release(draft_md, domain="curriculum", notes="Second iteration")
    assert rel2.name == "v2"
    assert (rel2 / "release.json").exists()
