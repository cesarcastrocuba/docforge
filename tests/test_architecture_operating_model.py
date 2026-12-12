"""Tests for the operating-model document type of the architecture pack."""

from __future__ import annotations

import shutil
from pathlib import Path
from types import SimpleNamespace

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
from docforge.packs.architecture.operating_model import (
    AREAS,
    OperatingModelFields,
    build_canvas,
    build_changes,
    build_type,
    check_operating_model,
    normalize_area,
    normalize_model,
)
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "architecture" / "operating-model"

ROWS = [
    {"area": area, "name": f"{area} element", "current": "Today", "target": "Tomorrow", "owner": "COO"}
    for area in AREAS
]


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


def _codes(root: Path, rows, **front_extra) -> list[str]:
    folder = root / "workspace" / "operating-model" / "case"
    (folder / "data").mkdir(parents=True, exist_ok=True)
    front = {"title": "O", "doc_type": "operating-model", "language": "en", "date": "2026-12-08",
             "value_proposition": "Outdoor gear, bought and returned anywhere", "operating_model": "unification"}
    front.update(front_extra)
    front = {key: value for key, value in front.items() if value is not None}
    if rows is not None:
        (folder / "data" / "elements.yaml").write_text(yaml.safe_dump(rows), encoding="utf-8")
        front["data"] = {"elements": "data/elements.yaml"}
    draft = folder / "draft.md"
    draft.write_text("---\n" + yaml.safe_dump(front) + "---\n\n# Operating Model Canvas\n", encoding="utf-8")
    ir = parse_draft_markdown(draft, root=root)
    report = ValidationReport(target_path=draft, is_valid=True)
    check_operating_model(ir, root=root, report=report)
    return [issue.rule for issue in report.issues]


def test_operating_model_is_discovered_with_its_fields():
    assert pack_for("operating-model").name == "architecture"
    assert "operating-model" in doc_types()
    assert pack_fields("operating-model") is OperatingModelFields
    assert {"value_proposition", "operating_model", "integration"} <= set(frontmatter_model("operating-model").model_fields)
    assert OperatingModelFields.model_validate({"operating_model": "Unificación"}).operating_model == "unification"
    assert OperatingModelFields.model_validate({"integration": "alta", "standardization": "low"}).integration == "high"
    for bad in ({"operating_model": "federated"}, {"integration": "medium"},
                {"operating_model": "coordination", "standardization": "high"},
                {"operating_model": "replication", "integration": "high"}):
        with pytest.raises(ValidationError):
            OperatingModelFields.model_validate(bad)


@pytest.mark.parametrize("language,heading", [("en", "Operating Model Canvas"), ("es", "Lienzo del Modelo Operativo")])
def test_scaffold_validates_in_en_and_es(tmp_path, language, heading):
    (tmp_path / "resources").mkdir()
    path = create_document_scaffold(tmp_path, "retail", doc_type="operating-model", language=language)[0]
    assert heading in path.read_text(encoding="utf-8")
    ir = parse_draft_markdown(path, root=tmp_path)
    report = LongDocValidator().validate(ir, tmp_path)
    for check in pack_checks("operating-model", tmp_path):
        check(ir=ir, output_dir=path.parent, root=tmp_path, report=report)
    errors = [issue.rule for issue in report.issues if issue.level == "error"]
    assert errors == ["om_elements_missing"]


@pytest.mark.parametrize(
    "function,raw,expected",
    [(normalize_area, "Organization", "organisation"), (normalize_area, "Management system", "management-system"),
     (normalize_area, "Procesos", "processes"), (normalize_area, "culture", None),
     (normalize_model, "Coordinación", "coordination"), (normalize_model, "federated", None)],
)
def test_vocabularies(function, raw, expected):
    assert function(raw) == expected


def test_a_complete_canvas_passes(tmp_path):
    assert _codes(tmp_path, ROWS) == []


@pytest.mark.parametrize(
    "index,change,code",
    [
        (0, {"area": "culture"}, "om_area_invalid"),
        (0, {"name": ""}, "om_name_missing"),
        (0, {"current": "", "target": ""}, "om_state_missing"),
        (0, {"owner": ""}, "om_change_unowned"),
        (1, {"area": "processes", "name": "processes element"}, "om_duplicate"),
        (1, {"area": "processes"}, "om_area_empty"),
    ],
)
def test_each_rule_fires(tmp_path, index, change, code):
    rows = [dict(row) for row in ROWS]
    rows[index].update(change)
    assert code in _codes(tmp_path, rows)


def test_canvas_level_rules(tmp_path):
    assert "om_elements_missing" in _codes(tmp_path, None)
    unchanged = [dict(row, target=row["current"]) for row in ROWS]
    assert "om_no_change" in _codes(tmp_path, unchanged)
    assert "om_value_proposition_missing" in _codes(tmp_path, ROWS, value_proposition=None)
    assert "om_type_missing" in _codes(tmp_path, ROWS, operating_model=None)
    assert "om_type_missing" not in _codes(tmp_path, ROWS, operating_model=None, integration="low", standardization="high")


def test_tables():
    front = SimpleNamespace(operating_model=None, integration="low", standardization="high", value_proposition="Gear")
    assert "**Replication** (chosen)" in build_type(front, "en")
    assert "No operating model chosen" in build_type(SimpleNamespace(), "en")
    canvas = build_canvas(ROWS, front, "en")
    assert canvas.splitlines()[2].startswith("| **Value proposition** |") and "| **Management system** |" in canvas
    rows = [dict(ROWS[0]), dict(ROWS[1], target="")]
    changes = build_changes(rows, "es")
    assert "processes element" in changes and "organisation element" not in changes
    assert "Del modelo operativo actual al objetivo" in changes


def test_example_builds_and_validates():
    assert (EXAMPLE / "data" / "elements.yaml").is_file()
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
