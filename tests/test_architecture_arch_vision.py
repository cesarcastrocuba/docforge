"""Tests for the arch-vision document type (TOGAF ADM Phase A)."""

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
from docforge.packs.architecture.arch_vision import (
    ArchVisionFields,
    check_arch_vision,
    expand_vision_stakeholder_map,
    stakeholder_map_table,
)
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


SAMPLE_STAKEHOLDERS_YAML = """
- name: "CFO"
  power: "high"
  interest: "high"
  concerns: "Cost control and ROI"
- name: "Security Office"
  power: "high"
  interest: "low"
  concerns: "Compliance and data isolation"
- name: "Product Managers"
  power: "low"
  interest: "high"
  concerns: "Feature delivery cadence"
- name: "External Vendors"
  power: "low"
  interest: "low"
  concerns: "API stability"
"""


def write_vision_draft(
    root: Path,
    stakeholders_yaml: str | None = SAMPLE_STAKEHOLDERS_YAML,
    language: str = "en",
    kpi_body: str | None = None,
    with_data: bool = True,
) -> Path:
    case = root / "workspace" / "arch-vision" / "case"
    case.mkdir(parents=True, exist_ok=True)
    fm = {
        "title": "Architecture Vision: Retail Modernisation",
        "doc_type": "arch-vision",
        "initiative": "Retail Modernisation",
        "sponsor": "Executive Sponsor",
        "version": "1.0.0",
        "status": "draft",
        "language": language,
    }
    if with_data and stakeholders_yaml is not None:
        (case / "data").mkdir(exist_ok=True)
        (case / "data" / "stakeholders.yaml").write_text(stakeholders_yaml, encoding="utf-8")
        fm["data"] = {"stakeholders": "data/stakeholders.yaml"}

    kpi_content = kpi_body or (
        "| KPI | Baseline | Target |\n"
        "| :--- | :--- | :--- |\n"
        "| Response time | 800ms | < 200ms |\n"
        "| Availability | 99.0% | >= 99.95% |\n"
    )

    body = (
        "# Problem and Opportunity {#sec-problem_and_opportunity}\n\nProblem context.\n\n"
        "# Business Goals and Drivers {#sec-business_goals_and_drivers}\n\nGoals.\n\n"
        "# Scope {#sec-scope}\n\nScope boundaries.\n\n"
        "# Stakeholders and Concerns {#sec-stakeholders_and_concerns}\n\n<!-- vision-stakeholder-map -->\n\n"
        "# Constraints {#sec-constraints}\n\nConstraints.\n\n"
        "# Principles That Apply {#sec-principles_that_apply}\n\nPrinciples.\n\n"
        "# Baseline Architecture Summary {#sec-baseline_architecture}\n\nBaseline.\n\n"
        "# Target Architecture Vision {#sec-target_vision}\n\nTarget vision.\n\n"
        f"# Value Proposition and KPIs {{#sec-value_proposition_and_kpis}}\n\n{kpi_content}\n\n"
        "# Risks and Mitigations {#sec-risks}\n\nRisks.\n\n"
        "# Next Steps {#sec-next_steps}\n\nNext steps.\n"
    )

    draft = case / "draft.md"
    draft.write_text("---\n" + yaml.safe_dump(fm, sort_keys=False) + "---\n\n" + body, encoding="utf-8")
    return draft


def test_discovery_and_fields():
    assert pack_for("arch-vision").name == "architecture"
    assert "arch-vision" in doc_types()
    assert pack_fields("arch-vision") is ArchVisionFields

    model = frontmatter_model("arch-vision")
    assert {"initiative", "sponsor", "version", "status"} <= set(model.model_fields)

    # Valid validation
    instance = model.model_validate(
        {
            "title": "Vision",
            "doc_type": "arch-vision",
            "initiative": "E-commerce",
            "sponsor": "COO",
        }
    )
    assert instance.initiative == "E-commerce"
    assert instance.sponsor == "COO"
    assert instance.version == "1.0.0"

    # Missing sponsor fails
    with pytest.raises(ValidationError):
        model.model_validate(
            {"title": "Vision", "doc_type": "arch-vision", "initiative": "E-commerce"}
        )

    # Unknown field forbidden
    with pytest.raises(ValidationError):
        model.model_validate(
            {"title": "Vision", "doc_type": "arch-vision", "initiative": "E", "sponsor": "C", "extra": "x"}
        )


def test_cover_fields():
    model = frontmatter_model("arch-vision")
    fm = model.model_validate(
        {
            "title": "Vision",
            "doc_type": "arch-vision",
            "initiative": "Core Banking",
            "sponsor": "CTO",
            "version": "2.0.0",
            "status": "approved",
            "language": "en",
        }
    )
    assert fm.cover_meta["Initiative"] == "Core Banking"
    assert fm.cover_meta["Sponsor"] == "CTO"
    assert fm.cover_meta["Version"] == "2.0.0"
    assert fm.cover_meta["Status"] == "approved"

    # Spanish cover meta
    fm_es = model.model_validate(
        {
            "title": "Visión",
            "doc_type": "arch-vision",
            "initiative": "Banca Central",
            "sponsor": "Director de Tecnología",
            "version": "2.0.0",
            "status": "aprobado",
            "language": "es",
        }
    )
    assert fm_es.cover_meta["Iniciativa"] == "Banca Central"
    assert fm_es.cover_meta["Patrocinador"] == "Director de Tecnología"
    assert fm_es.cover_meta["Versión"] == "2.0.0"
    assert fm_es.cover_meta["Estado"] == "aprobado"


@pytest.mark.parametrize(
    "language,heading",
    [("en", "Problem and Opportunity"), ("es", "Problema y Oportunidad")],
)
def test_scaffold_validates_in_es_and_en(tmp_path: Path, language: str, heading: str):
    draft = create_document_scaffold(
        tmp_path, "cloud-vision", doc_type="arch-vision", language=language
    )[0]
    text = draft.read_text(encoding="utf-8")
    assert heading in text
    assert "<!-- vision-stakeholder-map -->" in text

    ir = parse_draft_markdown(draft, root=tmp_path)
    report = LongDocValidator().validate(ir, root=tmp_path)
    check_arch_vision(ir, root=tmp_path, report=report)
    errors = [issue for issue in report.issues if issue.level == "error"]
    assert errors == [], errors


def test_check_vision_stakeholder_invalid_fires_and_passes(tmp_path: Path):
    # Firing: invalid power and interest
    bad_yaml = (
        "- name: 'Product Owner'\n"
        "  power: 'medium'\n"
        "  interest: 'extreme'\n"
        "  concerns: 'Speed'\n"
    )
    draft_bad = write_vision_draft(tmp_path / "bad", stakeholders_yaml=bad_yaml)
    ir_bad = parse_draft_markdown(draft_bad, root=tmp_path / "bad")
    report_bad = ValidationReport(target_path=draft_bad, is_valid=True)
    check_arch_vision(ir_bad, root=tmp_path / "bad", report=report_bad)
    assert not report_bad.is_valid
    codes = [issue.rule for issue in report_bad.issues if issue.level == "error"]
    assert "vision_stakeholder_invalid" in codes

    # Firing: non-list shape (mapping with arbitrary keys)
    bad_shape_yaml = (
        "config:\n"
        "  key: value\n"
    )
    draft_shape = write_vision_draft(tmp_path / "bad_shape", stakeholders_yaml=bad_shape_yaml)
    ir_shape = parse_draft_markdown(draft_shape, root=tmp_path / "bad_shape")
    report_shape = ValidationReport(target_path=draft_shape, is_valid=True)
    check_arch_vision(ir_shape, root=tmp_path / "bad_shape", report=report_shape)
    assert not report_shape.is_valid
    assert any(i.rule == "vision_stakeholder_invalid" for i in report_shape.issues)

    # Firing: list of non-dict items
    bad_items_yaml = (
        "- 'just a string'\n"
    )
    draft_items = write_vision_draft(tmp_path / "bad_items", stakeholders_yaml=bad_items_yaml)
    ir_items = parse_draft_markdown(draft_items, root=tmp_path / "bad_items")
    report_items = ValidationReport(target_path=draft_items, is_valid=True)
    check_arch_vision(ir_items, root=tmp_path / "bad_items", report=report_items)
    assert not report_items.is_valid
    assert any(i.rule == "vision_stakeholder_invalid" for i in report_items.issues)

    # Passing: unwrapping a single 'stakeholders' dict key
    wrapped_yaml = (
        "stakeholders:\n"
        "  - name: 'Lead Architect'\n"
        "    power: 'high'\n"
        "    interest: 'high'\n"
        "    concerns: 'Platform scalability'\n"
    )
    draft_wrapped = write_vision_draft(tmp_path / "wrapped", stakeholders_yaml=wrapped_yaml)
    ir_wrapped = parse_draft_markdown(draft_wrapped, root=tmp_path / "wrapped")
    report_wrapped = ValidationReport(target_path=draft_wrapped, is_valid=True)
    check_arch_vision(ir_wrapped, root=tmp_path / "wrapped", report=report_wrapped)
    assert report_wrapped.is_valid
    assert not any(issue.rule == "vision_stakeholder_invalid" for issue in report_wrapped.issues)

    # Not firing: valid high and low
    draft_good = write_vision_draft(tmp_path / "good", stakeholders_yaml=SAMPLE_STAKEHOLDERS_YAML)
    ir_good = parse_draft_markdown(draft_good, root=tmp_path / "good")
    report_good = ValidationReport(target_path=draft_good, is_valid=True)
    check_arch_vision(ir_good, root=tmp_path / "good", report=report_good)
    assert report_good.is_valid
    assert not any(issue.rule == "vision_stakeholder_invalid" for issue in report_good.issues)


def test_check_vision_kpi_without_target_fires_and_passes(tmp_path: Path):
    # Firing case 1: target cell is empty / dash (asserting exactly 2 warnings for the 2 bad rows)
    bad_kpi = (
        "| KPI | Baseline | Target |\n"
        "| :--- | :--- | :--- |\n"
        "| Latency | 500ms | — |\n"
        "| Throughput | 100 rps | [TODO: target] |\n"
    )
    draft_bad = write_vision_draft(tmp_path / "kpi_bad", kpi_body=bad_kpi)
    ir_bad = parse_draft_markdown(draft_bad, root=tmp_path / "kpi_bad")
    report_bad = ValidationReport(target_path=draft_bad, is_valid=True)
    check_arch_vision(ir_bad, root=tmp_path / "kpi_bad", report=report_bad)
    kpi_warnings = [issue for issue in report_bad.issues if issue.rule == "vision_kpi_without_target"]
    assert len(kpi_warnings) == 2, f"Expected 2 warnings for the two bad rows, got {len(kpi_warnings)}"

    # Firing case 2: KPI table missing Target column
    no_target_col = (
        "| KPI | Current State |\n"
        "| :--- | :--- |\n"
        "| Latency | 500ms |\n"
    )
    draft_no_col = write_vision_draft(tmp_path / "kpi_no_col", kpi_body=no_target_col)
    ir_no_col = parse_draft_markdown(draft_no_col, root=tmp_path / "kpi_no_col")
    report_no_col = ValidationReport(target_path=draft_no_col, is_valid=True)
    check_arch_vision(ir_no_col, root=tmp_path / "kpi_no_col", report=report_no_col)
    warnings_no_col = [issue.rule for issue in report_no_col.issues if issue.rule == "vision_kpi_without_target"]
    assert len(warnings_no_col) == 1

    # Not firing: valid KPI values, pipe table without outer pipes, and escaped pipe in name
    good_kpi = (
        "KPI | Baseline | Target\n"
        ":--- | :--- | :---\n"
        "P99 \\| Latency | 500ms | < 100ms\n"
        "Throughput | 100 rps | >= 1000 rps\n"
    )
    draft_good = write_vision_draft(tmp_path / "kpi_good", kpi_body=good_kpi)
    ir_good = parse_draft_markdown(draft_good, root=tmp_path / "kpi_good")
    report_good = ValidationReport(target_path=draft_good, is_valid=True)
    check_arch_vision(ir_good, root=tmp_path / "kpi_good", report=report_good)
    assert not any(issue.rule == "vision_kpi_without_target" for issue in report_good.issues)

    # Substring check: '# Background on KPIs' must not match value proposition section
    bg_kpi = (
        "# Background on KPIs\n\n"
        "| KPI | Current State |\n"
        "| :--- | :--- |\n"
        "| Latency | 500ms |\n\n"
        "# Value Proposition and KPIs {#sec-value_proposition_and_kpis}\n\n"
        "| KPI | Baseline | Target |\n"
        "| :--- | :--- | :--- |\n"
        "| Latency | 500ms | 100ms |\n"
    )
    draft_bg = tmp_path / "bg_kpi" / "draft.md"
    draft_bg.parent.mkdir(parents=True, exist_ok=True)
    draft_bg.write_text(
        "---\ntitle: T\ndoc_type: arch-vision\ninitiative: I\nsponsor: S\n---\n\n" + bg_kpi,
        encoding="utf-8",
    )
    ir_bg = parse_draft_markdown(draft_bg, root=tmp_path / "bg_kpi")
    report_bg = ValidationReport(target_path=draft_bg, is_valid=True)
    check_arch_vision(ir_bg, root=tmp_path / "bg_kpi", report=report_bg)
    assert not any(issue.rule == "vision_kpi_without_target" for issue in report_bg.issues)

    # Fenced code block: tables or headings inside fences are skipped
    fenced_kpi = (
        "```markdown\n"
        "| KPI | Baseline |\n"
        "| :--- | :--- |\n"
        "| Latency | 500ms |\n"
        "```\n\n"
        "~~~markdown\n"
        "# Value Proposition and KPIs\n"
        "| KPI | Current |\n"
        "| :--- | :--- |\n"
        "| Latency | 500ms |\n"
        "~~~\n\n"
        "| KPI | Baseline | Target |\n"
        "| :--- | :--- | :--- |\n"
        "| Latency | 500ms | 100ms |\n"
    )
    draft_fenced = write_vision_draft(tmp_path / "fenced", kpi_body=fenced_kpi)
    ir_fenced = parse_draft_markdown(draft_fenced, root=tmp_path / "fenced")
    report_fenced = ValidationReport(target_path=draft_fenced, is_valid=True)
    check_arch_vision(ir_fenced, root=tmp_path / "fenced", report=report_fenced)
    assert not any(issue.rule == "vision_kpi_without_target" for issue in report_fenced.issues)


def test_preprocessor_stakeholder_map(tmp_path: Path):
    rows = [
        {"name": "CTO", "power": "high", "interest": "high", "concerns": "Architecture stability"},
        {"name": "Operations", "power": "low", "interest": "low", "concerns": "Runbooks"},
    ]
    en_table = stakeholder_map_table(rows, language="en")
    # Assert whole quadrant rows so a swapped quadrant or column fails
    assert "| Manage Closely (High Power, High Interest) | Manage closely | CTO | High | High | Architecture stability |" in en_table
    assert "| Keep Satisfied (High Power, Low Interest) | Keep satisfied | — | High | Low | — |" in en_table
    assert "| Keep Informed (Low Power, High Interest) | Keep informed | — | Low | High | — |" in en_table
    assert "| Monitor (Low Power, Low Interest) | Monitor | Operations | Low | Low | Runbooks |" in en_table

    es_table = stakeholder_map_table(rows, language="es")
    assert "| Gestionar de Cerca (Alto Poder, Alto Interés) | Gestionar de cerca | CTO | Alto | Alto | Architecture stability |" in es_table
    assert "| Mantener Satisfecho (Alto Poder, Bajo Interés) | Mantener satisfecho | — | Alto | Bajo | — |" in es_table
    assert "| Mantener Informado (Bajo Poder, Alto Interés) | Mantener informado | — | Bajo | Alto | — |" in es_table
    assert "| Monitorizar (Bajo Poder, Bajo Interés) | Monitorizar | Operations | Bajo | Bajo | Runbooks |" in es_table

    # Test full preprocessing replacement
    draft = write_vision_draft(tmp_path)
    ir = parse_draft_markdown(draft, root=tmp_path)
    assert "<!-- vision-stakeholder-map -->" not in ir.markdown_content
    assert "tbl-stakeholder-map" in ir.markdown_content
    assert "CFO" in ir.markdown_content
