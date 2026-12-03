"""Diagrams phase 13c review: compact frames and the flow fallback."""

from __future__ import annotations

from docforge.diagrams import auto_positions, build_scene, check_diagram_source, parse_diagram
from docforge.diagrams.autolayout import placement_score

SMALL_BOUNDARIES = """
type: c4-container
title: t
layout: grid
relation_labels: hidden
elements:
  - {id: a, kind: container, label: A, at: [0,0], size: small}
  - {id: c, kind: container, label: C, at: [1,0], size: small}
boundaries:
  - {id: f1, label: A rather long boundary label that wraps over lines, contains: [a]}
  - {id: f2, label: Second boundary, contains: [c]}
relations:
  - {from: a, to: c, label: x}
"""


# 4. Stacked compact frames keep a real gap under a long label.


def test_stacked_small_boundaries_keep_an_eight_point_gap():
    diagram = parse_diagram(SMALL_BOUNDARIES)
    scene = build_scene(diagram, caption=False)
    frames = {frame.id: frame for frame in scene.frames}

    upper_bottom = frames["f1"].y + frames["f1"].h
    lower_top = frames["f2"].y
    assert lower_top - upper_bottom >= 8.0 - 1e-6
    assert [
        problem
        for problem in check_diagram_source(SMALL_BOUNDARIES)
        if problem.rule == "diagram_frame_overlap"
    ] == []


# 5. Flow never loses to the layered placement on a clean simple graph.


def _scores(source: str):
    diagram = parse_diagram(source)
    flow = auto_positions(diagram)
    layered_diagram = diagram.model_copy(update={"arrange": "layers"})
    layered = auto_positions(layered_diagram)
    by_column = diagram.direction == "LR"
    return (
        placement_score(diagram, flow, by_column=by_column),
        placement_score(layered_diagram, layered, by_column=by_column),
        flow,
        layered,
    )


def test_flow_skip_edge_is_not_worse_than_layers():
    source = """
type: c4-container
title: t
direction: LR
arrange: flow
elements:
  - {id: u, kind: person, label: U}
  - {id: b, kind: container, label: B}
  - {id: c, kind: container, label: C}
relations:
  - {from: u, to: b, label: x}
  - {from: b, to: c, label: x}
  - {from: u, to: c, label: x}
"""
    flow_cost, layered_cost, flow, _ = _scores(source)

    assert flow_cost <= layered_cost
    assert flow["b"][0] > flow["u"][0]


def test_flow_cycle_is_not_worse_than_layers_in_both_directions():
    for direction in ("LR", "TB"):
        source = f"""
type: c4-container
title: t
direction: {direction}
arrange: flow
elements:
  - {{id: a, kind: container, label: A}}
  - {{id: b, kind: container, label: B}}
  - {{id: c, kind: container, label: C}}
relations:
  - {{from: a, to: b, label: x}}
  - {{from: b, to: c, label: x}}
  - {{from: c, to: a, label: x}}
"""
        flow_cost, layered_cost, _, _ = _scores(source)
        assert flow_cost <= layered_cost, direction


def test_flow_boundary_falls_back_when_its_frame_would_cover_a_foreign_box():
    source = """
type: c4-container
title: t
direction: LR
arrange: flow
elements:
  - {id: u, kind: person, label: U}
  - {id: b, kind: container, label: B}
  - {id: c, kind: container, label: C}
  - {id: e, kind: container, label: E}
  - {id: s, kind: container, label: S}
boundaries:
  - {id: f, label: F, contains: [b, s, e]}
relations:
  - {from: u, to: b, label: x}
  - {from: b, to: c, label: x}
  - {from: c, to: e, label: x}
  - {from: b, to: s, label: x}
"""
    flow_cost, layered_cost, flow, layered = _scores(source)

    assert flow_cost <= layered_cost
    # The frame holds b, s and e and must not reach over c.
    assert flow == layered
