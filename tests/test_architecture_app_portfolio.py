"""Tests for the app-portfolio document type: fields, TIME tables and checks."""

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
from docforge.packs.architecture.app_portfolio import (
    Application,
    AppPortfolioFields,
    applications_from_rows,
    build_portfolio_assessment,
    build_portfolio_catalog,
    build_portfolio_cost,
    build_portfolio_time,
    check_app_portfolio,
    derive_time,
    expand_portfolio_tables,
)
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold

REPO_ROOT = Path(__file__).resolve().parents[1]
HEADER = [
    "id",
    "name",
    "owner",
    "capability",
    "business_value",
    "technical_fit",
    "annual_cost",
    "users",
    "time",
    "lifecycle",
]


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


def make_project(tmp_path: Path, applications=None, **frontmatter) -> tuple[Path, Path]:
    root = tmp_path / "project"
    (root / "resources").mkdir(parents=True)
    (root / "resources" / "contact.yaml").write_text(
        "name: Jane Doe\nemail: jane@example.com\nphone: '+34 600 000 000'\n",
        encoding="utf-8",
    )
    data = {}
    if applications is not None:
        write_csv(
            root / "workspace" / "app-portfolio" / "case" / "data" / "applications.csv",
            HEADER,
            applications,
        )
        data["applications"] = "data/applications.csv"

    frontmatter = {
        "title": "Fictional Portfolio",
        "doc_type": "app-portfolio",
        "language": "en",
        "organisation": "Fictional Group",
        "currency": "EUR",
        **frontmatter,
    }
    if data:
        frontmatter["data"] = data
    draft = root / "workspace" / "app-portfolio" / "case" / "draft.md"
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
    check_app_portfolio(ir, root=root, report=report)
    return report


def codes(report: ValidationReport) -> list[str]:
    return [issue.rule for issue in report.issues]


def application(**overrides) -> Application:
    values = {
        "id": "app-1",
        "name": "Application One",
        "owner": "Team",
        "capability": "",
        "business_value": 4,
        "technical_fit": 4,
        "annual_cost": 1000.0,
        "users": 10.0,
        "time_text": "",
        "declared_time": None,
    }
    values.update(overrides)
    return Application(**values)


# Registry and fields


def test_app_portfolio_is_discovered_as_an_architecture_type():
    assert pack_for("app-portfolio").name == "architecture"
    assert "app-portfolio" in doc_types()
    assert pack_fields("app-portfolio") is AppPortfolioFields
    model = frontmatter_model("app-portfolio")
    assert {
        "title",
        "organisation",
        "version",
        "status",
        "owner",
        "date",
        "currency",
        "data",
    } <= set(model.model_fields)


def test_app_portfolio_fields_require_an_iso_currency():
    with pytest.raises(ValidationError):
        AppPortfolioFields.model_validate({})
    for bad in ("EURO", "XYZ", "12", "euro"):
        with pytest.raises(ValidationError):
            AppPortfolioFields.model_validate({"currency": bad})
    fields = AppPortfolioFields.model_validate({"currency": "eur"})
    assert fields.currency == "EUR"
    with pytest.raises(ValidationError):
        AppPortfolioFields.model_validate({"currency": "EUR", "adr_id": 1})


def test_app_portfolio_cover_fields_are_localised():
    assert AppPortfolioFields.COVER_FIELDS
    model = frontmatter_model("app-portfolio")
    for attribute, label_es, label_en, _ in AppPortfolioFields.COVER_FIELDS:
        assert label_es and label_en
        assert attribute in model.model_fields, attribute

    english = model.model_validate(
        {
            "title": "Portfolio",
            "doc_type": "app-portfolio",
            "organisation": "Fictional Group",
            "currency": "EUR",
            "version": "1.0",
            "date": "2026-11-22",
            "language": "en",
        }
    )
    assert english.cover_meta == {
        "Organisation": "Fictional Group",
        "Version": "1.0",
        "Currency": "EUR",
    }

    spanish = model.model_validate(
        {
            "title": "Portfolio",
            "doc_type": "app-portfolio",
            "organisation": "Grupo Ficticio",
            "currency": "EUR",
            "version": "1.0",
            "language": "es",
        }
    )
    assert spanish.cover_meta == {
        "Organización": "Grupo Ficticio",
        "Versión": "1.0",
        "Moneda": "EUR",
    }


def test_derive_time_follows_the_documented_rule():
    assert derive_time(3, 3) == "Invest"
    assert derive_time(5, 5) == "Invest"
    assert derive_time(3, 2) == "Migrate"
    assert derive_time(5, 1) == "Migrate"
    assert derive_time(2, 3) == "Tolerate"
    assert derive_time(1, 5) == "Tolerate"
    assert derive_time(2, 2) == "Eliminate"
    assert derive_time(1, 1) == "Eliminate"
    assert derive_time(None, 3) is None


# Scaffold


def test_app_portfolio_scaffold_validates_in_english_and_spanish(tmp_path: Path):
    for language, title, header in (
        ("en", "Purpose and Scope", "Application Catalog"),
        ("es", "Propósito y Alcance", "Catálogo de Aplicaciones"),
    ):
        (tmp_path / "resources").mkdir(exist_ok=True)
        draft = create_document_scaffold(
            tmp_path, f"case-{language}", doc_type="app-portfolio", language=language
        )[0]
        text = draft.read_text(encoding="utf-8")
        assert title in text
        assert header in text
        assert "<!-- portfolio-catalog -->" in text
        ir = parse_draft_markdown(draft, root=tmp_path)
        report = LongDocValidator().validate(ir, tmp_path)
        check_app_portfolio(ir, root=tmp_path, report=report)
        errors = [issue for issue in report.issues if issue.level == "error"]
        assert errors == [], errors


# Preprocessors


def test_app_portfolio_catalog_is_generated_with_money_and_time(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        applications=[
            ["crm", "CRM Suite", "Customer Team", "customer", "5", "4", "120000.00", "1400", ""],
            ["fax", "Fax Gateway", "Integration Team", "", "1", "2", "3000.50", "15", "Eliminate"],
        ],
    )
    append_body(draft, "# Application Catalog {#sec-catalog}\n\n<!-- portfolio-catalog -->\n")

    content = parse_draft_markdown(draft, root=root).markdown_content

    assert "<!-- portfolio-catalog -->" not in content
    assert "| ID | Application | Owner | Capability | Lifecycle |" in content
    assert "| crm | CRM Suite | Customer Team | customer | — |" in content
    assert "| fax | Fax Gateway | Integration Team | — | — |" in content
    assert "| ID | Business value | Technical fit | Annual cost | Users | TIME |" in content
    assert "| crm | 5 | 4 | €120,000.00 | 1,400 | Invest |" in content
    assert "| fax | 1 | 2 | €3,000.50 | 15 | Eliminate |" in content
    assert ": Application catalog {#tbl-portfolio-catalog}" in content
    assert ": Application assessment {#tbl-portfolio-assessment}" in content


def test_app_portfolio_catalog_formats_spanish_numbers(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        applications=[
            ["crm", "CRM Suite", "Equipo de Clientes", "clientes", "5", "4", "1234.56", "1400", ""],
        ],
        language="es",
    )
    append_body(draft, "# Catálogo {#sec-catalog}\n\n<!-- portfolio-catalog -->\n")

    content = parse_draft_markdown(draft, root=root).markdown_content

    assert "| ID | Aplicación | Responsable | Capacidad | Ciclo de vida |" in content
    assert "| crm | CRM Suite | Equipo de Clientes | clientes | — |" in content
    assert "| ID | Valor de negocio | Encaje técnico | Coste anual | Usuarios | TIME |" in content
    assert "| crm | 5 | 4 | 1.234,56 € | 1.400 | Invertir |" in content
    assert ": Catálogo de aplicaciones {#tbl-portfolio-catalog}" in content
    assert ": Evaluación de aplicaciones {#tbl-portfolio-assessment}" in content


def test_app_portfolio_catalog_shows_the_lifecycle_state(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        applications=[
            ["crm", "CRM Suite", "Team", "customer", "5", "4", "10.00", "1", "", "active"],
        ],
    )
    append_body(draft, "# Application Catalog {#sec-catalog}\n\n<!-- portfolio-catalog -->\n")
    content = parse_draft_markdown(draft, root=root).markdown_content

    assert "| ID | Application | Owner | Capability | Lifecycle |" in content
    assert "| crm | CRM Suite | Team | customer | active |" in content


def test_app_portfolio_duplicate_ids_are_compared_without_case(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        applications=[
            ["CRM", "CRM Suite", "Team", "", "3", "3", "10.00", "1", ""],
            ["crm", "CRM Legacy", "Team", "", "3", "3", "10.00", "1", ""],
        ],
    )
    report = run_check(draft, root)
    assert "portfolio_duplicate_id" in codes(report)
    assert not report.is_valid


def test_portfolio_score_accepts_a_decimal_comma(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        applications=[["crm", "CRM Suite", "Team", "", "3,0", "4,0", "10.00", "1", ""]],
    )
    report = run_check(draft, root)
    assert "portfolio_score_range" not in codes(report)
    assert report.is_valid
    assert applications_from_rows(
        [{"id": "crm", "business_value": "3,0", "technical_fit": "4,0"}]
    )[0].business_value == 3


def test_app_portfolio_time_matrix_places_applications_in_their_quadrant(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        applications=[
            ["invest", "Invest App", "Team", "", "4", "4", "10.00", "1", ""],
            ["migrate", "Migrate App", "Team", "", "4", "2", "10.00", "1", ""],
            ["tolerate", "Tolerate App", "Team", "", "2", "4", "10.00", "1", ""],
            ["eliminate", "Eliminate App", "Team", "", "2", "2", "10.00", "1", ""],
        ],
    )
    append_body(draft, "# TIME Assessment {#sec-time_assessment}\n\n<!-- portfolio-time -->\n")
    content = parse_draft_markdown(draft, root=root).markdown_content

    assert (
        "| Business value / Technical fit | Strong fit (3-5) | Weak fit (1-2) |" in content
    )
    assert "| High value (3-5) | **Invest**: Invest App | **Migrate**: Migrate App |" in content
    assert "| Low value (1-2) | **Tolerate**: Tolerate App | **Eliminate**: Eliminate App |" in content
    assert ": TIME matrix {#tbl-portfolio-time}" in content


def test_app_portfolio_time_matrix_is_localised(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        applications=[["invest", "CRM", "Equipo", "", "4", "4", "10.00", "1", ""]],
        language="es",
    )
    append_body(draft, "# TIME {#sec-time_assessment}\n\n<!-- portfolio-time -->\n")
    content = parse_draft_markdown(draft, root=root).markdown_content

    assert "| Valor de negocio / Encaje técnico | Encaje fuerte (3-5) | Encaje débil (1-2) |" in content
    assert "| Alto valor (3-5) | **Invertir**: CRM | **Migrar**: — |" in content
    assert "| Bajo valor (1-2) | **Tolerar**: — | **Eliminar**: — |" in content


def test_app_portfolio_cost_table_counts_and_sums_each_quadrant(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        applications=[
            ["one", "One", "Team", "", "4", "4", "1000.00", "1", ""],
            ["two", "Two", "Team", "", "5", "3", "2000.00", "1", ""],
            ["three", "Three", "Team", "", "2", "2", "500.00", "1", ""],
        ],
    )
    append_body(draft, "# Cost {#sec-cost_by_quadrant}\n\n<!-- portfolio-cost -->\n")
    content = parse_draft_markdown(draft, root=root).markdown_content

    assert "| TIME quadrant | Applications | Annual cost |" in content
    assert "| Invest | 2 | €3,000.00 |" in content
    assert "| Migrate | 0 | €0.00 |" in content
    assert "| Tolerate | 0 | €0.00 |" in content
    assert "| Eliminate | 1 | €500.00 |" in content
    assert "| **Total** | **3** | **€3,500.00** |" in content
    assert ": Annual cost per quadrant {#tbl-portfolio-cost}" in content


def test_app_portfolio_cost_table_formats_spanish_numbers(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        applications=[["one", "Uno", "Equipo", "", "4", "4", "1234567.89", "1", ""]],
        language="es",
    )
    append_body(draft, "# Coste {#sec-cost_by_quadrant}\n\n<!-- portfolio-cost -->\n")
    content = parse_draft_markdown(draft, root=root).markdown_content

    assert "| Cuadrante TIME | Aplicaciones | Coste anual |" in content
    assert "| Invertir | 1 | 1.234.567,89 € |" in content
    assert "| **Total** | **1** | **1.234.567,89 €** |" in content


def test_app_portfolio_without_data_explains_the_marker(tmp_path: Path):
    root, draft = make_project(tmp_path)
    append_body(
        draft,
        "# Catalog {#sec-catalog}\n\n<!-- portfolio-catalog -->\n"
        "<!-- portfolio-time -->\n<!-- portfolio-cost -->\n",
    )
    content = parse_draft_markdown(draft, root=root).markdown_content
    assert "<!-- portfolio-catalog -->" not in content
    assert "No applications declared" in content
    assert "Application catalog" not in content

    root, draft = make_project(tmp_path / "es", language="es")
    append_body(draft, "# Catálogo {#sec-catalog}\n\n<!-- portfolio-catalog -->\n")
    content = parse_draft_markdown(draft, root=root).markdown_content
    assert "No se han declarado aplicaciones" in content


def test_app_portfolio_tables_are_deterministic():
    applications = [
        application(id="b", name="Beta", business_value=2, technical_fit=1),
        application(id="a", name="Alpha", business_value=4, technical_fit=4),
    ]
    shuffled = list(reversed(applications))
    builders = (
        lambda items: build_portfolio_catalog(items, "en"),
        lambda items: build_portfolio_assessment(items, "EUR", "en"),
        lambda items: build_portfolio_time(items, "en"),
        lambda items: build_portfolio_cost(items, "EUR", "en"),
    )
    for build in builders:
        first = build(applications)
        assert first == build(applications)
        assert first == build(shuffled)


def test_expand_app_portfolio_tables_ignores_other_doc_types():
    assert (
        expand_portfolio_tables(
            markdown="<!-- portfolio-catalog -->",
            frontmatter=type("F", (), {"doc_type": "sad", "language": "en"})(),
            draft_path=Path("draft.md"),
        )
        == "<!-- portfolio-catalog -->"
    )


# Checks


def test_portfolio_score_range(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        applications=[["a", "A", "Team", "", "6", "0", "10.00", "1", ""]],
    )
    report = run_check(draft, root)
    assert "portfolio_score_range" in codes(report)
    assert not report.is_valid

    root, draft = make_project(
        tmp_path / "missing",
        applications=[["a", "A", "Team", "", "", "3", "10.00", "1", ""]],
    )
    assert "portfolio_score_range" in codes(run_check(draft, root))

    root, draft = make_project(
        tmp_path / "ok",
        applications=[
            ["a", "A", "Team", "", "1", "5", "10.00", "1", ""],
            ["b", "B", "Team", "", "5", "1", "10.00", "1", ""],
        ],
    )
    assert "portfolio_score_range" not in codes(run_check(draft, root))


def test_portfolio_duplicate_id(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        applications=[
            ["same", "A", "Team", "", "3", "3", "10.00", "1", ""],
            ["same", "B", "Team", "", "3", "3", "10.00", "1", ""],
        ],
    )
    report = run_check(draft, root)
    assert "portfolio_duplicate_id" in codes(report)
    assert not report.is_valid

    root, draft = make_project(
        tmp_path / "ok",
        applications=[
            ["one", "A", "Team", "", "3", "3", "10.00", "1", ""],
            ["two", "B", "Team", "", "3", "3", "10.00", "1", ""],
        ],
    )
    assert "portfolio_duplicate_id" not in codes(run_check(draft, root))


def test_portfolio_time_disagrees_is_a_warning(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        applications=[["a", "A", "Team", "", "5", "5", "10.00", "1", "Eliminate"]],
    )
    report = run_check(draft, root)
    assert "portfolio_time_disagrees" in codes(report)
    assert report.is_valid

    root, draft = make_project(
        tmp_path / "ok",
        applications=[["a", "A", "Team", "", "5", "5", "10.00", "1", "Invest"]],
    )
    assert "portfolio_time_disagrees" not in codes(run_check(draft, root))


def test_portfolio_time_invalid(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        applications=[["a", "A", "Team", "", "5", "5", "10.00", "1", "Improve"]],
    )
    report = run_check(draft, root)
    assert "portfolio_time_invalid" in codes(report)
    assert not report.is_valid

    root, draft = make_project(
        tmp_path / "ok",
        applications=[["a", "A", "Team", "", "5", "5", "10.00", "1", "invest"]],
    )
    assert "portfolio_time_invalid" not in codes(run_check(draft, root))


def test_portfolio_data_reports_an_unreadable_file(tmp_path: Path):
    root, draft = make_project(tmp_path)
    data_file = root / "workspace" / "app-portfolio" / "case" / "data" / "applications.yaml"
    data_file.parent.mkdir(parents=True, exist_ok=True)
    data_file.write_text("not: a list\n", encoding="utf-8")
    text = draft.read_text(encoding="utf-8").replace(
        "title: Fictional Portfolio",
        "title: Fictional Portfolio\ndata:\n  applications: data/applications.yaml",
    )
    draft.write_text(text, encoding="utf-8")

    report = run_check(draft, root)
    assert "portfolio_data" in codes(report)
    assert not report.is_valid

    root, draft = make_project(
        tmp_path / "ok",
        applications=[["a", "A", "Team", "", "3", "3", "10.00", "1", ""]],
    )
    assert "portfolio_data" not in codes(run_check(draft, root))


def test_applications_from_rows_reads_scores_and_times():
    rows = applications_from_rows(
        [
            {
                "id": "a",
                "name": "Alpha",
                "business_value": "4",
                "technical_fit": 2,
                "annual_cost": "1.234,50",
                "users": "1,200",
                "time": "migrate",
            }
        ]
    )
    assert rows[0].business_value == 4
    assert rows[0].technical_fit == 2
    assert rows[0].annual_cost == pytest.approx(1234.5)
    assert rows[0].users == pytest.approx(1200)
    assert rows[0].time == "Migrate"


# Example


def test_app_portfolio_word_cover_lists_its_fields_once(tmp_path: Path):
    from docx import Document

    root, draft = make_project(
        tmp_path,
        applications=[["a", "A", "Team", "", "4", "4", "10.00", "1", ""]],
        date="2026-11-22",
    )
    result = api.build(draft.parent, formats=["docx"])
    assert result.ok, result.problems

    text = "\n".join(paragraph.text for paragraph in Document(str(draft.with_suffix(".docx"))).paragraphs)
    assert "Organisation: Fictional Group" in text
    assert "Currency: EUR" in text
    # The long-document cover already prints the date; the cover fields must not repeat it.
    assert text.count("Date:") == 1


def test_app_portfolio_example_builds_and_validates():
    example = REPO_ROOT / "examples" / "architecture" / "app-portfolio"
    assert (example / "draft.md").is_file()
    assert (example / "data" / "applications.csv").is_file()
    try:
        built = api.build(example, formats=["docx", "pdf"])
        assert built.ok, built.problems
        assert (example / "draft.docx").is_file()
        assert (example / "draft.pdf").is_file()

        report = api.validate(example, generate_previews=False)
        assert report.problems == [], report.problems

        diagrams = api.diagram(example / "draft.md", check=True)
        assert diagrams.problems == [], diagrams.problems
    finally:
        for path in example.rglob("*"):
            if path.is_file() and (
                path.suffix in (".pdf", ".docx") or path.name == ".build.json"
            ):
                path.unlink()
