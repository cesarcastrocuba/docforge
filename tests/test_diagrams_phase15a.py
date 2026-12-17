"""Diagrams phase 15a: technology pills, key position and line-kind ink (R1-R3)."""

from __future__ import annotations

from pathlib import Path

from diagramforge import (
    build_scene,
    parse_diagram,
)

FIXTURES = Path(__file__).parent / "fixtures" / "diagrams" / "phase15"
REGION = (864.0, 356.4)


def _fixture(name: str):
    return parse_diagram((FIXTURES / name).read_text(encoding="utf-8"))


def _source(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


# R1: protocol and port pills on lines.


# R2: key position.


# R3: line kinds as in a hand-drawn key.


def test_r2_the_condensed_panel_measures_the_real_block():
    from types import SimpleNamespace

    from docforge.renderers.pptx_renderer import _condensed_diagram_required

    source = _source("r2-key-right.yaml")
    width = 5000000
    right = _condensed_diagram_required(
        SimpleNamespace(diagram_source=source, diagram_style=None), width
    )
    bottom = _condensed_diagram_required(
        SimpleNamespace(
            diagram_source=source.replace("key: right\n", ""), diagram_style=None
        ),
        width,
    )
    assert right != bottom
    scene = build_scene(
        _fixture("r2-key-right.yaml"), caption=False, region=REGION
    )
    expected = scene.height * min(1.0, width / 12700 / scene.width)
    assert right >= round(expected) - 1
