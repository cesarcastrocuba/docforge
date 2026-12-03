"""A transition view's own lines and retired items read for what they are."""

from __future__ import annotations

from docforge.diagrams.infra import register_model_source
from docforge.diagrams.layout import build_scene
from docforge.diagrams.legend import build_legend
from docforge.diagrams.model import parse_diagram
from docforge.diagrams.validate import check_diagram

MODEL = """
type: infra-model
id: move
zones:
  - {id: old, label: Old cloud, kind: cloud, state: retired, contains: [old-api, old-db]}
  - {id: new, label: New cloud, kind: cloud, state: new, contains: [new-api, new-db]}
elements:
  - {id: old-api, kind: workload, label: Loans API, technology: VMs, description: Loan rules, state: retired, moves_to: new-api}
  - {id: old-db, kind: store, label: Loans database, technology: PostgreSQL, description: Loans, state: retired, moves_to: new-db}
  - {id: new-api, kind: workload, label: Loans API, technology: Containers, description: Loan rules, state: new}
  - {id: new-db, kind: store, label: Loans database, technology: Managed PostgreSQL, description: Loans, state: new}
relations:
  - {from: old-api, to: old-db, label: Reads and writes loans, technology: SQL}
"""

VIEW = """
type: deployment
id: fig-move
title: Moving the loans system
alt: The loans API and database move from the old cloud to the new one.
model: move
view: {transition: true}
"""


def _transition():
    register_model_source(MODEL)
    return parse_diagram(VIEW)


def test_the_moves_to_lines_need_no_technology():
    problems = [p for p in check_diagram(_transition()) if p.rule == "diagram_missing_technology"]
    assert problems == []


def test_the_key_names_retired_items_as_retired_not_external():
    diagram = _transition()
    legend = build_legend(build_scene(diagram), diagram)
    labels = [item.label for item in legend.items]
    assert "Retired container" in labels and "Retired database" in labels
    assert not any(label.startswith("External") for label in labels)
