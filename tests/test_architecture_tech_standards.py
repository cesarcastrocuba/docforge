"""Tests for the tech-standards document type of the architecture pack."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from docforge import api
from docforge.longdoc.validator import LongDocValidator
from docforge.models.document import ValidationReport
from docforge.packs import (
    clear_cache,
    doc_types,
    frontmatter_model,
    pack_checks,
    pack_fields,
    pack_for,
)
from docforge.packs.architecture.tech_standards import (
    TechStandardsFields,
    build_catalog,
    build_summary,
    build_transitions,
    check_tech_standards,
    normalize_class,
    normalize_status,
)
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "architecture" / "tech-standards"

ACTIVE = {"id": "TEC-01", "name": "PostgreSQL", "version": "16", "domain": "technology", "category": "Databases",
          "class": "organizational", "status": "active", "owner": "Platform", "review": "2027-09-30"}
OLD = {"id": "TEC-02", "name": "Old database", "domain": "technology", "category": "Databases",
       "class": "organizational", "status": "deprecated", "owner": "Platform", "review": "2027-03-31",
       "replaced_by": "TEC-01", "rationale": "Out of support"}


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


def _codes(root: Path, rows) -> list[str]:
    folder = root / "workspace" / "tech-standards" / "case"
    (folder / "data").mkdir(parents=True, exist_ok=True)
    (folder / "data" / "standards.yaml").write_text(yaml.safe_dump(rows), encoding="utf-8")
    front = {"title": "S", "doc_type": "tech-standards", "language": "en", "date": "2026-12-08",
             "data": {"standards": "data/standards.yaml"}}
    draft = folder / "draft.md"
    draft.write_text("---\n" + yaml.safe_dump(front) + "---\n\n# Standards Catalogue\n", encoding="utf-8")
    ir = parse_draft_markdown(draft, root=root)
    report = ValidationReport(target_path=draft, is_valid=True)
    check_tech_standards(ir, root=root, report=report)
    return [issue.rule for issue in report.issues]


def test_tech_standards_is_discovered_with_its_fields():
    assert pack_for("tech-standards").name == "architecture"
    assert "tech-standards" in doc_types()
    assert pack_fields("tech-standards") is TechStandardsFields
    assert {"scope", "review_date"} <= set(frontmatter_model("tech-standards").model_fields)
    with pytest.raises(ValidationError):
        TechStandardsFields.model_validate({"review_date": "next year"})


@pytest.mark.parametrize("language,heading", [("en", "Standards Catalogue"), ("es", "Catálogo de Estándares")])
def test_scaffold_validates_in_en_and_es(tmp_path, language, heading):
    (tmp_path / "resources").mkdir()
    path = create_document_scaffold(tmp_path, "enterprise", doc_type="tech-standards", language=language)[0]
    assert heading in path.read_text(encoding="utf-8")
    ir = parse_draft_markdown(path, root=tmp_path)
    report = LongDocValidator().validate(ir, tmp_path)
    for check in pack_checks("tech-standards", tmp_path):
        check(ir=ir, output_dir=path.parent, root=tmp_path, report=report)
    assert [issue for issue in report.issues if issue.level == "error"] == []


@pytest.mark.parametrize(
    "function,raw,expected",
    [
        (normalize_status, "Phasing-Out", "deprecated"),
        (normalize_status, "provisional", "trial"),
        (normalize_status, "retired", "obsolete"),
        (normalize_status, "hold", None),
        (normalize_class, "Legal and regulatory", "legal"),
        (normalize_class, "organisational", "organizational"),
        (normalize_class, "vendor", None),
    ],
)
def test_togaf_vocabularies(function, raw, expected):
    assert function(raw) == expected


def test_a_consistent_catalogue_passes(tmp_path):
    assert _codes(tmp_path, [ACTIVE, OLD]) == []


@pytest.mark.parametrize(
    "row,change,code",
    [
        (0, {"name": ""}, "std_name_missing"),
        (0, {"domain": "security"}, "std_domain_invalid"),
        (0, {"class": ""}, "std_class_missing"),
        (0, {"class": "vendor"}, "std_class_invalid"),
        (0, {"status": "hold"}, "std_status_invalid"),
        (0, {"owner": ""}, "std_owner_missing"),
        (0, {"review": "soon"}, "std_review_invalid"),
        (0, {"review": ""}, "std_review_missing"),
        (0, {"review": "2026-01-01"}, "std_review_overdue"),
        (0, {"replaced_by": "TEC-02"}, "std_replacement_unused"),
        (1, {"replaced_by": ""}, "std_replacement_missing"),
        (1, {"replaced_by": "TEC-99"}, "std_replacement_unknown"),
        (1, {"replaced_by": "TEC-02"}, "std_replacement_self"),
        (0, {"status": "trial", "rationale": ""}, "std_trial_unscoped"),
        (0, {"id": ""}, "std_id_missing"),
    ],
)
def test_each_rule_fires(tmp_path, row, change, code):
    rows = [dict(ACTIVE), dict(OLD)]
    rows[row].update(change)
    assert code in _codes(tmp_path, rows)


def test_replacement_that_is_itself_retiring(tmp_path):
    rows = [dict(ACTIVE, status="obsolete", replaced_by="", review=""), dict(OLD)]
    assert "std_replacement_retiring" in _codes(tmp_path, rows)
    assert "std_duplicate" in _codes(tmp_path, [ACTIVE, dict(ACTIVE, id="tec-01")])


def test_tables():
    summary = build_summary([ACTIVE, OLD], "en")
    assert summary.splitlines()[0] == "| Domain | Active | Deprecated |"
    assert "| Technology | 1 | 1 |" in summary
    catalog = build_catalog([OLD, ACTIVE], "en")
    assert catalog.index("PostgreSQL 16") < catalog.index("Old database")
    assert "Standard (active)" in catalog and "{#tbl-standards-technology}" in catalog
    assert "Estándar (activo)" in build_catalog([ACTIVE], "es")
    transitions = build_transitions([ACTIVE, OLD], "en")
    assert "| **Old database** | Phasing out (deprecated) | PostgreSQL 16 | Out of support |" in transitions
    assert "No standard" in build_transitions([ACTIVE], "en")


def test_example_builds_and_validates():
    assert (EXAMPLE / "data" / "standards.yaml").is_file()
    try:
        assert api.build(EXAMPLE, formats=["docx", "pdf"]).ok
        report = api.validate(EXAMPLE, generate_previews=False)
        assert report.ok
        assert [problem for problem in report.problems if problem.severity in ("error", "warning")] == []
    finally:
        for path in EXAMPLE.rglob("*"):
            if path.is_file() and (path.suffix in (".pdf", ".docx") or path.name == ".build.json"):
                path.unlink(missing_ok=True)
        shutil.rmtree(EXAMPLE / "previews", ignore_errors=True)
