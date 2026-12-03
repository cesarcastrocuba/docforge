"""Tests for the readiness document type: pillars, generated tables and checks."""

from __future__ import annotations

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
from docforge.packs.architecture.readiness import (
    PILLARS,
    ReadinessFields,
    check_readiness,
    expand_readiness_tables,
    normalize_pillar,
    open_items,
    open_items_table,
    summary_table,
)
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold

REPO_ROOT = Path(__file__).resolve().parents[1]

HEADER = "id,pillar,question,status,risk,evidence,owner,due\n"

CHECKLIST = (
    HEADER
    + "REL-01,reliability,Is recovery tested?,met,high,Failover test 2026-10-28,Site Reliability,\n"
    + "SEC-01,security,Is the threat model reviewed?,not-met,medium,,Security Engineering,2026-11-29\n"
    + "REL-02,reliability,Is a load test recorded?,partial,high,Load test at 1.4x peak,Performance Engineering,2026-11-28\n"
    + "SEC-02,security,Is the data classification recorded?,n/a,low,,,\n"
    + "PERF-01,performance-efficiency,Is p95 within objective?,met,low,k6 report 2026-11-12,Performance Engineering,\n"
)


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


def write_case(
    root: Path,
    *,
    rows: str | None = CHECKLIST,
    language: str = "en",
    decision: str = "go-with-conditions",
    body: str | None = None,
    **frontmatter,
) -> Path:
    case = root / "workspace" / "readiness" / "case"
    case.mkdir(parents=True, exist_ok=True)
    data = {
        "title": "Production readiness review",
        "doc_type": "readiness",
        "service": "Order Intake Service",
        "review_date": "2026-11-18",
        "decision": decision,
        "language": language,
    }
    if rows is not None:
        (case / "data").mkdir(exist_ok=True)
        (case / "data" / "checklist.csv").write_text(rows, encoding="utf-8")
        data["data"] = {"checklist": "data/checklist.csv"}
    data.update(frontmatter)
    draft = case / "draft.md"
    default_body = (
        "# Summary and Decision {#sec-summary_and_decision}\n\nGo with conditions.\n\n"
        "# Results by Pillar {#sec-results_by_pillar}\n\n<!-- readiness-summary -->\n\n"
        "# Open Items and Conditions {#sec-open_items}\n\n<!-- readiness-open-items -->\n"
    )
    draft.write_text(
        "---\n"
        + yaml.safe_dump(data, sort_keys=False, allow_unicode=True)
        + "---\n\n"
        + (body if body is not None else default_body),
        encoding="utf-8",
    )
    return draft


def run_check(draft: Path, root: Path) -> ValidationReport:
    ir = parse_draft_markdown(draft, root=root, expand_data=False)
    report = ValidationReport(target_path=draft, is_valid=True)
    check_readiness(ir, root=root, report=report)
    return report


def codes(report: ValidationReport) -> list[str]:
    return [issue.rule for issue in report.issues]


# Registry and fields


def test_readiness_is_discovered_as_an_architecture_type():
    assert pack_for("readiness").name == "architecture"
    assert "readiness" in doc_types()
    assert pack_fields("readiness") is ReadinessFields
    model = frontmatter_model("readiness")
    assert {
        "title",
        "service",
        "review_date",
        "launch_date",
        "reviewers",
        "decision",
        "data",
    } <= set(model.model_fields)


def test_readiness_fields_validate_the_decision_and_reviewers():
    fields = ReadinessFields.model_validate(
        {
            "service": "Orders",
            "review_date": "2026-11-18",
            "launch_date": "2026-12-02",
            "decision": "Go With Conditions",
            "reviewers": "Site Reliability",
        }
    )
    assert fields.decision == "go-with-conditions"
    assert fields.reviewers == ["Site Reliability"]
    assert ReadinessFields.model_validate({}).decision == "pending"

    for decision in ("go", "go-with-conditions", "no-go", "pending"):
        assert ReadinessFields.model_validate({"decision": decision}).decision == decision
    with pytest.raises(ValidationError):
        ReadinessFields.model_validate({"decision": "maybe"})
    with pytest.raises(ValidationError):
        ReadinessFields.model_validate({"unknown_field": "x"})


def test_readiness_cover_fields_are_localized():
    model = frontmatter_model("readiness")
    english = model.model_validate(
        {
            "title": "PRR",
            "doc_type": "readiness",
            "service": "Order Intake Service",
            "review_date": "2026-11-18",
            "launch_date": "2026-12-02",
            "decision": "go-with-conditions",
            "reviewers": ["Ana Torres", "Miguel Santos"],
            "language": "en",
        }
    )
    assert english.cover_meta == {
        "Service": "Order Intake Service",
        "Review date": "2026-11-18",
        "Launch date": "2026-12-02",
        "Decision": "Go with conditions",
        "Reviewers": "Ana Torres, Miguel Santos",
    }

    spanish = model.model_validate(
        {
            "title": "PRR",
            "doc_type": "readiness",
            "service": "Servicio de Pedidos",
            "review_date": "2026-11-18",
            "decision": "no-go",
            "language": "es",
        }
    )
    assert spanish.cover_meta["Servicio"] == "Servicio de Pedidos"
    assert spanish.cover_meta["Fecha de revisión"] == "2026-11-18"
    assert spanish.cover_meta["Decisión"] == "No adelante"
    assert "Launch date" not in spanish.cover_meta


# Scaffold


@pytest.mark.parametrize(
    ("language", "heading"),
    [("en", "Results by Pillar"), ("es", "Resultados por Pilar")],
)
def test_readiness_scaffold_validates_in_english_and_spanish(
    tmp_path: Path, language: str, heading: str
):
    (tmp_path / "resources").mkdir(exist_ok=True)
    draft = create_document_scaffold(
        tmp_path, f"order-intake-{language}", doc_type="readiness", language=language
    )[0]
    text = draft.read_text(encoding="utf-8")
    assert heading in text
    assert "<!-- readiness-summary -->" in text
    assert "<!-- readiness-open-items -->" in text

    ir = parse_draft_markdown(draft, root=tmp_path)
    report = LongDocValidator().validate(ir, tmp_path)
    check_readiness(ir, root=tmp_path, report=report)
    errors = [issue for issue in report.issues if issue.level == "error"]
    assert errors == [], errors
    assert "No checklist items declared" in ir.markdown_content or "No se han declarado" in ir.markdown_content


# Generated tables


def test_summary_table_counts_every_pillar_and_excludes_not_applicable(tmp_path: Path):
    root = tmp_path / "project"
    draft = write_case(root)
    content = parse_draft_markdown(draft, root=root).markdown_content

    assert "<!-- readiness-summary -->" not in content
    assert "| Pillar | Items | Met | Partial | Not met | % met |" in content
    for label in (
        "Operational excellence",
        "Security",
        "Reliability",
        "Performance efficiency",
        "Cost optimization",
        "Sustainability",
    ):
        assert f"| {label} |" in content
    # Reliability: two applicable items, one met and one partial.
    assert "| Reliability | 2 | 1 | 1 | 0 | 50.0% |" in content
    # Security: the n/a item does not count and the not-met one makes 0 %.
    assert "| Security | 1 | 0 | 0 | 1 | 0.0% |" in content
    # A pillar with no applicable item shows an em dash, not a meaningless 0.0 %.
    assert "| Operational excellence | 0 | 0 | 0 | 0 | — |" in content
    # The four applicable items of the fixture: two met.
    assert "| **Total** | **4** | **2** | **1** | **1** | **50.0%** |" in content
    assert ": Results by pillar {#tbl-readiness-summary}" in content


def test_invalid_status_stays_out_of_every_summary_column():
    rows = [
        {"id": "OE-01", "pillar": "operational-excellence", "status": "met", "risk": "low", "evidence": "Runbook"},
        {"id": "OE-02", "pillar": "operational-excellence", "status": "done", "risk": "low"},
    ]
    table = summary_table(rows, "en")
    assert "| Operational excellence | 1 | 1 | 0 | 0 | 100.0% |" in table
    assert "| **Total** | **1** | **1** | **0** | **0** | **100.0%** |" in table


def test_summary_with_no_applicable_items_shows_an_em_dash():
    rows = [
        {"id": "SEC-01", "pillar": "security", "status": "n/a", "risk": "low"},
    ]
    table = summary_table(rows, "en")
    assert "| Security | 0 | 0 | 0 | 0 | — |" in table
    assert "| **Total** | **0** | **0** | **0** | **0** | **—** |" in table


def test_open_items_table_sorts_by_risk_and_hides_closed_items(tmp_path: Path):
    root = tmp_path / "project"
    draft = write_case(root)
    content = parse_draft_markdown(draft, root=root).markdown_content

    assert "<!-- readiness-open-items -->" not in content
    assert "| ID | Pillar | Question | Status | Risk | Owner | Due |" in content
    assert "REL-02" in content and "SEC-01" in content
    assert "REL-01" not in content and "PERF-01" not in content and "SEC-02" not in content
    # SEC-01 comes first in the file; the table puts the high risk first.
    assert content.index("REL-02") < content.index("SEC-01")
    assert "| REL-02 | Reliability | Is a load test recorded? | Partial | High | Performance Engineering | 2026-11-28 |" in content
    assert ": Open items and conditions {#tbl-readiness-open-items}" in content


def test_open_items_keep_file_order_within_a_risk():
    rows = [
        {"id": "PRR-10", "pillar": "security", "status": "partial", "risk": "high"},
        {"id": "PRR-2", "pillar": "reliability", "status": "not-met", "risk": "high"},
        {"id": "PRR-3", "pillar": "security", "status": "partial", "risk": "low"},
    ]
    assert [row["id"] for row in open_items(rows)] == ["PRR-10", "PRR-2", "PRR-3"]
    table = open_items_table(rows, "en")
    assert table.index("PRR-10") < table.index("PRR-2") < table.index("PRR-3")


def test_generated_tables_are_localized(tmp_path: Path):
    root = tmp_path / "project"
    draft = write_case(root, language="es")
    content = parse_draft_markdown(draft, root=root).markdown_content

    assert "| Pilar | Elementos | Cumple | Parcial | No cumple | % Cumple |" in content
    assert "| Fiabilidad | 2 | 1 | 1 | 0 | 50,0% |" in content
    assert "| Seguridad | 1 | 0 | 0 | 1 | 0,0% |" in content
    assert "| Excelencia operativa | 0 | 0 | 0 | 0 | — |" in content
    assert "| **Total** | **4** | **2** | **1** | **1** | **50,0%** |" in content
    assert "| ID | Pilar | Pregunta | Estado | Riesgo | Responsable | Vencimiento |" in content
    assert "Parcial" in content and "Alto" in content
    assert ": Resultado por pilar {#tbl-readiness-summary}" in content
    assert ": Puntos abiertos y condiciones {#tbl-readiness-open-items}" in content


def test_open_items_table_without_open_items_says_so():
    rows = [
        {
            "id": "OE-01",
            "pillar": "operational-excellence",
            "question": "Runbook?",
            "status": "met",
            "risk": "low",
            "evidence": "ORB-1",
        }
    ]
    table = open_items_table(rows, "en")
    assert table == "_No open items: every checklist item is met or does not apply._"
    assert open_items(rows) == []


def test_generated_tables_without_data_explain_the_markers(tmp_path: Path):
    root = tmp_path / "project"
    draft = write_case(root, rows=None)
    content = parse_draft_markdown(draft, root=root).markdown_content
    assert "<!-- readiness-summary -->" not in content
    assert "<!-- readiness-open-items -->" not in content
    assert "No checklist items declared" in content


def test_tables_are_deterministic_from_shuffled_rows():
    rows = [
        {"id": "PRR-10", "pillar": "security", "status": "partial", "risk": "low"},
        {"id": "PRR-2", "pillar": "reliability", "status": "not-met", "risk": "high"},
        {"id": "PRR-3", "pillar": "security", "status": "met", "risk": "low", "evidence": "e"},
    ]
    shuffled = [rows[1], rows[2], rows[0]]
    assert summary_table(shuffled, "en") == summary_table(rows, "en")
    assert open_items_table(shuffled, "en") == open_items_table(shuffled, "en")
    assert [row["id"] for row in open_items(shuffled)] == ["PRR-2", "PRR-10"]


def test_pillars_normalize_english_spanish_and_spaced_names():
    assert PILLARS[0] == "operational-excellence"
    assert normalize_pillar("Operational Excellence") == "operational-excellence"
    assert normalize_pillar("operational_excellence") == "operational-excellence"
    assert normalize_pillar("OPERATIONAL-EXCELLENCE") == "operational-excellence"
    assert normalize_pillar("Excelencia operativa") == "operational-excellence"
    assert normalize_pillar("Optimización de costes") == "cost-optimization"
    assert normalize_pillar("Cost Optimisation") == "cost-optimization"
    assert normalize_pillar("cost-optimisation") == "cost-optimization"
    assert normalize_pillar("  performance   efficiency  ") == "performance-efficiency"
    assert normalize_pillar("Eficiencia del rendimiento") == "performance-efficiency"
    assert normalize_pillar("Sostenibilidad") == "sustainability"
    assert normalize_pillar("compliance") is None


def test_expand_readiness_tables_ignores_other_doc_types():
    marker = "<!-- readiness-summary -->"
    assert (
        expand_readiness_tables(
            markdown=marker,
            frontmatter=type("F", (), {"doc_type": "sad", "language": "en"})(),
            draft_path=Path("draft.md"),
        )
        == marker
    )


def test_unquoted_yaml_dates_are_accepted(tmp_path: Path):
    from datetime import date

    assert ReadinessFields.model_validate(
        {"review_date": date(2026, 11, 18), "launch_date": date(2026, 12, 2)}
    ).review_date == "2026-11-18"

    case = tmp_path / "workspace" / "readiness" / "case"
    case.mkdir(parents=True)
    draft = case / "draft.md"
    draft.write_text(
        "---\n"
        "title: PRR\n"
        "doc_type: readiness\n"
        "service: Order Intake Service\n"
        "review_date: 2026-11-18\n"
        "launch_date: 2026-12-02\n"
        "decision: pending\n"
        "language: en\n"
        "---\n\n# Summary\n\nText.\n",
        encoding="utf-8",
    )
    frontmatter = parse_draft_markdown(draft, root=tmp_path).frontmatter
    assert frontmatter.review_date == "2026-11-18"
    assert frontmatter.launch_date == "2026-12-02"
    assert frontmatter.cover_meta["Review date"] == "2026-11-18"
    assert frontmatter.cover_meta["Launch date"] == "2026-12-02"


# Checks


def test_readiness_go_with_blockers(tmp_path: Path):
    blocked_rows = (
        HEADER
        + "SEC-01,security,Is the threat model reviewed?,not-met,high,,Security Engineering,2026-11-29\n"
    )
    root = tmp_path / "blocked"
    report = run_check(write_case(root, rows=blocked_rows, decision="go"), root)
    assert "readiness_go_with_blockers" in codes(report)
    assert not report.is_valid

    # A partial high-risk item is a condition, not a blocker.
    root = tmp_path / "partial"
    rows = (
        HEADER
        + "REL-02,reliability,Is a load test recorded?,partial,high,Load test at 1.4x peak,Performance Engineering,2026-11-28\n"
    )
    assert "readiness_go_with_blockers" not in codes(run_check(write_case(root, rows=rows, decision="go"), root))

    root = tmp_path / "conditional"
    assert "readiness_go_with_blockers" not in codes(
        run_check(write_case(root, decision="go-with-conditions"), root)
    )


def test_readiness_unknown_pillar(tmp_path: Path):
    root = tmp_path / "unknown"
    rows = HEADER + "CMP-01,compliance,Is it audited?,met,low,Audit report,Legal,\n"
    report = run_check(write_case(root, rows=rows), root)
    assert "readiness_unknown_pillar" in codes(report)
    assert not report.is_valid

    root = tmp_path / "ok"
    rows = HEADER + "OE-01,Operational Excellence,Is it audited?,met,low,Audit report,Legal,\n"
    assert "readiness_unknown_pillar" not in codes(run_check(write_case(root, rows=rows), root))


def test_readiness_status_invalid(tmp_path: Path):
    root = tmp_path / "bad"
    rows = HEADER + "OE-01,operational-excellence,Is it ready?,done,low,Note,Team,2026-11-30\n"
    report = run_check(write_case(root, rows=rows), root)
    assert "readiness_status_invalid" in codes(report)
    assert not report.is_valid

    for status in ("met", "partial", "not-met", "n/a"):
        root = tmp_path / status.replace("/", "-")
        rows = HEADER + f"OE-01,operational-excellence,Is it ready?,{status},low,Note,Team,2026-11-30\n"
        assert "readiness_status_invalid" not in codes(run_check(write_case(root, rows=rows), root))


def test_readiness_risk_invalid_only_errors_on_a_non_empty_invalid_value(tmp_path: Path):
    root = tmp_path / "bad"
    rows = HEADER + "OE-01,operational-excellence,Is it ready?,met,critical,Note,Team,\n"
    report = run_check(write_case(root, rows=rows), root)
    assert "readiness_risk_invalid" in codes(report)
    assert not report.is_valid

    root = tmp_path / "empty"
    rows = HEADER + "OE-01,operational-excellence,Is it ready?,met,,Note,Team,\n"
    report = run_check(write_case(root, rows=rows), root)
    assert "readiness_risk_invalid" not in codes(report)
    assert "readiness_risk_missing" not in codes(report)
    assert report.is_valid

    for risk in ("high", "medium", "low"):
        root = tmp_path / risk
        rows = HEADER + f"OE-01,operational-excellence,Is it ready?,met,{risk},Note,Team,\n"
        assert "readiness_risk_invalid" not in codes(run_check(write_case(root, rows=rows), root))


def test_readiness_risk_missing_warns_only_for_open_items(tmp_path: Path):
    rows = (
        HEADER
        + "OE-01,operational-excellence,Needs a risk,partial,,Note,Team,2026-11-30\n"
        + "OE-02,operational-excellence,Not met without risk,not-met,,Note,Team,2026-11-30\n"
        + "OE-03,operational-excellence,Does not apply,n/a,,,\n"
    )
    root = tmp_path / "project"
    report = run_check(write_case(root, rows=rows), root)
    warnings = [issue for issue in report.issues if issue.rule == "readiness_risk_missing"]
    assert len(warnings) == 2
    assert all(issue.level == "warning" for issue in warnings)
    messages = " ".join(issue.message for issue in warnings)
    assert "OE-01" in messages and "OE-02" in messages and "OE-03" not in messages
    assert report.is_valid


def test_readiness_condition_without_owner(tmp_path: Path):
    rows = (
        HEADER
        + "OE-01,operational-excellence,Needs an owner,partial,medium,Note,,2026-11-30\n"
        + "OE-02,operational-excellence,Needs a due date,not-met,low,Note,Team,\n"
        + "OE-03,operational-excellence,Complete condition,partial,low,Note,Team,2026-11-30\n"
        + "OE-04,operational-excellence,Met needs no owner,met,low,Note,,\n"
    )
    root = tmp_path / "project"
    report = run_check(write_case(root, rows=rows), root)
    warnings = [issue for issue in report.issues if issue.rule == "readiness_condition_without_owner"]
    assert len(warnings) == 2
    assert all(issue.level == "warning" for issue in warnings)
    messages = " ".join(issue.message for issue in warnings)
    assert "OE-01" in messages and "owner" in messages
    assert "OE-02" in messages and "due date" in messages
    assert "OE-03" not in messages and "OE-04" not in messages
    assert report.is_valid


def test_readiness_met_without_evidence(tmp_path: Path):
    rows = (
        HEADER
        + "OE-01,operational-excellence,Met without evidence,met,low,,Team,\n"
        + "OE-02,operational-excellence,Met with evidence,met,low,Runbook ORB-1,Team,\n"
        + "OE-03,operational-excellence,Partial without evidence,partial,low,,Team,2026-11-30\n"
    )
    root = tmp_path / "project"
    report = run_check(write_case(root, rows=rows), root)
    warnings = [issue for issue in report.issues if issue.rule == "readiness_met_without_evidence"]
    assert len(warnings) == 1
    assert warnings[0].level == "warning"
    assert "OE-01" in warnings[0].message
    assert report.is_valid


def test_readiness_data_reports_an_unreadable_file(tmp_path: Path):
    root = tmp_path / "project"
    draft = write_case(root)
    draft.write_text(
        draft.read_text(encoding="utf-8").replace(
            "checklist: data/checklist.csv", "checklist: data/missing.csv"
        ),
        encoding="utf-8",
    )
    report = run_check(draft, root)
    assert "readiness_data" in codes(report)
    assert not report.is_valid


# Example


def test_readiness_example_builds_and_validates():
    example = REPO_ROOT / "examples" / "architecture" / "readiness"
    assert (example / "draft.md").is_file()
    assert (example / "data" / "checklist.csv").is_file()
    try:
        built = api.build(example, formats=["docx", "pdf"])
        assert built.ok, built.problems
        assert (example / "draft.docx").is_file()
        assert (example / "draft.pdf").is_file()

        report = api.validate(example, generate_previews=False)
        assert report.ok, report.problems
        assert [p for p in report.problems if p.severity == "error"] == []
        assert [p for p in report.problems if p.severity == "warning"] == []

        diagrams = api.diagram(example / "draft.md", check=True)
        assert diagrams.ok, diagrams.problems
        assert [p for p in diagrams.problems if p.severity == "warning"] == []

        import pypdf

        text = "".join(
            page.extract_text() for page in pypdf.PdfReader(str(example / "draft.pdf")).pages
        )
        assert "Results by pillar" in text
        assert "Open items and conditions" in text
        assert "Operational excellence" in text
    finally:
        for path in example.rglob("*"):
            if path.is_file() and (
                path.suffix in (".pdf", ".docx") or path.name == ".build.json"
            ):
                try:
                    path.unlink()
                except OSError:
                    pass
