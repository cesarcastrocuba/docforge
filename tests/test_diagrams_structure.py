"""Tests for the UML class diagram and the crow's foot entity-relationship diagram."""

from __future__ import annotations

import pytest

from docforge.diagrams.layout import build_scene
from docforge.diagrams.model import DiagramError, diagram_to_yaml, parse_diagram
from docforge.diagrams.svg import scene_to_svg
from docforge.diagrams.validate import check_diagram

CLASSES = """type: class-diagram
title: Ordering
classes:
  - {id: order, name: Order, stereotype: aggregate root, attributes: ["- id: OrderId"], operations: ["+ place(): void"]}
  - {id: line, name: OrderLine, attributes: ["- quantity: int"]}
  - {id: repo, name: OrderRepository, stereotype: interface, operations: ["+ save(order: Order): void"]}
  - {id: sql, name: SqlOrderRepository}
  - {id: base, name: Entity}
relations:
  - {from: order, to: line, kind: composition, from_multiplicity: "1", to_multiplicity: "1..*", label: lines}
  - {from: sql, to: repo, kind: realization}
  - {from: repo, to: order, kind: dependency}
  - {from: order, to: base, kind: generalization}
"""

ENTITIES = """type: er-diagram
title: Ordering schema
entities:
  - {id: customer, name: customer, attributes: ["PK customer_id", "email"]}
  - {id: order, name: order, attributes: ["PK order_id", "FK customer_id"]}
relations:
  - {from: customer, to: order, from_cardinality: "1", to_cardinality: "0..*", label: places}
"""


def _errors(diagram):
    return [problem for problem in check_diagram(diagram) if problem.severity == "error"]


def test_class_diagram_draws_compartments_and_uml_markers():
    diagram = parse_diagram(CLASSES)
    assert diagram.type == "class-diagram"
    assert _errors(diagram) == []
    scene = build_scene(diagram)
    assert {box.id for box in scene.boxes} >= {"order", "line", "repo", "sql", "base"}
    svg = scene_to_svg(scene)
    for text in ("«aggregate root»", "- id: OrderId", "+ place(): void", "1..*", "lines"):
        assert text in svg
    # Realization and dependency are dashed; composition and generalization are solid.
    dashed = {(line.source, line.target) for line in scene.lines if line.dashed}
    assert ("sql", "repo") in dashed and ("repo", "order") in dashed
    assert ("order", "line") not in dashed and ("order", "base") not in dashed
    text = diagram_to_yaml(diagram)
    assert "type: class-diagram" in text and "kind: composition" in text
    assert parse_diagram(text).relations == diagram.relations


def test_class_relation_aliases_and_rules():
    diagram = parse_diagram(
        "type: class-diagram\nclasses:\n  - {id: a, name: A}\n  - {id: b, name: B}\n"
        "relations:\n  - {from: a, to: b, kind: inheritance}\n  - {from: b, to: a, kind: generalization}\n"
        "  - {from: a, to: z, kind: association}\n  - {from: a, to: b, kind: realization, to_multiplicity: '1'}\n"
    )
    assert diagram.relations[0].kind == "generalization"
    problems = check_diagram(diagram)
    rules = {problem.rule for problem in problems}
    assert {"diagram_class_rule", "diagram_unknown_element"} <= rules
    assert any("cycle" in problem.message for problem in problems)
    assert any("multiplicity" in problem.message and problem.severity == "warning" for problem in problems)
    with pytest.raises(DiagramError):
        parse_diagram("type: class-diagram\nclasses:\n  - {id: a, name: A}\nrelations:\n  - {from: a, to: a, kind: friendship}\n")


def test_er_diagram_marks_keys_and_crows_feet():
    diagram = parse_diagram(ENTITIES)
    assert diagram.type == "er-diagram"
    assert _errors(diagram) == []
    assert (diagram.relations[0].from_cardinality, diagram.relations[0].to_cardinality) == ("one", "zero-or-many")
    scene = build_scene(diagram)
    svg = scene_to_svg(scene)
    for text in ("PK", "FK", "customer_id", "places"):
        assert text in svg
    # The optional end draws a circle; the many end draws the crow's foot lines.
    assert any(item.kind == "ellipse" for box in scene.boxes for item in box.decorations)
    text = diagram_to_yaml(diagram)
    assert "from_cardinality: one" in text and "to_cardinality: zero-or-many" in text


def test_er_rules():
    diagram = parse_diagram("type: er-diagram\nentities:\n  - {id: a, name: a, attributes: [name]}\n")
    assert any(problem.rule == "diagram_er_rule" and problem.severity == "warning" for problem in check_diagram(diagram))
    with pytest.raises(DiagramError):
        parse_diagram("type: er-diagram\nentities:\n  - {id: a, name: a, operations: [x]}\n")
    with pytest.raises(DiagramError):
        parse_diagram(
            "type: er-diagram\nentities:\n  - {id: a, name: a}\n  - {id: b, name: b}\n"
            "relations:\n  - {from: a, to: b, to_cardinality: several}\n"
        )


def test_pinned_grid_round_trips_and_checks_overlap():
    from docforge.diagrams.extended5 import place_extended

    placed = place_extended(parse_diagram(CLASSES))
    assert all(box.at is not None for box in placed.classes)
    again = parse_diagram(diagram_to_yaml(placed))
    assert [box.at for box in again.classes] == [box.at for box in placed.classes]
    clash = parse_diagram(
        "type: er-diagram\nentities:\n  - {id: a, name: a, attributes: [PK id], at: [0, 0]}\n"
        "  - {id: b, name: b, attributes: [PK id], at: [0, 0]}\n"
    )
    assert "diagram_overlap" in {problem.rule for problem in check_diagram(clash)}
