"""Tests for commercial proposals: profiles, rendering, templates, and validation."""

from __future__ import annotations

import base64
import json
import shutil
import subprocess
import tempfile
import time
import re
from pathlib import Path

import docx
import pypdf
import pytest
from typer.testing import CliRunner

from docforge.cli import app
from docforge.models.document import DocumentIR, DocumentFrontmatter
from docforge.profiles import get_profile, load_profiles
from docforge.publish.manager import ReleaseManager
from docforge.renderers.base import final_output_stem, parse_draft_markdown
from docx import Document
from pypdf import PdfReader
from docforge.renderers.pdf_renderer import PdfRenderer
from docforge.renderers.docx_renderer import DocxRenderer
from docforge.renderers.pdf_renderer import PdfRenderer
from docforge.validate.checker import DocumentValidator
from docforge.validate.proposal import ProposalValidator

from support import builtin_templates

runner = CliRunner()
TEMPLATES_DIR = builtin_templates()
TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


@pytest.fixture
def proposal_project(tmp_path: Path) -> Path:
    """Disposable project root with templates for proposals."""
    root = tmp_path / "project"
    root.mkdir()
    (root / "workspace" / "proposal" / "acme-cloud").mkdir(parents=True)
    (root / "templates").mkdir()
    shutil.copytree(TEMPLATES_DIR, root / "templates", dirs_exist_ok=True)
    return root


def create_proposal_draft(
    draft_dir: Path,
    body: str,
    title: str = "Cloud Migration Services",
    client: str = "Acme Corp",
    reference: str = "PROP-2026-001",
    date: str = "2026-11-08",
    valid_until: str = "2026-12-08",
    **extra_frontmatter,
) -> Path:
    draft_dir.mkdir(parents=True, exist_ok=True)
    draft_file = draft_dir / "draft.md"
    fm_lines = [
        "---",
        f"title: \"{title}\"",
        "doc_type: proposal",
        "template: modern",
        f"client: \"{client}\"",
        f"reference: \"{reference}\"",
        f"date: \"{date}\"",
        f"valid_until: \"{valid_until}\"",
    ]
    # These proposals are written in Spanish; English is the default otherwise.
    if "language" not in extra_frontmatter:
        fm_lines.append("language: es")
    for k, v in extra_frontmatter.items():
        if v is not None:
            fm_lines.append(f"{k}: \"{v}\"")
    fm_lines.append("---\n")
    draft_file.write_text("\n".join(fm_lines) + "\n" + body, encoding="utf-8")
    return draft_file


def _toc_entries(docx_path: Path) -> list[tuple[str, int]]:
    """(title, page) for every cached TOC entry with a page number."""
    document = Document(str(docx_path))
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    entries = []
    for link in document.element.body.iter(f"{w}hyperlink"):
        if not link.get(f"{w}anchor"):
            continue
        texts = [node.text for node in link.iter(f"{w}t")]
        if texts and texts[-1].isdigit():
            entries.append((texts[0], int(texts[-1])))
    return entries


def test_full_proposal_docx_and_pdf_with_cover_toc_numbering_image_table(proposal_project: Path):
    draft_dir = proposal_project / "workspace" / "proposal" / "acme-cloud"
    img_dir = draft_dir / "images"
    img_dir.mkdir(parents=True)
    (img_dir / "architecture.png").write_bytes(TINY_PNG)

    body = """# Introducción

Esta es la introducción de la propuesta comercial.

![Diagrama de Arquitectura](images/architecture.png)

## Alcance del Proyecto

Detalles técnicos y actividades a realizar.

### Entregables Principales

Lista de entregables garantizados.

# Propuesta Económica

A continuación se detalla el presupuesto:

| Concepto | Horas | Tarifa | Total |
| --- | --- | --- | --- |
| Consultoría Cloud | 40 | 50,00 € | 2.000,00 € |
| Implementación | 20 | 50,00 € | 1.000,00 € |
| Total | | | 3.000,00 € |

El importe total de la propuesta es de 3.000,00 €.
"""
    draft = create_proposal_draft(draft_dir, body)
    ir = parse_draft_markdown(draft, root=proposal_project)

    docx_path = draft_dir / "draft.docx"
    pdf_path = draft_dir / "draft.pdf"

    build_res = runner.invoke(app, ["build", str(draft_dir), "--templates", str(proposal_project / "templates")])
    assert build_res.exit_code == 0, build_res.output
    assert docx_path.is_file()
    assert pdf_path.is_file()

    # Validate DOCX structure
    doc = docx.Document(str(docx_path))
    doc_text = "\n".join(p.text for p in doc.paragraphs)
    assert "Cloud Migration Services" in doc_text
    assert "Cliente: Acme Corp" in doc_text
    assert "Referencia: PROP-2026-001" in doc_text
    assert "Índice" in doc_text
    assert "1. Introducción" in doc_text
    assert "1.1. Alcance del Proyecto" in doc_text
    assert "1.1.1. Entregables Principales" in doc_text
    assert "2. Propuesta Económica" in doc_text

    # Validate table in DOCX has repeating header
    assert len(doc.tables) >= 1
    table = doc.tables[0]
    header_tr = table.rows[0]._tr.get_or_add_trPr()
    assert header_tr.find("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}tblHeader") is not None

    # Validate PDF structure
    reader = pypdf.PdfReader(str(pdf_path))
    assert len(reader.pages) >= 3
    page1_text = reader.pages[0].extract_text()
    assert "Cloud Migration Services" in page1_text
    assert "Acme Corp" in page1_text
    assert "PROP-2026-001" in page1_text

    page2_text = reader.pages[1].extract_text()
    assert "Índice" in page2_text
    assert "1. Introducción" in page2_text
    assert "2. Propuesta Económica" in page2_text

    page3_text = reader.pages[2].extract_text()
    assert "1. Introducción" in page3_text
    assert "Consultoría Cloud" in page3_text

    # Package validation passes
    report = DocumentValidator().validate_package(draft, generate_previews=False, root=proposal_project)
    assert report.is_valid, report.issues


def test_missing_required_fields(proposal_project: Path):
    draft_dir = proposal_project / "workspace" / "proposal" / "acme-cloud"
    required = ["client", "reference", "date", "valid_until"]

    for missing_field in required:
        vals = {
            "title": "Proposal",
            "client": "Acme Corp",
            "reference": "REF-01",
            "date": "2026-11-08",
            "valid_until": "2026-12-08",
        }
        del vals[missing_field]

        lines = ["---", "doc_type: proposal", "template: modern"]
        for k, v in vals.items():
            lines.append(f"{k}: \"{v}\"")
        lines.append("---\n\n# Body\nContent.\n")

        draft = draft_dir / "draft.md"
        draft.write_text("\n".join(lines), encoding="utf-8")

        # Parsing or validation fails naming the missing field
        report = DocumentValidator().validate_package(draft, generate_previews=False, root=proposal_project)
        assert not report.is_valid
        issues_str = " ".join(f"{i.rule}: {i.message}" for i in report.issues)
        assert missing_field in issues_str


def test_valid_until_before_date(proposal_project: Path):
    draft_dir = proposal_project / "workspace" / "proposal" / "acme-cloud"
    draft = create_proposal_draft(
        draft_dir,
        "# Section\nText",
        date="2026-11-08",
        valid_until="2026-10-01",
    )
    report = DocumentValidator().validate_package(draft, generate_previews=False, root=proposal_project)
    assert not report.is_valid
    rules = {i.rule for i in report.issues}
    assert "proposal_valid_until_before_date" in rules


def test_image_validation_missing_outside_and_remote(proposal_project: Path):
    draft_dir = proposal_project / "workspace" / "proposal" / "acme-cloud"

    # 1. Missing local image
    draft_missing = create_proposal_draft(draft_dir, "# Sec\n![Missing](images/ghost.png)")
    report = DocumentValidator().validate_package(draft_missing, generate_previews=False, root=proposal_project)
    assert not report.is_valid
    assert any(i.rule == "proposal_image_missing" for i in report.issues)

    # 2. Image outside project
    draft_outside = create_proposal_draft(draft_dir, "# Sec\n![Outside](../../../../etc/passwd.png)")
    report_outside = DocumentValidator().validate_package(draft_outside, generate_previews=False, root=proposal_project)
    assert not report_outside.is_valid
    assert any(i.rule == "proposal_image_outside_project" for i in report_outside.issues)

    # 3. Remote image
    draft_remote = create_proposal_draft(draft_dir, "# Sec\n![Remote](https://example.com/logo.png)")
    report_remote = DocumentValidator().validate_package(draft_remote, generate_previews=False, root=proposal_project)
    assert not report_remote.is_valid
    assert any(i.rule == "proposal_image_remote" for i in report_remote.issues)


def test_weasyprint_network_blocked(proposal_project: Path):
    draft_dir = proposal_project / "workspace" / "proposal" / "acme-cloud"
    draft = create_proposal_draft(draft_dir, "# Sec\n![Remote](https://example.com/test.png)")
    ir = parse_draft_markdown(draft, root=proposal_project)

    pdf_res = PdfRenderer().render(ir, draft_dir / "draft.pdf", proposal_project / "templates")
    # Rendering must fail with network access forbidden
    assert not pdf_res.success
    assert "Network access forbidden" in (pdf_res.error_message or "")


def test_table_totals_european_format_correct_and_incorrect(proposal_project: Path):
    draft_dir = proposal_project / "workspace" / "proposal" / "acme-cloud"

    # Correct European format
    body_correct = """# Presupuesto
| Concepto | Subtotal |
| --- | --- |
| Servicio A | 1.200,50 € |
| Servicio B | 800,00 € |
| Total | 2.000,50 € |
"""
    draft_ok = create_proposal_draft(draft_dir, body_correct)
    report_ok = DocumentValidator().validate_package(draft_ok, generate_previews=False, root=proposal_project)
    assert not any(i.rule == "proposal_table_total_mismatch" for i in report_ok.issues)

    # Incorrect European format
    body_bad = """# Presupuesto
| Concepto | Subtotal |
| --- | --- |
| Servicio A | 1.200,50 € |
| Servicio B | 800,00 € |
| Total | 3.500,00 € |
"""
    draft_bad = create_proposal_draft(draft_dir, body_bad)
    report_bad = DocumentValidator().validate_package(draft_bad, generate_previews=False, root=proposal_project)
    assert not report_bad.is_valid
    assert any(i.rule == "proposal_table_total_mismatch" for i in report_bad.issues)


def test_table_totals_english_format_correct_and_incorrect(proposal_project: Path):
    draft_dir = proposal_project / "workspace" / "proposal" / "acme-cloud"

    # Correct English format
    body_correct = """# Pricing
| Concept | Cost |
| --- | --- |
| Work A | $1,200.50 |
| Work B | $800.00 |
| Total | $2,000.50 |
"""
    draft_ok = create_proposal_draft(draft_dir, body_correct, language="en")
    report_ok = DocumentValidator().validate_package(draft_ok, generate_previews=False, root=proposal_project)
    assert not any(i.rule == "proposal_table_total_mismatch" for i in report_ok.issues)

    # Incorrect English format
    body_bad = """# Pricing
| Concept | Cost |
| --- | --- |
| Work A | $1,200.50 |
| Work B | $800.00 |
| Total | $2,500.00 |
"""
    draft_bad = create_proposal_draft(draft_dir, body_bad, language="en")
    report_bad = DocumentValidator().validate_package(draft_bad, generate_previews=False, root=proposal_project)
    assert not report_bad.is_valid
    assert any(i.rule == "proposal_table_total_mismatch" for i in report_bad.issues)


def test_text_total_mismatch_with_table(proposal_project: Path):
    draft_dir = proposal_project / "workspace" / "proposal" / "acme-cloud"
    body = """# Presupuesto
| Concepto | Coste |
| --- | --- |
| Servicio | 3.000,00 € |
| Total | 3.000,00 € |

El importe total de la propuesta asciende a 4.500,00 €.
"""
    draft = create_proposal_draft(draft_dir, body)
    report = DocumentValidator().validate_package(draft, generate_previews=False, root=proposal_project)
    assert not report.is_valid
    assert any(i.rule == "proposal_text_total_mismatch" for i in report.issues)


def test_indeterminate_financial_cases_only_warn(proposal_project: Path):
    draft_dir = proposal_project / "workspace" / "proposal" / "acme-cloud"
    body = """# Presupuesto
| Concepto | Coste |
| --- | --- |
| Servicio | A convenir |
| Total | 3.000,00 € |

El importe total dependerá del volumen final contratado.
"""
    draft = create_proposal_draft(draft_dir, body)
    runner.invoke(app, ["build", str(draft_dir), "--templates", str(proposal_project / "templates")])
    report = DocumentValidator().validate_package(draft, generate_previews=False, root=proposal_project)
    assert report.is_valid
    warning_rules = {i.rule for i in report.issues if i.level == "warning"}
    assert "proposal_table_total_indeterminate" in warning_rules
    assert "proposal_text_total_indeterminate" in warning_rules


def test_custom_base_docx_preserves_header_and_footer(proposal_project: Path):
    custom_template_path = proposal_project / "custom_base.docx"
    doc_custom = docx.Document()
    sec = doc_custom.sections[0]
    header_p = sec.header.paragraphs[0]
    header_p.text = "ACME PROPRIETARY ENTERPRISE HEADER"
    footer_p = sec.footer.paragraphs[0]
    footer_p.text = "ACME PROPRIETARY FOOTER"
    doc_custom.save(str(custom_template_path))

    # Create project profile pointing to custom_base.docx
    (proposal_project / "profiles").mkdir()
    (proposal_project / "profiles" / "proposal.yaml").write_text(
        "docx:\n  base_docx: custom_base.docx\n", encoding="utf-8"
    )

    draft_dir = proposal_project / "workspace" / "proposal" / "acme-cloud"
    draft = create_proposal_draft(draft_dir, "# Introducción\nTexto de la propuesta.")
    ir = parse_draft_markdown(draft, root=proposal_project)

    output_docx = draft_dir / "draft.docx"
    res = DocxRenderer().render(ir, output_docx, proposal_project / "templates")
    assert res.success

    rendered_doc = docx.Document(str(output_docx))
    header_text = rendered_doc.sections[0].header.paragraphs[0].text
    footer_text = rendered_doc.sections[0].footer.paragraphs[0].text
    assert "ACME PROPRIETARY ENTERPRISE HEADER" in header_text
    assert "ACME PROPRIETARY FOOTER" in footer_text


def test_proposal_docx_deterministic(proposal_project: Path):
    draft_dir = proposal_project / "workspace" / "proposal" / "acme-cloud"
    draft = create_proposal_draft(draft_dir, "# Introducción\nTexto de prueba.")
    ir = parse_draft_markdown(draft, root=proposal_project)

    out1 = draft_dir / "first.docx"
    out2 = draft_dir / "second.docx"

    DocxRenderer().render(ir, out1, proposal_project / "templates")
    time.sleep(2.1)
    DocxRenderer().render(ir, out2, proposal_project / "templates")

    assert out1.read_bytes() == out2.read_bytes()
    if shutil.which("soffice"):
        assert _toc_entries(out1) and _toc_entries(out1) == _toc_entries(out2)


def test_publish_proposal(proposal_project: Path):
    draft_dir = proposal_project / "workspace" / "proposal" / "acme-cloud"
    draft = create_proposal_draft(draft_dir, "# Introducción\nTexto de la propuesta.")
    ir = parse_draft_markdown(draft, root=proposal_project)

    # Render docx and pdf so release has artifacts to copy
    DocxRenderer().render(ir, draft_dir / "draft.docx", proposal_project / "templates")
    PdfRenderer().render(ir, draft_dir / "draft.pdf", proposal_project / "templates")

    manager = ReleaseManager(base_dir=proposal_project)
    release_dir = manager.publish_release(draft, notes="Initial commercial proposal")

    assert release_dir.is_dir()
    assert "published/proposal/acme-cloud/v1" in str(release_dir)

    stem = final_output_stem(ir.frontmatter, ir.profile)
    assert "Propuesta" in stem
    assert "Acme_Corp" in stem

    assert (release_dir / f"{stem}.docx").is_file()
    assert (release_dir / f"{stem}.pdf").is_file()
    assert (release_dir / "draft.md").is_file()

    meta = json.loads((release_dir / "release.json").read_text(encoding="utf-8"))
    assert meta["domain"] == "proposal"
    assert meta["document_type"] == "proposal"
    assert meta["version"] == "v1"


def test_cv_and_cover_letter_do_not_activate_proposal_rules(proposal_project: Path):
    cv_dir = proposal_project / "workspace" / "curriculum" / "test-cv"
    cv_dir.mkdir(parents=True)
    cv_draft = cv_dir / "draft.md"
    cv_draft.write_text(
        "---\n"
        "title: \"Jane Doe\"\n"
        "doc_type: curriculum\n"
        "template: modern\n"
        "target_company: \"Acme\"\n"
        "contact:\n"
        "  email: \"jane@example.com\"\n"
        "  phone: \"+34 600 000 000\"\n"
        "---\n\n"
        "## Resumen Profesional\n"
        "10 años de experiencia.\n",
        encoding="utf-8",
    )
    ir = parse_draft_markdown(cv_draft, root=proposal_project)
    assert ir.profile.checks.proposal is False

    # ProposalValidator does not add any issues for CV
    report = DocumentValidator().validate_package(cv_draft, generate_previews=False, root=proposal_project)
    assert not any(i.rule.startswith("proposal_") for i in report.issues)


def test_libreoffice_conversion_no_blank_pages_no_empty_toc(proposal_project: Path):
    draft_dir = proposal_project / "workspace" / "proposal" / "acme-cloud"
    body = """# Resumen Ejecutivo

Este es el resumen ejecutivo del proyecto de transformación digital.

# Arquitectura Propuesta

Detalles de los componentes técnicos.

## Módulos Principales

Descripción de módulos.

# Presupuesto y Cronograma

A continuación se presenta el presupuesto consolidado:

| Concepto | Horas | Precio | Total |
| --- | --- | --- | --- |
| Diseño | 20 | 50 € | 1.000 € |
| Desarrollo | 40 | 50 € | 2.000 € |
| Total | | | 3.000 € |

El importe total es de 3.000 €.
"""
    draft = create_proposal_draft(draft_dir, body)
    ir = parse_draft_markdown(draft, root=proposal_project)

    docx_path = draft_dir / "proposal.docx"
    res = DocxRenderer().render(ir, docx_path, proposal_project / "templates")
    assert res.success

    # Convert to PDF with LibreOffice
    subprocess.run(
        ["soffice", "--headless", "--convert-to", "pdf", str(docx_path), "--outdir", str(draft_dir)],
        check=True,
    )
    pdf_converted = draft_dir / "proposal.pdf"
    assert pdf_converted.is_file()

    reader = pypdf.PdfReader(str(pdf_converted))
    assert len(reader.pages) >= 3

    # Check each page is non-empty (no blank pages)
    for idx, page in enumerate(reader.pages):
        text = (page.extract_text() or "").strip()
        assert len(text) > 30, f"Page {idx+1} is empty or suspiciously small ({len(text)} chars)"

    # Page 2 must contain the TOC entries
    toc_text = (reader.pages[1].extract_text() or "").strip()
    assert "Índice" in toc_text
    assert "Resumen Ejecutivo" in toc_text
    assert "Arquitectura Propuesta" in toc_text
    assert "Presupuesto y Cronograma" in toc_text


def _rules(project: Path, body: str) -> set:
    draft_dir = project / "workspace" / "proposal" / "acme-cloud"
    draft = create_proposal_draft(draft_dir, body)
    report = DocumentValidator().validate_package(draft, generate_previews=False, root=project)
    return {issue.rule for issue in report.issues}


def test_subtotal_and_tax_rows_add_up(proposal_project: Path):
    body = """# Presupuesto

| Concepto | Importe |
| --- | --- |
| Servicio A | 600,00 € |
| Servicio B | 400,00 € |
| Subtotal | 1.000,00 € |
| IVA 21 | 210,00 € |
| Total | 1.210,00 € |

El importe total asciende a 1.210,00 €.
"""
    rules = _rules(proposal_project, body)
    assert not rules & {"proposal_table_total_mismatch", "proposal_text_total_mismatch"}


def test_wrong_subtotal_is_an_error(proposal_project: Path):
    body = """# Presupuesto

| Concepto | Importe |
| --- | --- |
| Servicio A | 600,00 € |
| Subtotal | 1.000,00 € |
| IVA | 210,00 € |
| Total | 1.210,00 € |
"""
    assert "proposal_table_total_mismatch" in _rules(proposal_project, body)


def test_discount_rows_subtract(proposal_project: Path):
    body = """# Budget

| Item | Amount |
| --- | --- |
| Service | 1,000.00 |
| Discount | -100.00 |
| Total | 900.00 |
"""
    assert "proposal_table_total_mismatch" not in _rules(proposal_project, body)


def test_percent_row_makes_the_total_indeterminate(proposal_project: Path):
    body = """# Budget

| Item | Amount |
| --- | --- |
| Service | 1,000.00 |
| VAT | 21% |
| Total | 1,210.00 |
"""
    rules = _rules(proposal_project, body)
    assert "proposal_table_total_mismatch" not in rules
    assert "proposal_table_total_indeterminate" in rules


def test_a_row_about_something_total_is_not_a_total(proposal_project: Path):
    body = """# Budget

| Item | Amount |
| --- | --- |
| Total cost of ownership workshop for the team | 500.00 |
| Service | 500.00 |
| Total | 1,000.00 |
"""
    assert "proposal_table_total_mismatch" not in _rules(proposal_project, body)


def test_bare_numbers_near_the_word_total_are_not_amounts(proposal_project: Path):
    body = """# Budget

| Item | Amount |
| --- | --- |
| Service | 1,000.00 |
| Total | 1,000.00 |

The total of 3 phases takes 12 weeks and comes to 1,000.00 EUR.
"""
    assert "proposal_text_total_mismatch" not in _rules(proposal_project, body)


def test_docx_bookmarks_and_toc_are_valid_for_word(proposal_project: Path):
    draft_dir = proposal_project / "workspace" / "proposal" / "acme-cloud"
    draft = create_proposal_draft(draft_dir, "# Uno\n\nTexto.\n\n## Dos\n\nTexto.\n")
    output = draft_dir / "draft.docx"
    assert DocxRenderer().render(parse_draft_markdown(draft, root=proposal_project), output, proposal_project / "templates").success
    document = Document(str(output))
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    body = document.element.body
    starts = list(body.iter(f"{w}bookmarkStart"))
    assert starts and all(item.get(f"{w}id").isdigit() for item in starts)
    assert len({item.get(f"{w}id") for item in starts}) == len(starts)
    assert all("-" not in item.get(f"{w}name") for item in starts)
    for paragraph in body.iter(f"{w}p"):
        children = [child.tag for child in paragraph]
        assert f"{w}pPr" not in children[1:]
    instruction = "".join(item.text for item in body.iter(f"{w}instrText"))
    hyperlinks = list(body.iter(f"{w}hyperlink"))
    assert hyperlinks
    if shutil.which("soffice"):
        # Page numbers were filled from a real conversion, so the field no longer hides them.
        assert " \\n " not in instruction
        assert any(tab.get(f"{w}leader") == "dot" for tab in body.iter(f"{w}tab"))
        for link in hyperlinks:
            assert list(link.iter(f"{w}tab"))
            texts = [node.text for node in link.iter(f"{w}t")]
            assert texts[-1].isdigit() and int(texts[-1]) > 0
    else:
        # Without LibreOffice the DOCX keeps the old cached TOC with no page numbers.
        assert " \\n " in instruction
        assert not any(list(link.iter(f"{w}tab")) for link in hyperlinks)


@pytest.mark.skipif(shutil.which("soffice") is None, reason="LibreOffice is required for TOC page numbers")
def test_docx_toc_page_numbers_are_real_and_match_conversion(proposal_project: Path):
    draft_dir = proposal_project / "workspace" / "proposal" / "acme-cloud"
    filler = (
        "Este párrafo rellena la página con contenido suficiente para empujar el siguiente título. " * 120
    )
    body = f"# Uno\n\n{filler}\n\n# Dos\n\n{filler}\n\n# Tres\n\nTexto final.\n"
    draft = create_proposal_draft(draft_dir, body)
    output = draft_dir / "draft.docx"
    result = DocxRenderer().render(parse_draft_markdown(draft, root=proposal_project), output, proposal_project / "templates")
    assert result.success, result.error_message

    entries = _toc_entries(output)
    assert len(entries) == 3
    assert all(page > 0 for _, page in entries)
    assert entries[1][1] > entries[0][1], "the second title should be on a later page"

    with tempfile.TemporaryDirectory(prefix="docforge-toc-check-") as tmp:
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
        pages = [page.extract_text() or "" for page in PdfReader(str(workdir / "draft.pdf")).pages]

    for title, page in entries:
        normalized = " ".join(title.split()).casefold()
        assert normalized in " ".join(pages[page - 1].split()).casefold()

    toc_text = " ".join(pages[1].split())
    assert "1. Uno" in toc_text
    assert re.search(r"1\. Uno[ .]*\d+", toc_text), toc_text


def test_docx_toc_without_soffice_keeps_the_previous_output(proposal_project: Path, monkeypatch):
    real_which = shutil.which
    monkeypatch.setattr(
        "docforge.renderers.docx_renderer.shutil.which",
        lambda name: None if name == "soffice" else real_which(name),
    )
    draft_dir = proposal_project / "workspace" / "proposal" / "acme-cloud"
    draft = create_proposal_draft(draft_dir, "# Uno\n\nTexto.\n\n# Dos\n\nTexto.\n")
    output = draft_dir / "draft.docx"
    result = DocxRenderer().render(parse_draft_markdown(draft, root=proposal_project), output, proposal_project / "templates")

    assert result.success, result.error_message
    assert result.warnings
    assert "soffice" in result.warnings[0]
    assert _toc_entries(output) == []

    document = Document(str(output))
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    instruction = "".join(item.text for item in document.element.body.iter(f"{w}instrText"))
    assert " \\n " in instruction
    hyperlinks = list(document.element.body.iter(f"{w}hyperlink"))
    assert hyperlinks and not any(list(link.iter(f"{w}tab")) for link in hyperlinks)


def test_numbering_follows_the_profile_flag(proposal_project: Path):
    (proposal_project / "profiles").mkdir()
    (proposal_project / "profiles" / "proposal.yaml").write_text("section_numbering: false\n", encoding="utf-8")
    draft_dir = proposal_project / "workspace" / "proposal" / "acme-cloud"
    draft = create_proposal_draft(draft_dir, "# Alcance\n\nTexto.\n")
    output = draft_dir / "draft.docx"
    assert DocxRenderer().render(parse_draft_markdown(draft, root=proposal_project), output, proposal_project / "templates").success
    texts = [paragraph.text for paragraph in Document(str(output)).paragraphs]
    assert "Alcance" in texts and "1. Alcance" not in texts


def test_pdf_index_shows_real_page_numbers(proposal_project: Path):
    draft_dir = proposal_project / "workspace" / "proposal" / "acme-cloud"
    draft = create_proposal_draft(draft_dir, "# Uno\n\nTexto.\n\n# Dos\n\nTexto.\n")
    output = draft_dir / "draft.pdf"
    ir = parse_draft_markdown(draft, root=proposal_project)
    assert PdfRenderer().render(ir, output, proposal_project / "templates").success
    index_page = PdfReader(str(output)).pages[1].extract_text()
    assert re.search(r"1\. Uno[ .]*3\b", index_page), index_page


def test_two_column_proposal_docx(proposal_project: Path):
    from docx.oxml.ns import qn

    draft_dir = proposal_project / "workspace" / "proposal" / "acme-cloud"
    draft = create_proposal_draft(
        draft_dir,
        "# Executive Overview\n\nDetailed column narrative text.\n\n# Technical Architecture\n\nSystem design details.",
        template="two-column",
    )
    output = draft_dir / "draft.docx"
    ir = parse_draft_markdown(draft, root=proposal_project)
    res = DocxRenderer().render(ir, output, proposal_project / "templates")
    assert res.success, res.error_message

    doc = Document(str(output))
    assert len(doc.sections) == 2
    # Section 1 is cover + TOC (single column)
    sect1_cols = doc.sections[0]._sectPr.find(qn("w:cols"))
    assert sect1_cols is None or sect1_cols.get(qn("w:num")) in (None, "1")
    # Section 2 is body (two columns)
    sect2_cols = doc.sections[1]._sectPr.find(qn("w:cols"))
    assert sect2_cols is not None
    assert sect2_cols.get(qn("w:num")) == "2"
    assert sect2_cols.get(qn("w:space")) == "720"
    children = [child.tag for child in doc.sections[1]._sectPr]
    if qn("w:docGrid") in children:
        assert children.index(qn("w:cols")) < children.index(qn("w:docGrid"))


def test_two_column_proposal_pdf(proposal_project: Path):
    draft_dir = proposal_project / "workspace" / "proposal" / "acme-cloud"
    draft = create_proposal_draft(
        draft_dir,
        "# Executive Overview\n\nDetailed column narrative text.\n\n# Technical Architecture\n\nSystem design details.",
        template="two-column",
    )
    output = draft_dir / "draft.pdf"
    ir = parse_draft_markdown(draft, root=proposal_project)
    res = PdfRenderer().render(ir, output, proposal_project / "templates")
    assert res.success, res.error_message
    assert output.exists() and output.stat().st_size > 0


def test_two_column_rejected_in_cv_and_letter(proposal_project: Path):
    from docforge.renderers.base import DraftError

    # Curriculum rejection
    cv_dir = proposal_project / "workspace" / "curriculum" / "test-cv"
    cv_dir.mkdir(parents=True, exist_ok=True)
    cv_draft = cv_dir / "draft.md"
    cv_draft.write_text(
        "---\ntitle: 'Jane Doe'\ndoc_type: 'curriculum'\ntemplate: 'two-column'\n---\n## Resumen\nTexto",
        encoding="utf-8",
    )
    with pytest.raises(DraftError) as exc_cv:
        parse_draft_markdown(cv_draft, root=proposal_project)
    assert "two-column" in str(exc_cv.value)
    assert "curriculum" in str(exc_cv.value)

    # Cover letter rejection
    cl_dir = proposal_project / "workspace" / "cover_letter" / "test-cl"
    cl_dir.mkdir(parents=True, exist_ok=True)
    cl_draft = cl_dir / "draft.md"
    cl_draft.write_text(
        "---\ntitle: 'Jane Doe'\ndoc_type: 'cover_letter'\ntemplate: 'two-column'\n---\nEstimados señores:\nTexto",
        encoding="utf-8",
    )
    with pytest.raises(DraftError) as exc_cl:
        parse_draft_markdown(cl_draft, root=proposal_project)
    assert "two-column" in str(exc_cl.value)
    assert "cover_letter" in str(exc_cl.value)



def test_two_column_table_fits_inside_its_column(proposal_project: Path):
    draft_dir = proposal_project / "workspace" / "proposal" / "acme-cloud"
    draft = create_proposal_draft(
        draft_dir, "# Coste\n\n| Concepto | Importe |\n| --- | --- |\n| Fase | 10 € |\n", template="two-column"
    )
    output = draft_dir / "draft.docx"
    ir = parse_draft_markdown(draft, root=proposal_project)
    assert DocxRenderer().render(ir, output, proposal_project / "templates").success
    doc = Document(str(output))
    section = doc.sections[-1]
    column = (section.page_width - section.left_margin - section.right_margin) // 2
    assert sum(col.width for col in doc.tables[0].columns) <= column
