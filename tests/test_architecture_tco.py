"""Tests for the tco document type: fields, generated tables and checks."""

from __future__ import annotations

import csv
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
    pack_fields,
    pack_for,
)
from docforge.packs.architecture.tco import (
    ISO_4217_CODES,
    TcoFields,
    build_tco_summary,
    check_tco,
    expand_tco_summary,
)
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold

REPO_ROOT = Path(__file__).resolve().parents[1]
COSTS_HEADER = ["scenario", "category", "item", "year", "amount", "kind"]
BENEFITS_HEADER = ["scenario", "item", "year", "amount"]


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


def write_csv(path: Path, header: list[str], rows: list[list[str]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)
    return path


def make_project(tmp_path: Path, costs=None, benefits=None, **frontmatter) -> tuple[Path, Path]:
    root = tmp_path / "project"
    (root / "resources").mkdir(parents=True)
    (root / "resources" / "contact.yaml").write_text(
        "name: Jane Doe\nemail: jane@example.com\nphone: '+34 600 000 000'\n",
        encoding="utf-8",
    )
    data = {}
    if costs is not None:
        write_csv(root / "workspace" / "tco" / "case" / "data" / "costs.csv", COSTS_HEADER, costs)
        data["costs"] = "data/costs.csv"
    if benefits is not None:
        write_csv(
            root / "workspace" / "tco" / "case" / "data" / "benefits.csv",
            BENEFITS_HEADER,
            benefits,
        )
        data["benefits"] = "data/benefits.csv"

    frontmatter = {
        "title": "Fictional TCO",
        "doc_type": "tco",
        "language": "en",
        "currency": "EUR",
        "horizon_years": 5,
        "scenarios": ["baseline"],
        **frontmatter,
    }
    if data:
        frontmatter["data"] = data
    draft = root / "workspace" / "tco" / "case" / "draft.md"
    draft.parent.mkdir(parents=True, exist_ok=True)
    draft.write_text(
        "---\n" + yaml.safe_dump(frontmatter, sort_keys=False, allow_unicode=True) + "---\n\n",
        encoding="utf-8",
    )
    return root, draft


def append_body(draft: Path, body: str) -> Path:
    draft.write_text(draft.read_text(encoding="utf-8") + body, encoding="utf-8")
    return draft


def run_check(draft: Path, root: Path) -> ValidationReport:
    ir = parse_draft_markdown(draft, root=root, expand_data=False)
    report = ValidationReport(target_path=draft, is_valid=True)
    check_tco(ir, root=root, report=report)
    return report


def codes(report: ValidationReport) -> list[str]:
    return [issue.rule for issue in report.issues]


# Registry and fields


def test_tco_is_discovered_as_an_architecture_type():
    assert pack_for("tco").name == "architecture"
    assert "tco" in doc_types()
    assert pack_fields("tco") is TcoFields
    model = frontmatter_model("tco")
    assert {"title", "currency", "horizon_years", "discount_rate", "scenarios", "data"} <= set(
        model.model_fields
    )


def test_tco_fields_require_currency_and_a_bounded_horizon():
    with pytest.raises(ValidationError):
        TcoFields.model_validate({"horizon_years": 5})
    with pytest.raises(ValidationError):
        TcoFields.model_validate({"currency": "EUR"})
    for years in (0, 11):
        with pytest.raises(ValidationError):
            TcoFields.model_validate({"currency": "EUR", "horizon_years": years})
    fields = TcoFields.model_validate(
        {"currency": "EUR", "horizon_years": 5, "discount_rate": 7.5, "scenarios": ["A", "B"]}
    )
    assert fields.scenarios == ["A", "B"]
    for bad in ([], ["A", "a"], [""]):
        with pytest.raises(ValidationError):
            TcoFields.model_validate(
                {"currency": "EUR", "horizon_years": 5, "scenarios": bad}
            )
    with pytest.raises(ValidationError):
        TcoFields.model_validate({"currency": "EUR", "horizon_years": 5, "adr_id": 1})


# Scaffold


def test_tco_scaffold_validates_in_english_and_spanish(tmp_path: Path):
    for language, title in (
        ("en", "Executive Summary"),
        ("es", "Resumen Ejecutivo"),
    ):
        (tmp_path / "resources").mkdir(exist_ok=True)
        draft = create_document_scaffold(
            tmp_path, f"case-{language}", doc_type="tco", language=language
        )[0]
        text = draft.read_text(encoding="utf-8")
        assert title in text
        assert "<!-- tco-summary -->" in text
        ir = parse_draft_markdown(draft, root=tmp_path)
        report = LongDocValidator().validate(ir, tmp_path)
        check_tco(ir, root=tmp_path, report=report)
        errors = [issue for issue in report.issues if issue.level == "error"]
        assert errors == [], errors


# Preprocessor


def test_tco_summary_tables_are_generated_with_npv_roi_and_payback(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        costs=[
            ["Pilot", "Hosting", "Servers", "1", "1500.00", "opex"],
            ["Pilot", "Migration", "Setup", "1", "1000.00", "capex"],
            ["Pilot", "Hosting", "Servers", "2", "500.00", "opex"],
        ],
        benefits=[["Pilot", "Savings", "2", "3600.00"]],
        horizon_years=2,
        discount_rate=10.0,
        scenarios=["Pilot"],
    )
    append_body(
        draft,
        "# Scenarios Compared {#sec-scenarios_compared}\n\n<!-- tco-summary -->\n",
    )

    content = parse_draft_markdown(draft, root=root).markdown_content

    assert "<!-- tco-summary -->" not in content
    assert (
        "| Scenario | Total cost | NPV | Total benefits | ROI | Payback (year) |" in content
    )
    assert "| Pilot | €3,000.00 | €2,685.95 | €3,600.00 | 20.0% | 2 |" in content
    assert "| 1 | €1,000.00 | €1,500.00 | €2,500.00 | €2,500.00 |" in content
    assert "| 2 | €0.00 | €500.00 | €500.00 | €3,000.00 |" in content
    assert "| **Total** | **€1,000.00** | **€2,000.00** | **€3,000.00** | **€3,000.00** |" in content
    assert ": Scenario comparison {#tbl-tco-comparison}" in content
    assert ": Pilot — annual cost profile {#tbl-tco-1}" in content


def test_tco_summary_formats_spanish_numbers(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        costs=[["Piloto", "Hosting", "Servidores", "1", "1234.56", "opex"]],
        benefits=[["Piloto", "Ahorro", "1", "2000.00"]],
        language="es",
        horizon_years=1,
        discount_rate=10.0,
        scenarios=["Piloto"],
    )
    append_body(draft, "# Escenarios {#sec-scenarios_compared}\n\n<!-- tco-summary -->\n")

    content = parse_draft_markdown(draft, root=root).markdown_content

    assert "| Escenario | Coste total | VAN | Beneficios totales | ROI | Recuperación (año) |" in content
    assert "1.234,56 €" in content
    assert "1.122,33 €" in content  # 1.234,56 / 1,10
    assert "2.000,00 €" in content
    assert "62,0%" in content
    assert ": Comparación de escenarios {#tbl-tco-comparison}" in content
    assert ": Piloto — perfil anual de costes {#tbl-tco-1}" in content


def test_tco_summary_without_optional_data_has_no_empty_columns(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        costs=[
            ["baseline", "Hosting", "Servers", "1", "100.00", "opex"],
            ["target", "Hosting", "Servers", "1", "50.00", "opex"],
        ],
        scenarios=["baseline", "target"],
    )
    append_body(draft, "## Scenarios\n\n<!-- tco-summary -->\n")
    content = parse_draft_markdown(draft, root=root).markdown_content

    assert "NPV" not in content
    assert "Total benefits" not in content
    assert "| Scenario | Total cost |" in content
    assert "| baseline | €100.00 |" in content
    assert "| target | €50.00 |" in content


def test_tco_summary_without_cost_data_explains_the_marker(tmp_path: Path):
    root, draft = make_project(tmp_path)
    append_body(draft, "## Scenarios\n\n<!-- tco-summary -->\n")
    content = parse_draft_markdown(draft, root=root).markdown_content

    assert "<!-- tco-summary -->" not in content
    assert "No cost data declared" in content
    assert "Scenario comparison" not in content


def test_tco_summary_is_deterministic():
    kwargs = dict(
        costs=[{"scenario": "A", "category": "x", "item": "y", "year": "1", "amount": "10", "kind": "opex"}],
        benefits=[],
        scenarios=["A"],
        horizon=1,
        currency="EUR",
        discount_rate=None,
        language="en",
    )
    assert build_tco_summary(**kwargs) == build_tco_summary(**kwargs)


def test_expand_tco_summary_ignores_other_doc_types():
    assert (
        expand_tco_summary(
            markdown="<!-- tco-summary -->",
            frontmatter=type("F", (), {"doc_type": "sad", "language": "en"})(),
            draft_path=Path("draft.md"),
        )
        == "<!-- tco-summary -->"
    )


# Checks


def test_tco_currency_invalid(tmp_path: Path):
    root, draft = make_project(tmp_path, currency="EURO")
    report = run_check(draft, root)
    assert "tco_currency_invalid" in codes(report)
    assert not report.is_valid

    for valid in ("EUR", "usd", "GBP"):
        root, draft = make_project(tmp_path / valid, currency=valid)
        assert "tco_currency_invalid" not in codes(run_check(draft, root))

    root, draft = make_project(tmp_path / "xyz", currency="XYZ")
    assert "tco_currency_invalid" in codes(run_check(draft, root))
    assert "EUR" in ISO_4217_CODES


def test_tco_year_out_of_horizon(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        costs=[["baseline", "Hosting", "Servers", "6", "100.00", "opex"]],
        horizon_years=5,
    )
    report = run_check(draft, root)
    assert "tco_year_out_of_horizon" in codes(report)

    root, draft = make_project(
        tmp_path / "ok",
        costs=[["baseline", "Hosting", "Servers", "5", "100.00", "opex"]],
        horizon_years=5,
    )
    assert "tco_year_out_of_horizon" not in codes(run_check(draft, root))


def test_tco_unknown_scenario(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        costs=[["other", "Hosting", "Servers", "1", "100.00", "opex"]],
        scenarios=["baseline"],
    )
    report = run_check(draft, root)
    assert "tco_unknown_scenario" in codes(report)

    root, draft = make_project(
        tmp_path / "ok",
        costs=[["Baseline", "Hosting", "Servers", "1", "100.00", "opex"]],
        scenarios=["baseline"],
    )
    assert "tco_unknown_scenario" not in codes(run_check(draft, root))


def test_tco_assumptions_missing(tmp_path: Path):
    root, draft = make_project(tmp_path)
    append_body(
        draft,
        "# Scope and Assumptions {#sec-scope_and_assumptions}\n\n<!-- a hint only -->\n",
    )
    assert "tco_assumptions_missing" in codes(run_check(draft, root))

    root, draft = make_project(tmp_path / "ok")
    append_body(
        draft,
        "# Scope and Assumptions {#sec-scope_and_assumptions}\n\n"
        "Labour is costed at the internal rate.\n",
    )
    assert "tco_assumptions_missing" not in codes(run_check(draft, root))


def test_tco_kind_invalid_is_a_warning(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        costs=[["baseline", "Hosting", "Servers", "1", "100.00", "capital"]],
    )
    report = run_check(draft, root)
    assert "tco_kind_invalid" in codes(report)
    assert report.is_valid

    root, draft = make_project(
        tmp_path / "ok",
        costs=[["baseline", "Hosting", "Servers", "1", "100.00", "capex"]],
    )
    assert "tco_kind_invalid" not in codes(run_check(draft, root))


def test_tco_data_reports_an_unreadable_file(tmp_path: Path):
    root, draft = make_project(tmp_path)
    data_file = root / "workspace" / "tco" / "case" / "data" / "costs.yaml"
    data_file.parent.mkdir(parents=True, exist_ok=True)
    data_file.write_text("not: a list\n", encoding="utf-8")
    text = draft.read_text(encoding="utf-8").replace(
        "title: Fictional TCO",
        "title: Fictional TCO\ndata:\n  costs: data/costs.yaml",
    )
    draft.write_text(text, encoding="utf-8")

    report = run_check(draft, root)
    assert "tco_data" in codes(report)
    assert not report.is_valid

    root, draft = make_project(
        tmp_path / "ok",
        costs=[["baseline", "Hosting", "Servers", "1", "100.00", "opex"]],
    )
    assert "tco_data" not in codes(run_check(draft, root))


# Example


def test_tco_example_builds_and_validates():
    example = REPO_ROOT / "examples" / "architecture" / "tco"
    assert (example / "draft.md").is_file()
    assert (example / "data" / "costs.csv").is_file()
    try:
        built = api.build(example, formats=["docx", "pdf"])
        assert built.ok, built.problems
        assert (example / "draft.docx").is_file()
        assert (example / "draft.pdf").is_file()

        report = api.validate(example, generate_previews=False)
        errors = [problem for problem in report.problems if problem.severity == "error"]
        assert errors == [], errors
    finally:
        for path in example.rglob("*"):
            if path.is_file() and (
                path.suffix in (".pdf", ".docx") or path.name == ".build.json"
            ):
                path.unlink()
