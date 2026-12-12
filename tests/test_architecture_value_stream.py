"""Tests for the value-stream document type and the value-stream and layered-view diagrams."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
import yaml
from diagramforge.layout import build_scene
from diagramforge.model import DiagramError, diagram_to_yaml, parse_diagram
from diagramforge.svg import scene_to_svg
from diagramforge.validate import check_diagram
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
from docforge.packs.architecture.value_stream import (
    ValueStreamFields,
    build_cross_map,
    build_diagram,
    build_stages,
    check_value_stream,
)
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "architecture" / "value-stream"

STAGES = [
    {"id": "order", "name": "Place Order", "description": "The customer pays.", "stakeholders": ["Customer"],
     "entrance": "A product is chosen", "exit": "The order is paid", "value_item": "Order confirmed",
     "capabilities": ["Order Management", "Payment Management"]},
    {"id": "deliver", "name": "Deliver Product", "description": "A carrier delivers.", "stakeholders": "Carrier; Customer",
     "entrance": "The order is packed", "exit": "The customer has it", "value_item": "Product received",
     "capabilities": "Shipment Management, Order Management"},
]


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


def _codes(root: Path, rows, **front) -> list[str]:
    folder = root / "workspace" / "value-stream" / "case"
    (folder / "data").mkdir(parents=True, exist_ok=True)
    (folder / "data" / "stages.yaml").write_text(yaml.safe_dump(rows), encoding="utf-8")
    data = {
        "title": "V",
        "doc_type": "value-stream",
        "value_stream": "Acquire Product",
        "stakeholder": "Customer",
        "value": "Product obtained",
        "language": "en",
        "data": {"stages": "data/stages.yaml"},
    }
    data.update(front)
    draft = folder / "draft.md"
    draft.write_text("---\n" + yaml.safe_dump(data) + "---\n\n# Value Stream Stages\n", encoding="utf-8")
    ir = parse_draft_markdown(draft, root=root)
    report = ValidationReport(target_path=draft, is_valid=True)
    check_value_stream(ir, root=root, report=report)
    return [issue.rule for issue in report.issues]


def test_value_stream_is_discovered_with_its_fields():
    assert pack_for("value-stream").name == "architecture"
    assert "value-stream" in doc_types()
    assert pack_fields("value-stream") is ValueStreamFields
    assert {"value_stream", "stakeholder", "value"} <= set(frontmatter_model("value-stream").model_fields)
    with pytest.raises(ValidationError):
        ValueStreamFields.model_validate({})


@pytest.mark.parametrize("language,heading", [("en", "Value Stream Stages"), ("es", "Etapas del Flujo de Valor")])
def test_scaffold_validates_in_en_and_es(tmp_path, language, heading):
    (tmp_path / "resources").mkdir()
    path = create_document_scaffold(tmp_path, "acquire-product", doc_type="value-stream", language=language)[0]
    assert heading in path.read_text(encoding="utf-8")
    ir = parse_draft_markdown(path, root=tmp_path)
    report = LongDocValidator().validate(ir, tmp_path)
    for check in pack_checks("value-stream", tmp_path):
        check(ir=ir, output_dir=path.parent, root=tmp_path, report=report)
    assert [issue for issue in report.issues if issue.level == "error"] == []


def test_complete_stages_pass(tmp_path):
    assert _codes(tmp_path, STAGES) == []


@pytest.mark.parametrize(
    "change,code",
    [
        ({"value_item": ""}, "vs_value_item_missing"),
        ({"name": ""}, "vs_stage_name_missing"),
        ({"name": "Receive and check the order before paying"}, "vs_stage_name_long"),
        ({"entrance": ""}, "vs_entrance_missing"),
        ({"exit": ""}, "vs_exit_missing"),
        ({"stakeholders": []}, "vs_stakeholders_missing"),
        ({"capabilities": []}, "vs_stage_unenabled"),
        ({"id": ""}, "vs_stage_id_missing"),
    ],
)
def test_each_stage_rule_fires(tmp_path, change, code):
    assert code in _codes(tmp_path, [dict(STAGES[0], **change), STAGES[1]])


def test_stream_rules(tmp_path):
    assert "vs_stage_duplicate" in _codes(tmp_path, [STAGES[0], dict(STAGES[1], id="ORDER")])
    assert "vs_stakeholder_missing" in _codes(tmp_path, STAGES, stakeholder="")
    assert "vs_value_missing" in _codes(tmp_path, STAGES, value="")
    many = [dict(STAGES[0], id=f"s{n}") for n in range(9)]
    assert "vs_too_many_stages" in _codes(tmp_path, many)


def test_stage_table_uses_the_guide_headings():
    table = build_stages(STAGES, "en")
    assert table.splitlines()[0] == (
        "| Value Stream Stage | Description | Participating Stakeholders | Entrance Criteria | Exit Criteria | Value Items |"
    )
    assert "Carrier, Customer" in table and "{#tbl-value-stream-stages}" in table
    assert "Criterios de entrada" in build_stages(STAGES, "es")


def test_cross_map_lists_each_capability_once():
    table = build_cross_map(STAGES, "en")
    rows = [line for line in table.splitlines() if line.startswith("| Order Management")]
    assert rows == ["| Order Management | ● | ● |"]
    assert table.count("Shipment Management") == 1


class _Front:
    value_stream = "Acquire Product"
    stakeholder = "Customer"
    value = "Product obtained"


def test_the_diagram_block_is_a_valid_value_stream():
    block = build_diagram(STAGES, _Front(), "es")
    source = block.split("\n", 1)[1].rsplit("```", 1)[0]
    diagram = parse_diagram(source)
    assert diagram.type == "value-stream"
    assert [problem for problem in check_diagram(diagram) if problem.severity == "error"] == []
    svg = scene_to_svg(build_scene(diagram))
    assert "Place Order" in svg and "Shipment Management" in svg and "Valor entregado" in svg
    assert "type: value-stream" in diagram_to_yaml(diagram)


def test_value_stream_diagram_rules():
    diagram = parse_diagram("type: value-stream\nstages:\n  - {id: a, label: A}\n  - {id: a, label: B}\n")
    rules = {problem.rule for problem in check_diagram(diagram)}
    assert {"diagram_duplicate_id", "diagram_value_stream_rule"} <= rules
    with pytest.raises(DiagramError):
        parse_diagram("type: value-stream\nstages: []\n")


LAYERED = """type: layered-view
title: Orders
elements:
  - {id: proc, layer: business, kind: Business process, label: Fulfil order}
  - {id: oms, layer: application, kind: Application component, label: Order service}
  - {id: erp, layer: application, kind: Application component, label: Legacy ERP}
  - {id: k8s, layer: technology, kind: Node, label: Container platform}
relations:
  - {from: oms, to: proc, kind: serving}
  - {from: erp, to: proc, kind: serving}
  - {from: oms, to: erp, kind: flow, label: Orders}
  - {from: k8s, to: oms, kind: serving}
"""


def test_layered_view_draws_layers_relations_and_key():
    diagram = parse_diagram(LAYERED)
    assert diagram.type == "layered-view"
    assert [problem for problem in check_diagram(diagram) if problem.severity == "error"] == []
    scene = build_scene(diagram)
    assert [frame.label for frame in scene.frames] == ["Business", "Application", "Technology"]
    flow = next(line for line in scene.lines if line.source == "oms" and line.target == "erp")
    assert flow.dashed and flow.arrow == "filled"
    # Two lines into one box land on different points of its edge.
    into_proc = [line for line in scene.lines if line.target == "proc"]
    assert len({line.x2 for line in into_proc}) == 2
    assert [item.label for item in scene.legend.items] == ["Serving", "Flow"]
    svg = scene_to_svg(scene)
    assert "«Application component»" in svg and "Orders" in svg
    assert "type: layered-view" in diagram_to_yaml(diagram)


def test_layered_view_rules():
    with pytest.raises(DiagramError):
        parse_diagram("type: layered-view\nelements:\n  - {id: a, layer: motivation, label: A}\n")
    with pytest.raises(DiagramError):
        parse_diagram(
            "type: layered-view\nelements:\n  - {id: a, layer: business, label: A}\n"
            "relations:\n  - {from: a, to: a, kind: uses}\n"
        )
    diagram = parse_diagram(
        "type: layered-view\nelements:\n  - {id: a, layer: business, label: A}\n"
        "relations:\n  - {from: a, to: z, kind: serving}\n  - {from: a, to: a, kind: serving}\n"
    )
    rules = {problem.rule for problem in check_diagram(diagram)}
    assert {"diagram_unknown_element", "diagram_layered_rule"} <= rules


def test_example_builds_and_validates():
    assert (EXAMPLE / "data" / "stages.yaml").is_file()
    try:
        assert api.build(EXAMPLE, formats=["docx", "pdf"]).ok
        report = api.validate(EXAMPLE, generate_previews=False)
        assert report.ok
        assert [problem for problem in report.problems if problem.severity in ("error", "warning")] == []
    finally:
        for path in EXAMPLE.rglob("*"):
            if path.is_file() and (path.suffix in (".pdf", ".docx", ".svg") or path.name == ".build.json"):
                path.unlink(missing_ok=True)
        shutil.rmtree(EXAMPLE / "previews", ignore_errors=True)
