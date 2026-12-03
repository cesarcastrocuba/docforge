"""Diagrams phase 16a: the tool places grid elements (R1) and cuts crossings (R2)."""

from __future__ import annotations

import time
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from docforge.cli import app
from docforge.diagrams.deployment import DeploymentDiagram
from docforge.diagrams.layout import build_scene
from docforge.diagrams.model import DiagramError, element_span, parse_diagram
from docforge.diagrams.placement import (
    element_roles,
    suggest_positions,
    suggested_source,
)
from docforge.diagrams.svg import scene_to_svg
from docforge.diagrams.routing import line_crossing_pairs
from docforge.diagrams.validate import check_diagram_source

FIXTURES = Path(__file__).parent / "fixtures" / "diagrams"
PHASE16 = FIXTURES / "phase16"
runner = CliRunner()

LAYOUT_RULES = {
    "diagram_layout_mixed",
    "diagram_overlap",
    "diagram_boundary_overlap",
    "diagram_syntax",
}


def _source(name: str) -> str:
    return (PHASE16 / name).read_text(encoding="utf-8")


def _cells(name: str) -> dict:
    return {element.id: tuple(element.at) for element in parse_diagram(_source(name)).elements}


def _unplaced_model(source: str) -> DeploymentDiagram:
    data = yaml.safe_load(source)
    model = DeploymentDiagram.model_validate(data)
    model._direction_explicit = "direction" in data
    return model


def _frame_box(cells: dict, members) -> tuple:
    rows = [cells[member][0] for member in members]
    columns = [cells[member][1] for member in members]
    return min(rows), min(columns), max(rows), max(columns)


# R1: placement with the flow convention.


def test_an_unplaced_clinic_follows_the_flow_convention():
    cells = _cells("r1-clinic-unplaced.yaml")

    # The input sits at the top left.
    assert cells["staff"] == (0, 0)
    # The LAN is left of the cloud, on the same row as the line into it.
    assert cells["desk"][1] < cells["api"][1]
    assert cells["staff"][0] == cells["desk"][0] == cells["api"][0]
    # Store and worker hang off the API, in the row below it.
    assert cells["store"] == (cells["api"][0] + 1, cells["api"][1])
    assert cells["worker"][0] == cells["api"][0] + 1
    # Both externals share one row, below every element of the cloud.
    cloud_bottom = max(cells[e][0] for e in ("api", "store", "worker"))
    assert cells["sms"][0] == cells["insurer"][0] > cloud_bottom


def test_placed_frames_hold_only_their_members():
    for name in ("r1-clinic-unplaced.yaml", "r2-dense-depot.yaml", "r1-roles.yaml"):
        source = _source(name)
        diagram = parse_diagram(source)
        cells = {element.id: tuple(element.at) for element in diagram.elements}
        for node in diagram.nodes:
            top, left, bottom, right = _frame_box(cells, node.contains)
            for element, (row, column) in cells.items():
                if element in node.contains:
                    continue
                assert not (top <= row <= bottom and left <= column <= right), (
                    name,
                    node.id,
                    element,
                )
        assert len(set(cells.values())) == len(cells)
        rules = {problem.rule for problem in check_diagram_source(source)}
        assert not rules & LAYOUT_RULES, (name, rules)


def test_a_pinned_element_keeps_its_cell():
    cells = _cells("r1-clinic-pinned.yaml")

    assert cells["insurer"] == (0, 5)
    assert len(set(cells.values())) == len(cells)
    assert cells["staff"] == (0, 0)


def test_a_placed_element_moves_off_a_pinned_cell():
    source = _source("r1-clinic-unplaced.yaml").replace(
        "label: SMS gateway, description: Sends texts, size: small}",
        "label: SMS gateway, description: Sends texts, size: small, at: [1, 2]}",
    )
    cells = {element.id: tuple(element.at) for element in parse_diagram(source).elements}

    assert cells["sms"] == (1, 2)
    assert cells["store"] != (1, 2)
    assert len(set(cells.values())) == len(cells)


def test_role_support_moves_an_element_under_its_anchor():
    inferred = _cells("r1-roles-inferred.yaml")
    explicit = _cells("r1-roles.yaml")

    # Without a role the hub is on the main line, right of the gateway.
    assert inferred["hub"][0] == inferred["gateway"][0]
    assert inferred["hub"][1] > inferred["gateway"][1]
    # With role: support it sits under the gateway.
    assert explicit["hub"] == (explicit["gateway"][0] + 1, explicit["gateway"][1])


def test_roles_are_inferred_from_the_relations():
    roles = element_roles(parse_diagram(_source("r1-clinic-unplaced.yaml")))

    assert roles["staff"] == "input"
    assert roles["sms"] == roles["insurer"] == "external"
    assert roles["api"] == "main"


def test_an_unknown_role_is_a_schema_error():
    source = _source("r1-roles.yaml").replace("role: support", "role: helper")
    problems = check_diagram_source(source)

    assert problems and problems[0].severity == "error"
    assert "role" in problems[0].message


def test_top_to_bottom_transposes_the_left_to_right_placement():
    left_right = _cells("r1-clinic-unplaced.yaml")
    top_bottom = _cells("r1-tb.yaml")

    assert top_bottom == {element: (column, row) for element, (row, column) in left_right.items()}


def test_a_c4_diagram_with_a_boundary_is_placed_too():
    cells = _cells("r1-c4.yaml")

    assert cells["member"] == (0, 0)
    assert cells["member"][1] < cells["web"][1] < cells["api"][1]
    assert cells["mail"][0] > max(cells[e][0] for e in ("web", "api", "db"))
    assert check_diagram_source(_source("r1-c4.yaml")) == []


def test_a_mixed_diagram_without_layout_grid_is_still_rejected():
    source = (
        "type: c4-context\nelements:\n"
        "  - {id: a, kind: system, label: Alpha, description: Lends, at: [0, 0]}\n"
        "  - {id: b, kind: system, label: Beta, description: Reads}\n"
    )
    assert [problem.rule for problem in check_diagram_source(source)] == [
        "diagram_layout_mixed"
    ]


def test_a_fully_placed_grid_is_left_alone():
    source = (
        "type: c4-context\nlayout: grid\nelements:\n"
        "  - {id: a, kind: system, label: Alpha, description: Lends, at: [2, 3]}\n"
    )
    assert parse_diagram(source).elements[0].at == [2, 3]
    assert suggested_source(source) == (source, [])


# R1: --suggest and --write.


def test_suggested_source_adds_only_at_entries():
    source = (
        "type: c4-context\nlayout: grid\n# people first\nelements:\n"
        "  - id: a\n    kind: person   # the reader\n    label: Alpha\n"
        "    description: Reads\n"
        "  - {id: b, kind: system, label: Beta, description: Lends}\n"
        "relations:\n  - {from: a, to: b, label: Borrows books from}\n"
    )
    suggested, placed = suggested_source(source)

    assert placed == ["a", "b"]
    added = [line for line in suggested.splitlines() if line not in source.splitlines()]
    assert added == ["    at: [0, 0]", "  - {id: b, kind: system, label: Beta, description: Lends, at: [0, 1]}"]
    assert "# people first" in suggested and "# the reader" in suggested


def test_the_suggestion_renders_the_same_svg_as_the_unplaced_source():
    for name in ("r1-clinic-unplaced.yaml", "r1-c4.yaml", "r2-dense-depot.yaml"):
        source = _source(name)
        suggested, placed = suggested_source(source)
        assert placed
        assert scene_to_svg(build_scene(parse_diagram(suggested))) == scene_to_svg(
            build_scene(parse_diagram(source))
        )


def test_suggest_prints_and_write_rewrites_a_draft(tmp_path: Path):
    block = _source("r1-clinic-unplaced.yaml")
    draft = tmp_path / "draft.md"
    draft.write_text(f"# Notes\n\nText.\n\n```diagram\n{block}```\n\nAfter.\n", encoding="utf-8")

    printed = runner.invoke(app, ["diagram", str(draft), "--suggest"])
    assert printed.exit_code == 0, printed.output
    assert "at: [0, 0]" in printed.stdout
    assert "at:" not in draft.read_text(encoding="utf-8")

    written = runner.invoke(app, ["diagram", str(draft), "--write"])
    assert written.exit_code == 0, written.output
    once = draft.read_text(encoding="utf-8")
    assert once.startswith("# Notes\n\nText.\n\n```diagram\n")
    assert once.endswith("```\n\nAfter.\n")
    assert once.count("at: [") == 7

    again = runner.invoke(app, ["diagram", str(draft), "--write"])
    assert again.exit_code == 0, again.output
    assert draft.read_text(encoding="utf-8") == once
    assert "nothing to write" in again.output


def test_write_keeps_an_indented_block_indented(tmp_path: Path):
    draft = tmp_path / "draft.md"
    draft.write_text(
        "- item\n\n  ```diagram\n  type: c4-context\n  layout: grid\n  elements:\n"
        "    - {id: a, kind: person, label: Alpha, description: Reads}\n  ```\n",
        encoding="utf-8",
    )
    result = runner.invoke(app, ["diagram", str(draft), "--write"])

    assert result.exit_code == 0, result.output
    assert "    - {id: a, kind: person, label: Alpha, description: Reads, at: [0, 0]}\n  ```" in (
        draft.read_text(encoding="utf-8")
    )


# R2: fewer crossings by placement.


def _routed(source: str, sweep: bool):
    model = _unplaced_model(source)
    cells = suggest_positions(model, sweep=sweep)
    elements = [e.model_copy(update={"at": list(cells[e.id])}) for e in model.elements]
    scene = build_scene(model.model_copy(update={"elements": elements}))
    return len(line_crossing_pairs(list(scene.lines))), max(
        len(line.points or ()) for line in scene.lines
    )


def test_the_dense_depot_halves_its_crossings():
    source = _source("r2-dense-depot.yaml")
    document_order, _ = _routed(source, sweep=False)
    placed, bends = _routed(source, sweep=True)

    assert document_order >= 8
    assert placed * 2 <= document_order
    assert bends <= 4


def test_a_scrambled_declaration_order_is_repaired_too():
    source = (
        _source("r2-dense-depot.yaml")
        .replace("contains: [scanner, dock, sorter]", "contains: [sorter, dock, scanner]")
        .replace(
            "contains: [hub, routes, tracking, billing, ledger, notify]",
            "contains: [hub, billing, notify, tracking, ledger, routes]",
        )
    )
    document_order, _ = _routed(source, sweep=False)
    placed, _ = _routed(source, sweep=True)

    assert placed * 2 <= document_order


def test_placement_and_routing_stay_fast():
    source = _source("r2-dense-depot.yaml")
    started = time.perf_counter()
    build_scene(parse_diagram(source))
    assert time.perf_counter() - started < 10.0


@pytest.mark.parametrize("name", sorted(path.name for path in PHASE16.glob("r[12]-*.yaml")))
def test_every_phase16a_fixture_places_without_a_layout_error(name: str):
    rules = {problem.rule for problem in check_diagram_source(_source(name))}
    assert not rules & LAYOUT_RULES


def test_spans_are_respected_when_placing():
    source = (
        "type: c4-container\nlayout: grid\nelements:\n"
        "  - {id: user, kind: person, label: Reader, description: Reads}\n"
        "  - {id: web, kind: container, label: Web, technology: JS, description: Serves, span: [1, 2]}\n"
        "  - {id: db, kind: database, label: Store, technology: SQL, description: Keeps}\n"
        "relations:\n"
        "  - {from: user, to: web, label: Reads books with}\n"
        "  - {from: web, to: db, label: Stores loans in}\n"
    )
    diagram = parse_diagram(source)
    cells = {e.id: tuple(e.at) for e in diagram.elements}
    spans = {e.id: element_span(e) for e in diagram.elements}

    covered = set()
    for element, (row, column) in cells.items():
        rows, columns = spans[element]
        block = {(row + r, column + c) for r in range(rows) for c in range(columns)}
        assert not covered & block
        covered |= block
    assert cells["db"][1] >= cells["web"][1] + 2


def test_an_impossible_pin_set_is_reported():
    # A pinned outsider sits between two pinned members of one frame, so no
    # cell keeps the frame whole for the third member.
    with pytest.raises(DiagramError, match="cannot be placed"):
        parse_diagram(
            "type: deployment\nlayout: grid\n"
            "nodes:\n  - {id: n, label: Net, contains: [a, b, c]}\n"
            "elements:\n"
            "  - {id: a, kind: container, label: A, technology: T, at: [0, 0]}\n"
            "  - {id: b, kind: container, label: B, technology: T}\n"
            "  - {id: c, kind: container, label: C, technology: T, at: [0, 2]}\n"
            "  - {id: x, kind: system, label: X, at: [0, 1]}\n"
        )
