"""Phase 12c (12c-2) tests: the ``units`` diagram type (R11)."""

from __future__ import annotations

from diagramforge import build_scene, parse_diagram
from diagramforge.validate import check_diagram

from docforge.design import default_tokens

# ---------------------------------------------------------------------------
# R11: the unit chart diagram
# ---------------------------------------------------------------------------
UNIT_SOURCE = """
type: units
id: pod-shift
title: "Pods per cloud at each cutover step"
unit: "one pod"
note: "illustrative"
steps: ["0 start", "1 canary", "2 half", "3 most", "4 done"]
series:
  - {label: "Azure", counts: [4, 3, 2, 1, 0]}
  - {label: "GCP", counts: [0, 1, 2, 3, 4]}
"""


def test_units_is_registered_as_a_diagram_type():
    diagram = parse_diagram(UNIT_SOURCE)
    assert diagram.type == "units"
    assert diagram.unit == "one pod"
    assert check_diagram(diagram) == []
    scene = build_scene(diagram)
    assert scene.caption.endswith("Pods per cloud at each cutover step")
    assert scene.boxes  # 20 squares, a rule and a key swatch
    assert scene.legend is not None
    assert scene.legend.items[-1].label == "= one pod (illustrative)"  # after one swatch per series
    # The key square is an outlined unit, not a filled series colour.
    key = scene.legend.items[-1].swatch
    assert key is not None
    assert key.fill.lower() == default_tokens().color_value("canvas").lower()  # the paper colour
    assert key.stroke.lower() != key.fill.lower()
