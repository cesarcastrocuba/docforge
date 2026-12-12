"""Tests for the api-guidelines document type of the architecture pack."""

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
from docforge.packs.architecture.api_guidelines import (
    CONFORMANCE_EN,
    ApiGuidelinesFields,
    build_problems,
    build_rules,
    build_summary,
    check_api_guidelines,
    keywords_in,
    normalize_level,
)
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "architecture" / "api-guidelines"

RULE = {"id": "ERR-01", "category": "Errors", "level": "MUST",
        "statement": "Error responses MUST use problem details.", "rationale": "One format", "lint": "error-format"}
SOFT = {"id": "NAM-01", "category": "Naming", "level": "SHOULD", "statement": "Paths SHOULD use plural nouns."}
PROBLEM = {"type": "https://api.example.com/problems/out-of-stock", "title": "Out of stock", "status": 409, "use": "Too many units"}


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


def _codes(root: Path, rules, problems=None) -> list[str]:
    folder = root / "workspace" / "api-guidelines" / "case"
    (folder / "data").mkdir(parents=True, exist_ok=True)
    data = {}
    if rules is not None:
        (folder / "data" / "rules.yaml").write_text(yaml.safe_dump(rules), encoding="utf-8")
        data["rules"] = "data/rules.yaml"
    if problems is not None:
        (folder / "data" / "problems.yaml").write_text(yaml.safe_dump(problems), encoding="utf-8")
        data["problems"] = "data/problems.yaml"
    front = {"title": "A", "doc_type": "api-guidelines", "language": "en", "date": "2026-12-08", "data": data}
    draft = folder / "draft.md"
    draft.write_text("---\n" + yaml.safe_dump(front) + "---\n\n# Rules\n", encoding="utf-8")
    ir = parse_draft_markdown(draft, root=root)
    report = ValidationReport(target_path=draft, is_valid=True)
    check_api_guidelines(ir, root=root, report=report)
    return [issue.rule for issue in report.issues]


def test_api_guidelines_is_discovered_with_its_fields():
    assert pack_for("api-guidelines").name == "architecture"
    assert "api-guidelines" in doc_types()
    assert pack_fields("api-guidelines") is ApiGuidelinesFields
    assert {"scope", "openapi_version"} <= set(frontmatter_model("api-guidelines").model_fields)
    assert ApiGuidelinesFields.model_validate({"openapi_version": 3.1}).openapi_version == "3.1"
    with pytest.raises(ValidationError):
        ApiGuidelinesFields.model_validate({"openapi_version": "2.0"})


@pytest.mark.parametrize("language,heading", [("en", "Errors"), ("es", "Errores")])
def test_scaffold_validates_in_en_and_es(tmp_path, language, heading):
    (tmp_path / "resources").mkdir()
    path = create_document_scaffold(tmp_path, "platform", doc_type="api-guidelines", language=language)[0]
    assert heading in path.read_text(encoding="utf-8")
    ir = parse_draft_markdown(path, root=tmp_path)
    report = LongDocValidator().validate(ir, tmp_path)
    for check in pack_checks("api-guidelines", tmp_path):
        check(ir=ir, output_dir=path.parent, root=tmp_path, report=report)
    errors = [issue.rule for issue in report.issues if issue.level == "error"]
    assert errors == ["api_rules_missing"]


@pytest.mark.parametrize(
    "raw,expected",
    [("must", "MUST"), ("Must not", "MUST NOT"), ("SHALL", "MUST"), ("recommended", "SHOULD"),
     ("not recommended", "SHOULD NOT"), ("OPTIONAL", "MAY"), ("could", None)],
)
def test_bcp14_levels(raw, expected):
    assert normalize_level(raw) == expected


def test_keywords_are_read_longest_first_and_only_in_capitals():
    assert keywords_in("Clients MUST NOT retry; servers SHALL log") == ["MUST NOT", "MUST"]
    assert keywords_in("you must try") == []


def test_consistent_rules_pass(tmp_path):
    assert _codes(tmp_path, [RULE, SOFT], [PROBLEM]) == []


@pytest.mark.parametrize(
    "change,code",
    [
        ({"id": ""}, "api_id_missing"),
        ({"level": "could"}, "api_level_invalid"),
        ({"statement": ""}, "api_statement_missing"),
        ({"statement": "Error responses use problem details."}, "api_keyword_missing"),
        ({"statement": "Error responses SHOULD use problem details."}, "api_keyword_mismatch"),
        ({"category": ""}, "api_category_missing"),
        ({"rationale": ""}, "api_rationale_missing"),
    ],
)
def test_each_rule_check_fires(tmp_path, change, code):
    assert code in _codes(tmp_path, [dict(RULE, **change), SOFT])


@pytest.mark.parametrize(
    "change,code",
    [
        ({"type": ""}, "api_problem_type_missing"),
        ({"type": "/problems/out-of-stock"}, "api_problem_type_relative"),
        ({"type": "about:blank"}, "api_problem_blank"),
        ({"title": ""}, "api_problem_title_missing"),
        ({"status": 200}, "api_problem_status_invalid"),
        ({"status": "conflict"}, "api_problem_status_invalid"),
    ],
)
def test_each_problem_check_fires(tmp_path, change, code):
    assert code in _codes(tmp_path, [RULE], [dict(PROBLEM, **change)])


def test_missing_and_duplicate(tmp_path):
    assert "api_rules_missing" in _codes(tmp_path, None)
    assert "api_duplicate" in _codes(tmp_path, [RULE, dict(SOFT, id="err-01")])
    assert "api_problem_duplicate" in _codes(tmp_path, [RULE], [PROBLEM, PROBLEM])


def test_tables():
    summary = build_summary([RULE, SOFT], "en")
    assert summary.splitlines()[0] == "| Category | MUST | SHOULD | Automated |"
    assert "| Errors | 1 | 0 | 1 |" in summary
    rules = build_rules([RULE, SOFT], "en")
    assert "{#tbl-api-rules-errors}" in rules and "{#tbl-api-rules-naming}" in rules
    assert "*Why: One format*" in rules and "`error-format`" in rules
    problems = build_problems([PROBLEM], "es")
    assert "Miembros de los detalles del problema (RFC 9457)" in problems and "`https://api.example.com/problems/out-of-stock`" in problems
    assert "Problem types" not in build_problems(None, "en")
    assert "BCP 14 [RFC 2119] [RFC 8174]" in CONFORMANCE_EN


def test_example_builds_and_validates():
    assert (EXAMPLE / "data" / "rules.yaml").is_file()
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
