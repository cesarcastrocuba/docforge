"""Tests for the arch-contract document type (TOGAF Architecture Governance)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from docforge.longdoc.validator import LongDocValidator
from docforge.models.document import ValidationReport
from docforge.packs import (
    clear_cache,
    doc_types,
    frontmatter_model,
    pack_fields,
    pack_for,
)
from docforge.packs.architecture.arch_contract import (
    ArchContractFields,
    Signatory,
    check_arch_contract,
    contract_signatures_table,
    expand_contract_signatures,
)
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


def write_contract_draft(
    root: Path,
    kind: str = "statement-of-work",
    status: str = "draft",
    signatories: list | None = None,
    language: str = "en",
    acceptance_text: str | None = "All deliverables validated against architectural rules.",
    omit_section: str | None = None,
) -> Path:
    case = root / "workspace" / "arch-contract" / f"case_{kind}_{status}"
    case.mkdir(parents=True, exist_ok=True)

    sig_list = signatories if signatories is not None else [
        {"name": "Alice Smith", "role": "Lead Architect", "date": None},
        {"name": "Bob Jones", "role": "Sponsor", "date": None},
    ]

    fm = {
        "title": f"Architecture Agreement: {kind}",
        "doc_type": "arch-contract",
        "kind": kind,
        "initiative": "Digital Platform",
        "parties": ["Architecture Board", "Delivery Team"],
        "version": "1.0.0",
        "status": status,
        "signatories": sig_list,
        "language": language,
    }

    if kind == "statement-of-work":
        sections = [
            ("request_and_background", "# Request and Background {#sec-request_and_background}\n\nRequest context.\n"),
            ("scope", "# Scope {#sec-scope}\n\nScope details.\n"),
            ("architecture_vision_reference", "# Architecture Vision Reference {#sec-architecture_vision_reference}\n\nVision ref.\n"),
            ("roles_and_responsibilities", "# Roles and Responsibilities {#sec-roles_and_responsibilities}\n\nRACI matrix.\n"),
            ("approach", "# Approach {#sec-approach}\n\nMethodology.\n"),
            ("plan_and_deliverables", "# Plan and Deliverables {#sec-plan_and_deliverables}\n\nMilestones.\n"),
            ("acceptance_criteria", f"# Acceptance Criteria {{#sec-acceptance_criteria}}\n\n{acceptance_text or ''}\n"),
            ("risks", "# Risks {#sec-risks}\n\nRisks.\n"),
            ("approvals", "# Approvals {#sec-approvals}\n\n<!-- contract-signatures -->\n"),
        ]
    else:
        sections = [
            ("parties", "# Parties {#sec-parties}\n\nParty details.\n"),
            ("scope", "# Scope {#sec-scope}\n\nScope boundaries.\n"),
            ("architecture_and_principles", "# Architecture and Principles to Comply With {#sec-architecture_and_principles}\n\nPrinciples.\n"),
            ("deliverables", "# Deliverables {#sec-deliverables}\n\nDeliverable specs.\n"),
            ("conformance_requirements", f"# Conformance Requirements {{#sec-conformance_requirements}}\n\n{acceptance_text or ''}\n"),
            ("measures", "# Measures {#sec-measures}\n\nKPIs and SLAs.\n"),
            ("governance_and_dispensations", "# Governance and Dispensations {#sec-governance_and_dispensations}\n\nDispensations.\n"),
            ("change_process", "# Change Process {#sec-change_process}\n\nChange control.\n"),
            ("sign_off", "# Sign-off {#sec-sign_off}\n\n<!-- contract-signatures -->\n"),
        ]

    body_parts = [sec[1] for sec in sections if sec[0] != omit_section]
    body = "\n".join(body_parts)

    draft = case / "draft.md"
    draft.write_text("---\n" + yaml.safe_dump(fm, sort_keys=False) + "---\n\n" + body, encoding="utf-8")
    return draft


def test_discovery_and_fields():
    assert pack_for("arch-contract").name == "architecture"
    assert "arch-contract" in doc_types()
    assert pack_fields("arch-contract") is ArchContractFields

    model = frontmatter_model("arch-contract")
    assert {"kind", "initiative", "parties", "version", "status", "signatories"} <= set(model.model_fields)

    # Valid statement-of-work
    instance = model.model_validate(
        {
            "title": "SoW",
            "doc_type": "arch-contract",
            "kind": "statement-of-work",
            "initiative": "Payments",
            "parties": ["Finance", "Architecture"],
        }
    )
    assert instance.kind == "statement-of-work"
    assert instance.initiative == "Payments"
    assert instance.parties == ["Finance", "Architecture"]
    assert instance.status == "draft"

    # Valid contract kind
    contract_inst = model.model_validate(
        {
            "title": "Contract",
            "doc_type": "arch-contract",
            "kind": "contract",
            "initiative": "Core",
            "parties": "Engineering, Architecture",
        }
    )
    assert contract_inst.kind == "contract"
    assert contract_inst.parties == ["Engineering", "Architecture"]

    # Signatory with organization
    sig = Signatory.model_validate(
        {
            "name": "Jane Doe",
            "role": "Chief Architect",
            "organization": "Enterprise Architecture",
            "date": "2026-11-22",
        }
    )
    assert sig.name == "Jane Doe"
    assert sig.role == "Chief Architect"
    assert sig.organization == "Enterprise Architecture"
    assert sig.date == "2026-11-22"

    # Invalid kind rejected
    with pytest.raises(ValidationError):
        model.model_validate(
            {"title": "C", "doc_type": "arch-contract", "kind": "service-agreement", "initiative": "I"}
        )

    # Invalid status rejected
    with pytest.raises(ValidationError):
        model.model_validate(
            {"title": "C", "doc_type": "arch-contract", "kind": "contract", "initiative": "I", "status": "pending"}
        )


def test_cover_fields():
    model = frontmatter_model("arch-contract")
    fm = model.model_validate(
        {
            "title": "Contract",
            "doc_type": "arch-contract",
            "kind": "contract",
            "initiative": "Cloud Migration",
            "parties": ["Infra Board", "Vendor X"],
            "version": "1.2.0",
            "status": "signed",
            "language": "en",
        }
    )
    assert fm.cover_meta["Kind"] == "contract"
    assert fm.cover_meta["Initiative"] == "Cloud Migration"
    assert fm.cover_meta["Parties"] == "Infra Board, Vendor X"
    assert fm.cover_meta["Version"] == "1.2.0"
    assert fm.cover_meta["Status"] == "signed"

    # Spanish cover meta
    fm_es = model.model_validate(
        {
            "title": "Contrato",
            "doc_type": "arch-contract",
            "kind": "contract",
            "initiative": "Migración Cloud",
            "parties": ["Comité de Infraestructura", "Proveedor"],
            "version": "1.2.0",
            "status": "signed",
            "language": "es",
        }
    )
    assert fm_es.cover_meta["Tipo"] == "contract"
    assert fm_es.cover_meta["Iniciativa"] == "Migración Cloud"
    assert fm_es.cover_meta["Partes"] == "Comité de Infraestructura, Proveedor"
    assert fm_es.cover_meta["Estado"] == "signed"


@pytest.mark.parametrize(
    "language,heading",
    [("en", "Request and Background"), ("es", "Solicitud y Antecedentes")],
)
def test_scaffold_validates_in_es_and_en(tmp_path: Path, language: str, heading: str):
    draft = create_document_scaffold(
        tmp_path, "cloud-sow", doc_type="arch-contract", language=language
    )[0]
    text = draft.read_text(encoding="utf-8")
    assert heading in text
    assert "<!-- contract-signatures -->" in text

    ir = parse_draft_markdown(draft, root=tmp_path)
    report = LongDocValidator().validate(ir, root=tmp_path)
    check_arch_contract(ir, root=tmp_path, report=report)
    errors = [issue for issue in report.issues if issue.level == "error"]
    assert errors == [], errors


def test_check_contract_signed_without_signatures_fires_and_passes(tmp_path: Path):
    # Firing: status is signed but signatory date is None
    unsigned_sigs = [
        {"name": "Alice Smith", "role": "Lead Architect", "date": "2026-11-20"},
        {"name": "Bob Jones", "role": "Sponsor", "date": None},
    ]
    draft_bad = write_contract_draft(tmp_path / "bad", status="signed", signatories=unsigned_sigs)
    ir_bad = parse_draft_markdown(draft_bad, root=tmp_path / "bad")
    report_bad = ValidationReport(target_path=draft_bad, is_valid=True)
    check_arch_contract(ir_bad, root=tmp_path / "bad", report=report_bad)
    assert not report_bad.is_valid
    codes = [issue.rule for issue in report_bad.issues if issue.level == "error"]
    assert "contract_signed_without_signatures" in codes

    # Not firing: status is signed and all signatories have dates
    signed_sigs = [
        {"name": "Alice Smith", "role": "Lead Architect", "date": "2026-11-20"},
        {"name": "Bob Jones", "role": "Sponsor", "date": "2026-11-21"},
    ]
    draft_good = write_contract_draft(tmp_path / "good", status="signed", signatories=signed_sigs)
    ir_good = parse_draft_markdown(draft_good, root=tmp_path / "good")
    report_good = ValidationReport(target_path=draft_good, is_valid=True)
    check_arch_contract(ir_good, root=tmp_path / "good", report=report_good)
    assert report_good.is_valid
    assert not any(issue.rule == "contract_signed_without_signatures" for issue in report_good.issues)

    # Not firing: status is draft even if signatories have no dates
    draft_draft = write_contract_draft(tmp_path / "draft", status="draft", signatories=unsigned_sigs)
    ir_draft = parse_draft_markdown(draft_draft, root=tmp_path / "draft")
    report_draft = ValidationReport(target_path=draft_draft, is_valid=True)
    check_arch_contract(ir_draft, root=tmp_path / "draft", report=report_draft)
    assert not any(issue.rule == "contract_signed_without_signatures" for issue in report_draft.issues)


def test_check_contract_missing_section_fires_and_passes(tmp_path: Path):
    # Firing for statement-of-work: missing acceptance_criteria
    draft_sow_bad = write_contract_draft(tmp_path / "sow_bad", kind="statement-of-work", omit_section="acceptance_criteria")
    ir_sow_bad = parse_draft_markdown(draft_sow_bad, root=tmp_path / "sow_bad")
    report_sow_bad = ValidationReport(target_path=draft_sow_bad, is_valid=True)
    check_arch_contract(ir_sow_bad, root=tmp_path / "sow_bad", report=report_sow_bad)
    assert not report_sow_bad.is_valid
    assert any(issue.rule == "contract_missing_section" for issue in report_sow_bad.issues)

    # Firing for contract: missing governance_and_dispensations
    draft_cnt_bad = write_contract_draft(tmp_path / "cnt_bad", kind="contract", omit_section="governance_and_dispensations")
    ir_cnt_bad = parse_draft_markdown(draft_cnt_bad, root=tmp_path / "cnt_bad")
    report_cnt_bad = ValidationReport(target_path=draft_cnt_bad, is_valid=True)
    check_arch_contract(ir_cnt_bad, root=tmp_path / "cnt_bad", report=report_cnt_bad)
    assert not report_cnt_bad.is_valid
    assert any(issue.rule == "contract_missing_section" for issue in report_cnt_bad.issues)

    # Passing for statement-of-work
    draft_sow_ok = write_contract_draft(tmp_path / "sow_ok", kind="statement-of-work")
    ir_sow_ok = parse_draft_markdown(draft_sow_ok, root=tmp_path / "sow_ok")
    report_sow_ok = ValidationReport(target_path=draft_sow_ok, is_valid=True)
    check_arch_contract(ir_sow_ok, root=tmp_path / "sow_ok", report=report_sow_ok)
    assert not any(issue.rule == "contract_missing_section" for issue in report_sow_ok.issues)

    # Passing for contract
    draft_cnt_ok = write_contract_draft(tmp_path / "cnt_ok", kind="contract")
    ir_cnt_ok = parse_draft_markdown(draft_cnt_ok, root=tmp_path / "cnt_ok")
    report_cnt_ok = ValidationReport(target_path=draft_cnt_ok, is_valid=True)
    check_arch_contract(ir_cnt_ok, root=tmp_path / "cnt_ok", report=report_cnt_ok)
    assert not any(issue.rule == "contract_missing_section" for issue in report_cnt_ok.issues)

    # Passing for statement-of-work with plain English headings (no {#sec-...} anchors)
    plain_en_body = (
        "# Request and Background\n\nBackground info.\n\n"
        "# Scope\n\nScope boundaries.\n\n"
        "# Architecture Vision Reference\n\nVision ref.\n\n"
        "# Roles and Responsibilities\n\nRACI matrix.\n\n"
        "# Approach\n\nApproach info.\n\n"
        "# Plan and Deliverables\n\nPlan info.\n\n"
        "# Acceptance Criteria\n\nCriteria met.\n\n"
        "# Risks\n\nRisks listed.\n\n"
        "# Approvals\n\n<!-- contract-signatures -->\n"
    )
    draft_plain_en = tmp_path / "plain_en" / "draft.md"
    draft_plain_en.parent.mkdir(parents=True, exist_ok=True)
    draft_plain_en.write_text(
        "---\ntitle: Plain EN\ndoc_type: arch-contract\nkind: statement-of-work\ninitiative: Core\nparties: [A, B]\nlanguage: en\n---\n\n"
        + plain_en_body,
        encoding="utf-8",
    )
    ir_plain_en = parse_draft_markdown(draft_plain_en, root=tmp_path / "plain_en")
    report_plain_en = ValidationReport(target_path=draft_plain_en, is_valid=True)
    check_arch_contract(ir_plain_en, root=tmp_path / "plain_en", report=report_plain_en)
    assert not any(issue.rule == "contract_missing_section" for issue in report_plain_en.issues)

    # Passing for statement-of-work with plain Spanish headings (no {#sec-...} anchors)
    plain_es_body = (
        "# Solicitud y Antecedentes\n\nContexto.\n\n"
        "# Alcance\n\nAlcance.\n\n"
        "# Referencia a la Visión de Arquitectura\n\nVisión.\n\n"
        "# Roles y Responsabilidades\n\nRoles.\n\n"
        "# Enfoque\n\nEnfoque.\n\n"
        "# Plan y Entregables\n\nEntregables.\n\n"
        "# Criterios de Aceptación\n\nCriterios.\n\n"
        "# Riesgos\n\nRiesgos.\n\n"
        "# Aprobaciones\n\n<!-- contract-signatures -->\n"
    )
    draft_plain_es = tmp_path / "plain_es" / "draft.md"
    draft_plain_es.parent.mkdir(parents=True, exist_ok=True)
    draft_plain_es.write_text(
        "---\ntitle: Plain ES\ndoc_type: arch-contract\nkind: statement-of-work\ninitiative: Core\nparties: [A, B]\nlanguage: es\n---\n\n"
        + plain_es_body,
        encoding="utf-8",
    )
    ir_plain_es = parse_draft_markdown(draft_plain_es, root=tmp_path / "plain_es")
    report_plain_es = ValidationReport(target_path=draft_plain_es, is_valid=True)
    check_arch_contract(ir_plain_es, root=tmp_path / "plain_es", report=report_plain_es)
    assert not any(issue.rule == "contract_missing_section" for issue in report_plain_es.issues)

    # Substring check: '# Risks to the Architecture Vision' must not satisfy Architecture Vision Reference
    substring_body = (
        "# Request and Background\n\nBackground.\n\n"
        "# Scope\n\nScope.\n\n"
        "# Risks to the Architecture Vision\n\nNot the vision reference.\n\n"
        "# Roles and Responsibilities\n\nRACI.\n\n"
        "# Approach\n\nApproach.\n\n"
        "# Plan and Deliverables\n\nPlan.\n\n"
        "# Acceptance Criteria\n\nCriteria.\n\n"
        "# Risks\n\nRisks.\n\n"
        "# Approvals\n\n<!-- contract-signatures -->\n"
    )
    draft_sub = tmp_path / "substring" / "draft.md"
    draft_sub.parent.mkdir(parents=True, exist_ok=True)
    draft_sub.write_text(
        "---\ntitle: Substring\ndoc_type: arch-contract\nkind: statement-of-work\ninitiative: Core\nparties: [A, B]\nlanguage: en\n---\n\n"
        + substring_body,
        encoding="utf-8",
    )
    ir_sub = parse_draft_markdown(draft_sub, root=tmp_path / "substring")
    report_sub = ValidationReport(target_path=draft_sub, is_valid=True)
    check_arch_contract(ir_sub, root=tmp_path / "substring", report=report_sub)
    assert any(
        issue.rule == "contract_missing_section" and "Architecture Vision Reference" in issue.message
        for issue in report_sub.issues
    )

    # Fenced code block check: '# Scope' inside fenced code blocks (``` or ~~~) must be ignored
    fenced_body = (
        "# Request and Background\n\nBackground.\n\n"
        "```markdown\n"
        "# Scope\n\nFenced scope.\n"
        "```\n\n"
        "~~~markdown\n"
        "# Scope\n\nTilde fenced scope.\n"
        "~~~\n\n"
        "# Architecture Vision Reference\n\nVision.\n\n"
        "# Roles and Responsibilities\n\nRACI.\n\n"
        "# Approach\n\nApproach.\n\n"
        "# Plan and Deliverables\n\nPlan.\n\n"
        "# Acceptance Criteria\n\nCriteria.\n\n"
        "# Risks\n\nRisks.\n\n"
        "# Approvals\n\n<!-- contract-signatures -->\n"
    )
    draft_fenced = tmp_path / "fenced_contract" / "draft.md"
    draft_fenced.parent.mkdir(parents=True, exist_ok=True)
    draft_fenced.write_text(
        "---\ntitle: Fenced\ndoc_type: arch-contract\nkind: statement-of-work\ninitiative: Core\nparties: [A, B]\nlanguage: en\n---\n\n"
        + fenced_body,
        encoding="utf-8",
    )
    ir_fenced = parse_draft_markdown(draft_fenced, root=tmp_path / "fenced_contract")
    report_fenced = ValidationReport(target_path=draft_fenced, is_valid=True)
    check_arch_contract(ir_fenced, root=tmp_path / "fenced_contract", report=report_fenced)
    assert any(
        issue.rule == "contract_missing_section" and "Scope" in issue.message
        for issue in report_fenced.issues
    )


def test_check_contract_acceptance_empty_fires_and_passes(tmp_path: Path):
    # Firing: empty acceptance criteria
    draft_empty = write_contract_draft(tmp_path / "empty", kind="statement-of-work", acceptance_text="")
    ir_empty = parse_draft_markdown(draft_empty, root=tmp_path / "empty")
    report_empty = ValidationReport(target_path=draft_empty, is_valid=True)
    check_arch_contract(ir_empty, root=tmp_path / "empty", report=report_empty)
    warnings = [issue.rule for issue in report_empty.issues if issue.level == "warning"]
    assert "contract_acceptance_empty" in warnings

    # Not firing: with valid text
    draft_filled = write_contract_draft(tmp_path / "filled", kind="statement-of-work", acceptance_text="Meets all requirements.")
    ir_filled = parse_draft_markdown(draft_filled, root=tmp_path / "filled")
    report_filled = ValidationReport(target_path=draft_filled, is_valid=True)
    check_arch_contract(ir_filled, root=tmp_path / "filled", report=report_filled)
    assert not any(issue.rule == "contract_acceptance_empty" for issue in report_filled.issues)


def test_preprocessor_contract_signatures(tmp_path: Path):
    sigs = [
        {"name": "Alice Smith", "role": "Lead Architect", "date": "2026-11-20"},
        {"name": "Bob Jones", "role": "Sponsor", "date": None},
    ]
    en_table = contract_signatures_table(sigs, language="en")
    assert "Alice Smith" in en_table
    assert "Lead Architect" in en_table
    assert "2026-11-20" in en_table
    assert "Signed" in en_table
    assert "Bob Jones" in en_table
    assert "Pending" in en_table

    es_table = contract_signatures_table(sigs, language="es")
    assert "Firmante" in es_table
    assert "Firmado" in es_table
    assert "Pendiente" in es_table

    # Test full preprocessing replacement
    draft = write_contract_draft(tmp_path, signatories=sigs)
    ir = parse_draft_markdown(draft, root=tmp_path)
    assert "<!-- contract-signatures -->" not in ir.markdown_content
    assert "tbl-contract-signatures" in ir.markdown_content
    assert "Alice Smith" in ir.markdown_content


@pytest.mark.parametrize(
    "language,title,headings",
    [
        ("en", "Architecture Contract: ", ["Parties {#sec-parties}", "Conformance Requirements", "Sign-off {#sec-sign_off}"]),
        ("es", "Contrato de Arquitectura: ", ["Partes {#sec-parties}", "Requisitos de Conformidad", "Firma y Aceptación {#sec-sign_off}"]),
    ],
)
def test_the_contract_kind_scaffolds_the_nine_contract_sections(tmp_path: Path, language, title, headings):
    draft = create_document_scaffold(
        tmp_path, "ipaas", doc_type="arch-contract", language=language, kind="contract"
    )[0]
    text = draft.read_text(encoding="utf-8")
    front = yaml.safe_load(text.split("---")[1])
    assert front["kind"] == "contract"
    assert front["title"].startswith(title)
    for heading in headings:
        assert heading in text
    assert "sec-request_and_background" not in text
    assert text.count("\n# ") == 9

    ir = parse_draft_markdown(draft, root=tmp_path)
    report = LongDocValidator().validate(ir, root=tmp_path)
    check_arch_contract(ir, root=tmp_path, report=report)
    assert [issue for issue in report.issues if issue.level == "error"] == []


def test_kind_is_refused_for_a_type_without_kinds(tmp_path: Path):
    from docforge.scaffold import ScaffoldError

    with pytest.raises(ScaffoldError, match="has no kinds"):
        create_document_scaffold(tmp_path, "orders", doc_type="adr", kind="contract")
