"""Tests for phase 10b: crossing minimisation and compact deployment packing.

The layout tests measure the real drawn segments, not the internal score, so a
change that only reorders a score cannot claim an improvement. The page-fit
tests live in tests/test_diagrams_phase10b_page.py.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Dict, Tuple

from docforge.diagrams import (
    build_scene,
    deployment_positions,
    parse_diagram,
    place_diagram,
    scene_to_svg,
)
from docforge.diagrams.autolayout import (
    AREA_WEIGHT,
    BOX_HIT_WEIGHT,
    CROSSING_WEIGHT,
    DIAGONAL_WEIGHT,
    FRAME_WEIGHT,
    LENGTH_WEIGHT,
    LONG_DIAGONAL_WEIGHT,
    WIDTH_WEIGHT,
    _Plan,
    _candidate_placements,
    _segment_intersects_rect,
    auto_positions,
)
from docforge.diagrams.deployment import (
    DEPLOYMENT_ROW_WIDTH,
    _Block,
    _available_columns,
    _fill_rows,
    build_deployment_scene,
)
from docforge.diagrams.layout import frame_label_rect

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "diagrams"
PHASE10 = FIXTURES / "phase10"


def fixture(name: str) -> str:
    return (PHASE10 / name).read_text(encoding="utf-8")


def source_of(name: str) -> str:
    text = fixture(name)
    return text.split("```diagram", 1)[1].split("```", 1)[0]


def positions_of(diagram) -> Dict[str, Tuple[int, int]]:
    return auto_positions(diagram)


def metrics(diagram, positions: Dict[str, Tuple[int, int]]) -> Tuple[int, int, int]:
    """Crossings, lines through a box and grid area of one placement."""
    plan = _Plan.build(diagram)
    indexed = {
        node: positions[element.id]
        for node, element in enumerate(diagram.elements)
    }
    return (
        len(plan._relation_crossings(indexed)),
        len(plan._crossing_hits(indexed)),
        plan._area(indexed),
    )


def row_of(diagram, positions: Dict[str, Tuple[int, int]], element_id: str) -> int:
    return positions[element_id][0]


# 1. Scoring


def test_the_score_is_the_sum_of_its_visual_terms():
    diagram = parse_diagram(
        "type: c4-container\n"
        "elements:\n"
        "  - {id: a, kind: container, label: Alpha}\n"
        "  - {id: b, kind: container, label: Beta}\n"
        "  - {id: c, kind: container, label: Gamma}\n"
        "relations:\n"
        "  - {from: a, to: c, label: Calls}\n"
    )
    plan = _Plan.build(diagram)
    positions = auto_positions(diagram)
    indexed = {node: positions[element.id] for node, element in enumerate(diagram.elements)}
    expected = (
        LENGTH_WEIGHT * plan._length(indexed)
        + AREA_WEIGHT * plan._area(indexed)
        + plan._straightness(indexed)
        + plan._width_penalty(indexed)
        + CROSSING_WEIGHT * len(plan._relation_crossings(indexed))
        + BOX_HIT_WEIGHT * len(plan._crossing_hits(indexed))
        + plan._frame_penalty(indexed)
    )
    assert plan.cost(indexed) == expected
    # The review's weights, multiplied by ten so the score stays integral.
    assert CROSSING_WEIGHT == 100
    assert BOX_HIT_WEIGHT == 200
    assert LENGTH_WEIGHT == 20
    assert DIAGONAL_WEIGHT == 30
    assert LONG_DIAGONAL_WEIGHT == 60
    assert FRAME_WEIGHT == 80
    assert WIDTH_WEIGHT == 150


def test_a_line_through_a_box_costs_more_than_a_clean_detour():
    diagram = parse_diagram(
        "type: c4-container\n"
        "elements:\n"
        "  - {id: a, kind: container, label: Alpha}\n"
        "  - {id: b, kind: container, label: Beta}\n"
        "  - {id: c, kind: container, label: Gamma}\n"
        "relations:\n"
        "  - {from: a, to: c, label: Calls}\n"
    )
    plan = _Plan.build(diagram)
    through = {"a": (0, 0), "b": (1, 0), "c": (2, 0)}
    aside = {"a": (0, 0), "b": (1, 1), "c": (2, 0)}
    indexed_through = {node: through[element.id] for node, element in enumerate(diagram.elements)}
    indexed_aside = {node: aside[element.id] for node, element in enumerate(diagram.elements)}
    assert plan._crossing_hits(indexed_through)
    assert plan.cost(indexed_through) > plan.cost(indexed_aside)


# 2. Candidates and determinism


def test_the_candidate_order_is_fixed_and_only_tries_the_other_direction_when_implicit():
    elements = (
        "elements:\n"
        "  - {id: a, kind: container, label: Alpha}\n"
        "  - {id: b, kind: container, label: Beta}\n"
        "relations:\n  - {from: a, to: b, label: Calls}\n"
    )
    implicit = parse_diagram("type: c4-container\n" + elements)
    first = [(cell, by_column) for cell, by_column in _candidate_placements(implicit)]
    assert first == [(cell, by_column) for cell, by_column in _candidate_placements(implicit)]
    assert {by_column for _, by_column in first} == {False, True}

    explicit = parse_diagram("type: c4-container\ndirection: TB\n" + elements)
    assert [by_column for _, by_column in _candidate_placements(explicit)] == [False] * 6


def test_an_automatic_layout_is_identical_on_every_run():
    diagram = parse_diagram(source_of("context-auto.md"))
    first = auto_positions(diagram)
    second = auto_positions(parse_diagram(source_of("context-auto.md")))
    assert first == second
    assert scene_to_svg(build_scene(parse_diagram(source_of("context-auto.md")))) == scene_to_svg(
        build_scene(parse_diagram(source_of("context-auto.md")))
    )


def test_thirty_elements_stay_under_a_generous_performance_bound():
    elements = "".join(
        f"  - {{id: n{index}, kind: container, label: Service {index}}}\n"
        for index in range(30)
    )
    relations = "".join(
        f"  - {{from: n{index}, to: n{(index + 1) % 30}, label: Calls}}\n"
        for index in range(30)
    )
    diagram = parse_diagram(
        "type: c4-container\nelements:\n" + elements + "relations:\n" + relations
    )
    started = time.perf_counter()
    positions = auto_positions(diagram)
    elapsed = time.perf_counter() - started
    assert len(positions) == 30
    # The spec asks for 200 ms on the development machine; the bound is generous
    # so a slow CI runner does not fail a correct layout.
    assert elapsed < 2.0, f"automatic layout took {elapsed * 1000:.0f} ms"


# 3. C4 placement


def test_context_auto_has_no_crossings_and_the_person_on_top():
    diagram = parse_diagram(source_of("context-auto.md"))
    positions = positions_of(diagram)
    crossings, hits, _ = metrics(diagram, positions)
    assert crossings == 0
    assert hits == 0
    assert row_of(diagram, positions, "clerk") == 0, "the actor is in the first rank"
    # The system in scope is central to its neighbours: three columns, service in
    # the middle one.
    columns = sorted({positions[element.id][1] for element in diagram.elements})
    assert positions["service"][1] == columns[1]
    assert columns.index(positions["service"][1]) == 1


def test_a_person_that_receives_relations_is_not_pinned_to_the_first_rank():
    diagram = parse_diagram(
        "type: c4-container\n"
        "elements:\n"
        "  - {id: api, kind: container, label: API}\n"
        "  - {id: clerk, kind: person, label: Clerk}\n"
        "relations:\n  - {from: api, to: clerk, label: Notifies}\n"
    )
    positions = auto_positions(diagram)
    assert positions["clerk"][0] > positions["api"][0]


def test_container_auto_reads_as_the_review_asks():
    diagram = parse_diagram(source_of("container-auto.md"))
    positions = positions_of(diagram)
    crossings, hits, _ = metrics(diagram, positions)
    assert crossings <= 1
    assert hits == 0, "no relation runs through a box"
    columns = len({column for _, column in positions.values()})
    assert columns <= 4, "the container fixture fits the four readable columns"

    # The three containers are contiguous in one rank, inside their frame.
    members = [positions[element_id] for element_id in ("adapter", "workflow", "gateway")]
    ranks = {cell[0] for cell in members}
    assert len(ranks) == 1, "the three containers share one row"
    slots = sorted(cell[1] for cell in members)
    assert slots == list(range(slots[0], slots[0] + len(slots)))

    # Internal topics sits one grid step from at least two of its writers, so the
    # relations into it stay short instead of crossing the whole figure.
    row, column = positions["internal"]
    near = 0
    for writer in ("adapter", "workflow", "gateway"):
        writer_row, writer_column = positions[writer]
        if max(abs(writer_row - row), abs(writer_column - column)) == 1:
            near += 1
    assert near >= 2

    # No relation strikes the "Order platform" label block.
    scene = build_scene(diagram, caption=False)
    frame = next(frame for frame in scene.frames if frame.id == "platform")
    label = frame_label_rect(frame)
    assert label is not None
    for line in scene.lines:
        assert not _segment_intersects_rect(
            line.x1, line.y1, line.x2, line.y2, label
        ), f"relation {line.source} -> {line.target} crosses the boundary label"


# 4. Deployment packing


def test_deployment_blocks_fill_two_rows_without_the_empty_band():
    diagram = parse_diagram(source_of("deployment.md"))
    placed = place_diagram(diagram)
    scene = build_deployment_scene(placed, caption=False)
    frames = {frame.id: frame for frame in scene.frames}
    # Target cloud and Current cloud share the first row; the right half is used.
    assert frames["target"].y == frames["source"].y
    assert frames["target"].x + frames["target"].w <= frames["source"].x
    # The next row starts just below the first one: the regular gap plus the
    # header and room for the relation labels, not a band hundreds of points deep.
    band = frames["streaming"].y - (frames["source"].y + frames["source"].h)
    assert 0 <= band <= 70
    assert scene.height < 520


def test_a_deployment_row_starts_a_new_line_only_when_the_width_is_full():
    blocks = [_Block({f"e{index}": (0, 0)}, 1, 1) for index in range(4)]
    available = _available_columns(DEPLOYMENT_ROW_WIDTH)
    assert available >= 3
    offsets = _fill_rows(blocks, [0, 1, 2, 3], available)
    assert offsets[0][0] == offsets[1][0] == offsets[2][0] == 0
    assert offsets[3][0] == 1, "the fourth block starts the second row"
    assert offsets[3][1] == 0


def test_deployment_positions_are_deterministic():
    diagram = parse_diagram(source_of("deployment.md"))
    assert deployment_positions(diagram) == deployment_positions(diagram)
