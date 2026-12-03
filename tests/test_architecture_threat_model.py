"""Tests for the threat-model document type (STRIDE and OWASP risk rating)."""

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
from docforge.packs.architecture.threat_model import (
    ThreatModelFields,
    check_threat_model,
    risk_level,
    risk_matrix,
    threat_table,
)
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


THREATS = (
    "id,element,stride,title,likelihood,impact,mitigation,status,residual\n"
    "T-01,web,S,Credential stuffing,high,high,Bot detection,mitigated,medium\n"
    "T-02,web,T,Price tampering,medium,high,Recalculate prices,mitigated,low\n"
    "T-03,db,I,Backup exposure,low,high,Encrypt backups,open,medium\n"
)

DFD = (
    "```diagram\n"
    "type: dataflow\n"
    "id: fig-dfd\n"
    "title: Order data flow\n"
    "elements:\n"
    "  - {id: web, kind: process, label: Checkout, at: [0, 0]}\n"
    "  - {id: db, kind: store, label: D1 Orders, at: [1, 0]}\n"
    "relations:\n"
    "  - {from: web, to: db, label: order record}\n"
    "```\n"
)


def write_case(
    root: Path,
    rows: str = THREATS,
    language: str = "en",
    diagram: str | None = DFD,
    body: str | None = None,
    with_data: bool = True,
) -> Path:
    case = root / "workspace" / "threat-model" / "case"
    case.mkdir(parents=True, exist_ok=True)
    frontmatter = {
        "title": "Threat model",
        "doc_type": "threat-model",
        "system": "Orders",
        "version": "1.0.0",
        "language": language,
    }
    if with_data:
        (case / "data").mkdir(exist_ok=True)
        (case / "data" / "threats.csv").write_text(rows, encoding="utf-8")
        frontmatter["data"] = {"threats": "data/threats.csv"}
    draft = case / "draft.md"
    default_body = (
        "# Data-Flow Diagram {#sec-data_flow_diagram}\n\n"
        + (diagram or "")
        + "\n# Threats {#sec-threats}\n\n<!-- threat-table -->\n\n"
        "# Residual Risk {#sec-residual_risk}\n\n<!-- risk-matrix -->\n"
    )
    draft.write_text(
        "---\n"
        + yaml.safe_dump(frontmatter, sort_keys=False)
        + "---\n\n"
        + (body or default_body),
        encoding="utf-8",
    )
    return draft


def run_check(root: Path, rows: str, diagram: str | None = DFD) -> ValidationReport:
    draft = write_case(root, rows=rows, diagram=diagram)
    ir = parse_draft_markdown(draft, root=root)
    report = ValidationReport(target_path=draft, is_valid=True)
    check_threat_model(ir, root=root, report=report)
    return report


def test_pack_discovery_and_fields():
    assert pack_for("threat-model").name == "architecture"
    assert "threat-model" in doc_types()
    assert pack_fields("threat-model") is ThreatModelFields

    merged = frontmatter_model("threat-model")
    assert {"system", "version", "data"} <= set(merged.model_fields)
    instance = merged.model_validate(
        {
            "title": "Threat model",
            "doc_type": "threat-model",
            "system": "Orders",
            "version": 1.0,
        }
    )
    assert instance.system == "Orders"
    assert instance.version == "1.0"

    with pytest.raises(ValidationError):
        ThreatModelFields.model_validate({"unknown_field": "x"})


@pytest.mark.parametrize(
    ("language", "heading"),
    [("en", "Data-Flow Diagram"), ("es", "Diagrama de Flujo de Datos")],
)
def test_scaffold_validates_in_es_and_en(tmp_path: Path, language: str, heading: str):
    draft = create_document_scaffold(
        tmp_path, "orders", doc_type="threat-model", language=language
    )[0]
    text = draft.read_text(encoding="utf-8")
    assert heading in text
    assert "type: dataflow" in text

    ir = parse_draft_markdown(draft, root=tmp_path)
    report = LongDocValidator().validate(ir, root=tmp_path)
    check_threat_model(ir, root=tmp_path, report=report)

    errors = [issue for issue in report.issues if issue.level == "error"]
    assert errors == [], errors
    assert "No threats recorded" in ir.markdown_content or "No hay amenazas" in ir.markdown_content


def test_risk_level_uses_the_owasp_product():
    assert risk_level("low", "low") == "low"
    assert risk_level("low", "medium") == "low"
    assert risk_level("medium", "medium") == "medium"
    assert risk_level("low", "high") == "medium"
    assert risk_level("medium", "high") == "high"
    assert risk_level("high", "high") == "high"
    assert risk_level("certain", "high") is None


def test_generated_threat_table_and_matrix_sort_and_label():
    rows = [
        {"id": "T-03", "element": "db", "stride": "I", "likelihood": "low", "impact": "high", "mitigation": "M", "status": "open", "residual": "medium"},
        {"id": "T-01", "element": "web", "stride": "S", "likelihood": "high", "impact": "high", "mitigation": "M", "status": "mitigated", "residual": "medium"},
        {"id": "T-02", "element": "web", "stride": "T", "likelihood": "medium", "impact": "high", "mitigation": "M", "status": "mitigated", "residual": "low"},
    ]
    english = threat_table(rows, "en")
    assert english.index("T-01") < english.index("T-02") < english.index("T-03")
    assert "High" in english and "Mitigated" in english

    matrix = risk_matrix(rows, "en")
    assert "Likelihood \\ Impact" in matrix
    high_row = next(line for line in matrix.splitlines() if line.startswith("| High |"))
    assert "T-01" in high_row

    spanish = threat_table(rows, "es")
    assert "Alto" in spanish and "Mitigado" in spanish
    assert "Probabilidad \\ Impacto" in risk_matrix(rows, "es")


def test_preprocessor_expands_both_markers_in_english_and_spanish(tmp_path: Path):
    for language, header in (("en", "| Likelihood |"), ("es", "| Probabilidad |")):
        draft = write_case(tmp_path / language, language=language)
        markdown = parse_draft_markdown(draft, root=tmp_path / language).markdown_content
        assert "<!-- threat-table -->" not in markdown
        assert "<!-- risk-matrix -->" not in markdown
        assert header in markdown
        assert "{#tbl-threats}" in markdown
        assert "{#tbl-risk-matrix}" in markdown


def test_without_data_the_markers_become_a_note(tmp_path: Path):
    draft = write_case(tmp_path, with_data=False)
    markdown = parse_draft_markdown(draft, root=tmp_path).markdown_content
    assert "_No threats recorded._" in markdown
    assert "| Likelihood |" not in markdown


def test_threat_dfd_missing_fires_and_passes(tmp_path: Path):
    report = run_check(tmp_path / "missing", THREATS, diagram=None)
    assert not report.is_valid
    assert "threat_dfd_missing" in [i.rule for i in report.issues]

    report_ok = run_check(tmp_path / "ok", THREATS, diagram=DFD)
    assert "threat_dfd_missing" not in [i.rule for i in report_ok.issues]


def test_threat_element_unknown_fires_and_passes(tmp_path: Path):
    bad = (
        "id,element,stride,title,likelihood,impact,mitigation,status,residual\n"
        "T-01,ghost,S,Unknown element,high,high,Mitigated,mitigated,low\n"
    )
    report = run_check(tmp_path / "bad", bad)
    assert not report.is_valid
    assert "threat_element_unknown" in [i.rule for i in report.issues]

    report_ok = run_check(tmp_path / "ok", THREATS)
    assert "threat_element_unknown" not in [i.rule for i in report_ok.issues]


def test_threat_stride_invalid_fires_and_passes(tmp_path: Path):
    bad = (
        "id,element,stride,title,likelihood,impact,mitigation,status,residual\n"
        "T-01,web,X,Unknown category,high,high,Mitigated,mitigated,low\n"
    )
    report = run_check(tmp_path / "bad", bad)
    assert not report.is_valid
    assert "threat_stride_invalid" in [i.rule for i in report.issues]

    report_ok = run_check(tmp_path / "ok", THREATS)
    assert "threat_stride_invalid" not in [i.rule for i in report_ok.issues]


def test_threat_unmitigated_warns_only_for_high_risk_without_a_mitigation(tmp_path: Path):
    rows = (
        "id,element,stride,title,likelihood,impact,mitigation,status,residual\n"
        "T-01,web,S,High with no mitigation,high,high,,open,high\n"
        "T-02,web,T,High with mitigation,high,high,Bot detection,mitigated,low\n"
        "T-03,web,R,Low with no mitigation,low,low,,open,low\n"
    )
    report = run_check(tmp_path, rows)
    warnings = [i for i in report.issues if i.rule == "threat_unmitigated"]
    assert len(warnings) == 1
    assert warnings[0].level == "warning"
    assert "T-01" in warnings[0].message


def test_example_builds():
    example = Path(__file__).resolve().parents[1] / "examples" / "architecture" / "threat-model"
    assert (example / "draft.md").is_file()
    assert (example / "data" / "threats.csv").is_file()
    try:
        built = api.build(example, formats=["docx", "pdf"])
        assert built.ok, built.problems
        report = api.validate(example, generate_previews=False)
        assert report.ok, report.problems
        assert [p for p in report.problems if p.severity == "error"] == []
        assert [p for p in report.problems if p.code == "diagram_too_wide"] == []

        import pypdf

        text = "".join(
            page.extract_text() for page in pypdf.PdfReader(str(example / "draft.pdf")).pages
        )
        assert "Threats and computed risk" in text
        assert "Likelihood x impact matrix" in text
        assert "Data flow diagram" in text
    finally:
        for path in example.rglob("*"):
            if path.is_file() and (path.suffix in (".pdf", ".docx") or path.name == ".build.json"):
                try:
                    path.unlink()
                except OSError:
                    pass
