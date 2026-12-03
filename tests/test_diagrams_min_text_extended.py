"""min_text on the data-flow diagram and the capability map (phase 21 review)."""

from __future__ import annotations

from docforge.diagrams.layout import build_scene, scene_slide_font_size
from docforge.diagrams.model import parse_diagram
from docforge.diagrams.validate import check_diagram

REGION = (400.0, 300.0)


def _map(extra: str = "") -> str:
    rows = "\n".join(
        f"  - {{id: c{i}, name: Capability {i}, level: 1}}\n"
        f"  - {{id: c{i}a, name: Sub {i}, level: 2, parent: c{i}}}\n"
        f"  - {{id: c{i}a1, name: Leaf one {i}, level: 3, parent: c{i}a}}"
        for i in range(6)
    )
    return f"type: capability-map\n{extra}capabilities:\n{rows}\n"


def _rules(diagram, region=REGION):
    return {problem.rule: problem for problem in check_diagram(diagram, region=region)}


def test_min_text_wraps_a_wide_capability_map_and_says_so():
    plain = parse_diagram(_map())
    asked = parse_diagram(_map("min_text: 9\n"))
    before = scene_slide_font_size(build_scene(plain, region=REGION), REGION)
    after = scene_slide_font_size(build_scene(asked, region=REGION), REGION)
    assert after > 2 * before
    rules = _rules(asked)
    assert "wrap: " in rules["diagram_auto_adjusted"].message
    assert "capability names" in rules["diagram_text_below_minimum"].message


def test_an_explicit_wrap_puts_the_columns_in_rows():
    scene = build_scene(parse_diagram(_map("wrap: 3\n")))
    tops = sorted({frame.y for frame in scene.frames if frame.id in {f"c{i}" for i in range(6)}})
    assert len(tops) == 2
    assert "diagram_auto_adjusted" not in _rules(parse_diagram(_map("wrap: 3\nmin_text: 4\n")))


def test_min_text_on_a_data_flow_reports_an_unreachable_target_without_crashing():
    flow = parse_diagram(
        "type: dataflow\nmin_text: 9\nelements:\n"
        "  - {id: u, kind: external, label: User, at: [0, 0]}\n"
        "  - {id: p, kind: process, label: Handle, at: [0, 1]}\n"
        "relations:\n  - {from: u, to: p, label: Order}\n"
    )
    assert "diagram_text_below_minimum" in _rules(flow, (120.0, 60.0))
    assert "diagram_text_below_minimum" not in _rules(flow, None)
    assert build_scene(flow).width > 0
