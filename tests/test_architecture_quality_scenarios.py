"""Tests for the quality-scenarios document type of the architecture pack."""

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
from docforge.packs.architecture.quality_scenarios import (
    QualityScenariosFields,
    build_fitness_functions,
    build_scenario_catalog,
    build_utility_tree,
    check_quality_scenarios,
    normalize_attribute,
    normalize_rating,
)
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "architecture" / "quality-scenarios"

SCENARIO = {
    "id": "QS-01",
    "attribute": "performance efficiency",
    "refinement": "Latency",
    "source": "Customer",
    "stimulus": "Submits an order",
    "artifact": "Order service",
    "environment": "Peak load",
    "response": "Order accepted",
    "measure": "p95 under 800 ms",
    "importance": "H",
    "difficulty": "H",
    "fitness": "Load test",
    "automated": "yes",
}


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


def _codes(root: Path, rows) -> list[str]:
    folder = root / "workspace" / "quality-scenarios" / "case"
    (folder / "data").mkdir(parents=True, exist_ok=True)
    (folder / "data" / "scenarios.yaml").write_text(yaml.safe_dump(rows), encoding="utf-8")
    front = {
        "title": "Q",
        "doc_type": "quality-scenarios",
        "system": "Checkout",
        "language": "en",
        "data": {"scenarios": "data/scenarios.yaml"},
    }
    draft = folder / "draft.md"
    draft.write_text("---\n" + yaml.safe_dump(front) + "---\n\n# Utility Tree\n", encoding="utf-8")
    ir = parse_draft_markdown(draft, root=root)
    report = ValidationReport(target_path=draft, is_valid=True)
    check_quality_scenarios(ir, root=root, report=report)
    return [issue.rule for issue in report.issues]


def test_quality_scenarios_is_discovered_with_its_fields():
    assert pack_for("quality-scenarios").name == "architecture"
    assert "quality-scenarios" in doc_types()
    assert pack_fields("quality-scenarios") is QualityScenariosFields
    assert {"system", "version", "status", "owner"} <= set(frontmatter_model("quality-scenarios").model_fields)
    with pytest.raises(ValidationError):
        QualityScenariosFields.model_validate({})
    assert QualityScenariosFields.model_validate({"system": "S"}).cover_meta == {"System": "S"}


@pytest.mark.parametrize("language,heading", [("en", "Utility Tree"), ("es", "Árbol de Utilidad")])
def test_scaffold_validates_in_en_and_es(tmp_path, language, heading):
    (tmp_path / "resources").mkdir()
    path = create_document_scaffold(tmp_path, "checkout", doc_type="quality-scenarios", language=language)[0]
    assert heading in path.read_text(encoding="utf-8")
    ir = parse_draft_markdown(path, root=tmp_path)
    report = LongDocValidator().validate(ir, tmp_path)
    for check in pack_checks("quality-scenarios", tmp_path):
        check(ir=ir, output_dir=path.parent, root=tmp_path, report=report)
    assert [issue for issue in report.issues if issue.level == "error"] == []


@pytest.mark.parametrize(
    "raw,expected",
    [("Usability", "interaction-capability"), ("availability", "reliability"), ("Security", "security"), ("speed", None)],
)
def test_attributes_map_to_iso_25010_2023(raw, expected):
    assert normalize_attribute(raw) == expected


@pytest.mark.parametrize("raw,expected", [("High", "h"), ("m", "m"), ("baja", "l"), ("x", None)])
def test_ratings(raw, expected):
    assert normalize_rating(raw) == expected


def test_a_complete_scenario_passes(tmp_path):
    assert _codes(tmp_path, [SCENARIO]) == []


@pytest.mark.parametrize(
    "change,code",
    [
        ({"stimulus": ""}, "qas_part_missing"),
        ({"measure": "fast enough"}, "qas_measure_unquantified"),
        ({"attribute": "speed"}, "qas_attribute_unknown"),
        ({"attribute": ""}, "qas_attribute_missing"),
        ({"refinement": ""}, "qas_refinement_missing"),
        ({"importance": "huge"}, "qas_rating_invalid"),
        ({"difficulty": ""}, "qas_rating_missing"),
        ({"fitness": "", "automated": ""}, "qas_high_untested"),
        ({"automated": "maybe"}, "qas_automated_invalid"),
        ({"fitness": ""}, "qas_automated_without_fitness"),
        ({"importance": "M"}, "qas_no_high_priority"),
    ],
)
def test_each_rule_fires(tmp_path, change, code):
    assert code in _codes(tmp_path, [dict(SCENARIO, **change)])


def test_duplicate_ids_fire(tmp_path):
    assert "qas_duplicate" in _codes(tmp_path, [SCENARIO, dict(SCENARIO, id="qs-01")])


def test_tables_in_english_and_spanish():
    second = dict(SCENARIO, id="QS-02", importance="L", difficulty="M", fitness="")
    tree = build_utility_tree([second, SCENARIO], "en")
    assert tree.index("QS-01") < tree.index("QS-02")
    assert "**Performance efficiency**" in tree and "(H,H)" in tree and "{#tbl-utility-tree}" in tree
    spanish = build_utility_tree([SCENARIO], "es")
    assert "Eficiencia de desempeño" in spanish and "(A,A)" in spanish
    catalog = build_scenario_catalog([SCENARIO], "es")
    assert "Medida de respuesta" in catalog and "{#tbl-scenario-stimulus}" in catalog
    fitness = build_fitness_functions([SCENARIO, second], "en")
    assert "Load test" in fitness and "QS-02" not in fitness


def test_example_builds_and_validates():
    assert (EXAMPLE / "data" / "scenarios.csv").is_file()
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
