"""Tests for the business-case document type (HM Treasury Five Case Model)."""

from __future__ import annotations

import math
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
from docforge.packs.architecture.business_case import (
    BusinessCaseFields,
    appraise,
    build_appraisal,
    build_longlist,
    build_objectives,
    check_business_case,
    normalize_kind,
)
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "architecture" / "business-case"

OBJECTIVES = [{"id": "SO-1", "objective": "Click and collect", "measure": "Stores", "target": "120", "by": "2028-03-31"}]
CSFS = [{"id": "CSF-1", "name": "Strategic fit"}, {"id": "CSF-2", "name": "Affordability"}]
OPTIONS = [
    {"id": "O-1", "name": "Keep", "kind": "bau", "shortlisted": "yes"},
    {"id": "O-2", "name": "Patch", "kind": "do-minimum", "meets": "CSF-2", "shortlisted": "yes"},
    {"id": "O-3", "name": "Build", "kind": "preferred", "meets": "CSF-1;CSF-2", "shortlisted": "yes", "optimism_bias": 20},
    {"id": "O-4", "name": "Outsource", "kind": "other", "meets": "CSF-2", "shortlisted": "no", "reason": "Fails fit"},
]
CASHFLOWS = [
    {"option": "O-1", "year": 0, "costs": 100, "benefits": 0},
    {"option": "O-2", "year": 0, "costs": 150, "benefits": 50},
    {"option": "O-3", "year": 0, "costs": 100, "benefits": 0},
    {"option": "O-3", "year": 1, "costs": 0, "benefits": 207},
]


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


class _Front:
    currency = "EUR"
    discount_rate = 3.5


def _codes(root: Path, objectives=OBJECTIVES, csfs=CSFS, options=OPTIONS, cashflows=CASHFLOWS, stage="obc") -> list[str]:
    folder = root / "workspace" / "business-case" / "case"
    (folder / "data").mkdir(parents=True, exist_ok=True)
    data = {}
    for name, rows in (("objectives", objectives), ("csfs", csfs), ("options", options), ("cashflows", cashflows)):
        (folder / "data" / f"{name}.yaml").write_text(yaml.safe_dump(rows), encoding="utf-8")
        data[name] = f"data/{name}.yaml"
    front = {"title": "B", "doc_type": "business-case", "proposal": "P", "stage": stage, "language": "en", "data": data}
    draft = folder / "draft.md"
    draft.write_text("---\n" + yaml.safe_dump(front) + "---\n\n# Economic Case\n", encoding="utf-8")
    ir = parse_draft_markdown(draft, root=root)
    report = ValidationReport(target_path=draft, is_valid=True)
    check_business_case(ir, root=root, report=report)
    return [issue.rule for issue in report.issues]


def test_business_case_is_discovered_with_its_fields():
    assert pack_for("business-case").name == "architecture"
    assert "business-case" in doc_types()
    assert pack_fields("business-case") is BusinessCaseFields
    assert {"proposal", "stage", "sponsor", "discount_rate"} <= set(frontmatter_model("business-case").model_fields)
    fields = BusinessCaseFields.model_validate({"proposal": "P", "stage": "Full business case"})
    assert fields.stage == "fbc" and fields.discount_rate == 3.5
    with pytest.raises(ValidationError):
        BusinessCaseFields.model_validate({"proposal": "P", "stage": "draft"})
    with pytest.raises(ValidationError):
        BusinessCaseFields.model_validate({})


@pytest.mark.parametrize("language,heading", [("en", "Economic Case"), ("es", "Caso Económico")])
def test_scaffold_validates_in_en_and_es(tmp_path, language, heading):
    (tmp_path / "resources").mkdir()
    path = create_document_scaffold(tmp_path, "orders", doc_type="business-case", language=language)[0]
    assert heading in path.read_text(encoding="utf-8")
    ir = parse_draft_markdown(path, root=tmp_path)
    report = LongDocValidator().validate(ir, tmp_path)
    for check in pack_checks("business-case", tmp_path):
        check(ir=ir, output_dir=path.parent, root=tmp_path, report=report)
    assert [issue for issue in report.issues if issue.level == "error"] == []


@pytest.mark.parametrize("raw,expected", [("Business as usual", "bau"), ("do nothing", "bau"), ("", "other"), ("x", None)])
def test_kinds(raw, expected):
    assert normalize_kind(raw) == expected


def test_appraisal_discounts_and_applies_optimism_bias():
    results = appraise(OPTIONS, CASHFLOWS, 3.5)
    assert results["o-3"]["costs"] == pytest.approx(120.0)
    assert results["o-3"]["benefits"] == pytest.approx(200.0)
    assert results["o-3"]["npsv"] == pytest.approx(80.0)
    assert results["o-1"]["bcr"] == 0
    assert math.isnan(appraise([{"id": "x"}], [{"option": "x", "year": 0, "benefits": 5}], 3.5)["x"]["bcr"])


def test_a_consistent_case_passes(tmp_path):
    assert _codes(tmp_path) == []


@pytest.mark.parametrize(
    "kwargs,code",
    [
        ({"objectives": [dict(OBJECTIVES[0], measure="")]}, "bc_objective_unmeasured"),
        ({"objectives": [dict(OBJECTIVES[0], by="")]}, "bc_objective_untimed"),
        ({"objectives": [dict(OBJECTIVES[0], by="soon")]}, "bc_date_invalid"),
        ({"objectives": [dict(OBJECTIVES[0], objective="")]}, "bc_objective_missing"),
        ({"options": [OPTIONS[0], OPTIONS[1], dict(OPTIONS[2], kind="dream"), OPTIONS[3]]}, "bc_option_kind_invalid"),
        ({"options": [OPTIONS[0], OPTIONS[1], dict(OPTIONS[2], meets="CSF-9"), OPTIONS[3]]}, "bc_csf_unknown"),
        ({"options": [OPTIONS[0], OPTIONS[1], dict(OPTIONS[2], meets="CSF-1"), OPTIONS[3]]}, "bc_shortlist_fails_csf"),
        ({"options": OPTIONS[:3] + [dict(OPTIONS[3], reason="")]}, "bc_discard_unexplained"),
        ({"options": OPTIONS[1:]}, "bc_bau_missing"),
        ({"options": [OPTIONS[0]] + OPTIONS[2:]}, "bc_do_minimum_missing"),
        ({"options": OPTIONS[:2] + OPTIONS[3:]}, "bc_preferred_count"),
        ({"options": [OPTIONS[0], OPTIONS[1], dict(OPTIONS[2], optimism_bias="lots"), OPTIONS[3]]}, "bc_optimism_invalid"),
        ({"options": [OPTIONS[0], OPTIONS[1], dict(OPTIONS[2], shortlisted="maybe"), OPTIONS[3]]}, "bc_flag_invalid"),
        ({"cashflows": CASHFLOWS + [{"option": "O-9", "year": 0, "costs": 1}]}, "bc_cashflow_unknown"),
        ({"cashflows": CASHFLOWS + [{"option": "O-1", "year": 1.5, "costs": 1}]}, "bc_cashflow_year_invalid"),
        ({"cashflows": CASHFLOWS + [{"option": "O-1", "year": 1, "costs": "many"}]}, "bc_cashflow_invalid"),
        ({"cashflows": CASHFLOWS[:2]}, "bc_appraisal_missing"),
        ({"cashflows": CASHFLOWS[:3]}, "bc_preferred_not_best"),
        ({"csfs": CSFS + [CSFS[0]]}, "bc_csf_duplicate"),
        ({"options": OPTIONS + [OPTIONS[0]]}, "bc_option_duplicate"),
        ({"objectives": OBJECTIVES + OBJECTIVES}, "bc_objective_duplicate"),
    ],
)
def test_each_rule_fires(tmp_path, kwargs, code):
    assert code in _codes(tmp_path, **kwargs)


def test_a_strategic_outline_case_needs_no_appraisal(tmp_path):
    assert "bc_appraisal_missing" not in _codes(tmp_path, cashflows=[], stage="soc")


def test_tables():
    objectives = build_objectives(OBJECTIVES, "en")
    assert "| ID | Spending objective | Measure | Target | By |" in objectives
    longlist = build_longlist(OPTIONS, CSFS, "en")
    assert "| **O-3** Build | Preferred way forward | All | Shortlisted |" in longlist
    assert "Discarded: Fails fit" in longlist
    appraisal = build_appraisal(OPTIONS, CASHFLOWS, _Front(), "en")
    rows = [line for line in appraisal.splitlines() if line.startswith("| ") and "O-" in line]
    assert rows[0].startswith("| **O-3 Build**") and "| 80 |" in rows[0] and "1.67" in rows[0]
    assert "discounted at 3.5%" in appraisal and "{#tbl-economic-appraisal}" in appraisal
    assert "VANS (EUR)" in build_appraisal(OPTIONS, CASHFLOWS, _Front(), "es")
    assert "No cash flows" in build_appraisal(OPTIONS, [], _Front(), "en")


def test_example_builds_and_validates():
    assert (EXAMPLE / "data" / "cashflows.csv").is_file()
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
