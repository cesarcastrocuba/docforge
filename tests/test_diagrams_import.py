"""Tests for importing Mermaid and D2 diagrams into diagram YAML."""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from docforge.cli import app
from docforge.diagrams import (
    DiagramImportError,
    build_scene,
    check_diagram_source,
    diagram_to_yaml,
    import_d2,
    import_file,
    import_mermaid,
    parse_diagram,
    scene_to_svg,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "diagrams" / "import"
runner = CliRunner()

CASES = [
    ("mermaid-c4.mmd", "mermaid-c4.yaml"),
    ("mermaid-flowchart.mmd", "mermaid-flowchart.yaml"),
    ("d2.d2", "d2.yaml"),
    ("c4.mmd", "c4.yaml"),
]


def golden(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


@pytest.mark.parametrize(("source_name", "yaml_name"), CASES)
def test_samples_import_to_the_golden_yaml(source_name: str, yaml_name: str):
    imported = import_file(FIXTURES / source_name)
    assert diagram_to_yaml(imported.diagram) == golden(yaml_name)


@pytest.mark.parametrize(("source_name", "yaml_name"), CASES)
def test_imported_yaml_validates_and_builds_to_svg(source_name: str, yaml_name: str):
    text = golden(yaml_name)
    # A Mermaid flowchart or a D2 file has no field for a C4 description or a
    # technology, so the notation warnings are expected there; errors are not.
    assert [
        problem for problem in check_diagram_source(text) if problem.severity == "error"
    ] == []
    svg = scene_to_svg(build_scene(parse_diagram(text)))
    assert "<svg" in svg
    for element in parse_diagram(text).elements:
        assert element.label in svg


def test_c4_boundaries_external_kinds_and_birel():
    imported = import_mermaid((FIXTURES / "mermaid-c4.mmd").read_text(encoding="utf-8"))
    diagram = imported.diagram
    assert diagram.type == "c4-container"
    assert diagram.boundaries[0].contains == ["api", "db", "bus"]
    assert {element.id: element.external for element in diagram.elements}["operator"] is True
    assert {element.id: element.kind for element in diagram.elements}["bus"] == "queue"
    # A BiRel is one symmetric relation with two arrowheads, not two relations.
    pairs = [(relation.from_, relation.to) for relation in diagram.relations]
    assert ("operator", "customer") in pairs
    assert ("customer", "operator") not in pairs
    two_way = [relation for relation in diagram.relations if relation.bidirectional]
    assert [(relation.from_, relation.to) for relation in two_way] == [("operator", "customer")]


def test_flowchart_shapes_subgraph_and_edge_forms():
    source = (
        "flowchart TD\n"
        "  a([Start]) --> b\n"
        "  b -- sends --> c[(Store)]\n"
        "  c --> e\n"
        "  e>Flag]\n"
        "  d((Person)) --- b\n"
        "  subgraph zone [Zone]\n"
        "    b\n"
        "    c\n"
        "  end\n"
    )
    diagram = import_mermaid(source).diagram
    kinds = {element.id: element.kind for element in diagram.elements}
    assert kinds == {
        "a": "container",
        "b": "container",
        "c": "database",
        "e": "container",
        "d": "person",
    }
    assert diagram.direction == "TB"
    assert diagram.boundaries[0].contains == ["b", "c"]
    labels = {(relation.from_, relation.to): relation.label for relation in diagram.relations}
    assert labels[("b", "c")] == "sends"
    assert labels[("d", "b")] == "uses"
    assert labels[("c", "e")] == "uses"


def test_flowchart_direction_lr_maps_to_the_diagram_field():
    diagram = import_mermaid("flowchart LR\n  a --> b\n").diagram
    assert diagram.direction == "LR"


def test_c4_context_header_selects_the_context_type():
    diagram = import_mermaid('C4Context\nPerson(a, "A user")\n').diagram
    assert diagram.type == "c4-context"


def test_styling_statements_are_ignored_with_a_note():
    source = (
        "C4Container\n"
        'Person(a, "A")\n'
        "UpdateRelStyle(a, a)\n"
    )
    imported = import_mermaid(source)
    assert imported.notes == ("line 3: ignored UpdateRelStyle (styling only)",)


def test_d2_inline_container_members_and_dotted_references():
    source = (
        "platform: Platform { api; db }\n"
        "platform.api -> platform.db: reads\n"
    )
    diagram = import_d2(source).diagram
    assert diagram.boundaries[0].id == "platform"
    assert diagram.boundaries[0].contains == ["api", "db"]
    assert [relation.from_ for relation in diagram.relations] == ["api"]
    symmetric = import_d2("a <-> b\n").diagram.relations
    assert len(symmetric) == 1 and symmetric[0].bidirectional is True
    assert import_d2("a -- b\n").diagram.relations[0].label == "uses"


def test_d2_tooltip_is_ignored_with_a_note():
    imported = import_d2("a: A\na.tooltip: internal\n")
    assert imported.notes == ("line 2: ignored tooltip on 'a' (styling only)",)


# CLI


def test_import_command_writes_yaml(tmp_path: Path):
    output = tmp_path / "out.yaml"
    result = runner.invoke(
        app, ["diagram", "import", str(FIXTURES / "mermaid-c4.mmd"), "-o", str(output)]
    )
    assert result.exit_code == 0, result.output
    assert output.read_text(encoding="utf-8") == golden("mermaid-c4.yaml")


def test_import_command_prints_yaml_on_stdout():
    result = runner.invoke(app, ["diagram", "import", str(FIXTURES / "d2.d2")])
    assert result.exit_code == 0, result.output
    assert result.stdout == golden("d2.yaml")


def test_import_command_can_print_a_fenced_block():
    result = runner.invoke(
        app, ["diagram", "import", str(FIXTURES / "mermaid-flowchart.mmd"), "--fenced"]
    )
    assert result.exit_code == 0, result.output
    assert result.stdout.startswith("```diagram\n")
    assert result.stdout.rstrip().endswith("```")


def test_import_command_reports_an_unsupported_mermaid_line(tmp_path: Path):
    source = tmp_path / "bad.mmd"
    source.write_text("flowchart TD\n  a --> b\n  classDef warn fill:#f00\n", encoding="utf-8")
    result = runner.invoke(app, ["diagram", "import", str(source)])
    assert result.exit_code == 1
    assert "line 3:" in result.output
    assert "classDef" in result.output


def test_import_command_reports_an_unsupported_d2_line(tmp_path: Path):
    source = tmp_path / "bad.d2"
    source.write_text("a: A\na.shape: hexagon\n", encoding="utf-8")
    result = runner.invoke(app, ["diagram", "import", str(source)])
    assert result.exit_code == 1
    assert "line 2:" in result.output
    assert "hexagon" in result.output


def test_import_command_rejects_an_unknown_suffix(tmp_path: Path):
    source = tmp_path / "bad.txt"
    source.write_text("flowchart TD\n  a --> b\n", encoding="utf-8")
    result = runner.invoke(app, ["diagram", "import", str(source)])
    assert result.exit_code == 1
    assert ".mmd" in result.output


def test_import_type_can_be_overridden():
    imported = import_mermaid("flowchart TD\n  a --> b\n", diagram_type="c4-context")
    assert imported.diagram.type == "c4-context"


def test_import_rejects_an_unknown_type():
    with pytest.raises(DiagramImportError):
        import_d2("a: A\n", diagram_type="c4-sequence")
