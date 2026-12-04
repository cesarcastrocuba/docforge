"""Phase 12c (12c-2) tests: the ``units`` diagram type (R11)."""

from __future__ import annotations

import docx
import pytest

from docforge.design import default_tokens

from docforge.diagrams import build_scene, parse_diagram
from docforge.diagrams.docx import add_scene_paragraph
from docforge.diagrams.model import DiagramError
from docforge.diagrams.svg import scene_to_svg
from docforge.diagrams.units import (
    MAX_UNITS_PER_CELL,
    build_units_scene,
    square_columns,
)
from docforge.diagrams.validate import check_diagram, check_diagram_source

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
    assert scene.legend.items[0].label == "= one pod (illustrative)"
    # The key square is an outlined unit, not a filled series colour.
    key = scene.legend.items[0].swatch
    assert key is not None
    assert key.fill.lower() == default_tokens().color_value("canvas").lower()  # the paper colour
    assert key.stroke.lower() != key.fill.lower()


def test_units_scene_draws_one_square_per_unit():
    diagram = parse_diagram(UNIT_SOURCE)
    scene = build_units_scene(diagram, caption=False)
    squares = [box for box in scene.boxes if box.id.startswith("unit-")]
    assert len(squares) == sum(
        sum(series.counts) for series in diagram.series
    )
    assert len({(box.w, box.h) for box in squares}) == 1  # every square the same
    assert all(box.w >= 6.0 for box in squares)
    step_labels = [label for label in scene.labels if label.id.startswith("step-")]
    assert [line.text for label in step_labels for line in label.text][:2] == [
        "0 start",
        "1 canary",
    ]


def test_units_cells_wrap_to_at_most_two_rows():
    assert square_columns(4) == 4
    assert square_columns(6) == 6
    assert square_columns(7) == 4
    assert square_columns(MAX_UNITS_PER_CELL) == 6


def test_units_rejects_more_steps_or_series_than_it_draws():
    nine_steps = UNIT_SOURCE.replace(
        'steps: ["0 start", "1 canary", "2 half", "3 most", "4 done"]',
        'steps: ["a", "b", "c", "d", "e", "f", "g", "h", "i"]',
    )
    with pytest.raises(DiagramError) as caught:
        parse_diagram(nine_steps)
    assert "at most 8 steps" in str(caught.value)

    five_series = UNIT_SOURCE + """
  - {label: "On-prem", counts: [0, 0, 0, 0, 0]}
  - {label: "Edge", counts: [0, 0, 0, 0, 0]}
  - {label: "Tape", counts: [0, 0, 0, 0, 0]}
"""
    with pytest.raises(DiagramError) as caught:
        parse_diagram(five_series)
    assert "at most 4 series" in str(caught.value)


def test_units_counts_must_be_one_per_step():
    source = UNIT_SOURCE.replace("counts: [4, 3, 2, 1, 0]", "counts: [4, 3, 2]")
    problems = check_diagram_source(source)
    assert [problem.rule for problem in problems] == ["diagram_units_counts"]
    assert "one count per step" in problems[0].message


def test_units_rejects_negative_and_oversized_counts():
    negative = UNIT_SOURCE.replace("counts: [4, 3, 2, 1, 0]", "counts: [4, 3, -1, 1, 0]")
    problems = check_diagram_source(negative)
    assert problems[0].rule == "diagram_units_count"
    assert "cannot be negative" in problems[0].message

    oversized = UNIT_SOURCE.replace(
        "counts: [4, 3, 2, 1, 0]", "counts: [13, 3, 2, 1, 0]"
    )
    problems = check_diagram_source(oversized)
    assert problems[0].rule == "diagram_units_count"
    assert "at most 12" in problems[0].message


def test_units_tone_must_name_a_known_role():
    source = UNIT_SOURCE.replace('{label: "Azure", counts', '{label: "Azure", tone: teal, counts')
    problems = check_diagram_source(source)
    assert [problem.rule for problem in problems] == ["diagram_units_tone"]
    assert "series1" in problems[0].message

    known = UNIT_SOURCE.replace('{label: "Azure", counts', '{label: "Azure", tone: positive, counts')
    assert check_diagram_source(known) == []


def test_units_renders_in_svg_and_docx():
    diagram = parse_diagram(UNIT_SOURCE)
    svg = scene_to_svg(build_scene(diagram, caption=False))
    assert svg.count("<rect") > 20
    assert "= one pod" in svg

    document = docx.Document()
    paragraph = document.add_paragraph()
    add_scene_paragraph(document, paragraph, build_scene(diagram), max_width_pt=460.0)
    assert "<w:drawing" in paragraph._p.xml
    assert "unit-1-1-1" in paragraph._p.xml
