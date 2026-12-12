"""Tests for the domain-model document type and the context-map diagram."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
import yaml
from diagramforge.context_map import relationship_label, validate_context_map_data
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
from docforge.packs.architecture.domain_model import (
    DomainModelFields,
    build_context_canvases,
    build_context_catalog,
    build_context_map_block,
    build_context_relationships,
    check_domain_model,
    expand_domain_model,
    normalize_pattern,
)
from docforge.renderers.base import parse_draft_markdown
from docforge.scaffold import create_document_scaffold

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "architecture" / "domain-model"

CONTEXTS = [
    {"id": "ordering", "name": "Ordering", "type": "core", "team": "Checkout", "responsibility": "Orders"},
    {"id": "payments", "name": "Payments", "type": "supporting", "team": "Payments", "responsibility": "Pay"},
    {"id": "identity", "name": "Identity", "type": "generic", "team": "Platform", "responsibility": "Login"},
]
RELATIONSHIPS = [
    {"upstream": "payments", "downstream": "ordering", "pattern": "open-host-service, published-language"},
    {"upstream": "identity", "downstream": "ordering", "pattern": "conformist"},
]


@pytest.fixture(autouse=True)
def _fresh_packs():
    clear_cache()
    yield
    clear_cache()


def _write(root: Path, name: str, rows) -> str:
    folder = root / "workspace" / "domain-model" / "case" / "data"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.yaml").write_text(yaml.safe_dump(rows, sort_keys=False), encoding="utf-8")
    return f"data/{name}.yaml"


def _draft(root: Path, body: str = "# Bounded Contexts\n\n<!-- context-catalog -->\n", **data) -> Path:
    folder = root / "workspace" / "domain-model" / "case"
    folder.mkdir(parents=True, exist_ok=True)
    declared = {name: _write(root, name, rows) for name, rows in data.items()}
    front = {"title": "Domain", "doc_type": "domain-model", "language": "en"}
    if declared:
        front["data"] = declared
    path = folder / "draft.md"
    path.write_text("---\n" + yaml.safe_dump(front, sort_keys=False) + "---\n\n" + body, encoding="utf-8")
    return path


def _codes(root: Path, **data) -> list[str]:
    draft = _draft(root, **data)
    ir = parse_draft_markdown(draft, root=root)
    report = ValidationReport(target_path=draft, is_valid=True)
    check_domain_model(ir, root=root, report=report)
    return [issue.rule for issue in report.issues]


def test_domain_model_is_discovered_with_its_fields():
    assert pack_for("domain-model").name == "architecture"
    assert "domain-model" in doc_types()
    assert pack_fields("domain-model") is DomainModelFields
    model = frontmatter_model("domain-model")
    assert {"domain", "version", "status", "owner", "data"} <= set(model.model_fields)
    with pytest.raises(ValidationError):
        DomainModelFields.model_validate({"unknown": "x"})


def test_cover_fields_are_translated():
    fields = DomainModelFields.model_validate({"domain": "Checkout", "owner": "Team"})
    assert fields.cover_meta == {"Domain": "Checkout", "Owner": "Team"}


@pytest.mark.parametrize("language,heading", [("en", "Bounded Contexts"), ("es", "Contextos Delimitados")])
def test_scaffold_validates_in_en_and_es(tmp_path, language, heading):
    (tmp_path / "resources").mkdir()
    path = create_document_scaffold(tmp_path, "checkout", doc_type="domain-model", language=language)[0]
    assert heading in path.read_text(encoding="utf-8")
    ir = parse_draft_markdown(path, root=tmp_path)
    report = LongDocValidator().validate(ir, tmp_path)
    for check in pack_checks("domain-model", tmp_path):
        check(ir=ir, output_dir=path.parent, root=tmp_path, report=report)
    assert [issue for issue in report.issues if issue.level == "error"] == []


@pytest.mark.parametrize(
    "raw,expected",
    [("ACL", "anticorruption-layer"), ("Open host service", "open-host-service"), ("c/s", "customer-supplier"), ("bogus", None)],
)
def test_patterns_accept_names_and_abbreviations(raw, expected):
    assert normalize_pattern(raw) == expected


def test_a_consistent_model_has_no_errors(tmp_path):
    codes = _codes(tmp_path, contexts=CONTEXTS, relationships=RELATIONSHIPS)
    assert codes == []


@pytest.mark.parametrize(
    "relationships,code",
    [
        ([{"upstream": "payments", "downstream": "nowhere", "pattern": "conformist"}], "domain_context_unknown"),
        ([{"upstream": "payments", "downstream": "ordering", "pattern": "bogus"}], "domain_pattern_invalid"),
        ([{"upstream": "payments", "downstream": "ordering", "pattern": ""}], "domain_pattern_missing"),
        ([{"upstream": "ordering", "downstream": "ordering", "pattern": "partnership"}], "domain_relationship_self"),
        (
            [{"upstream": "payments", "downstream": "ordering", "pattern": "conformist"}] * 2,
            "domain_relationship_duplicate",
        ),
    ],
)
def test_relationship_errors_fire(tmp_path, relationships, code):
    assert code in _codes(tmp_path, contexts=CONTEXTS, relationships=relationships)


def test_conformist_with_an_anticorruption_layer_warns(tmp_path):
    rows = [{"upstream": "payments", "downstream": "ordering", "pattern": "conformist, acl"}]
    assert "domain_pattern_conflict" in _codes(tmp_path, contexts=CONTEXTS, relationships=rows)


def test_context_rules(tmp_path):
    contexts = [dict(row, type="supporting") for row in CONTEXTS] + [dict(CONTEXTS[0])]
    contexts[0]["type"] = "bogus"
    codes = _codes(tmp_path, contexts=contexts)
    assert "domain_context_duplicate" in codes
    assert "domain_context_type_invalid" in codes
    assert "domain_context_isolated" in codes


def test_no_core_context_warns(tmp_path):
    contexts = [dict(row, type="supporting") for row in CONTEXTS]
    assert "domain_core_missing" in _codes(tmp_path, contexts=contexts, relationships=RELATIONSHIPS)


def test_glossary_and_aggregate_rules(tmp_path):
    terms = [
        {"term": "Order", "context": "ordering", "definition": "A"},
        {"term": "order", "context": "ordering", "definition": "B"},
        {"term": "Order", "context": "payments", "definition": "C"},
        {"term": "Ghost", "context": "nowhere", "definition": "D"},
    ]
    aggregates = [
        {"id": "AGG-1", "context": "ordering", "name": "Order", "root": "", "invariants": ""},
        {"id": "AGG-1", "context": "", "name": "Other", "root": "X", "invariants": "One rule"},
    ]
    codes = _codes(tmp_path, contexts=CONTEXTS, relationships=RELATIONSHIPS, terms=terms, aggregates=aggregates)
    assert codes.count("domain_term_duplicate") == 1
    assert "domain_context_unknown" in codes
    assert "domain_aggregate_duplicate" in codes
    assert "domain_aggregate_root_missing" in codes
    assert "domain_aggregate_context_missing" in codes
    assert "domain_aggregate_invariants_missing" in codes


def test_generated_tables_in_english_and_spanish():
    english = build_context_catalog(CONTEXTS, "en")
    assert english.index("Ordering") < english.index("Payments") < english.index("Identity")
    assert "| Core |" in english and "{#tbl-context-catalog}" in english
    spanish = build_context_relationships(CONTEXTS, RELATIONSHIPS, "es")
    assert "Servicio de host abierto, Lenguaje publicado" in spanish
    assert "Aguas arriba (U)" in spanish


def test_markers_without_data_leave_a_note(tmp_path):
    draft = _draft(tmp_path, body="<!-- context-catalog -->\n<!-- context-map -->\n")
    ir = parse_draft_markdown(draft, root=tmp_path)
    text = expand_domain_model(markdown="<!-- context-catalog -->", frontmatter=ir.frontmatter, draft_path=draft, root=tmp_path)
    assert "data.contexts" in text


def test_the_context_map_block_is_a_valid_diagram():
    block = build_context_map_block(CONTEXTS, RELATIONSHIPS, "en")
    source = block.split("\n", 1)[1].rsplit("```", 1)[0]
    diagram = parse_diagram(source)
    assert diagram.type == "context-map"
    assert [problem for problem in check_diagram(diagram) if problem.severity == "error"] == []
    svg = scene_to_svg(build_scene(diagram))
    assert "Ordering" in svg and "U: OHS, PL" in svg and "Core subdomain" in svg
    assert "type: context-map" in diagram_to_yaml(diagram)


def test_context_map_labels():
    data = {"type": "context-map", "contexts": [{"id": "a", "name": "A"}, {"id": "b", "name": "B"}]}
    diagram = validate_context_map_data(
        dict(data, relationships=[{"upstream": "a", "downstream": "b", "patterns": "customer-supplier, acl"}])
    )
    assert relationship_label(diagram.relationships[0]) == "U: Supplier / D: Customer, ACL"
    diagram = validate_context_map_data(
        dict(data, relationships=[{"upstream": "a", "downstream": "b", "patterns": ["partnership"]}])
    )
    assert relationship_label(diagram.relationships[0]) == "Partnership"
    scene = build_scene(diagram)
    assert all(line.arrow == "none" for line in scene.lines)


def test_context_map_rejects_unknown_patterns_and_contexts():
    with pytest.raises(DiagramError):
        parse_diagram("type: context-map\ncontexts:\n  - {id: a, name: A}\nrelationships:\n  - {upstream: a, downstream: a, patterns: [bogus]}\n")
    diagram = parse_diagram(
        "type: context-map\ncontexts:\n  - {id: a, name: A}\nrelationships:\n  - {upstream: a, downstream: z, patterns: [conformist]}\n"
    )
    assert any(problem.rule == "diagram_unknown_element" for problem in check_diagram(diagram))


def test_example_builds_and_validates():
    assert (EXAMPLE / "draft.md").is_file()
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


def test_canvas_rows_follow_the_canvas_order_and_skip_empty_sections():
    contexts = [
        dict(
            CONTEXTS[0],
            purpose="Accept orders",
            business_model="revenue generator",
            evolution="custom built",
            inbound=["Storefront: PlaceOrder"],
            metrics="Charged twice: 0",
        )
    ]
    terms = [{"term": "Order", "context": "ordering", "definition": "x"}]
    text = build_context_canvases(contexts, terms, "en")
    assert text.startswith("## Ordering")
    order = ["Purpose", "Strategic classification", "Inbound communication", "Ubiquitous language", "Verification metrics"]
    positions = [text.index(item) for item in order]
    assert positions == sorted(positions)
    assert "Revenue generator" in text and "Custom built" in text and "Outbound" not in text
    assert "{#tbl-canvas-ordering}" in text
    assert "Clasificación estratégica" in build_context_canvases(contexts, terms, "es")


def test_canvas_classification_rules(tmp_path):
    contexts = [dict(CONTEXTS[0], business_model="profit", evolution="commodity")] + CONTEXTS[1:]
    codes = _codes(tmp_path, contexts=contexts, relationships=RELATIONSHIPS)
    assert "domain_business_model_invalid" in codes
    assert "domain_core_commodity" in codes
    contexts = [dict(CONTEXTS[0], evolution="ancient")] + CONTEXTS[1:]
    assert "domain_evolution_invalid" in _codes(tmp_path, contexts=contexts, relationships=RELATIONSHIPS)
