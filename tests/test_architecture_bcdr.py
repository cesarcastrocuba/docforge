"""Tests for the bcdr document type: fields, generated tables and checks."""

from __future__ import annotations

import csv
from datetime import date, datetime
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
from docforge.packs.architecture.bcdr import (
    BcdrFields,
    build_bia_table,
    build_tests_table,
    check_bcdr,
    expand_bcdr_tables,
    format_duration,
    minus_months,
    normalize_result,
    normalize_strategy,
    parse_duration,
    services_from_rows,
)
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold

REPO_ROOT = Path(__file__).resolve().parents[1]
HEADER = [
    "service",
    "tier",
    "mtpd",
    "rto",
    "rpo",
    "strategy",
    "depends_on",
    "last_test",
    "test_result",
]


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


def write_services(root: Path, rows: list) -> Path:
    path = root / "workspace" / "bcdr" / "case" / "data" / "services.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(HEADER)
        for row in rows:
            writer.writerow(
                [row[column] for column in HEADER] if isinstance(row, dict) else row
            )
    return path


def make_project(tmp_path: Path, rows=None, **frontmatter) -> tuple[Path, Path]:
    root = tmp_path / "project"
    (root / "resources").mkdir(parents=True)
    (root / "resources" / "contact.yaml").write_text(
        "name: Jane Doe\nemail: jane@example.com\nphone: '+34 600 000 000'\n",
        encoding="utf-8",
    )
    data = {}
    if rows is not None:
        write_services(root, rows)
        data["data"] = {"services": "data/services.csv"}

    merged = {
        "title": "Fictional continuity plan",
        "doc_type": "bcdr",
        "language": "en",
        "organisation": "Fictional Water Services",
        "version": "1.0.0",
        "status": "Draft",
        "owner": "Continuity Manager",
        "review_date": "2026-11-02",
        **frontmatter,
        **data,
    }
    draft = root / "workspace" / "bcdr" / "case" / "draft.md"
    draft.parent.mkdir(parents=True, exist_ok=True)
    draft.write_text(
        "---\n" + yaml.safe_dump(merged, sort_keys=False, allow_unicode=True) + "---\n\n",
        encoding="utf-8",
    )
    return root, draft


def append_body(draft: Path, body: str) -> Path:
    draft.write_text(draft.read_text(encoding="utf-8") + body, encoding="utf-8")
    return draft


def run_check(draft: Path, root: Path) -> ValidationReport:
    ir = parse_draft_markdown(draft, root=root, expand_data=False)
    report = ValidationReport(target_path=draft, is_valid=True)
    check_bcdr(ir, root=root, report=report)
    return report


def codes(report: ValidationReport) -> list[str]:
    return [issue.rule for issue in report.issues]


def service(name="Billing", **overrides) -> dict[str, str]:
    row = {
        "service": name,
        "tier": "1",
        "mtpd": "4h",
        "rto": "2h",
        "rpo": "15m",
        "strategy": "warm-standby",
        "depends_on": "",
        "last_test": "2026-09-17",
        "test_result": "pass",
    }
    row.update(overrides)
    return row


# Registry and fields


def test_bcdr_is_discovered_as_an_architecture_type():
    assert pack_for("bcdr").name == "architecture"
    assert "bcdr" in doc_types()
    assert pack_fields("bcdr") is BcdrFields
    model = frontmatter_model("bcdr")
    assert {
        "title",
        "organisation",
        "system",
        "version",
        "status",
        "owner",
        "review_date",
        "data",
    } <= set(model.model_fields)


def test_bcdr_fields_need_an_organisation_or_a_system():
    for valid in (
        {"organisation": "Fictional Water"},
        {"system": "Order platform"},
        {"organisation": "Fictional Water", "system": "Order platform"},
    ):
        assert BcdrFields.model_validate(valid)
    for invalid in ({}, {"organisation": "  "}, {"version": "1.0"}):
        with pytest.raises(ValidationError):
            BcdrFields.model_validate(invalid)
    with pytest.raises(ValidationError):
        BcdrFields.model_validate({"organisation": "O", "adr_id": 1})


def test_bcdr_review_date_is_an_iso_date():
    fields = BcdrFields.model_validate({"organisation": "O", "review_date": " 2026-11-02 "})
    assert fields.review_date == "2026-11-02"
    assert BcdrFields.model_validate({"organisation": "O", "review_date": ""}).review_date is None
    for bad in ("2026-13-01", "02/11/2026", "20261102"):
        with pytest.raises(ValidationError):
            BcdrFields.model_validate({"organisation": "O", "review_date": bad})


def test_bcdr_accepts_yaml_dates(tmp_path: Path):
    # An unquoted YAML date reaches the model as a date object, not as text.
    assert BcdrFields.model_validate(
        {"organisation": "O", "review_date": date(2026, 11, 2)}
    ).review_date == "2026-11-02"
    assert BcdrFields.model_validate(
        {"organisation": "O", "review_date": datetime(2026, 11, 2, 8, 30)}
    ).review_date == "2026-11-02"

    # last_test may arrive as a date or a datetime from a YAML data file.
    services = services_from_rows(
        [
            service("Billing", last_test=date(2026, 9, 17)),
            service("Reporting", last_test=datetime(2026, 2, 19, 7, 30)),
        ]
    )
    assert [item.last_test for item in services] == ["2026-09-17", "2026-02-19"]

    root = tmp_path / "project"
    (root / "resources").mkdir(parents=True)
    draft = root / "workspace" / "bcdr" / "case" / "draft.md"
    draft.parent.mkdir(parents=True)
    draft.write_text(
        "---\ntitle: T\ndoc_type: bcdr\norganisation: O\nreview_date: 2026-11-02\n---\n\n",
        encoding="utf-8",
    )
    frontmatter = parse_draft_markdown(draft, root=root).frontmatter
    assert frontmatter.review_date == "2026-11-02"


def test_cover_fields_are_localised():
    english = frontmatter_model("bcdr").model_validate(
        {
            "title": "T",
            "doc_type": "bcdr",
            "organisation": "Fictional Water",
            "version": "1.0",
            "status": "approved",
            "owner": "Continuity Manager",
            "review_date": "2026-11-02",
            "language": "en",
        }
    )
    assert english.cover_meta == {
        "Organisation": "Fictional Water",
        "Version": "1.0",
        "Status": "approved",
        "Owner": "Continuity Manager",
        "Review date": "2026-11-02",
    }
    spanish = frontmatter_model("bcdr").model_validate(
        {"title": "T", "doc_type": "bcdr", "system": "Plataforma", "language": "es"}
    )
    assert spanish.cover_meta == {"Sistema": "Plataforma"}


def test_durations_are_parsed_into_minutes():
    assert parse_duration("30m").minutes == 30
    assert parse_duration("4h").minutes == 240
    assert parse_duration("2d").minutes == 2880
    assert parse_duration("1 H").minutes == 60
    assert parse_duration("90mins").minutes == 90
    assert parse_duration("1,5h").minutes == 90
    assert format_duration(parse_duration("1,5h"), "en") == "1.5h"
    assert format_duration(parse_duration("1,5h"), "es") == "1,5h"
    assert format_duration(parse_duration("4h"), "es") == "4h"
    assert parse_duration("") is None
    assert parse_duration("4 hours") is None
    assert parse_duration("soon") is None


def test_strategy_and_result_names_are_normalised():
    assert normalize_strategy("Warm Standby") is None
    assert normalize_strategy("warm_standby") == "warm-standby"
    assert normalize_strategy("backup") == "backup-restore"
    assert normalize_strategy("multi_site") == "multi-site"
    assert normalize_strategy("hot site") is None
    assert normalize_result("PASS") == "pass"
    assert normalize_result("partial") == "partial"
    assert normalize_result("passed") is None


def test_minus_months_clamps_to_the_month_end():
    assert minus_months(date(2026, 11, 2), 12) == date(2025, 11, 2)
    assert minus_months(date(2024, 2, 29), 12) == date(2023, 2, 28)
    assert minus_months(date(2026, 1, 15), 3) == date(2025, 10, 15)


# Scaffold


def test_bcdr_scaffold_validates_in_english_and_spanish(tmp_path: Path):
    for language, title in (
        ("en", "Exercising and Testing"),
        ("es", "Pruebas y Simulacros"),
    ):
        (tmp_path / "resources").mkdir(exist_ok=True)
        draft = create_document_scaffold(
            tmp_path, f"case-{language}", doc_type="bcdr", language=language
        )[0]
        text = draft.read_text(encoding="utf-8")
        assert title in text
        assert "<!-- bcdr-bia -->" in text
        assert "<!-- bcdr-tests -->" in text
        ir = parse_draft_markdown(draft, root=tmp_path)
        report = LongDocValidator().validate(ir, tmp_path)
        check_bcdr(ir, root=tmp_path, report=report)
        errors = [issue for issue in report.issues if issue.level == "error"]
        assert errors == [], errors


# Preprocessor


def test_bia_table_is_generated_and_localised(tmp_path: Path):
    rows = [
        service("Billing", tier="1", mtpd="4h", rto="2h", rpo="15m", strategy="warm-standby"),
        service("Reporting", tier="3", mtpd="5d", rto="2d", rpo="1d", strategy="backup-restore"),
        service("Batch intake", tier="2", mtpd="2h", rto="1,5h", rpo="15m", strategy="pilot-light"),
    ]
    root, draft = make_project(tmp_path, rows=rows)
    append_body(
        draft,
        "# Business Impact Analysis {#sec-business_impact_analysis}\n\n<!-- bcdr-bia -->\n",
    )
    content = parse_draft_markdown(draft, root=root).markdown_content

    assert "<!-- bcdr-bia -->" not in content
    assert "| Service | Tier | MTPD | RTO | RPO | Strategy |" in content
    assert "| Billing | Tier 1 | 4h | 2h | 15m | Warm standby |" in content
    assert "| Reporting | Tier 3 | 5d | 2d | 1d | Backup and restore |" in content
    assert "| Batch intake | Tier 2 | 2h | 1.5h | 15m | Pilot light |" in content
    assert ": Business impact analysis {#tbl-bcdr-bia}" in content

    spanish_root, spanish_draft = make_project(tmp_path / "es", rows=rows, language="es")
    append_body(
        spanish_draft,
        "# Análisis {#sec-business_impact_analysis}\n\n<!-- bcdr-bia -->\n",
    )
    spanish = parse_draft_markdown(spanish_draft, root=spanish_root).markdown_content
    assert "| Servicio | Nivel | MTPD | RTO | RPO | Estrategia |" in spanish
    assert "| Billing | Nivel 1 | 4h | 2h | 15m | Standby cálido |" in spanish
    assert "| Reporting | Nivel 3 | 5d | 2d | 1d | Copia de seguridad y restauración |" in spanish
    assert "| Batch intake | Nivel 2 | 2h | 1,5h | 15m | Sitio piloto |" in spanish
    assert ": Análisis de impacto en el negocio {#tbl-bcdr-bia}" in spanish


def test_tests_table_uses_the_latest_exercise_record(tmp_path: Path):
    rows = [
        service("Billing", last_test="2026-09-17", test_result="pass"),
        service("Supplier portal", last_test="2026-01-15", test_result="fail"),
        service("Planning", last_test="", test_result=""),
    ]
    root, draft = make_project(tmp_path, rows=rows)
    append_body(
        draft,
        "# Exercising {#sec-exercising_and_testing}\n\n<!-- bcdr-tests -->\n",
    )
    content = parse_draft_markdown(draft, root=root).markdown_content

    assert "| Service | Last test | Result |" in content
    assert "| Billing | 2026-09-17 | Pass |" in content
    assert "| Supplier portal | 2026-01-15 | Fail |" in content
    assert "| Planning | — | — |" in content
    assert ": Continuity exercise record {#tbl-bcdr-tests}" in content

    spanish_root, spanish_draft = make_project(tmp_path / "es", rows=rows, language="es")
    append_body(
        spanish_draft,
        "# Pruebas {#sec-exercising_and_testing}\n\n<!-- bcdr-tests -->\n",
    )
    spanish = parse_draft_markdown(spanish_draft, root=spanish_root).markdown_content
    assert "| Servicio | Última prueba | Resultado |" in spanish
    assert "| Billing | 2026-09-17 | Superada |" in spanish
    assert "| Supplier portal | 2026-01-15 | Fallida |" in spanish


def test_plan_without_data_explains_the_marker(tmp_path: Path):
    root, draft = make_project(tmp_path)
    append_body(
        draft,
        "# Business Impact Analysis {#sec-business_impact_analysis}\n\n<!-- bcdr-bia -->\n",
    )
    content = parse_draft_markdown(draft, root=root).markdown_content

    assert "<!-- bcdr-bia -->" not in content
    assert "No services declared" in content


def test_tiers_sort_as_numbers():
    services = services_from_rows(
        [
            service("Ten", tier="10"),
            service("Two", tier="2"),
            service("One", tier="1"),
        ]
    )
    table = build_bia_table(services, "en")
    assert table.index("| One | Tier 1") < table.index("| Two | Tier 2")
    assert table.index("| Two | Tier 2") < table.index("| Ten | 10")


def test_plan_tables_are_deterministic_from_any_row_order():
    rows = [
        service("Zulu", tier="2"),
        service("Alpha", tier="1"),
        service("Mike", tier="1"),
    ]
    forward = services_from_rows(rows)
    backward = services_from_rows(list(reversed(rows)))
    for language in ("en", "es"):
        assert build_bia_table(forward, language) == build_bia_table(backward, language)
        assert build_tests_table(forward, language) == build_tests_table(backward, language)


def test_expand_bcdr_tables_ignores_other_doc_types():
    assert (
        expand_bcdr_tables(
            markdown="<!-- bcdr-bia -->",
            frontmatter=type("F", (), {"doc_type": "tco", "language": "en"})(),
            draft_path=Path("draft.md"),
        )
        == "<!-- bcdr-bia -->"
    )


# Checks


def test_bcdr_rto_exceeds_mtpd(tmp_path: Path):
    root, draft = make_project(tmp_path, rows=[service("Billing", mtpd="2h", rto="4h")])
    report = run_check(draft, root)
    assert "bcdr_rto_exceeds_mtpd" in codes(report)
    assert not report.is_valid

    root, draft = make_project(
        tmp_path / "ok", rows=[service("Billing", mtpd="4h", rto="4h")]
    )
    assert "bcdr_rto_exceeds_mtpd" not in codes(run_check(draft, root))


def test_bcdr_unknown_dependency(tmp_path: Path):
    root, draft = make_project(
        tmp_path, rows=[service("Billing", depends_on="Identity platform")]
    )
    report = run_check(draft, root)
    assert "bcdr_unknown_dependency" in codes(report)
    assert not report.is_valid

    # Service names match without regard to case.
    root, draft = make_project(
        tmp_path / "ok",
        rows=[
            service("Billing", depends_on="identity platform"),
            service("Identity platform"),
        ],
    )
    assert "bcdr_unknown_dependency" not in codes(run_check(draft, root))


def test_bcdr_dependency_slower_is_a_warning(tmp_path: Path):
    root, draft = make_project(
        tmp_path,
        rows=[
            service("Billing", rto="2h", depends_on="Identity platform"),
            service("Identity platform", mtpd="8h", rto="8h"),
        ],
    )
    report = run_check(draft, root)
    assert "bcdr_dependency_slower" in codes(report)
    assert report.is_valid

    root, draft = make_project(
        tmp_path / "ok",
        rows=[
            service("Billing", rto="4h", depends_on="Identity platform"),
            service("Identity platform", rto="2h"),
        ],
    )
    assert "bcdr_dependency_slower" not in codes(run_check(draft, root))


def test_bcdr_untested_warns_without_a_test_or_after_twelve_months(tmp_path: Path):
    root, draft = make_project(tmp_path, rows=[service("Billing", last_test="")])
    report = run_check(draft, root)
    assert "bcdr_untested" in codes(report)
    assert report.is_valid

    root, draft = make_project(
        tmp_path / "old", rows=[service("Billing", last_test="2025-11-01")]
    )
    assert "bcdr_untested" in codes(run_check(draft, root))

    # Exactly twelve months before the review date is still accepted.
    root, draft = make_project(
        tmp_path / "edge", rows=[service("Billing", last_test="2025-11-02")]
    )
    assert "bcdr_untested" not in codes(run_check(draft, root))

    # Without a review date only a missing test warns.
    root, draft = make_project(
        tmp_path / "no-review",
        rows=[service("Billing", last_test="2020-01-01")],
        review_date="",
    )
    assert "bcdr_untested" not in codes(run_check(draft, root))


def test_bcdr_strategy_invalid(tmp_path: Path):
    root, draft = make_project(tmp_path, rows=[service("Billing", strategy="hot-site")])
    report = run_check(draft, root)
    assert "bcdr_strategy_invalid" in codes(report)
    assert not report.is_valid

    root, draft = make_project(
        tmp_path / "ok", rows=[service("Billing", strategy="multi-site")]
    )
    assert "bcdr_strategy_invalid" not in codes(run_check(draft, root))


def test_bcdr_test_result_invalid(tmp_path: Path):
    root, draft = make_project(tmp_path, rows=[service("Billing", test_result="passed")])
    report = run_check(draft, root)
    assert "bcdr_test_result_invalid" in codes(report)
    assert not report.is_valid

    root, draft = make_project(
        tmp_path / "ok", rows=[service("Billing", test_result="partial")]
    )
    assert "bcdr_test_result_invalid" not in codes(run_check(draft, root))


def test_bcdr_data_reports_malformed_rows(tmp_path: Path):
    root, draft = make_project(tmp_path, rows=[service("Billing", rto="2 hours")])
    report = run_check(draft, root)
    assert "bcdr_data" in codes(report)
    assert not report.is_valid

    root, draft = make_project(
        tmp_path / "duplicate", rows=[service("Billing"), service("billing")]
    )
    assert "bcdr_data" in codes(run_check(draft, root))

    root, draft = make_project(
        tmp_path / "date", rows=[service("Billing", last_test="17/09/2026")]
    )
    assert "bcdr_data" in codes(run_check(draft, root))


def test_bcdr_without_data_has_no_issues(tmp_path: Path):
    root, draft = make_project(tmp_path)
    report = run_check(draft, root)
    assert codes(report) == []
    assert report.is_valid


# Example


def test_bcdr_example_builds_and_validates():
    example = REPO_ROOT / "examples" / "architecture" / "bcdr"
    assert (example / "draft.md").is_file()
    assert (example / "data" / "services.csv").is_file()
    try:
        built = api.build(example, formats=["docx", "pdf"])
        assert built.ok, built.problems
        assert (example / "draft.docx").is_file()
        assert (example / "draft.pdf").is_file()

        report = api.validate(example, generate_previews=False)
        errors = [problem for problem in report.problems if problem.severity == "error"]
        assert errors == [], errors
        warnings = [problem for problem in report.problems if problem.severity == "warning"]
        assert warnings == [], warnings

        diagrams = api.diagram(example / "draft.md", check=True)
        assert diagrams.ok
        assert [p for p in diagrams.problems if p.severity in ("error", "warning")] == []
    finally:
        for path in example.rglob("*"):
            if path.is_file() and (
                path.suffix in (".pdf", ".docx") or path.name == ".build.json"
            ):
                path.unlink()
