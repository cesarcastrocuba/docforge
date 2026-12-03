"""Diagrams phase 13c review: default geometry and text stay as they were."""

from __future__ import annotations

from types import SimpleNamespace

from docforge.diagrams import (
    build_scene,
    check_diagram_source,
    diagram_visible_text,
    parse_diagram,
)
from docforge.diagrams.layout import (
    TEXT_PAD,
    SceneBox,
    SceneIcon,
    SceneText,
    can_cap_height,
    can_radius,
    element_cells,
)
from docforge.diagrams.pptx import _shift_text_below_icon


# 1. A compact cap only applies to ``size: small``.


def test_cylinder_cap_keeps_history_outside_a_small_box():
    assert can_radius(60.0) == 12.0
    assert can_radius(100.0) == 12.0
    assert can_radius(14.0) == 3.5
    assert can_radius(56.0, compact=True) == 4.0
    assert can_cap_height(60.0) == 24.0


# 2. A k8s icon's slightly lower top does not move a plain box's text.


def test_pptx_icon_margin_keeps_the_historical_offset_for_a_plain_box():
    box = SceneBox(
        id="a",
        kind="container",
        x=0.0,
        y=0.0,
        w=100.0,
        h=80.0,
        fill="#ffffff",
        stroke="#000000",
        text=(SceneText("Plain", 11.0, bold=True),),
        icon=SceneIcon(38.0, 0.6, 24.0, 24.0, None, box_width=24.0, box_height=24.0),
    )
    shape = SimpleNamespace(text_frame=SimpleNamespace(margin_top=None))

    _shift_text_below_icon(shape, box, 1.0)

    assert shape.text_frame.margin_top.pt == TEXT_PAD + 24.6


# 6. A span next to an unplaced element reports the mixed layout, not a crash.


def test_span_next_to_an_unplaced_element_reports_mixed_layout():
    source = """
type: c4-container
title: t
elements:
  - {id: a, kind: container, label: A, at: [0,0], span: [1,2]}
  - {id: b, kind: container, label: B}
"""
    problems = check_diagram_source(source)

    assert [problem.rule for problem in problems] == ["diagram_layout_mixed"]


# Also: only used line kinds reach the visible text, and sized sums are clean.


def test_visible_text_ignores_an_unused_line_kind():
    source = """
type: c4-container
title: t
lines:
  egress: {label: Internet egress, tone: warning}
  unused: {label: Never drawn, tone: muted}
elements:
  - {id: a, kind: container, label: A}
  - {id: b, kind: container, label: B}
relations:
  - {from: a, to: b, label: x, line: egress}
"""
    texts = diagram_visible_text(source)

    assert "Internet egress" in texts
    assert "Never drawn" not in texts


def test_element_cells_rounds_a_spanned_track_sum():
    source = """
type: c4-container
title: t
layout: grid
elements:
  - {id: a, kind: container, label: A, at: [0,0], span: [1,9]}
  - {id: b, kind: container, label: B, at: [1,9], size: small}
"""
    diagram = parse_diagram(source)
    cells = element_cells(diagram)
    scene = build_scene(diagram, caption=False)

    assert cells["a"][2] == round(cells["a"][2], 6)
    assert scene.width == round(scene.width, 6)
