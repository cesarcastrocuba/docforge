"""Tests for the architecture pack: ADR and SAD document types."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from docforge import api
from docforge.longdoc.validator import LongDocValidator
from docforge.models.document import ValidationReport
from docforge.packs import (
    clear_cache,
    doc_types,
    frontmatter_model,
    load_packs,
    pack_fields,
    pack_for,
)
from docforge.packs.architecture.adr_registry import next_adr_id
from docforge.packs.architecture.checks import (
    build_adr_index_table,
    check_adr,
    check_sad,
    expand_adr_index,
)
from docforge.packs.architecture.fields import AdrFields, SadFields
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


def test_pack_discovery():
    packs = {p.name: p for p in load_packs()}
    assert "architecture" in packs
    arch = packs["architecture"]
    assert "adr" in arch.doc_types
    assert "sad" in arch.doc_types
    assert arch.default_doc_type == "sad"
    assert pack_for("adr").name == "architecture"
    assert pack_for("sad").name == "architecture"
    all_types = doc_types()
    assert "adr" in all_types
    assert "sad" in all_types
    assert "arch-review" in all_types
    assert "threat-model" in all_types
    assert pack_for("threat-model").name == "security"


def test_frontmatter_fields_adr():
    # Valid ADR fields
    valid_data = {
        "adr_id": 1,
        "status": "accepted",
        "deciders": ["Jane Doe"],
        "tags": ["database", "storage"],
    }
    model = AdrFields.model_validate(valid_data)
    assert model.adr_id == 1
    assert model.status == "accepted"

    # All 5 statuses valid
    for st in ["proposed", "accepted", "rejected", "deprecated", "superseded"]:
        m = AdrFields.model_validate({"adr_id": 2, "status": st})
        assert m.status == st

    # Invalid status
    with pytest.raises(ValidationError):
        AdrFields.model_validate({"adr_id": 3, "status": "approved"})

    # Missing required adr_id
    with pytest.raises(ValidationError):
        AdrFields.model_validate({"status": "accepted"})

    # Unknown field rejected (extra='forbid')
    with pytest.raises(ValidationError):
        AdrFields.model_validate({"adr_id": 1, "status": "accepted", "unknown_field": "val"})

    # pack_fields returns AdrFields
    fields_cls = pack_fields("adr")
    assert fields_cls is not None
    assert fields_cls.__name__ == "AdrFields"

    # Merged frontmatter model includes both DocumentFrontmatter and AdrFields
    merged = frontmatter_model("adr")
    assert {"title", "doc_type", "adr_id", "status", "date"} <= set(merged.model_fields)
    full_valid = {
        "title": "Use PostgreSQL",
        "doc_type": "adr",
        "adr_id": 1,
        "status": "accepted",
        "date": "2026-11-20",
    }
    instance = merged.model_validate(full_valid)
    assert instance.title == "Use PostgreSQL"
    assert instance.adr_id == 1
    assert instance.date == "2026-11-20"


def test_frontmatter_fields_sad():
    # Valid SAD fields
    valid_data = {
        "system": "Retail Core",
        "version": "1.0.0",
        "status": "draft",
        "owner": "Architecture Team",
    }
    model = SadFields.model_validate(valid_data)
    assert model.system == "Retail Core"
    assert model.version == "1.0.0"

    # Unknown field rejected (e.g. adr_id)
    with pytest.raises(ValidationError):
        SadFields.model_validate({"system": "Retail", "adr_id": 1})

    # pack_fields returns SadFields
    fields_cls = pack_fields("sad")
    assert fields_cls is not None
    assert fields_cls.__name__ == "SadFields"

    # Merged frontmatter model includes both DocumentFrontmatter and SadFields
    merged = frontmatter_model("sad")
    assert {"title", "doc_type", "system", "version", "status", "owner"} <= set(merged.model_fields)
    full_valid = {
        "title": "Retail Platform SAD",
        "doc_type": "sad",
        "system": "Retail Core",
        "version": "1.0.0",
        "status": "draft",
        "owner": "Architecture Team",
    }
    instance = merged.model_validate(full_valid)
    assert instance.system == "Retail Core"


def test_adr_id_allocation(tmp_path: Path):
    # Empty workspace -> 1
    assert next_adr_id(tmp_path) == 1

    # First ADR scaffold
    scaffold1 = create_document_scaffold(tmp_path, "use-postgresql", doc_type="adr")
    draft1_path = scaffold1[0]
    assert draft1_path.parent.name == "0001-use-postgresql"
    assert draft1_path.is_file()
    assert "adr_id: 1" in draft1_path.read_text(encoding="utf-8")

    # Second ADR scaffold
    assert next_adr_id(tmp_path) == 2
    scaffold2 = create_document_scaffold(tmp_path, "event-driven", doc_type="adr")
    draft2_path = scaffold2[0]
    assert draft2_path.parent.name == "0002-event-driven"
    assert draft2_path.is_file()
    assert "adr_id: 2" in draft2_path.read_text(encoding="utf-8")

    assert next_adr_id(tmp_path) == 3


def test_new_adr_prints_the_numbered_folder_to_build(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    from typer.testing import CliRunner

    from docforge.cli import app

    (tmp_path / "resources").mkdir()
    (tmp_path / "workspace").mkdir()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("COLUMNS", "200")

    result = CliRunner().invoke(app, ["new", "use-postgresql", "--type", "adr", "--lang", "en"])

    assert result.exit_code == 0, result.output
    assert "docforge build workspace/adr/0001-use-postgresql/" in result.output
    assert "workspace/adr/use-postgresql/" not in result.output


def test_check_adr_superseded_link(tmp_path: Path):
    # Error when status: superseded lacks superseded_by
    draft_file = tmp_path / "draft.md"
    draft_file.write_text(
        "---\n"
        "title: Old DB Decision\n"
        "doc_type: adr\n"
        "adr_id: 1\n"
        "status: superseded\n"
        "date: '2026-11-20'\n"
        "---\n\n"
        "## Context and Problem Statement\nSome context.\n",
        encoding="utf-8",
    )
    ir = parse_draft_markdown(draft_file)
    report = ValidationReport(target_path=draft_file, is_valid=True)
    check_adr(ir, root=tmp_path, report=report)
    assert not report.is_valid
    codes = [issue.rule for issue in report.issues]
    assert "adr_superseded_link" in codes

    # Pass when superseded_by is provided
    draft_file_ok = tmp_path / "draft_ok.md"
    draft_file_ok.write_text(
        "---\n"
        "title: Old DB Decision\n"
        "doc_type: adr\n"
        "adr_id: 1\n"
        "status: superseded\n"
        "superseded_by: 2\n"
        "date: '2026-11-20'\n"
        "---\n\n"
        "## Context and Problem Statement\nSome context.\n",
        encoding="utf-8",
    )
    ir_ok = parse_draft_markdown(draft_file_ok)
    report_ok = ValidationReport(target_path=draft_file_ok, is_valid=True)
    check_adr(ir_ok, root=tmp_path, report=report_ok)
    assert "adr_superseded_link" not in [issue.rule for issue in report_ok.issues]


def test_check_adr_option_chosen(tmp_path: Path):
    # Pass when outcome names one of the considered options
    draft_file_ok = tmp_path / "draft_ok.md"
    draft_file_ok.write_text(
        "---\n"
        "title: DB Choice\n"
        "doc_type: adr\n"
        "adr_id: 1\n"
        "status: accepted\n"
        "date: '2026-11-20'\n"
        "---\n\n"
        "## Considered Options\n"
        "### Option 1: PostgreSQL\n"
        "Mature relational DB.\n"
        "### Option 2: MongoDB\n"
        "Document store.\n\n"
        "## Decision Outcome\n"
        "Chosen option: PostgreSQL, because we need ACID transactions.\n",
        encoding="utf-8",
    )
    ir_ok = parse_draft_markdown(draft_file_ok)
    report_ok = ValidationReport(target_path=draft_file_ok, is_valid=True)
    check_adr(ir_ok, root=tmp_path, report=report_ok)
    assert "adr_option_chosen" not in [issue.rule for issue in report_ok.issues]

    # Error when outcome names no listed option
    draft_file_bad = tmp_path / "draft_bad.md"
    draft_file_bad.write_text(
        "---\n"
        "title: DB Choice\n"
        "doc_type: adr\n"
        "adr_id: 1\n"
        "status: accepted\n"
        "date: '2026-11-20'\n"
        "---\n\n"
        "## Considered Options\n"
        "### Option 1: PostgreSQL\n"
        "Mature relational DB.\n"
        "### Option 2: MongoDB\n"
        "Document store.\n\n"
        "## Decision Outcome\n"
        "Chosen option: Redis, because of pure speed.\n",
        encoding="utf-8",
    )
    ir_bad = parse_draft_markdown(draft_file_bad)
    report_bad = ValidationReport(target_path=draft_file_bad, is_valid=True)
    check_adr(ir_bad, root=tmp_path, report=report_bad)
    assert not report_bad.is_valid
    assert "adr_option_chosen" in [issue.rule for issue in report_bad.issues]


def _sad_views(tmp_path: Path, name: str, context_id: str = "", container_id: str = "") -> Path:
    path = tmp_path / f"{name}.md"
    path.write_text(
        "---\ntitle: Retail SAD\ndoc_type: sad\nsystem: Retail Core\nversion: '1.0.0'\nstatus: draft\n---\n\n"
        "# 3. Context and Scope\n## 3.1. Business Context\n"
        f"```diagram\n{context_id}type: c4-context\ntitle: Context\n```\n"
        "# 5. Building Block View\n## 5.1. Whitebox Overall System\n"
        f"```diagram\n{container_id}type: c4-container\ntitle: Containers\n```\n",
        encoding="utf-8",
    )
    return path


def _sad_rules(path: Path, root: Path) -> list:
    ir = parse_draft_markdown(path)
    report = ValidationReport(target_path=path, is_valid=True)
    check_sad(ir, root=root, report=report)
    return [issue.rule for issue in report.issues]


def test_check_sad_views_and_diagrams(tmp_path: Path):
    # Diagrams outside arc42 sections 3 and 5 do not count
    missing = tmp_path / "missing.md"
    missing.write_text(
        "---\ntitle: Retail SAD\ndoc_type: sad\nsystem: Retail Core\nversion: '1.0.0'\nstatus: draft\n---\n\n"
        "# Context and Scope\nNo diagram here.\n"
        "# Building Block View\nNo diagram here either.\n"
        "# Annexes\n```diagram\nid: fig-x\ntype: c4-context\n```\n```diagram\nid: fig-y\ntype: c4-container\n```\n",
        encoding="utf-8",
    )
    assert "sad_view_missing" in _sad_rules(missing, tmp_path)

    # Diagram without caption id -> warning
    rules = _sad_rules(_sad_views(tmp_path, "uncaptioned"), tmp_path)
    assert "sad_view_missing" not in rules
    assert "sad_view_uncaptioned" in rules

    # Captioned diagrams in their arc42 sections -> passes
    rules = _sad_rules(_sad_views(tmp_path, "ok", "id: fig-context\n", "id: fig-containers\n"), tmp_path)
    assert "sad_view_missing" not in rules
    assert "sad_view_uncaptioned" not in rules


def test_check_adr_reference_unknown(tmp_path: Path):
    adr_dir = tmp_path / "workspace" / "adr" / "0001-use-postgresql"
    adr_dir.mkdir(parents=True)
    (adr_dir / "draft.md").write_text(
        "---\ntitle: Use PG\ndoc_type: adr\nadr_id: 1\nstatus: accepted\ndate: '2026-11-20'\n---\n",
        encoding="utf-8",
    )

    draft_file = tmp_path / "draft.md"
    draft_file.write_text(
        "---\n"
        "title: Retail SAD\n"
        "doc_type: sad\n"
        "system: Retail Core\n"
        "version: '1.0.0'\n"
        "status: draft\n"
        "---\n\n"
        "## 9. Architecture Decisions\n"
        "We followed ADR-0001 and also ADR-0099 for caching.\n",
        encoding="utf-8",
    )
    ir = parse_draft_markdown(draft_file)
    report = ValidationReport(target_path=draft_file, is_valid=True)
    check_sad(ir, root=tmp_path, report=report)
    assert not report.is_valid
    issues = [i for i in report.issues if i.rule == "adr_reference_unknown"]
    assert len(issues) == 1
    assert "ADR-0099" in issues[0].message


def test_adr_index(tmp_path: Path):
    adr1 = tmp_path / "workspace" / "adr" / "0001-use-postgresql"
    adr1.mkdir(parents=True)
    (adr1 / "draft.md").write_text(
        "---\ntitle: Use PostgreSQL\ndoc_type: adr\nadr_id: 1\nstatus: accepted\ndate: 2026-11-20\n---\n",
        encoding="utf-8",
    )
    adr2 = tmp_path / "workspace" / "adr" / "0002-event-driven"
    adr2.mkdir(parents=True)
    (adr2 / "draft.md").write_text(
        "---\ntitle: Event Driven Architecture\ndoc_type: adr\nadr_id: 2\nstatus: proposed\ndate: 2026-11-21\n---\n",
        encoding="utf-8",
    )

    table = build_adr_index_table(tmp_path / "workspace" / "adr")
    assert "| ID | Title | Status | Date |" in table
    assert "| ADR-0001 | [Use PostgreSQL](../../adr/0001-use-postgresql/draft.md) | accepted | 2026-11-20 |" in table
    assert "| ADR-0002 | [Event Driven Architecture](../../adr/0002-event-driven/draft.md) | proposed | 2026-11-21 |" in table

    # Expand helper
    content = "## Decisions\n\n<!-- adr-index -->\n"
    expanded = expand_adr_index(content, tmp_path)
    assert "<!-- adr-index -->" not in expanded
    assert "ADR-0001" in expanded
    assert "ADR-0002" in expanded


def test_sad_skeleton_validity(tmp_path: Path):
    scaffold = create_document_scaffold(tmp_path, "fictional-system", doc_type="sad")
    draft_path = scaffold[0]
    assert draft_path.is_file()

    # The generated scaffold validates with no errors apart from empty-section warnings
    ir = parse_draft_markdown(draft_path, root=tmp_path)
    validator = LongDocValidator()
    report = validator.validate(ir, tmp_path)
    check_sad(ir, root=tmp_path, report=report)

    errors = [issue for issue in report.issues if issue.level == "error"]
    assert errors == [], f"Unexpected errors in scaffold: {errors}"
    assert report.is_valid


def test_es_and_en(tmp_path: Path):
    # ADR in English
    adr_en = create_document_scaffold(tmp_path, "cache-redis", doc_type="adr", language="en")[0]
    text_en = adr_en.read_text(encoding="utf-8")
    assert "Context and Problem Statement" in text_en
    assert "Decision Outcome" in text_en
    ir_en = parse_draft_markdown(adr_en, root=tmp_path)
    rep_en = LongDocValidator().validate(ir_en, tmp_path)
    check_adr(ir_en, root=tmp_path, report=rep_en)
    assert [i for i in rep_en.issues if i.level == "error"] == []

    # ADR in Spanish
    adr_es = create_document_scaffold(tmp_path, "cola-mensajes", doc_type="adr", language="es")[0]
    text_es = adr_es.read_text(encoding="utf-8")
    assert "Contexto y Planteamiento del Problema" in text_es
    assert "Decisión Tomada" in text_es
    ir_es = parse_draft_markdown(adr_es, root=tmp_path)
    rep_es = LongDocValidator().validate(ir_es, tmp_path)
    check_adr(ir_es, root=tmp_path, report=rep_es)
    assert [i for i in rep_es.issues if i.level == "error"] == []

    # SAD in English
    sad_en = create_document_scaffold(tmp_path, "sys-en", doc_type="sad", language="en")[0]
    sad_text_en = sad_en.read_text(encoding="utf-8")
    assert "Introduction and Goals" in sad_text_en
    assert "Building Block View" in sad_text_en
    ir_sad_en = parse_draft_markdown(sad_en, root=tmp_path)
    rep_sad_en = LongDocValidator().validate(ir_sad_en, tmp_path)
    check_sad(ir_sad_en, root=tmp_path, report=rep_sad_en)
    assert [i for i in rep_sad_en.issues if i.level == "error"] == []

    # SAD in Spanish
    sad_es = create_document_scaffold(tmp_path, "sys-es", doc_type="sad", language="es")[0]
    sad_text_es = sad_es.read_text(encoding="utf-8")
    assert "Introducción y Objetivos" in sad_text_es
    assert "Vista de Bloques de Construcción" in sad_text_es
    ir_sad_es = parse_draft_markdown(sad_es, root=tmp_path)
    rep_sad_es = LongDocValidator().validate(ir_sad_es, tmp_path)
    check_sad(ir_sad_es, root=tmp_path, report=rep_sad_es)
    assert [i for i in rep_sad_es.issues if i.level == "error"] == []


def test_adr_section_content_renders_in_pdf_and_docx(tmp_path: Path):
    adr_file = create_document_scaffold(tmp_path, "cache-choice", doc_type="adr", language="en")[0]
    original_text = adr_file.read_text(encoding="utf-8")
    custom_content = "UniqueArchitecturalRationaleForCachingRedis"
    modified_text = original_text.replace(
        "[TODO: Describe the context and problem statement in two or three sentences, or as a story. "
        "You may phrase the problem as a question. Make the scope of the decision explicit, "
        "for instance by naming the components involved.]",
        custom_content,
    )
    adr_file.write_text(modified_text, encoding="utf-8")

    result = api.build(adr_file.parent, formats=["docx", "pdf"])
    assert result.ok

    pdf_path = adr_file.parent / "draft.pdf"
    docx_path = adr_file.parent / "draft.docx"
    assert pdf_path.is_file()
    assert docx_path.is_file()

    import pypdf
    reader = pypdf.PdfReader(str(pdf_path))
    pdf_text = "".join(page.extract_text() for page in reader.pages)
    assert custom_content in pdf_text
    assert "Context and Problem Statement" in pdf_text

    from docx import Document
    doc = Document(str(docx_path))
    docx_text = " ".join(p.text for p in doc.paragraphs)
    assert custom_content in docx_text
    assert "Context and Problem Statement" in docx_text


def test_example_builds():
    example_dir = Path(__file__).resolve().parents[1] / "examples" / "architecture"
    assert (example_dir / "draft.md").is_file()
    assert (example_dir / "adr" / "0001-use-postgresql" / "draft.md").is_file()
    assert (example_dir / "adr" / "0002-event-driven-architecture" / "draft.md").is_file()

    try:
        # Build and validate ADR 1
        bld1 = api.build(example_dir / "adr" / "0001-use-postgresql", formats=["docx", "pdf"])
        assert bld1.ok
        rep1 = api.validate(example_dir / "adr" / "0001-use-postgresql", generate_previews=False)
        assert rep1.ok
        errors1 = [p for p in rep1.problems if p.severity == "error"]
        assert errors1 == []

        # Build and validate SAD
        bld_sad = api.build(example_dir, formats=["docx", "pdf"])
        assert bld_sad.ok
        rep_sad = api.validate(example_dir, generate_previews=False)
        assert rep_sad.ok
        errors_sad = [p for p in rep_sad.problems if p.severity == "error"]
        assert errors_sad == []
    finally:
        for path in example_dir.rglob("*"):
            if path.is_file() and (path.suffix in (".pdf", ".docx") or path.name == ".build.json"):
                try:
                    path.unlink()
                except OSError:
                    pass



def _sad_with_index(root: Path, language: str = "en") -> Path:
    adr = root / "workspace" / "adr" / "0003-use-queues" / "draft.md"
    adr.parent.mkdir(parents=True)
    adr.write_text(
        "---\ntitle: \"Use queues\"\ndoc_type: adr\nadr_id: 3\nstatus: accepted\n"
        "date: \"2026-01-02\"\nlanguage: en\n---\n\n# Context\n",
        encoding="utf-8",
    )
    sad = root / "workspace" / "sad" / "shop" / "draft.md"
    sad.parent.mkdir(parents=True)
    sad.write_text(
        f"---\ntitle: \"Shop\"\ndoc_type: sad\nsystem: Shop\nversion: \"1.0\"\nstatus: draft\nlanguage: {language}\n---\n\n"
        "# Architecture Decisions\n\n<!-- adr-index -->\n",
        encoding="utf-8",
    )
    return sad


def test_build_expands_the_adr_index(tmp_path: Path):
    (tmp_path / "resources").mkdir()
    sad = _sad_with_index(tmp_path)

    ir = parse_draft_markdown(sad, root=tmp_path)

    assert "<!-- adr-index -->" not in ir.markdown_content
    assert "| ADR-0003 | [Use queues](../../adr/0003-use-queues/draft.md) | accepted | 2026-01-02 |" in (
        ir.markdown_content
    )


def test_adr_index_without_adrs_says_so(tmp_path: Path):
    (tmp_path / "resources").mkdir()
    sad = tmp_path / "workspace" / "sad" / "shop" / "draft.md"
    sad.parent.mkdir(parents=True)
    sad.write_text(
        "---\ntitle: \"Tienda\"\ndoc_type: sad\nsystem: Tienda\nversion: \"1.0\"\nstatus: draft\nlanguage: es\n---\n\n# Decisiones\n\n<!-- adr-index -->\n",
        encoding="utf-8",
    )

    assert "_No hay ADR registrados._" in parse_draft_markdown(sad, root=tmp_path).markdown_content


def test_raw_parse_keeps_the_marker_for_line_numbers(tmp_path: Path):
    (tmp_path / "resources").mkdir()
    sad = _sad_with_index(tmp_path)

    assert "<!-- adr-index -->" in parse_draft_markdown(sad, root=tmp_path, expand_data=False).markdown_content


def test_pack_templates_use_only_defined_brand_variables():
    import re

    from docforge.design import css_variables, current_tokens

    try:
        css = str(css_variables(current_tokens()))
    except TypeError:
        css = str(css_variables())
    defined = set(re.findall(r"--(df-[a-z0-9-]+)\s*:", css))
    packs = Path(__file__).resolve().parents[1] / "src" / "docforge" / "packs"
    for template in sorted(packs.rglob("*.html")):
        relative = template.relative_to(packs).as_posix()
        used = set(re.findall(r"var\(--(df-[a-z0-9-]+)", template.read_text(encoding="utf-8")))
        assert used - defined == set(), relative
