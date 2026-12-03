"""Phase 10 polish: straight routes into aligned cylinders, markers off arrow tips."""

from __future__ import annotations

from pathlib import Path

from docforge.diagrams.layout import MARKER_RADIUS, build_scene
from docforge.diagrams.model import find_diagram_blocks, parse_diagram
from docforge.diagrams.routing import line_defects

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "architecture" / "cloud-style" / "draft.md"


def _scenes():
    blocks = find_diagram_blocks(EXAMPLE.read_text(encoding="utf-8"))
    return [build_scene(parse_diagram(block.source)) for block in blocks]


def _line(scene, source, target):
    return next(line for line in scene.lines if (line.source, line.target) == (source, target))


def test_a_database_straight_below_its_writer_gets_one_vertical_line():
    outline, _ = _scenes()
    line = _line(outline, "gateway", "db")
    assert line.points == ()
    assert abs(line.x1 - line.x2) < 0.01
    db = next(box for box in outline.boxes if box.id == "db")
    gateway = next(box for box in outline.boxes if box.id == "gateway")
    assert db.x < line.x1 < db.x + db.w
    assert gateway.x < line.x1 < gateway.x + gateway.w
    # The arrow ends on the drawn cap, not on the bounding box above it.
    assert db.y <= line.y2 <= db.y + 12.0
    assert line_defects(line, outline.frames, outline.boxes) == []


def test_step_markers_keep_clear_of_their_arrow_tip():
    _, cloud = _scenes()
    for line in cloud.lines:
        if not line.marker or line.label_x is None:
            continue
        distance = ((line.label_x - line.x2) ** 2 + (line.label_y - line.y2) ** 2) ** 0.5
        assert distance >= MARKER_RADIUS + 8.0, line.marker
