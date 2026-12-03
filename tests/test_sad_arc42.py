"""SADs follow arc42 9.1, with the ISO/IEC/IEEE 42010 viewpoints annex."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from docforge.longdoc.validator import LongDocValidator
from docforge.packs import clear_cache
from docforge.packs.architecture.checks import check_sad
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold

ARC42_EN = [
    "Introduction and Goals", "Architecture Constraints", "Context and Scope", "Solution Strategy",
    "Building Block View", "Runtime View", "Deployment View", "Cross-cutting Concepts",
    "Architecture Decisions", "Quality Requirements", "Risks and Technical Debts", "Glossary",
]
ARC42_ES = [
    "Introducción y Objetivos", "Restricciones de la Arquitectura", "Alcance y Contexto del Sistema",
    "Estrategia de Solución", "Vista de Bloques de Construcción", "Vista de Ejecución",
    "Vista de Despliegue", "Conceptos Transversales", "Decisiones de Arquitectura",
    "Requisitos de Calidad", "Riesgos y Deuda Técnica", "Glosario",
]


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


def _top_headings(text: str) -> list:
    return [re.sub(r"\s*\{#[^}]+\}", "", line[2:]).strip() for line in text.splitlines() if line.startswith("# ")]


@pytest.mark.parametrize("language,expected", [("en", ARC42_EN), ("es", ARC42_ES)])
def test_scaffold_has_the_twelve_arc42_sections_in_order(tmp_path: Path, language: str, expected: list):
    draft = create_document_scaffold(tmp_path, "shop", doc_type="sad", language=language)[0]
    text = draft.read_text(encoding="utf-8")
    headings = _top_headings(text)
    assert headings[:12] == expected
    assert headings[12] in ("Annexes", "Anexos")
    assert "ISO/IEC/IEEE 42010" in headings[13]
    for diagram in ("c4-context", "c4-container", "c4-component", "sequence", "deployment"):
        assert f"type: {diagram}" in text

    ir = parse_draft_markdown(draft, root=tmp_path)
    report = LongDocValidator().validate(ir, tmp_path)
    check_sad(ir, root=tmp_path, report=report)
    assert [i for i in report.issues if i.level == "error"] == []
    assert [i.rule for i in report.issues if i.level == "warning"] == []


def test_the_system_context_belongs_to_section_3(tmp_path: Path):
    draft = create_document_scaffold(tmp_path, "shop", doc_type="sad", language="en")[0]
    text = draft.read_text(encoding="utf-8")
    block = re.search(r"```diagram\ntype: c4-context.*?```\n", text, re.DOTALL).group(0)
    moved = text.replace(block, "").replace("<!-- adr-index -->", "<!-- adr-index -->\n\n" + block)
    draft.write_text(moved, encoding="utf-8")
    report = LongDocValidator().validate(parse_draft_markdown(draft, root=tmp_path), tmp_path)
    check_sad(parse_draft_markdown(draft, root=tmp_path), root=tmp_path, report=report)
    messages = [i.message for i in report.issues if i.rule == "sad_view_missing"]
    assert messages and "arc42 section 3" in messages[0]


def test_sections_out_of_arc42_order_are_reported(tmp_path: Path):
    draft = create_document_scaffold(tmp_path, "shop", doc_type="sad", language="en")[0]
    text = draft.read_text(encoding="utf-8")
    runtime = re.search(r"# Runtime View.*?(?=\n# Deployment View)", text, re.DOTALL).group(0)
    text = text.replace(runtime + "\n", "").replace("# Architecture Decisions", runtime + "\n\n# Architecture Decisions")
    draft.write_text(text, encoding="utf-8")
    report = LongDocValidator().validate(parse_draft_markdown(draft, root=tmp_path), tmp_path)
    assert "section_order" in [i.rule for i in report.issues]


def test_a_missing_arc42_section_is_an_error(tmp_path: Path):
    draft = create_document_scaffold(tmp_path, "shop", doc_type="sad", language="en")[0]
    text = draft.read_text(encoding="utf-8")
    text = re.sub(r"# Risks and Technical Debts.*?(?=\n# Glossary)", "", text, flags=re.DOTALL)
    draft.write_text(text, encoding="utf-8")
    report = LongDocValidator().validate(parse_draft_markdown(draft, root=tmp_path), tmp_path)
    assert "Required section 'risks_and_technical_debt' is missing" in [i.message for i in report.issues]
