"""A relation label never hides an arrowhead (phase 21 review)."""

from __future__ import annotations

from dataclasses import replace

from pathlib import Path

from docforge.diagrams.layout import (
    arrow_label_overlaps,
    build_scene,
    covers_own_head,
    line_label_rect,
)
from docforge.diagrams.model import parse_diagram
from docforge.diagrams.validate import scene_label_problems

CONTAINER = (Path(__file__).parent / "fixtures" / "diagrams" / "container.yaml").read_text(
    encoding="utf-8"
)

SOURCE = (
    "type: c4-container\n"
    "elements:\n"
    "  - {id: gateway, kind: container, label: Gateway, technology: Ingress, description: Routes, at: [0, 0]}\n"
    "  - {id: api, kind: container, label: Case API, technology: Service, description: Cases, at: [0, 1]}\n"
    "  - {id: registry, kind: database, label: Registry, technology: Config, description: Tenants, at: [1, 0]}\n"
    "relations:\n"
    "  - {from: gateway, to: api, label: Requests with tenant, technology: HTTPS}\n"
    "  - {from: gateway, to: registry, label: Resolves tenant, technology: Cached read}\n"
)


def test_no_drawn_label_covers_its_own_arrowhead():
    scene = build_scene(parse_diagram(SOURCE))
    for line in scene.lines:
        rect = line_label_rect(line)
        if rect is not None:
            assert not covers_own_head(rect, line), line.target
    assert arrow_label_overlaps(scene.lines) == []


def test_a_tight_c4_gap_widens_so_the_label_clears_its_head():
    # The container example: a frame border and a label share a 70 pt run.
    scene = build_scene(parse_diagram(CONTAINER))
    line = next(line for line in scene.lines if line.target == "merchant")
    assert line.marker == 0
    assert not covers_own_head(line_label_rect(line), line)


def test_a_label_moved_onto_an_arrowhead_is_reported():
    scene = build_scene(parse_diagram(SOURCE))
    index, line = next(
        (i, line) for i, line in enumerate(scene.lines) if line.target == "registry"
    )
    tip = (line.x2, line.y2)
    moved = replace(line, marker=None, label_x=tip[0], label_y=tip[1], label_dx=0.0, label_dy=0.0)
    scene.lines[index] = moved
    messages = [problem.message for problem in scene_label_problems(scene)]
    assert any("covers the arrowhead of relation 'gateway' -> 'registry'" in m for m in messages)
