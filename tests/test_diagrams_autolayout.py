"""Tests for automatic layout, the layout/at mixing rules and ``--print-layout``."""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from docforge.cli import app
from docforge.diagrams import (
    DiagramError,
    auto_positions,
    build_scene,
    check_diagram,
    check_diagram_source,
    diagram_to_yaml,
    import_file,
    layout_mode,
    parse_diagram,
    place_diagram,
    scene_to_svg,
)
from docforge.diagrams.autolayout import CROSSING_COST

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "diagrams"
runner = CliRunner()


def auto_source(relations: str, extra: str = "", elements: str = "") -> str:
    if not elements:
        elements = (
            "  - id: a\n    kind: container\n    label: Alpha\n"
            "    technology: Go\n    description: Serves Alpha\n"
            "  - id: b\n    kind: container\n    label: Beta\n"
            "    technology: Go\n    description: Serves Beta\n"
            "  - id: c\n    kind: container\n    label: Gamma\n"
            "    technology: Go\n    description: Serves Gamma\n"
        )
    return f"type: c4-container\n{extra}elements:\n{elements}relations:\n{relations}"


def relation(source: str, target: str, label: str = "Sends requests to") -> str:
    return (
        f"  - from: {source}\n    to: {target}\n    label: {label}\n"
        "    technology: HTTPS\n"
    )


# Ranks and directions


def test_a_tb_chain_gets_one_row_per_element():
    positions = auto_positions(
        parse_diagram(auto_source(relation("a", "b") + relation("b", "c")))
    )
    assert positions == {"a": (0, 0), "b": (1, 0), "c": (2, 0)}


def test_an_lr_chain_gets_one_column_per_element():
    source = auto_source(
        relation("a", "b") + relation("b", "c"), extra="direction: LR\n"
    )
    positions = auto_positions(parse_diagram(source))
    assert positions == {"a": (0, 0), "b": (0, 1), "c": (0, 2)}


def test_a_fan_out_keeps_yaml_order():
    elements = (
        "  - id: a\n    kind: container\n    label: Alpha\n"
        "  - id: b\n    kind: container\n    label: Beta\n"
        "  - id: c\n    kind: container\n    label: Gamma\n"
        "  - id: d\n    kind: container\n    label: Delta\n"
    )
    source = auto_source(
        relation("a", "b") + relation("a", "c") + relation("a", "d"), elements=elements
    )
    positions = auto_positions(parse_diagram(source))
    assert positions["a"] == (0, 0)
    assert [positions[key][1] for key in ("b", "c", "d")] == [0, 1, 2]
    assert {positions[key][0] for key in ("b", "c", "d")} == {1}


def test_a_cycle_terminates_and_is_stable():
    source = auto_source(
        relation("a", "b") + relation("b", "c") + relation("c", "a")
    )
    diagram = parse_diagram(source)
    first = auto_positions(diagram)
    assert first == auto_positions(diagram)
    assert len(set(first.values())) == 3


def test_boundary_members_stay_contiguous_in_a_rank():
    elements = (
        "  - id: a\n    kind: container\n    label: Alpha\n"
        "    technology: Go\n    description: Serves Alpha\n"
        "  - id: d\n    kind: container\n    label: Delta\n"
        "    technology: Go\n    description: Serves Delta\n"
        "  - id: b\n    kind: container\n    label: Beta\n"
        "    technology: Go\n    description: Serves Beta\n"
        "  - id: c\n    kind: container\n    label: Gamma\n"
        "    technology: Go\n    description: Serves Gamma\n"
    )
    boundaries = "boundaries:\n  - id: zone\n    label: Zone\n    contains: [b, c]\n"
    source = auto_source(
        relation("a", "b") + relation("a", "c") + relation("a", "d"),
        extra=boundaries,
        elements=elements,
    )
    diagram = parse_diagram(source)
    positions = auto_positions(diagram)
    assert abs(positions["b"][1] - positions["c"][1]) == 1
    assert positions["b"][0] == positions["c"][0]
    assert check_diagram_source(source) == []


def test_automatic_layout_is_identical_on_repeated_runs():
    source = auto_source(relation("a", "b") + relation("a", "c"))
    diagram = parse_diagram(source)
    assert auto_positions(diagram) == auto_positions(diagram)
    assert diagram_to_yaml(place_diagram(diagram)) == diagram_to_yaml(place_diagram(diagram))


# Crossing removal


def test_a_line_through_a_middle_element_gets_an_empty_cell():
    source = auto_source(
        relation("a", "b") + relation("b", "c") + relation("a", "c")
    )
    positions = auto_positions(parse_diagram(source))
    assert positions["a"] == (0, 0)
    assert positions["c"] == (2, 0)
    assert positions["b"][1] == 1, "the middle element moved aside to clear the line"
    assert check_diagram_source(source) == []


def test_the_repair_pass_removes_a_crossing_the_layered_placement_leaves():
    from docforge.diagrams.autolayout import _Plan, _layered_positions

    # Phase 7 imports a Mermaid BiRel as one relation, so the c4.mmd sample no
    # longer leaves a crossing; this source states the case it needs.
    source = auto_source(
        relation("a", "b")
        + relation("b", "c")
        + relation("a", "c")
        + relation("a", "d")
        + relation("d", "b"),
        elements=(
            "  - id: a\n    kind: container\n    label: Alpha\n"
            "  - id: b\n    kind: container\n    label: Beta\n"
            "  - id: c\n    kind: container\n    label: Gamma\n"
            "  - id: d\n    kind: container\n    label: Delta\n"
        ),
    )
    diagram = parse_diagram(source)
    layered = _layered_positions(diagram)
    plan = _Plan.build(diagram)
    assert plan.cost(layered) >= CROSSING_COST, "the initial placement crosses a box"
    # Notation warnings are phase 8's; this test is about the layout.
    assert [
        problem
        for problem in check_diagram_source(source)
        if problem.severity == "error"
    ] == []
    assert [problem for problem in check_diagram(diagram) if problem.severity == "error"] == []
    assert auto_positions(diagram) == auto_positions(diagram)


def test_a_crossing_the_repair_cannot_remove_asks_for_a_hand_placed_at():
    # The phase 10 candidate search solves the phase 6 case this test used to
    # exercise, so the fixture is a denser graph with the same property: no
    # ordering or direction removes the line through 'n2'.
    source = """
type: c4-container
elements:
  - id: n0
    kind: container
    label: Node 0
  - id: n1
    kind: container
    label: Node 1
  - id: n2
    kind: container
    label: Node 2
  - id: n3
    kind: container
    label: Node 3
  - id: n4
    kind: container
    label: Node 4
  - id: n5
    kind: container
    label: Node 5
relations:
  - from: n2
    to: n4
    label: calls
  - from: n4
    to: n1
    label: calls
  - from: n1
    to: n3
    label: calls
  - from: n1
    to: n2
    label: calls
  - from: n5
    to: n2
    label: calls
  - from: n0
    to: n1
    label: calls
  - from: n3
    to: n4
    label: calls
  - from: n4
    to: n0
    label: calls
  - from: n5
    to: n3
    label: calls
  - from: n0
    to: n3
    label: calls
"""
    problems = check_diagram_source(source)
    errors = [problem.rule for problem in problems if problem.severity == "error"]
    assert errors == ["diagram_line_crosses_element"]
    assert "set `at` by hand for these elements" in problems[0].message


# Mixing rules


def test_no_at_means_automatic_and_all_at_means_grid():
    auto = parse_diagram(
        "type: c4-context\nelements:\n  - id: a\n    kind: system\n    label: Alpha\n"
    )
    grid = parse_diagram(
        "type: c4-context\nelements:\n"
        "  - id: a\n    kind: system\n    label: Alpha\n    at: [0, 0]\n"
    )
    assert layout_mode(auto) == "auto"
    assert layout_mode(grid) == "grid"


@pytest.mark.parametrize(
    "source",
    [
        # some elements placed, others not
        "type: c4-context\nelements:\n"
        "  - id: a\n    kind: system\n    label: Alpha\n    at: [0, 0]\n"
        "  - id: b\n    kind: system\n    label: Beta\n",
        # layout: auto forbids any at
        "type: c4-context\nlayout: auto\nelements:\n"
        "  - id: a\n    kind: system\n    label: Alpha\n    at: [0, 0]\n",
    ],
)
def test_layout_and_at_mixing_is_reported(source: str):
    problems = check_diagram_source(source)
    assert [problem.rule for problem in problems] == ["diagram_layout_mixed"]
    with pytest.raises(DiagramError):
        place_diagram(parse_diagram(source))


def test_layout_grid_without_at_is_placed_by_the_tool():
    # Phase 16 R1: a grid diagram may leave elements unplaced.
    source = (
        "type: c4-context\nlayout: grid\nelements:\n"
        "  - id: a\n    kind: system\n    label: Alpha\n"
        "    description: Holds the shared data\n"
    )
    assert check_diagram_source(source) == []
    assert parse_diagram(source).elements[0].at == [0, 0]


def test_layout_grid_with_every_at_is_accepted():
    source = (
        "type: c4-context\nlayout: grid\nelements:\n"
        "  - id: a\n    kind: system\n    label: Alpha\n"
        "    description: Holds the shared data\n    at: [0, 0]\n"
    )
    assert check_diagram_source(source) == []


# --print-layout


def test_print_layout_parses_back_and_renders_the_same_svg(tmp_path: Path):
    source = auto_source(
        relation("a", "b") + relation("b", "c") + relation("a", "c")
    )
    path = tmp_path / "auto.yaml"
    path.write_text(source, encoding="utf-8")

    result = runner.invoke(app, ["diagram", str(path), "--print-layout"])
    assert result.exit_code == 0, result.output
    printed = result.stdout

    assert "layout:" not in printed
    assert "at:" in printed
    frozen = parse_diagram(printed)
    assert layout_mode(frozen) == "grid"

    automatic_svg = scene_to_svg(build_scene(parse_diagram(source)))
    frozen_svg = scene_to_svg(build_scene(frozen))
    assert frozen_svg == automatic_svg


def test_print_layout_keeps_the_documented_key_order(tmp_path: Path):
    source = auto_source(
        relation("a", "b"),
        extra="title: Sample\nboundaries:\n  - id: zone\n    label: Zone\n    contains: [a]\n",
    )
    path = tmp_path / "auto.yaml"
    path.write_text(source, encoding="utf-8")
    result = runner.invoke(app, ["diagram", str(path), "--print-layout"])
    assert result.exit_code == 0, result.output
    keys = [
        line.split(":", 1)[0]
        for line in result.stdout.splitlines()
        if line and not line.startswith(" ") and not line.startswith("-")
    ]
    assert keys == ["type", "title", "elements", "boundaries", "relations"]


def test_print_layout_exits_one_on_a_mixed_diagram(tmp_path: Path):
    source = (
        "type: c4-context\nelements:\n"
        "  - id: a\n    kind: system\n    label: Alpha\n    at: [0, 0]\n"
        "  - id: b\n    kind: system\n    label: Beta\n"
    )
    path = tmp_path / "mixed.yaml"
    path.write_text(source, encoding="utf-8")
    result = runner.invoke(app, ["diagram", str(path), "--print-layout"])
    assert result.exit_code == 1
    assert "diagram_layout_mixed" in result.output


def test_print_layout_still_prints_a_diagram_with_other_problems(tmp_path: Path):
    long_label = "A label that is far too long to fit inside one element box at all"
    path = tmp_path / "overflow.yaml"
    path.write_text(
        "type: c4-context\nelements:\n"
        f"  - id: a\n    kind: system\n    label: {long_label}\n",
        encoding="utf-8",
    )
    result = runner.invoke(app, ["diagram", str(path), "--print-layout"])
    assert result.exit_code == 1
    assert "diagram_text_overflow" in result.stderr
    assert "at:" in result.stdout


# Integration


def test_automatic_diagram_renders_in_markdown_html(tmp_path: Path):
    draft = tmp_path / "draft.md"
    draft.write_text(
        "---\ntitle: Automatic\ndoc_type: generic\n---\n\n"
        "```diagram\n"
        + auto_source(relation("a", "b"), extra="title: Rollout\n")
        + "```\n",
        encoding="utf-8",
    )
    from docforge.renderers.base import markdown_to_html

    html = markdown_to_html(draft.read_text(encoding="utf-8"))
    assert "<svg" in html
    assert "Alpha" in html and "Beta" in html
