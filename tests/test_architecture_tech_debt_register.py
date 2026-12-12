"""Tests for the tech-debt-register document type of the architecture pack."""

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
from docforge.packs.architecture.tech_debt_register import (
    TechDebtRegisterFields,
    build_items,
    build_quadrant,
    build_register,
    build_summary,
    check_tech_debt_register,
    normalize_quadrant,
    normalize_status,
    normalize_type,
)
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "architecture" / "tech-debt-register"

ITEM = {
    "id": "TD-01",
    "name": "Shared order database",
    "description": "Two systems share the order tables.",
    "consequences": "Schema changes need both teams.",
    "remediation": "Split the schema.",
    "reporter": "Architecture team",
    "assignee": "Ordering team",
    "type": "architectural",
    "quadrant": "prudent-deliberate",
    "principal": 40,
    "interest": 6,
    "status": "open",
    "found": "2026-03-02",
    "target": "2027-06-30",
}


class _Front:
    unit = "person-days"
    period = "month"


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


def _codes(root: Path, rows) -> list[str]:
    folder = root / "workspace" / "tech-debt-register" / "case"
    (folder / "data").mkdir(parents=True, exist_ok=True)
    (folder / "data" / "items.yaml").write_text(yaml.safe_dump(rows), encoding="utf-8")
    front = {"title": "T", "doc_type": "tech-debt-register", "language": "en", "data": {"items": "data/items.yaml"}}
    draft = folder / "draft.md"
    draft.write_text("---\n" + yaml.safe_dump(front) + "---\n\n# Debt Register\n", encoding="utf-8")
    ir = parse_draft_markdown(draft, root=root)
    report = ValidationReport(target_path=draft, is_valid=True)
    check_tech_debt_register(ir, root=root, report=report)
    return [issue.rule for issue in report.issues]


def test_tech_debt_register_is_discovered_with_its_fields():
    assert pack_for("tech-debt-register").name == "architecture"
    assert "tech-debt-register" in doc_types()
    assert pack_fields("tech-debt-register") is TechDebtRegisterFields
    assert {"system", "unit", "period"} <= set(frontmatter_model("tech-debt-register").model_fields)
    with pytest.raises(ValidationError):
        TechDebtRegisterFields.model_validate({"unit": ""})


@pytest.mark.parametrize("language,heading", [("en", "Technical Debt Items"), ("es", "Partidas de Deuda Técnica")])
def test_scaffold_validates_in_en_and_es(tmp_path, language, heading):
    (tmp_path / "resources").mkdir()
    path = create_document_scaffold(tmp_path, "checkout", doc_type="tech-debt-register", language=language)[0]
    assert heading in path.read_text(encoding="utf-8")
    ir = parse_draft_markdown(path, root=tmp_path)
    report = LongDocValidator().validate(ir, tmp_path)
    for check in pack_checks("tech-debt-register", tmp_path):
        check(ir=ir, output_dir=path.parent, root=tmp_path, report=report)
    assert [issue for issue in report.issues if issue.level == "error"] == []


@pytest.mark.parametrize(
    "function,raw,expected",
    [
        (normalize_type, "Architecture debt", "architectural"),
        (normalize_type, "pruebas", "test"),
        (normalize_type, "morale", None),
        (normalize_quadrant, "Deliberate/Prudent", "prudent-deliberate"),
        (normalize_quadrant, "reckless inadvertent", "reckless-inadvertent"),
        (normalize_quadrant, "wise", None),
        (normalize_status, "", "open"),
        (normalize_status, "closed", "repaid"),
        (normalize_status, "later", None),
    ],
)
def test_vocabularies(function, raw, expected):
    assert function(raw) == expected


def test_a_complete_item_passes(tmp_path):
    assert _codes(tmp_path, [ITEM]) == []


@pytest.mark.parametrize(
    "change,code",
    [
        ({"name": ""}, "td_name_missing"),
        ({"consequences": ""}, "td_template_incomplete"),
        ({"remediation": ""}, "td_template_incomplete"),
        ({"assignee": ""}, "td_assignee_missing"),
        ({"type": ""}, "td_type_missing"),
        ({"type": "morale"}, "td_type_unknown"),
        ({"quadrant": "wise"}, "td_quadrant_invalid"),
        ({"quadrant": "reckless-deliberate"}, "td_reckless_deliberate"),
        ({"principal": "a lot"}, "td_principal_invalid"),
        ({"interest": -1}, "td_interest_invalid"),
        ({"principal": ""}, "td_principal_missing"),
        ({"interest": ""}, "td_interest_missing"),
        ({"status": "later"}, "td_status_invalid"),
        ({"found": "March"}, "td_date_invalid"),
        ({"target": "2026-01-01"}, "td_date_order"),
        ({"status": "accepted"}, "td_accepted_untracked"),
        ({"id": ""}, "td_id_missing"),
    ],
)
def test_each_rule_fires(tmp_path, change, code):
    assert code in _codes(tmp_path, [dict(ITEM, **change)])


def test_duplicates_and_closed_items(tmp_path):
    assert "td_duplicate" in _codes(tmp_path, [ITEM, dict(ITEM, id="td-01")])
    # A repaid item needs neither an assignee nor estimates.
    assert _codes(tmp_path, [dict(ITEM, status="repaid", assignee="", principal="", interest="")]) == []


def test_register_is_ranked_and_translated():
    second = dict(ITEM, id="TD-02", name="Untested rules", type="test", interest=9, principal=5)
    closed = dict(ITEM, id="TD-03", name="Old", interest=99, status="repaid")
    register = build_register([ITEM, closed, second], _Front(), "en")
    assert register.index("TD-02") < register.index("TD-01") < register.index("TD-03")
    assert "Interest per month" in register and "{#tbl-debt-register}" in register
    summary = build_summary([ITEM, second, closed], _Front(), "en")
    assert "| **Total** | **2** | **45** | **15** |" in summary
    assert "Deuda técnica abierta por tipo" in build_summary([ITEM], _Front(), "es")


def test_quadrant_and_item_templates():
    quadrant = build_quadrant([ITEM, dict(ITEM, id="TD-09", quadrant="reckless-inadvertent")], "en")
    lines = quadrant.splitlines()
    assert lines[2] == "| **Deliberate** |   | TD-01 |"
    assert "TD-09" in lines[3]
    items = build_items([dict(ITEM, adr="ADR-0012", risk="R-07")], _Front(), "en")
    for field in ("Name", "Description", "Consequences", "Remediation approach", "Reporter / assignee"):
        assert f"| {field} |" in items
    assert "## TD-01: Shared order database" in items and "{#tbl-debt-td-01}" in items
    assert "ADR-0012" in items and "ADR ADR" not in items and "risk R-07" in items
    assert "Enfoque de remediación" in build_items([ITEM], _Front(), "es")


def test_example_builds_and_validates():
    assert (EXAMPLE / "data" / "items.yaml").is_file()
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
