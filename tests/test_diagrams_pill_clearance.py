"""Technology pills keep clear of arrowheads and frame borders.

A short run between two rows used to take the pill right over the arrowhead,
hiding the direction of the line, and a line entering a frame could carry its
pill on the frame's border. Both are obstacles now, and the room pass widens
the gap when no free spot is left. All content is invented.
"""

from __future__ import annotations

from docforge.diagrams.layout import (
    arrow_head_rects,
    build_scene,
    frame_border_rects,
    rects_intersect,
)
from docforge.diagrams.model import parse_diagram

BAKERY = """type: deployment
title: Bakery orders
style: {style}
layout: grid
relation_labels: technology
nodes:
  - {{id: cloud, label: Bakery cloud, contains: [edge, web]}}
elements:
  - {{id: shopper, kind: person, label: Shopper, at: [0, 1]}}
  - {{id: edge, kind: container, label: Edge, technology: Front Door, at: [1, 1]}}
  - {{id: web, kind: container, label: Shop, technology: App Service, at: [2, 1]}}
relations:
  - {{from: shopper, to: edge, label: Orders cakes, technology: HTTPS 443}}
  - {{from: edge, to: web, label: Forwards, technology: HTTPS 443}}
"""


def _scene(style: str):
    return build_scene(parse_diagram(BAKERY.format(style=style)))


def _rect(pill):
    return (pill.x, pill.y, pill.w, pill.h)


def test_no_pill_covers_an_arrowhead():
    for style in ("classic", "outline", "cloud"):
        scene = _scene(style)
        heads = [rect for line in scene.lines for rect in arrow_head_rects(line)]
        assert scene.pills, style
        for pill in scene.pills:
            assert pill.placed, (style, pill.text.text)
            assert not any(rects_intersect(_rect(pill), head) for head in heads), style


def test_no_pill_sits_on_a_frame_border():
    for style in ("classic", "outline", "cloud"):
        scene = _scene(style)
        borders = [rect for frame in scene.frames for rect in frame_border_rects(frame)]
        for pill in scene.pills:
            assert not any(rects_intersect(_rect(pill), border) for border in borders), style


def test_the_gap_grows_only_as_much_as_the_pill_needs():
    scene = _scene("cloud")
    line = next(line for line in scene.lines if line.source == "edge")
    run = abs(line.y2 - line.y1) + abs(line.x2 - line.x1)
    pill = next(pill for pill in scene.pills if pill.source == "edge")
    # Room for the pill and the head, and not a whole extra row.
    assert pill.h + 8.0 <= run <= pill.h + 8.0 + 48.0


def test_a_diagram_without_pills_gets_no_room_pass():
    from docforge.diagrams.room import room_applies

    source = BAKERY.format(style="cloud").replace("relation_labels: technology\n", "")
    assert not room_applies(parse_diagram(source))
    assert room_applies(parse_diagram(BAKERY.format(style="cloud")))


# A: a step badge and its pill joined into one block.

FIXTURES = __import__("pathlib").Path(__file__).parent / "fixtures" / "diagrams"


def test_a_step_badge_joins_its_pill_when_apart_they_do_not_fit():
    from docforge.diagrams.layout import MARKER_RADIUS, line_label_center

    source = (FIXTURES / "phase15" / "r1-technology-steps.yaml").read_text()
    scene = build_scene(parse_diagram(source), region=(864.0, 356.4))
    for pill in scene.pills:
        assert pill.placed and not pill.beside
        line = next(line for line in scene.lines if line.source == pill.source and line.target == pill.target)
        badge_x, badge_y = line_label_center(line)
        # The badge sits just left of its pill, on the same line.
        assert abs(badge_y - (pill.y + pill.h / 2)) < 0.5
        assert 0 <= pill.x - (badge_x + MARKER_RADIUS) <= 2.5


# B: a pill beside its line, the last resort.


def _vertical_line(x=100.0, source="a", target="b"):
    from docforge.diagrams.layout import SceneLine

    return SceneLine(x1=x, y1=0.0, x2=x, y2=60.0, source=source, target=target)


def test_a_pill_goes_beside_a_line_it_cannot_sit_on():
    from docforge.diagrams.layout import _beside_line

    line = _vertical_line()
    # Arrowhead-wide obstacles along the whole run: nowhere on the line.
    blocked = [(94.0, 0.0, 12.0, 60.0)]
    spot = _beside_line(line, 40.0, 12.0, blocked, [line])
    assert spot is not None
    # On the right of a vertical run, clear of the obstacles.
    assert spot[0] - 20.0 >= 106.0


def test_a_pill_is_never_put_beside_where_it_could_belong_to_another_line():
    from docforge.diagrams.layout import _beside_line

    line = _vertical_line()
    neighbours = [_vertical_line(x=140.0, source="c", target="d"), _vertical_line(x=60.0, source="e", target="f")]
    blocked = [(94.0, 0.0, 12.0, 60.0)]
    assert _beside_line(line, 40.0, 12.0, blocked, [line, *neighbours]) is None
