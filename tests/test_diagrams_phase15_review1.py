"""Diagrams phase 15, review 1: headers clear of lines, and readable previews.

Two defects of the phase 15 integration:

1. R8's second case (a line that crosses the bottom border of one frame and the
   header of the next one below it) was still drawn through the header on
   ``phase14/r1-straight-into-header.yaml``: the mover reset the header's y to
   ``frame.y + 6`` and judged the background fringe instead of the text, so every
   candidate collided with the element below and the header was marked open (the
   line then struck the words). The invariant here is general: across every phase
   13/14/15 fixture, its style plus classic/outline/cloud, with and without the
   slide region, no line segment may cross a header's drawn text unless the check
   reports it.
2. The PNG preview built its HTML without a charset, so "·" printed as "Â·".
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from docforge.diagrams.layout import (
    build_scene,
    frame_label_lines,
    frame_label_text_rect,
    line_points,
    rects_intersect,
    segment_rect_interval,
)
from docforge.diagrams.model import parse_diagram
from docforge.diagrams.preview import preview_html, preview_pdf
from docforge.diagrams.validate import check_diagram

FIXTURES = Path(__file__).parent / "fixtures" / "diagrams"
PHASE13 = FIXTURES / "phase13"
PHASE14 = FIXTURES / "phase14"
PHASE15 = FIXTURES / "phase15"
REGION = (864.0, 356.4)
ALLOWED_CLOUD_TYPES = frozenset({"c4-context", "c4-container", "deployment"})


def _fixtures():
    return sorted(PHASE13.glob("*.yaml")) + sorted(
        PHASE14.glob("*.yaml")
    ) + sorted(PHASE15.glob("*.yaml"))


def _styles(diagram):
    declared = getattr(diagram, "style", None) or "classic"
    styles = [declared]
    for style in ("classic", "outline", "cloud"):
        if style == declared:
            continue
        if style == "cloud" and getattr(diagram, "type", "") not in ALLOWED_CLOUD_TYPES:
            continue
        styles.append(style)
    return styles


def _variant(diagram, style):
    declared = getattr(diagram, "style", None) or "classic"
    return diagram if style == declared else diagram.model_copy(update={"style": style})


def _crossed_headers(scene):
    """Every (frame, line) whose drawn header text a line segment crosses."""
    for frame in scene.frames:
        text = frame_label_text_rect(frame)
        if text is None:
            continue
        for line in scene.lines:
            points = line_points(line)
            if any(
                segment_rect_interval(start, end, text) is not None
                for start, end in zip(points, points[1:])
            ):
                yield frame, line


def _reported(problems, frame_id, line):
    """Whether the check names this header crossing, either way it reports it."""
    for problem in problems:
        if problem.rule == "diagram_line_crosses_header" and problem.ids == (
            line.source,
            line.target,
            frame_id,
        ):
            return True
        if problem.rule == "diagram_label_overlap" and frame_id in problem.ids:
            return True
    return False


# 1. No header text is ever struck through silently.


@pytest.mark.parametrize("path", _fixtures(), ids=lambda path: path.name)
def test_a_line_through_a_header_is_always_reported(path: Path):
    diagram = parse_diagram(path.read_text(encoding="utf-8"))
    for style in _styles(diagram):
        variant = _variant(diagram, style)
        for region in (None, REGION):
            scene = build_scene(
                variant, caption=False, **({"region": region} if region else {})
            )
            problems = check_diagram(
                variant, **({"region": region} if region else {})
            )
            for frame, line in _crossed_headers(scene):
                assert _reported(problems, frame.id, line), (
                    path.name,
                    style,
                    region,
                    frame.id,
                    line.source,
                    line.target,
                )


def test_the_r1_header_moves_beside_its_line():
    """R8 case two: the phase 14 R1 repro, in every style and both sizes."""
    diagram = parse_diagram(
        (PHASE14 / "r1-straight-into-header.yaml").read_text(encoding="utf-8")
    )
    for style in _styles(diagram):
        variant = _variant(diagram, style)
        for region in (None, REGION):
            scene = build_scene(
                variant, caption=False, **({"region": region} if region else {})
            )
            frame = next(item for item in scene.frames if item.id == "catalogue")
            line = next(
                item
                for item in scene.lines
                if item.source == "kiosk" and item.target == "index"
            )
            points = line_points(line)
            assert len(points) == 2, (style, region)
            assert points[0][0] == pytest.approx(points[1][0]), "the line stays vertical"
            assert not line.points, "a single straight run, no detour"

            text = frame_label_text_rect(frame)
            assert text is not None
            assert frame.label_x is not None, "the header moved"
            assert text[0] >= points[0][0] + 4.0, "the header keeps 4 pt beside the line"
            assert len(frame_label_lines(frame)) <= 2, "the header wraps to two lines"
            assert text[0] >= frame.x - 0.01
            assert text[0] + text[2] <= frame.x + frame.w + 0.01
            assert text[1] >= frame.y - 0.01
            assert text[1] + text[3] <= frame.y + frame.h + 0.01
            for box in scene.boxes:
                rect = (box.x, box.y, box.w, box.h)
                assert not rects_intersect(text, rect), (style, region, box.id)

            assert not list(_crossed_headers(scene)), (style, region)
            rules = {problem.rule for problem in check_diagram(variant)}
            assert "diagram_line_crosses_header" not in rules
            assert "diagram_label_overlap" not in rules


@pytest.mark.parametrize("path", _fixtures(), ids=lambda path: path.name)
def test_a_moved_header_keeps_its_icon_beside_the_label(path: Path):
    diagram = parse_diagram(path.read_text(encoding="utf-8"))
    for style in _styles(diagram):
        variant = _variant(diagram, style)
        for region in (None, REGION):
            scene = build_scene(
                variant, caption=False, **({"region": region} if region else {})
            )
            for frame in scene.frames:
                if frame.label_x is None or frame.icon is None:
                    continue
                icon = (
                    frame.icon.x,
                    frame.icon.y,
                    frame.icon.width,
                    frame.icon.height,
                )
                text = frame_label_text_rect(frame)
                assert icon[0] >= frame.x - 0.01, (path.name, style, frame.id)
                assert icon[0] + icon[2] <= frame.x + frame.w + 0.01, (
                    path.name,
                    style,
                    frame.id,
                )
                assert not rects_intersect(icon, text), (path.name, style, frame.id)


# 2. The preview page is UTF-8, so a header keeps its "·".


def test_the_preview_page_declares_utf8():
    html = preview_html("<svg/>", 100.0, 50.0)

    assert '<meta charset="utf-8">' in html


def test_a_preview_keeps_a_middot():
    pytest.importorskip("weasyprint")
    pypdf = pytest.importorskip("pypdf")
    diagram = parse_diagram(
        (PHASE14 / "r4-compact-frames.yaml").read_text(encoding="utf-8")
    )
    scene = build_scene(diagram, caption=False)

    with tempfile.TemporaryDirectory() as folder:
        pdf = Path(folder) / "preview.pdf"
        assert preview_pdf(scene, pdf) is None
        text = "\n".join(page.extract_text() or "" for page in pypdf.PdfReader(str(pdf)).pages)

    assert "Library site · Main branch" in text
    assert "Â·" not in text
