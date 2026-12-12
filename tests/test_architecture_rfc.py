"""Tests for RFC (Request for Comments) design proposal document type."""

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
    pack_fields,
    pack_for,
)
from docforge.packs.architecture.rfc import RfcFields, check_rfc, next_rfc_id
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


def test_rfc_discovery_and_fields():
    assert "rfc" in doc_types()
    assert pack_for("rfc").name == "architecture"

    fields_cls = pack_fields("rfc")
    assert fields_cls is not None
    assert fields_cls.__name__ == "RfcFields"

    # Valid frontmatter
    valid_data = {
        "rfc_id": 1,
        "status": "draft",
        "authors": ["Carlos Mendoza"],
        "reviewers": ["Architecture Board"],
        "created": "2026-11-22",
    }
    m = RfcFields.model_validate(valid_data)
    assert m.rfc_id == 1
    assert m.status == "draft"
    assert m.authors == ["Carlos Mendoza"]

    # All 6 statuses allowed
    for st in ["draft", "review", "accepted", "rejected", "withdrawn", "superseded"]:
        assert RfcFields.model_validate({"rfc_id": 1, "status": st}).status == st

    # Invalid status
    with pytest.raises(ValidationError):
        RfcFields.model_validate({"rfc_id": 1, "status": "approved"})

    # Missing rfc_id
    with pytest.raises(ValidationError):
        RfcFields.model_validate({"status": "draft"})

    # Unknown field forbidden
    with pytest.raises(ValidationError):
        RfcFields.model_validate({"rfc_id": 1, "status": "draft", "random_field": "val"})

    # Single string author / reviewer coerced to list
    m_single = RfcFields.model_validate({"rfc_id": 2, "authors": "Solo Author", "reviewers": "Solo Reviewer"})
    assert m_single.authors == ["Solo Author"]
    assert m_single.reviewers == ["Solo Reviewer"]

    # Merged frontmatter model
    merged = frontmatter_model("rfc")
    assert {"title", "doc_type", "rfc_id", "status", "authors", "created"} <= set(merged.model_fields)


def test_rfc_id_allocation(tmp_path: Path):
    assert next_rfc_id(tmp_path) == 1
    rfc_dir = tmp_path / "workspace" / "rfc" / "0001-protocol"
    rfc_dir.mkdir(parents=True)
    (rfc_dir / "draft.md").write_text("---\ntitle: P1\ndoc_type: rfc\nrfc_id: 1\n---\n# S\n", encoding="utf-8")
    assert next_rfc_id(tmp_path) == 2


def test_rfc_scaffold_validation_es_and_en(tmp_path: Path):
    # English scaffold
    scaffold_en = create_document_scaffold(tmp_path, "0001-idempotency", doc_type="rfc", language="en")
    draft_en = scaffold_en[0]
    assert draft_en.is_file()
    ir_en = parse_draft_markdown(draft_en, root=tmp_path)
    report_en = LongDocValidator().validate(ir_en, root=tmp_path)
    check_rfc(ir_en, root=tmp_path, report=report_en)
    # Scaffold should have no errors (empty-section warnings are allowed)
    errors_en = [i for i in report_en.issues if i.level == "error"]
    assert not errors_en, f"English scaffold had errors: {errors_en}"

    # Spanish scaffold
    scaffold_es = create_document_scaffold(tmp_path, "0002-pagos", doc_type="rfc", language="es")
    draft_es = scaffold_es[0]
    assert draft_es.is_file()
    ir_es = parse_draft_markdown(draft_es, root=tmp_path)
    report_es = LongDocValidator().validate(ir_es, root=tmp_path)
    check_rfc(ir_es, root=tmp_path, report=report_es)
    errors_es = [i for i in report_es.issues if i.level == "error"]
    assert not errors_es, f"Spanish scaffold had errors: {errors_es}"


def test_rfc_check_accepted_without_adr(tmp_path: Path):
    # Firing: accepted without resulting_adr
    bad_file = tmp_path / "draft_bad.md"
    bad_file.write_text(
        "---\n"
        "title: Gateway RFC\n"
        "doc_type: rfc\n"
        "rfc_id: 10\n"
        "status: accepted\n"
        "authors: ['Elena']\n"
        "created: '2026-11-20'\n"
        "---\n\n"
        "# Summary {#sec-summary}\nOverview.\n"
        "# Motivation {#sec-motivation}\nWhy.\n"
        "# Proposal and Detailed Design {#sec-proposal}\nSpec.\n"
        "# Alternatives Considered {#sec-alternatives_considered}\nAlts.\n",
        encoding="utf-8",
    )
    ir_bad = parse_draft_markdown(bad_file, root=tmp_path)
    report_bad = ValidationReport(target_path=bad_file, is_valid=True)
    check_rfc(ir_bad, root=tmp_path, report=report_bad)
    assert not report_bad.is_valid
    assert any(i.rule == "rfc_accepted_without_adr" for i in report_bad.issues)

    # Not firing: status draft without resulting_adr
    draft_file = tmp_path / "draft_draft.md"
    draft_file.write_text(
        "---\n"
        "title: Gateway RFC\n"
        "doc_type: rfc\n"
        "rfc_id: 10\n"
        "status: draft\n"
        "authors: ['Elena']\n"
        "created: '2026-11-20'\n"
        "---\n\n"
        "# Summary {#sec-summary}\nOverview.\n"
        "# Motivation {#sec-motivation}\nWhy.\n"
        "# Proposal and Detailed Design {#sec-proposal}\nSpec.\n"
        "# Alternatives Considered {#sec-alternatives_considered}\nAlts.\n",
        encoding="utf-8",
    )
    ir_draft = parse_draft_markdown(draft_file, root=tmp_path)
    report_draft = ValidationReport(target_path=draft_file, is_valid=True)
    check_rfc(ir_draft, root=tmp_path, report=report_draft)
    assert not any(i.rule == "rfc_accepted_without_adr" for i in report_draft.issues)


def test_rfc_check_adr_unknown(tmp_path: Path):
    # ADR 1 exists
    adr_dir = tmp_path / "workspace" / "adr" / "0001-use-postgresql"
    adr_dir.mkdir(parents=True)
    (adr_dir / "draft.md").write_text("---\ntitle: DB\ndoc_type: adr\nadr_id: 1\n---\n", encoding="utf-8")

    # Firing: resulting_adr 99 is unknown
    bad_file = tmp_path / "draft_unknown_adr.md"
    bad_file.write_text(
        "---\n"
        "title: RFC with bad ADR\n"
        "doc_type: rfc\n"
        "rfc_id: 10\n"
        "status: accepted\n"
        "resulting_adr: 99\n"
        "authors: ['Elena']\n"
        "created: '2026-11-20'\n"
        "---\n\n"
        "# Summary {#sec-summary}\nOverview.\n"
        "# Motivation {#sec-motivation}\nWhy.\n"
        "# Proposal and Detailed Design {#sec-proposal}\nSpec.\n"
        "# Alternatives Considered {#sec-alternatives_considered}\nAlts.\n",
        encoding="utf-8",
    )
    ir_bad = parse_draft_markdown(bad_file, root=tmp_path)
    report_bad = ValidationReport(target_path=bad_file, is_valid=True)
    check_rfc(ir_bad, root=tmp_path, report=report_bad)
    assert not report_bad.is_valid
    assert any(i.rule == "rfc_adr_unknown" for i in report_bad.issues)

    # Not firing: resulting_adr 1 is known
    ok_file = tmp_path / "draft_ok_adr.md"
    ok_file.write_text(
        "---\n"
        "title: RFC with good ADR\n"
        "doc_type: rfc\n"
        "rfc_id: 10\n"
        "status: accepted\n"
        "resulting_adr: 1\n"
        "authors: ['Elena']\n"
        "created: '2026-11-20'\n"
        "---\n\n"
        "# Summary {#sec-summary}\nOverview.\n"
        "# Motivation {#sec-motivation}\nWhy.\n"
        "# Proposal and Detailed Design {#sec-proposal}\nSpec.\n"
        "# Alternatives Considered {#sec-alternatives_considered}\nAlts.\n",
        encoding="utf-8",
    )
    ir_ok = parse_draft_markdown(ok_file, root=tmp_path)
    report_ok = ValidationReport(target_path=ok_file, is_valid=True)
    check_rfc(ir_ok, root=tmp_path, report=report_ok)
    assert not any(i.rule == "rfc_adr_unknown" for i in report_ok.issues)


def test_rfc_check_review_closed(tmp_path: Path):
    # Firing: status review and review_until in past
    past_file = tmp_path / "draft_past.md"
    past_file.write_text(
        "---\n"
        "title: Expired Review RFC\n"
        "doc_type: rfc\n"
        "rfc_id: 10\n"
        "status: review\n"
        "review_until: '2020-01-01'\n"
        "authors: ['Elena']\n"
        "created: '2019-12-01'\n"
        "---\n\n"
        "# Summary {#sec-summary}\nOverview.\n"
        "# Motivation {#sec-motivation}\nWhy.\n"
        "# Proposal and Detailed Design {#sec-proposal}\nSpec.\n"
        "# Alternatives Considered {#sec-alternatives_considered}\nAlts.\n",
        encoding="utf-8",
    )
    ir_past = parse_draft_markdown(past_file, root=tmp_path)
    report_past = ValidationReport(target_path=past_file, is_valid=True)
    check_rfc(ir_past, root=tmp_path, report=report_past)
    assert any(i.rule == "rfc_review_closed" for i in report_past.issues)

    # Not firing: status review and review_until in future
    future_file = tmp_path / "draft_future.md"
    future_file.write_text(
        "---\n"
        "title: Active Review RFC\n"
        "doc_type: rfc\n"
        "rfc_id: 10\n"
        "status: review\n"
        "review_until: '2099-01-01'\n"
        "authors: ['Elena']\n"
        "created: '2026-11-20'\n"
        "---\n\n"
        "# Summary {#sec-summary}\nOverview.\n"
        "# Motivation {#sec-motivation}\nWhy.\n"
        "# Proposal and Detailed Design {#sec-proposal}\nSpec.\n"
        "# Alternatives Considered {#sec-alternatives_considered}\nAlts.\n",
        encoding="utf-8",
    )
    ir_future = parse_draft_markdown(future_file, root=tmp_path)
    report_future = ValidationReport(target_path=future_file, is_valid=True)
    check_rfc(ir_future, root=tmp_path, report=report_future)
    assert not any(i.rule == "rfc_review_closed" for i in report_future.issues)


def test_rfc_check_keywords_lowercase(tmp_path: Path):
    # Firing: lowercase "must", "should", "may" in detailed design
    bad_file = tmp_path / "draft_lower.md"
    bad_file.write_text(
        "---\n"
        "title: Lowercase keywords RFC\n"
        "doc_type: rfc\n"
        "rfc_id: 10\n"
        "status: draft\n"
        "authors: ['Elena']\n"
        "created: '2026-11-20'\n"
        "---\n\n"
        "# Summary {#sec-summary}\nOverview.\n"
        "# Motivation {#sec-motivation}\nWhy.\n"
        "# Proposal and Detailed Design {#sec-proposal}\n"
        "The client must provide an idempotency key.\n"
        "The server should return 409 on race conditions.\n"
        "# Alternatives Considered {#sec-alternatives_considered}\nAlts.\n",
        encoding="utf-8",
    )
    ir_bad = parse_draft_markdown(bad_file, root=tmp_path)
    report_bad = ValidationReport(target_path=bad_file, is_valid=True)
    check_rfc(ir_bad, root=tmp_path, report=report_bad)
    issues = [i for i in report_bad.issues if i.rule == "rfc_keywords_lowercase"]
    assert len(issues) == 1
    assert "lines" in issues[0].message

    # Not firing: uppercase MUST, SHOULD in detailed design
    ok_file = tmp_path / "draft_upper.md"
    ok_file.write_text(
        "---\n"
        "title: Uppercase keywords RFC\n"
        "doc_type: rfc\n"
        "rfc_id: 10\n"
        "status: draft\n"
        "authors: ['Elena']\n"
        "created: '2026-11-20'\n"
        "---\n\n"
        "# Summary {#sec-summary}\nOverview.\n"
        "# Motivation {#sec-motivation}\nWhy.\n"
        "# Proposal and Detailed Design {#sec-proposal}\n"
        "The client MUST provide an idempotency key.\n"
        "The server SHOULD return 409 on race conditions.\n"
        "# Alternatives Considered {#sec-alternatives_considered}\nAlts.\n",
        encoding="utf-8",
    )
    ir_ok = parse_draft_markdown(ok_file, root=tmp_path)
    report_ok = ValidationReport(target_path=ok_file, is_valid=True)
    check_rfc(ir_ok, root=tmp_path, report=report_ok)
    assert not any(i.rule == "rfc_keywords_lowercase" for i in report_ok.issues)


def test_rfc_example_builds():
    root = Path(__file__).resolve().parent.parent
    example_dir = root / "examples" / "architecture" / "rfc"
    assert example_dir.is_dir()
    res = api.build(example_dir, formats=["docx", "pdf"])
    assert res.ok, f"Build failed: {res.problems}"
    assert any(a.endswith(".docx") for a in res.artifacts)
    assert any(a.endswith(".pdf") for a in res.artifacts)

    # Validate example passes with no errors
    ir = parse_draft_markdown(example_dir / "draft.md", root=root)
    report = LongDocValidator().validate(ir, root=root)
    check_rfc(ir, root=root, report=report)
    errors = [i for i in report.issues if i.level == "error"]
    assert not errors, f"RFC example had validation errors: {errors}"


def test_new_rfc_gets_the_next_number_and_today(tmp_path: Path):
    from datetime import date

    from docforge.scaffold import create_document_scaffold

    first = create_document_scaffold(tmp_path, "idempotency", doc_type="rfc", language="en")[0]
    second = create_document_scaffold(tmp_path, "retries", doc_type="rfc", language="es")[0]

    assert first.parent.name == "0001-idempotency"
    assert second.parent.name == "0002-retries"
    assert "rfc_id: 2" in second.read_text(encoding="utf-8")
    assert f"created: '{date.today().isoformat()}'" in first.read_text(encoding="utf-8") or (
        f"created: {date.today().isoformat()}" in first.read_text(encoding="utf-8")
    )


def test_numbered_must_name_owned_doc_types(tmp_path: Path):
    from docforge.packs import PackError, clear_cache, load_packs

    pack = tmp_path / "packs" / "notes"
    (pack / "profiles").mkdir(parents=True)
    (pack / "pack.yaml").write_text(
        "name: notes\ndoc_types: [note]\nnumbered: {memo: memo_id}\n", encoding="utf-8"
    )
    clear_cache()
    with pytest.raises(PackError, match="numbered names doc types not in doc_types: memo"):
        load_packs(tmp_path)
