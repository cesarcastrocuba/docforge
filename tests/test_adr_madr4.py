"""ADRs follow MADR 4.0.0: people fields, bullet options, Confirmation, More Information."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from docforge import api
from docforge.longdoc.validator import LongDocValidator
from docforge.models.document import ValidationReport
from docforge.packs import clear_cache
from docforge.packs.architecture.checks import check_adr
from docforge.packs.architecture.fields import AdrFields
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


def test_people_fields_follow_madr4():
    model = AdrFields.model_validate({
        "adr_id": 1,
        "status": "accepted",
        "decision_makers": ["Fictional Architect"],
        "consulted": "Fictional Security Lead",
        "informed": ["Fictional Team"],
    })
    assert model.decision_makers == ["Fictional Architect"]
    assert model.consulted == ["Fictional Security Lead"]
    assert model.informed == ["Fictional Team"]


def test_madr3_deciders_is_an_alias_of_decision_makers():
    model = AdrFields.model_validate({"adr_id": 1, "status": "accepted", "deciders": ["Fictional Architect"]})
    assert model.decision_makers == ["Fictional Architect"]
    with pytest.raises(ValidationError, match="decision_makers only"):
        AdrFields.model_validate({
            "adr_id": 1,
            "status": "accepted",
            "deciders": ["A"],
            "decision_makers": ["B"],
        })


def _adr(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "draft.md"
    path.write_text(
        "---\ntitle: Cache\ndoc_type: adr\nadr_id: 1\nstatus: accepted\ndate: '2026-11-20'\n---\n\n" + body,
        encoding="utf-8",
    )
    return path


def _rules(path: Path, root: Path) -> list:
    ir = parse_draft_markdown(path)
    report = ValidationReport(target_path=path, is_valid=True)
    check_adr(ir, root=root, report=report)
    return [issue.rule for issue in report.issues]


def test_bullet_options_are_matched_by_the_outcome(tmp_path: Path):
    path = _adr(tmp_path, (
        "# Considered Options\n\n- Redis\n- **Memcached**\n\n"
        "# Decision Outcome\n\nChosen option: \"Memcached\", because it is simpler.\n"
    ))
    assert "adr_option_chosen" not in _rules(path, tmp_path)


def test_an_option_named_only_in_the_consequences_is_not_a_choice(tmp_path: Path):
    path = _adr(tmp_path, (
        "# Considered Options\n\n- Redis\n- Memcached\n\n"
        "# Decision Outcome\n\nChosen option: \"Hazelcast\", because it is fast.\n\n"
        "### Consequences\n\n- Bad, because Redis is no longer an option.\n"
    ))
    assert "adr_option_chosen" in _rules(path, tmp_path)


@pytest.mark.parametrize("language,headings", [
    ("en", ["Context and Problem Statement", "Decision Drivers", "Considered Options",
            "Decision Outcome", "### Consequences", "### Confirmation",
            "Pros and Cons of the Options", "More Information", "Neutral, because"]),
    ("es", ["Contexto y Planteamiento del Problema", "Criterios de Decisión", "Opciones Consideradas",
            "Decisión Tomada", "### Consecuencias", "### Confirmación",
            "Pros y Contras de las Opciones", "Más Información", "Neutral, porque"]),
])
def test_scaffold_is_the_madr4_template(tmp_path: Path, language: str, headings: list):
    draft = create_document_scaffold(tmp_path, "cache", doc_type="adr", language=language)[0]
    text = draft.read_text(encoding="utf-8")
    positions = [text.index(h) for h in headings[:-1]]
    assert positions == sorted(positions)
    assert headings[-1] in text
    ir = parse_draft_markdown(draft, root=tmp_path)
    assert ir.frontmatter.decision_makers
    assert ir.frontmatter.consulted == [] and ir.frontmatter.informed == []
    report = LongDocValidator().validate(ir, tmp_path)
    check_adr(ir, root=tmp_path, report=report)
    assert [i for i in report.issues if i.level == "error"] == []


def test_sections_out_of_madr_order_are_reported(tmp_path: Path):
    path = _adr(tmp_path, (
        "# Context and Problem Statement\n\nWhy.\n\n"
        "# Decision Outcome\n\nChosen option: \"Redis\", because it is fast.\n\n"
        "# Considered Options\n\n- Redis\n- Memcached\n"
    ))
    ir = parse_draft_markdown(path, root=tmp_path)
    report = LongDocValidator().validate(ir, tmp_path)
    assert "section_order" in [i.rule for i in report.issues]


def test_pdf_and_word_headers_list_who_decided_was_consulted_and_informed(tmp_path: Path):
    draft = create_document_scaffold(tmp_path, "cache", doc_type="adr", language="en")[0]
    text = draft.read_text(encoding="utf-8")
    text = text.replace("consulted: []", "consulted:\n- Fictional Security Lead")
    text = text.replace("informed: []", "informed:\n- Fictional Support Team")
    text = text.replace("status: proposed", "status: superseded\nsuperseded_by: [4, 5]")
    draft.write_text(text, encoding="utf-8")
    assert api.build(draft.parent, formats=["pdf", "docx"]).ok

    import pypdf
    from docx import Document

    pdf = "".join(page.extract_text() for page in pypdf.PdfReader(str(draft.parent / "draft.pdf")).pages)
    for expected in ("Decision makers:", "Consulted:", "Fictional Security Lead", "Informed:", "Fictional Support Team"):
        assert expected in pdf
    header = Document(str(draft.parent / "draft.docx")).paragraphs[1].text
    for expected in ("Number: ADR-0001", "Status: superseded", "Decision makers:",
                     "Consulted: Fictional Security Lead", "Informed: Fictional Support Team",
                     "Superseded by: ADR-0004, ADR-0005"):
        assert expected in header
