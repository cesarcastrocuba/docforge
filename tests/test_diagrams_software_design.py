"""Tests for the class, entity-relationship, state machine and module dependency diagrams."""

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


STATES = """type: state-machine
title: Order lifecycle
states:
  - {id: start, kind: initial}
  - {id: pending, label: PAYMENT_PENDING, entry: request authorisation, do: poll provider}
  - {id: check, kind: choice}
  - {id: paid, label: Paid}
  - {id: cancelled, label: Cancelled}
  - {id: done, kind: final}
transitions:
  - {from: start, to: pending}
  - {from: pending, to: check, trigger: provider reply}
  - {from: check, to: paid, guard: authorised}
  - {from: check, to: cancelled, guard: "[else]"}
  - {from: pending, to: pending, trigger: timeout, guard: retries < 3, effect: retry}
  - {from: paid, to: done}
  - {from: cancelled, to: done}
"""


def test_state_machine_draws_uml_shapes_and_transition_labels():
    diagram = parse_diagram(STATES)
    assert diagram.type == "state-machine"
    assert diagram.transitions[3].guard == "else"
    assert [problem for problem in check_diagram(diagram)] == []
    scene = build_scene(diagram)
    shapes = {box.id: box.shape for box in scene.boxes}
    assert shapes["start"] == "circle" and shapes["done"] == "circle" and shapes["check"] == "diamond"
    assert shapes["pending"] == "round"
    assert all(line.arrow == "open" for line in scene.lines)
    loop = next(line for line in scene.lines if line.source == line.target == "pending")
    assert loop.points
    svg = scene_to_svg(scene)
    for text in ("entry / request authorisation", "do / poll provider", "[authorised]", "timeout [retries &lt; 3] / retry"):
        assert text in svg
    text = diagram_to_yaml(diagram)
    assert "type: state-machine" in text and "kind: initial" in text
    assert parse_diagram(text).transitions == diagram.transitions


def test_state_machine_rules():
    with pytest.raises(DiagramError):
        parse_diagram("type: state-machine\nstates:\n  - {id: a, kind: initial, entry: x}\n")
    with pytest.raises(DiagramError):
        parse_diagram("type: state-machine\nstates:\n  - {id: a}\n")
    diagram = parse_diagram(
        "type: state-machine\nstates:\n  - {id: i, kind: initial}\n  - {id: j, kind: start}\n"
        "  - {id: a, label: A}\n  - {id: b, label: B}\n  - {id: c, kind: choice}\n  - {id: f, kind: final}\n"
        "  - {id: lost, label: Lost}\n"
        "transitions:\n  - {from: i, to: a, trigger: go}\n  - {from: f, to: a}\n"
        "  - {from: a, to: b, trigger: e}\n  - {from: a, to: c, trigger: e}\n  - {from: c, to: f}\n"
    )
    messages = [problem.message for problem in check_diagram(diagram)]
    joined = "\n".join(messages)
    for fragment in (
        "2 initial pseudostates",
        "may only have an effect",
        "final state 'f' has an outgoing transition",
        "choice 'c' needs at least two",
        "non-deterministic",
    ):
        assert fragment in joined


def test_state_machine_reachability_and_dead_ends():
    diagram = parse_diagram(
        "type: state-machine\nstates:\n  - {id: i, kind: initial}\n  - {id: a, label: A}\n  - {id: lost, label: Lost}\n"
        "transitions:\n  - {from: i, to: a}\n"
    )
    warnings = [problem.message for problem in check_diagram(diagram) if problem.severity == "warning"]
    assert any("'lost' cannot be reached" in message for message in warnings)
    assert any("'a' has no outgoing transition" in message for message in warnings)


DEPENDENCIES = """type: module-dependencies
title: Order service modules
layers: [API, Domain, Infrastructure]
modules:
  - {id: api, label: HTTP API, layer: API}
  - {id: ordering, label: Ordering, layer: Domain}
  - {id: payment, label: Payment, layer: Domain}
  - {id: store, label: Persistence, layer: Infrastructure}
dependencies:
  - {from: api, to: ordering, weight: 6}
  - {from: ordering, to: payment, weight: 5}
  - {from: payment, to: ordering, weight: 2}
  - {from: ordering, to: store, weight: 7}
  - {from: store, to: payment}
"""


def test_dependency_graph_marks_cycles_and_layer_violations():
    from docforge.diagrams.dependencies import ALERT, cycles

    diagram = parse_diagram(DEPENDENCIES)
    assert cycles(diagram) == [["ordering", "payment", "store"]]
    problems = check_diagram(diagram)
    assert all(problem.severity == "warning" for problem in problems)
    joined = "\n".join(problem.message for problem in problems)
    assert "dependency cycle between 'ordering', 'payment', 'store'" in joined
    assert "'store' (Infrastructure) depends on 'payment' (Domain), a higher layer" in joined
    scene = build_scene(diagram)
    red = {(line.source, line.target) for line in scene.lines if line.stroke == ALERT}
    assert ("ordering", "payment") in red and ("api", "ordering") not in red
    assert "[Domain]" in scene_to_svg(scene)
    text = diagram_to_yaml(diagram)
    assert "type: module-dependencies" in text and "weight: 7" in text


def test_dependency_structure_matrix_reads_row_depends_on_column():
    diagram = parse_diagram(DEPENDENCIES.replace("title:", "view: dsm\ndsm_heading: La fila depende de la columna\ntitle:"))
    scene = build_scene(diagram)
    assert len(scene.boxes) == 1 and not scene.lines
    texts = [item.text for item in scene.boxes[0].decorations if item.kind == "text"]
    assert texts[0] == "La fila depende de la columna"
    assert "1  HTTP API" in texts and "6" in texts and "×" in texts
    assert "dsm_heading: La fila depende de la columna" in diagram_to_yaml(diagram)


def test_dependency_rules():
    diagram = parse_diagram(
        "type: module-dependencies\nmodules:\n  - {id: a, label: A, layer: Core}\n"
        "dependencies:\n  - {from: a, to: a}\n  - {from: a, to: z}\n"
    )
    rules = {(problem.rule, problem.severity) for problem in check_diagram(diagram)}
    assert ("diagram_dependency_rule", "error") in rules
    assert ("diagram_unknown_element", "error") in rules
    assert ("diagram_dependency_rule", "warning") in rules


def test_mermaid_exports_use_the_native_diagram_kinds():
    from docforge.diagrams.mermaid_export import diagram_to_mermaid

    classes = diagram_to_mermaid(parse_diagram(CLASSES))
    assert "classDiagram" in classes and 'order "1" *-- "1..*" line : lines' in classes
    assert "<<interface>> repo" in classes and "order : -id: OrderId" in classes and "sql ..|> repo" in classes
    entities = diagram_to_mermaid(parse_diagram(ENTITIES))
    assert "erDiagram" in entities and 'customer ||--o{ order : "places"' in entities
    states = diagram_to_mermaid(parse_diagram(STATES))
    assert "stateDiagram-v2" in states and "[*] --> pending" in states and "done" not in states
    assert "state check <<choice>>" in states and "pending --> pending : timeout [retries < 3] / retry" in states
