"""Tests for long-document core features: document control, TOC depth,
captions, cross-references, annexes, glossary, and section skeletons.
"""

from __future__ import annotations

import base64
import re
import shutil
from pathlib import Path
from typing import Tuple

import pytest
from typer.testing import CliRunner

from docforge.cli import app
from docforge.longdoc.models import DocumentControlData, DocumentControlEntry, LongDocContext
from docforge.longdoc.processor import (
    extract_table_captions_from_markdown,
    inject_glossary_markdown,
    load_glossary_terms,
    parse_document_control,
    process_longdoc_headings_and_captions,
)
from docforge.longdoc.validator import LongDocValidator
from docforge.models.document import DocumentFrontmatter, DocumentIR
from docforge.packs import frontmatter_model
from docforge.profiles import get_profile, load_profiles
from docforge.renderers.base import markdown_to_html, parse_draft_markdown
from docforge.renderers.docx_renderer import DocxRenderer
from docforge.renderers.pdf_renderer import PdfRenderer
from docforge.scaffold import create_document_scaffold
from docforge.validate.checker import DocumentValidator
from docx import Document

runner = CliRunner()
from support import builtin_templates

TEMPLATES_DIR = builtin_templates()
TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


@pytest.fixture
def longdoc_project(tmp_path: Path) -> Path:
    """Disposable project root with templates for long documents."""
    root = tmp_path / "project"
    root.mkdir()
    (root / "workspace" / "proposal" / "nexus-core").mkdir(parents=True)
    (root / "templates").mkdir()
    shutil.copytree(TEMPLATES_DIR, root / "templates", dirs_exist_ok=True)
    (root / "resources").mkdir()
    (root / "resources" / "contact.yaml").write_text(
        "name: María Gómez\nemail: maria@example.com\nphone: '+34 600 111 222'\n",
        encoding="utf-8",
    )
    return root


def _proposal_frontmatter(data: dict) -> DocumentFrontmatter:
    """The merged model a proposal draft is parsed with."""
    return frontmatter_model("proposal").model_validate(data)


def _render_and_process(md: str, fm: DocumentFrontmatter) -> Tuple[str, LongDocContext]:
    profile = get_profile(fm.doc_type)
    md_content, tbl_captions = extract_table_captions_from_markdown(md)
    html_content = markdown_to_html(md_content, geometry="proposal")
    ir = DocumentIR(frontmatter=fm, markdown_content=md)
    proc_html, ctx = process_longdoc_headings_and_captions(
        html_content, ir, profile, table_captions=tbl_captions
    )
    return proc_html, ctx


# ---------------------------------------------------------------------------
# Unit tests: Document Control Parsing
# ---------------------------------------------------------------------------


def test_parse_document_control_empty() -> None:
    assert parse_document_control(None) is None
    assert parse_document_control({}) is None


def test_parse_document_control_populated() -> None:
    data = {
        "version": "1.0",
        "status": "Aprobado",
        "owner": "María Gómez",
        "reviewers": ["Carlos López", "Ana Ruiz"],
        "approvers": ["Directora General"],
        "history": [
            {
                "version": "0.9",
                "date": "2026-10-01",
                "author": "María Gómez",
                "changes": "Borrador preliminar",
            },
            {
                "version": "1.0",
                "date": "2026-10-15",
                "author": "Carlos López",
                "changes": "Versión inicial aprobada",
            },
        ],
    }
    dc = parse_document_control(data)
    assert dc is not None
    assert dc.version == "1.0"
    assert dc.status == "Aprobado"
    assert dc.owner == "María Gómez"
    assert len(dc.reviewers) == 2
    assert len(dc.approvers) == 1
    assert dc.approvers[0] == "Directora General"
    assert len(dc.history) == 2
    assert dc.history[0].version == "0.9"
    assert dc.history[1].changes == "Versión inicial aprobada"


# ---------------------------------------------------------------------------
# Unit tests: Glossary
# ---------------------------------------------------------------------------


def test_load_glossary_terms(tmp_path: Path) -> None:
    yaml_file = tmp_path / "glossary.yaml"
    yaml_file.write_text(
        "terms:\n"
        "  Kafka:\n"
        "    definition: Plataforma distribuida de streaming de eventos.\n"
        "  API:\n"
        "    definition: Interfaz de programación de aplicaciones.\n",
        encoding="utf-8",
    )
    terms = load_glossary_terms(yaml_file)
    assert len(terms) == 2
    # Alphabetical order: API before Kafka
    assert terms[0].term == "API"
    assert terms[1].term == "Kafka"


def test_inject_glossary_markdown(tmp_path: Path) -> None:
    yaml_file = tmp_path / "glossary.yaml"
    yaml_file.write_text(
        "terms:\n"
        "  SLA:\n"
        "    definition: Acuerdo de nivel de servicio.\n",
        encoding="utf-8",
    )
    md = "# Capítulo 1\n\nTexto.\n\n# Anexos\n\n## Anexo 1\n"
    injected = inject_glossary_markdown(md, yaml_file, is_es=True)
    assert "# Glosario" in injected
    assert "| **SLA** | Acuerdo de nivel de servicio. |" in injected
    # Injected before # Anexos
    assert injected.index("# Glosario") < injected.index("# Anexos")


# ---------------------------------------------------------------------------
# Unit tests: Headings, Captions, and Cross-References Processing
# ---------------------------------------------------------------------------


def test_process_longdoc_headings_and_captions_document_numbering() -> None:
    md = (
        "# Introducción {#sec-intro}\n\n"
        "Véase la @fig-arch y la @tbl-rates.\n\n"
        "![Diagrama de Arquitectura](arch.png){#fig-arch}\n\n"
        "| Métrica | Valor |\n"
        "|---|---|\n"
        "| QPS | 5000 |\n"
        ": Rendimiento Estimado {#tbl-rates}\n\n"
        "# Conclusiones {#sec-concl}\n\n"
        "Fin según la @sec-intro.\n"
    )
    fm = _proposal_frontmatter(
        {
            "title": "Test Doc",
            "doc_type": "proposal",
            "client": "Acme Corp",
            "reference": "PROP-01",
            "date": "2026-11-20",
            "valid_until": "2026-12-20",
            "caption_numbering": "document",
            "section_numbering": True,
            "language": "es",
        }
    )
    proc_html, ctx = _render_and_process(md, fm)

    # Document numbering: 1, 2...
    assert len(ctx.lof_items) == 1
    assert ctx.lof_items[0].num == "1"
    assert "Figura 1" in ctx.lof_items[0].label

    assert len(ctx.lot_items) == 1
    assert ctx.lot_items[0].num == "1"
    assert "Tabla 1" in ctx.lot_items[0].label

    # Headings numbered
    assert len(ctx.headings_by_id) >= 2
    assert ctx.headings_by_id["sec-intro"].number == "1."
    assert ctx.headings_by_id["sec-concl"].number == "2."

    # Cross-references replaced in HTML
    assert '<a href="#fig-arch" class="xref">Figura 1</a>' in proc_html
    assert '<a href="#tbl-rates" class="xref">Tabla 1</a>' in proc_html
    assert '<a href="#sec-intro" class="xref">Sección 1</a>' in proc_html


def test_process_longdoc_headings_and_captions_chapter_and_annexes() -> None:
    md = (
        "# Primer Capítulo {#sec-c1}\n\n"
        "En la @fig-flow se ilustra el flujo.\n\n"
        "![Flujo](flow.png){#fig-flow}\n\n"
        "# Segundo Capítulo {#sec-c2}\n\n"
        "En la @fig-detail se amplía el flujo. También el @ann-data.\n\n"
        "![Detalle](detail.png){#fig-detail}\n\n"
        "# Anexos\n\n"
        "# Datos Complementarios {#ann-data}\n\n"
        "En el anexo mostramos la @fig-annex.\n\n"
        "![Esquema Anexo](annex.png){#fig-annex}\n"
    )
    fm = _proposal_frontmatter(
        {
            "title": "Test Doc",
            "doc_type": "proposal",
            "client": "Acme Corp",
            "reference": "PROP-01",
            "date": "2026-11-20",
            "valid_until": "2026-12-20",
            "caption_numbering": "chapter",
            "section_numbering": True,
            "language": "es",
        }
    )
    proc_html, ctx = _render_and_process(md, fm)

    # Chapter 1 figure: 1.1
    fig_flow = ctx.captions_by_id["fig-flow"]
    assert fig_flow.num == "1.1"

    # Chapter 2 figure: 2.1
    fig_detail = ctx.captions_by_id["fig-detail"]
    assert fig_detail.num == "2.1"

    # Annex heading should be Anexo A
    annex_head = ctx.headings_by_id["ann-data"]
    assert annex_head.is_annex
    assert annex_head.annex_letter == "A"
    assert "Anexo A" in annex_head.title

    # Annex figure should be A.1
    fig_annex = ctx.captions_by_id["fig-annex"]
    assert fig_annex.num == "A.1"

    # Cross references
    assert '<a href="#fig-flow" class="xref">Figura 1.1</a>' in proc_html
    assert '<a href="#fig-detail" class="xref">Figura 2.1</a>' in proc_html
    assert '<a href="#ann-data" class="xref">Anexo A</a>' in proc_html
    assert '<a href="#fig-annex" class="xref">Figura A.1</a>' in proc_html


def test_english_localization() -> None:
    md = (
        "# Chapter One {#sec-one}\n\n"
        "See @fig-sample, @tbl-sample and @ann-notes.\n\n"
        "![Sample Image](sample.png){#fig-sample}\n\n"
        "| A | B |\n"
        "|---|---|\n"
        "| 1 | 2 |\n"
        ": Sample Table {#tbl-sample}\n\n"
        "# Appendices\n\n"
        "# Appendix Notes {#ann-notes}\n\n"
        "Notes here.\n"
    )
    fm = _proposal_frontmatter(
        {
            "title": "English Doc",
            "doc_type": "proposal",
            "client": "Acme Corp",
            "reference": "PROP-01",
            "date": "2026-11-20",
            "valid_until": "2026-12-20",
            "language": "en",
            "caption_numbering": "chapter",
            "section_numbering": True,
        }
    )
    proc_html, ctx = _render_and_process(md, fm)

    assert '<a href="#fig-sample" class="xref">Figure 1.1</a>' in proc_html
    assert '<a href="#tbl-sample" class="xref">Table 1.1</a>' in proc_html
    assert '<a href="#ann-notes" class="xref">Annex A</a>' in proc_html


# ---------------------------------------------------------------------------
# Unit tests: LongDocValidator
# ---------------------------------------------------------------------------


def test_validator_xref_unknown(tmp_path: Path) -> None:
    draft = tmp_path / "draft.md"
    draft.write_text(
        "---\n"
        "title: Validated Doc\n"
        "doc_type: generic\n"
        "---\n\n"
        "# Introducción\n\n"
        "Como se ve en la @fig-missing.\n",
        encoding="utf-8",
    )
    ir = parse_draft_markdown(draft)
    validator = LongDocValidator()
    report = validator.validate(ir, tmp_path)
    assert not report.is_valid
    codes = [issue.rule for issue in report.issues]
    assert "xref_unknown" in codes
    issue = next(i for i in report.issues if i.rule == "xref_unknown")
    assert "fig-missing" in issue.message


def test_validator_xref_duplicate(tmp_path: Path) -> None:
    draft = tmp_path / "draft.md"
    draft.write_text(
        "---\n"
        "title: Validated Doc\n"
        "doc_type: generic\n"
        "---\n\n"
        "# Sección Uno {#sec-dup}\n\n"
        "# Sección Dos {#sec-dup}\n",
        encoding="utf-8",
    )
    ir = parse_draft_markdown(draft)
    validator = LongDocValidator()
    report = validator.validate(ir, tmp_path)
    assert not report.is_valid
    codes = [issue.rule for issue in report.issues]
    assert "xref_duplicate" in codes


def test_validator_caption_missing_id(tmp_path: Path) -> None:
    draft = tmp_path / "draft.md"
    draft.write_text(
        "---\n"
        "title: Validated Doc\n"
        "doc_type: generic\n"
        "require_caption_ids: true\n"
        "---\n\n"
        "# Introducción\n\n"
        "![Diagrama sin ID](img.png)\n",
        encoding="utf-8",
    )
    ir = parse_draft_markdown(draft)
    validator = LongDocValidator()
    report = validator.validate(ir, tmp_path)
    assert not report.is_valid
    codes = [issue.rule for issue in report.issues]
    assert "caption_missing_id" in codes


def test_validator_figure_unreferenced(tmp_path: Path) -> None:
    draft = tmp_path / "draft.md"
    draft.write_text(
        "---\n"
        "title: Validated Doc\n"
        "doc_type: generic\n"
        "require_references: true\n"
        "---\n\n"
        "# Introducción\n\n"
        "![Diagrama con ID](img.png){#fig-unused}\n",
        encoding="utf-8",
    )
    ir = parse_draft_markdown(draft)
    validator = LongDocValidator()
    report = validator.validate(ir, tmp_path)
    # Figure unreferenced is a warning, so is_valid remains True
    assert report.is_valid
    codes = [issue.rule for issue in report.issues]
    assert "figure_unreferenced" in codes


def test_validator_section_checks(tmp_path: Path) -> None:
    # Test section_missing and section_empty with proposal profile
    draft = tmp_path / "draft.md"
    draft.write_text(
        "---\n"
        "title: Validated Proposal\n"
        "doc_type: proposal\n"
        "client: Acme Corp\n"
        "reference: REF-01\n"
        "date: 2026-11-20\n"
        "valid_until: 2026-12-20\n"
        "sections_check: true\n"
        "section_order: strict\n"
        "---\n\n"
        "# Resumen Ejecutivo\n\n"
        "# Alcance\n\n"
        "Texto de alcance.\n",
        encoding="utf-8",
    )
    ir = parse_draft_markdown(draft)
    validator = LongDocValidator()
    report = validator.validate(ir, tmp_path)

    codes = [issue.rule for issue in report.issues]
    # Resumen Ejecutivo has no text before Alcance -> section_empty warning
    assert "section_empty" in codes
    # Missing required sections like Solución Propuesta -> section_missing error
    assert "section_missing" in codes


def _empty_sections(tmp_path: Path, body: str) -> list:
    draft = tmp_path / "draft.md"
    draft.write_text(
        "---\ntitle: Choose a store\ndoc_type: adr\nadr_id: 1\nstatus: proposed\n"
        "date: 2026-12-03\ndecision_makers: [Architect]\nlanguage: en\n---\n\n" + body,
        encoding="utf-8",
    )
    report = LongDocValidator().validate(parse_draft_markdown(draft), tmp_path)
    return [issue.message for issue in report.issues if issue.rule == "section_empty"]


def test_a_section_with_text_only_under_its_subsections_is_not_empty(tmp_path: Path) -> None:
    body = (
        "# Pros and Cons of the Options {#sec-pros_and_cons}\n\n"
        "### Option A\n\n- Good, because it is simple.\n\n"
        "### Option B\n\n- Bad, because it is slow.\n"
    )
    assert not any("pros_and_cons" in message for message in _empty_sections(tmp_path, body))


def test_a_section_whose_subsections_are_empty_is_still_empty(tmp_path: Path) -> None:
    body = "# Pros and Cons of the Options {#sec-pros_and_cons}\n\n### Option A\n\n### Option B\n"
    assert any("pros_and_cons" in message for message in _empty_sections(tmp_path, body))


# ---------------------------------------------------------------------------
# Scaffolding: docforge new skeleton generation
# ---------------------------------------------------------------------------


def test_scaffold_proposal_with_sections(tmp_path: Path) -> None:
    (tmp_path / "resources").mkdir(parents=True)
    (tmp_path / "resources" / "contact.yaml").write_text(
        "name: María Gómez\nemail: maria@example.com\nphone: '+34 600 000 000'\n",
        encoding="utf-8",
    )
    paths = create_document_scaffold(
        root=tmp_path,
        slug="sample-bid",
        doc_type="proposal",
        company="Nexus Analytics",
        role="Solución Cloud",
        language="es",
    )
    draft_file = tmp_path / "workspace" / "proposal" / "sample-bid" / "draft.md"
    assert draft_file.exists()
    content = draft_file.read_text(encoding="utf-8")
    assert "# Resumen Ejecutivo" in content
    assert "# Solución Propuesta" in content
    assert "# Presupuesto" in content
    assert "Nexus Analytics" in content


# ---------------------------------------------------------------------------
# End-to-End Build: DOCX & PDF Rendering
# ---------------------------------------------------------------------------


def test_e2e_long_document_docx_and_pdf(longdoc_project: Path) -> None:
    ws_dir = longdoc_project / "workspace" / "proposal" / "nexus-core"
    img_dir = ws_dir / "images"
    img_dir.mkdir(parents=True)
    (img_dir / "arch.png").write_bytes(TINY_PNG)

    glossary_file = ws_dir / "glossary.yaml"
    glossary_file.write_text(
        "terms:\n"
        "  SLA:\n"
        "    definition: Service Level Agreement.\n"
        "  QPS:\n"
        "    definition: Queries Per Second.\n",
        encoding="utf-8",
    )

    draft_md = ws_dir / "draft.md"
    draft_md.write_text(
        "---\n"
        "title: Plataforma Central\n"
        "subtitle: Especificación\n"
        "doc_type: proposal\n"
        "language: es\n"
        "client: Nexus Analytics\n"
        "reference: NEX-01\n"
        "date: 2026-11-20\n"
        "valid_until: 2026-12-31\n"
        "cover_page: true\n"
        "table_of_contents: true\n"
        "toc_depth: 2\n"
        "list_of_figures: true\n"
        "list_of_tables: true\n"
        "caption_numbering: chapter\n"
        "glossary: glossary.yaml\n"
        "document_control:\n"
        "  version: '1.0'\n"
        "  status: Final\n"
        "  owner: María Gómez\n"
        "  history:\n"
        "    - version: '1.0'\n"
        "      date: '2026-11-20'\n"
        "      author: María Gómez\n"
        "      changes: Versión inicial\n"
        "---\n\n"
        "# Resumen Ejecutivo {#sec-exec}\n\n"
        "Resumen del proyecto. Véase la @fig-arch y la @tbl-plan.\n\n"
        "![Arquitectura General](images/arch.png){#fig-arch}\n\n"
        "# Plan de Trabajo {#sec-plan}\n\n"
        "Detalle del plan:\n\n"
        "| Fase | Duración |\n"
        "|---|---|\n"
        "| Fase 1 | 2 semanas |\n"
        ": Fases del Proyecto {#tbl-plan}\n\n"
        "## Subfase Detallada {#sec-sub}\n\n"
        "Detalle de la subfase.\n\n"
        "### Detalle Nivel 3 (No debe estar en TOC depth 2)\n\n"
        "Nivel 3 texto.\n\n"
        "# Anexos\n\n"
        "# Especificaciones Técnicas {#ann-tech}\n\n"
        "Detalles en anexo.\n",
        encoding="utf-8",
    )

    # Build using CLI
    res = runner.invoke(app, ["build", str(ws_dir)])
    assert res.exit_code == 0, res.output

    out_docx = ws_dir / "draft.docx"
    assert out_docx.exists()

    doc = Document(str(out_docx))
    all_text = "\n".join([p.text for p in doc.paragraphs])
    all_tables_text = "\n".join(
        [" ".join([c.text.strip() for c in r.cells]) for t in doc.tables for r in t.rows]
    )

    # Document control table present
    assert "Control del documento" in all_text or "Control del documento" in all_tables_text
    assert "María Gómez" in all_tables_text

    # Captions present in docx
    assert "Figura 1.1" in all_text
    assert "Tabla 2.1" in all_text

    # Cross-references replaced in docx
    assert "Véase la Figura 1.1 y la Tabla 2.1" in all_text

    # Annex heading converted
    assert "Anexo A" in all_text

    out_pdf = ws_dir / "draft.pdf"
    assert out_pdf.exists()

    # DocumentValidator integration check
    validator = DocumentValidator()
    report = validator.validate_package(ws_dir, root=longdoc_project)
    assert report.is_valid


# ---------------------------------------------------------------------------
# Backward compatibility invariant: curriculum / cover letter unchanged
# ---------------------------------------------------------------------------


def test_backward_compatibility_curriculum(longdoc_project: Path) -> None:
    ws_dir = longdoc_project / "workspace" / "curriculum" / "john-doe"
    ws_dir.mkdir(parents=True)
    draft_md = ws_dir / "draft.md"
    draft_md.write_text(
        "---\n"
        "title: John Doe\n"
        "doc_type: curriculum\n"
        "language: en\n"
        "template: modern\n"
        "target_company: Tech Corp\n"
        "target_role: Architect\n"
        "contact:\n"
        "  email: john@example.com\n"
        "  phone: '+1 555-0100'\n"
        "---\n\n"
        "## Summary\n\n"
        "Experienced architect.\n",
        encoding="utf-8",
    )
    ir = parse_draft_markdown(draft_md)
    assert ir.frontmatter.toc_depth is None
    assert ir.frontmatter.caption_numbering is None
    assert ir.frontmatter.document_control is None

    # Processing through longdoc should not modify headings or content
    profile = get_profile("curriculum")
    html_content = markdown_to_html(ir.markdown_content, geometry="cv")
    proc_html, ctx = process_longdoc_headings_and_captions(html_content, ir, profile)
    assert len(ctx.lof_items) == 0
    assert len(ctx.lot_items) == 0
    assert len(ctx.headings_by_id) == 0  # No H1s in curriculum summary
    assert "Experienced architect" in proc_html


def test_glossary_file_fills_the_drafts_own_glossary_section(tmp_path: Path):
    glossary = tmp_path / "glossary.yaml"
    glossary.write_text("glossary:\n  - term: ADR\n    definition: Architecture decision record.\n", encoding="utf-8")
    markdown = "# Risks {#sec-risks}\n\nNone.\n\n# Glossary {#sec-glossary}\n\nTerms used:\n\n# Annexes\n\nMore.\n"
    result = inject_glossary_markdown(markdown, glossary, is_es=False)
    assert result.count("Glossary") == 1
    glossary_part = result.split("# Glossary {#sec-glossary}")[1].split("# Annexes")[0]
    assert "Terms used:" in glossary_part and "| **ADR** | Architecture decision record. |" in glossary_part


def test_glossary_without_its_own_section_still_gets_one(tmp_path: Path):
    glossary = tmp_path / "glossary.yaml"
    glossary.write_text("- term: ADR\n  definition: Architecture decision record.\n", encoding="utf-8")
    markdown = "# Intro\n\nText.\n\n# Annexes\n\nMore.\n"
    result = inject_glossary_markdown(markdown, glossary, is_es=False)
    assert result.index("# Glossary {#sec-glossary}") < result.index("# Annexes")
    assert "| **ADR** | Architecture decision record. |" in result


def test_glossary_file_may_wrap_its_list_under_glossary_or_terms(tmp_path: Path):
    for key in ("glossary", "terms"):
        path = tmp_path / f"{key}.yaml"
        path.write_text(f"{key}:\n  - term: SAD\n    definition: Software architecture document.\n", encoding="utf-8")
        assert [(t.term, t.definition) for t in load_glossary_terms(path)] == [("SAD", "Software architecture document.")]


def test_a_reference_right_after_inline_markup_resolves() -> None:
    """``**Step.** @sec-intro`` puts the reference in the tail of <strong>."""
    md = (
        "# Introduction {#sec-intro}\n\n"
        "**Bold.** @sec-intro first.\n\n"
        "*Italic* @sec-intro second, then @sec-intro third.\n\n"
        "[A link](https://example.org) @sec-intro fourth.\n\n"
        "Code `@sec-intro` stays as written.\n"
    )
    fm = _proposal_frontmatter(
        {
            "title": "Test Doc",
            "doc_type": "proposal",
            "client": "Acme Corp",
            "reference": "PROP-01",
            "date": "2026-11-20",
            "valid_until": "2026-12-20",
            "section_numbering": True,
            "language": "en",
        }
    )
    proc_html, _ = _render_and_process(md, fm)

    assert proc_html.count('class="xref"') == 4
    assert "<code>@sec-intro</code>" in proc_html
    assert re.search(r"<strong>Bold\.</strong> <a [^>]*>[^<]+</a> first\.", proc_html)
    assert re.search(r"second, then <a [^>]*>[^<]+</a> third\.", proc_html)
