"""Diagrams phase 14 R7: routing a dense grid diagram stays fast."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from docforge.diagrams.layout import build_scene, scene_min_font_size
from docforge.diagrams.model import parse_diagram

FIXTURES = Path(__file__).parent / "fixtures" / "diagrams" / "phase14"
REGION = (864.0, 356.4)


@pytest.mark.parametrize(
    "name",
    [
        "tests/fixtures/diagrams/phase13/application-grid.yaml",
        "tests/fixtures/diagrams/phase13/application-flow.yaml",
        "tests/fixtures/diagrams/phase13/infrastructure-grid.yaml",
        "tests/fixtures/diagrams/phase13/infrastructure-flow.yaml",
        "tests/fixtures/diagrams/phase14/r4-compact-frames.yaml",
        "tests/fixtures/diagrams/phase14/r7-dense-grid.yaml",
    ],
)
def test_r7_routing_stays_under_ten_seconds(name: str):
    path = Path(name) if name.startswith("tests/") else FIXTURES / name
    source = path.read_text(encoding="utf-8")
    diagram = parse_diagram(source)
    start = time.perf_counter()
    scene = build_scene(diagram, caption=False, region=REGION)
    elapsed = time.perf_counter() - start
    assert scene.width > 0 and scene.height > 0
    assert elapsed < 10.0, (name, elapsed)


def test_r7_min_font_is_readable_on_the_content_slide():
    diagram = parse_diagram(
        (FIXTURES / "r4-compact-frames.yaml").read_text(encoding="utf-8")
    )
    scene = build_scene(diagram, caption=False, region=REGION)
    assert scene_min_font_size(scene) >= 8.0


def test_r7_svg_caption_is_not_clipped():
    from docforge.diagrams.layout import MARGIN, text_width

    diagram = parse_diagram(
        (FIXTURES / "r1-straight-into-header.yaml").read_text(encoding="utf-8")
    )
    scene = build_scene(diagram, caption=True)
    assert scene.caption is not None
    assert scene.width >= text_width(scene.caption, 10.0) + 2 * MARGIN - 1e-6
