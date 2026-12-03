"""A straight line moved off a shared attachment slides whole (phase 19c).

Two lines that leave one spot on a box side are spread apart. A straight line
used to move only its start, turn diagonal, and come back as an elbow whose
first run lay on the border it left: the hug the check rejects.
"""

from __future__ import annotations

import pytest

from docforge.diagrams.layout import build_scene, line_points
from docforge.diagrams.model import parse_diagram
from docforge.diagrams.validate import check_diagram_source

ELEMENTS = {
    "export": ('database', '"Nightly export"', '"Flat file"', '"Reference data"', ""),
    "flows": ('container', '"Partner flows"', '"iPaaS mappings"', '"Mapping"', ""),
    "partner-a": ('system', '"Partner A"', None, '"Ships orders"', ", external: true"),
    "dlq": ('database', '"Dead letters"', '"Queue"', '"Malformed documents"', ""),
    "partner-b": ('system', '"Partner B"', None, '"Ships orders"', ", external: true"),
    "secrets": ('database', '"Credentials"', '"Secret store"', '"One identity"', ""),
}
RELATIONS = """relations:
  - {from: export, to: flows, label: "Reference data", technology: "SFTP"}
  - {from: flows, to: partner-a, label: "Updates", technology: "AS2"}
  - {from: flows, to: partner-b, label: "Updates", technology: "HTTPS"}
  - {from: flows, to: dlq, label: "Malformed"}
"""


def _source(positions, extra=""):
    lines = ["type: c4-container", 'title: "Invented partner flow"', "relation_labels: technology", "elements:"]
    for element_id, at in positions.items():
        kind, label, technology, description, external = ELEMENTS[element_id]
        tech = f", technology: {technology}" if technology else ""
        lines.append(
            f"  - {{id: {element_id}, kind: {kind}{external}, label: {label}{tech}, "
            f"description: {description}, at: {at}}}"
        )
    return "\n".join(lines) + "\n" + RELATIONS + extra


TWO_ROWS = {
    "export": "[0, 0]",
    "flows": "[0, 1]",
    "partner-a": "[0, 2]",
    "dlq": "[1, 1]",
    "partner-b": "[1, 2]",
}
INTO_A_CYLINDER = {
    "export": "[0, 0]",
    "flows": "[0, 1]",
    "partner-a": "[0, 2]",
    "secrets": "[1, 0]",
    "dlq": "[1, 1]",
    "partner-b": "[1, 2]",
}


@pytest.mark.parametrize(
    "source",
    [
        _source(TWO_ROWS),
        _source(
            INTO_A_CYLINDER,
            '  - {from: flows, to: secrets, label: "Reads", technology: "HTTPS"}\n',
        ),
    ],
    ids=["shared-side", "into-a-cylinder"],
)
def test_a_straight_line_off_a_shared_spot_stays_straight(source):
    rules = [problem.rule for problem in check_diagram_source(source)]
    assert "diagram_line_hugs_element" not in rules
    scene = build_scene(parse_diagram(source))
    by_pair = {(line.source, line.target): line for line in scene.lines}
    for pair in (("flows", "partner-a"), ("export", "flows")):
        points = line_points(by_pair[pair])
        assert len(points) == 2, (pair, points)
        assert points[0][1] == pytest.approx(points[1][1]), (pair, points)
