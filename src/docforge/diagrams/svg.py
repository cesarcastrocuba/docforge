"""Draw a laid-out Scene as a standalone, byte-stable SVG."""

from __future__ import annotations

import math
from typing import Tuple
from xml.etree import ElementTree
from xml.sax.saxutils import escape

from docforge.diagrams.layout import (
    can_radius,
    DIAGRAM_STYLES,
    ICON_TILE_RADIUS,
    LANE_HEADER_W,
    LINE_HEIGHT,
    MARKER_FILL,
    MARKER_RADIUS,
    MARKER_STROKE,
    MARKER_TEXT_COLOR,
    MARKER_TEXT_SIZE,
    PILL_TEXT_COLOR,
    Scene,
    SceneBox,
    SceneFrame,
    SceneIcon,
    SceneLabel,
    SceneLegendItem,
    SceneLine,
    ScenePill,
    SceneText,
    box_text_color,
    box_text_center,
    frame_label_color,
    frame_label_lines,
    frame_label_rect,
    frame_stroke,
    line_dash,
    line_key_text,
    icon_tile_rect,
    line_label_center,
    line_points,
    line_stroke,
)

from docforge.diagrams.host import builtin_data

FONT_FAMILY = builtin_data()["type"]["text_family"] + ", Arial, Helvetica, sans-serif"
ARROW_LENGTH = 8.0
ARROW_HALF_WIDTH = 4.0


def _n(value: float) -> str:
    return f"{value:.1f}"


def _width(value: float) -> str:
    """A stroke width without a needless decimal zero, as the SVG wrote 1."""
    return f"{value:g}"


def _text_element(
    line: SceneText,
    x: float,
    y: float,
    anchor: str = "middle",
    color: str = "#FFFFFF",
) -> str:
    weight = ' font-weight="bold"' if line.bold else ""
    return (
        f'<text x="{_n(x)}" y="{_n(y)}" font-size="{_n(line.size)}"{weight} '
        f'text-anchor="{anchor}" fill="{color}">{escape(line.text)}</text>'
    )


def _stacked_lines_from(
    lines: tuple[SceneText, ...], x: float, top: float, anchor: str, color: str
) -> list[str]:
    """Draw lines from a known top edge."""
    output: list[str] = []
    cursor = top
    for line in lines:
        baseline = cursor + line.size
        output.append(
            _text_element(line, x, baseline, anchor, line.color or color)
        )
        cursor += line.size * LINE_HEIGHT
    return output


def _stacked_lines(
    lines: tuple[SceneText, ...], x: float, center_y: float, anchor: str, color: str
) -> list[str]:
    """Draw lines as one vertically centred block."""
    if not lines:
        return []
    total = sum(line.size * LINE_HEIGHT for line in lines)
    return _stacked_lines_from(lines, x, center_y - total / 2, anchor, color)


def _shape(box: SceneBox) -> list[str]:
    x, y, w, h = box.x, box.y, box.w, box.h
    style = (
        f'fill="{box.fill}" stroke="{box.stroke}" '
        f'stroke-width="{_width(box.stroke_width)}"'
    )
    if box.shape == "can":
        # The same cap the outline geometry assumes: an arrow stops on this curve.
        radius = can_radius(h, box.compact)
        half = w / 2
        body = (
            f'<path d="M {_n(x)},{_n(y + radius)} L {_n(x)},{_n(y + h - radius)} '
            f'A {_n(half)},{_n(radius)} 0 0 0 {_n(x + w)},{_n(y + h - radius)} '
            f'L {_n(x + w)},{_n(y + radius)} Z" {style}/>'
        )
        top = (
            f'<ellipse cx="{_n(x + w / 2)}" cy="{_n(y + radius)}" '
            f'rx="{_n(half)}" ry="{_n(radius)}" {style}/>'
        )
        return [body, top]
    if box.shape == "bucket":
        # An object-store cylinder whose bottom is narrower than its top.
        radius = min(10.0, h * 0.2)
        inset = min(10.0, w * 0.12)
        body = (
            f'<path d="M {_n(x)},{_n(y + radius)} '
            f'L {_n(x + inset)},{_n(y + h - radius)} '
            f'A {_n(w / 2 - inset)},{_n(radius)} 0 0 0 {_n(x + w - inset)},{_n(y + h - radius)} '
            f'L {_n(x + w)},{_n(y + radius)} Z" {style}/>'
        )
        top = (
            f'<ellipse cx="{_n(x + w / 2)}" cy="{_n(y + radius)}" '
            f'rx="{_n(w / 2)}" ry="{_n(radius)}" {style}/>'
        )
        return [body, top]
    if box.shape == "folder":
        tab = min(w * 0.42, 46.0)
        tab_h = min(8.0, h * 0.14)
        # Square corners in every emitter, matching the freeform in PowerPoint
        # and the custom geometry in Word.
        path = (
            f'M {_n(x)},{_n(y)} '
            f'L {_n(x + tab)},{_n(y)} L {_n(x + tab + 6)},{_n(y + tab_h)} '
            f'L {_n(x + w)},{_n(y + tab_h)} '
            f'L {_n(x + w)},{_n(y + h)} L {_n(x)},{_n(y + h)} Z'
        )
        return [f'<path d="{path}" {style}/>']
    if box.shape == "queue":
        parts = [
            f'<rect x="{_n(x)}" y="{_n(y)}" width="{_n(w)}" height="{_n(h)}" '
            f'rx="6" ry="6" {style}/>'
        ]
        marker_x = x + w - 14
        marker_stroke = box.chrome_color or "#FFFFFF"
        for offset in (-5.0, 0.0, 5.0):
            parts.append(
                f'<line x1="{_n(marker_x)}" y1="{_n(y + h / 2 + offset)}" '
                f'x2="{_n(marker_x + 8)}" y2="{_n(y + h / 2 + offset)}" '
                f'stroke="{marker_stroke}" stroke-width="1"/>'
            )
        return parts
    if box.shape == "ellipse":
        return [
            f'<ellipse cx="{_n(x + w / 2)}" cy="{_n(y + h / 2)}" '
            f'rx="{_n(w / 2)}" ry="{_n(h / 2)}" {style}/>'
        ]
    if box.shape == "circle":
        radius = min(w, h) / 2
        return [
            f'<ellipse cx="{_n(x + w / 2)}" cy="{_n(y + h / 2)}" '
            f'rx="{_n(radius)}" ry="{_n(radius)}" {style}/>'
        ]
    if box.shape == "diamond":
        points = " ".join(
            f"{_n(px)},{_n(py)}"
            for px, py in (
                (x + w / 2, y),
                (x + w, y + h / 2),
                (x + w / 2, y + h),
                (x, y + h / 2),
            )
        )
        return [f'<polygon points="{points}" {style}/>']
    if box.shape == "store":
        # A data store: open on the right side, top, left and bottom drawn.
        open_style = (
            f'fill="none" stroke="{box.stroke}" '
            f'stroke-width="{_width(box.stroke_width)}"'
        )
        return [
            f'<path d="M {_n(x + w)},{_n(y)} L {_n(x)},{_n(y)} '
            f'L {_n(x)},{_n(y + h)} L {_n(x + w)},{_n(y + h)}" {open_style}/>'
        ]
    if box.shape == "rect" or box.shape == "node":
        return [
            f'<rect x="{_n(x)}" y="{_n(y)}" width="{_n(w)}" height="{_n(h)}" '
            f'{style}/>'
        ]
    return [
        f'<rect x="{_n(x)}" y="{_n(y)}" width="{_n(w)}" height="{_n(h)}" '
        f'rx="6" ry="6" {style}/>'
    ]


def _decorations(box: SceneBox) -> list[str]:
    """Draw the chrome and icons of a box, in the order the layout lists them."""
    parts: list[str] = []
    for item in box.decorations:
        if item.kind == "line":
            stroke = item.stroke or "#FFFFFF"
            parts.append(
                f'<line x1="{_n(item.x)}" y1="{_n(item.y)}" '
                f'x2="{_n(item.x + item.w)}" y2="{_n(item.y + item.h)}" '
                f'stroke="{stroke}" stroke-width="{_width(item.stroke_width)}"/>'
            )
        elif item.kind == "rect":
            fill = item.fill or "none"
            stroke = item.stroke or "none"
            parts.append(
                f'<rect x="{_n(item.x)}" y="{_n(item.y)}" width="{_n(item.w)}" '
                f'height="{_n(item.h)}" fill="{fill}" stroke="{stroke}" '
                f'stroke-width="{_width(item.stroke_width)}"/>'
            )
        elif item.kind == "ellipse":
            fill = item.fill or "none"
            stroke = item.stroke or "none"
            parts.append(
                f'<ellipse cx="{_n(item.x + item.w / 2)}" cy="{_n(item.y + item.h / 2)}" '
                f'rx="{_n(item.w / 2)}" ry="{_n(item.h / 2)}" fill="{fill}" '
                f'stroke="{stroke}" stroke-width="{_width(item.stroke_width)}"/>'
            )
        else:
            anchor = "start" if item.align == "left" else "middle"
            x = item.x if anchor == "start" else item.x + item.w / 2
            weight = ' font-weight="bold"' if item.bold else ""
            parts.append(
                f'<text x="{_n(x)}" y="{_n(item.y + item.size)}" '
                f'font-size="{_n(item.size)}"{weight} text-anchor="{anchor}" '
                f'fill="{item.fill or "#FFFFFF"}">{escape(item.text)}</text>'
            )
    return parts


def _prefixed_svg(icon: SceneIcon, number: int) -> str:
    """Inline one vendor SVG as a nested ``<svg>`` with ids made unique.

    Two icons may both use an internal ``id="a"`` or a gradient named ``a``;
    every occurrence gets its own ``icon<n>-`` prefix, so the second never
    borrows the first one's paint. The aspect ratio is preserved inside the
    scene box and the artwork is never cropped, rotated or recoloured.
    """
    try:
        root = ElementTree.fromstring(icon.icon.svg)
    except ElementTree.ParseError:
        return ""
    if root.tag.rsplit("}", 1)[-1] != "svg":
        return ""
    prefix = f"icon{number}-"
    names = {
        element.get("id"): prefix + element.get("id")
        for element in root.iter()
        if element.get("id")
    }

    def rewrite(value: str) -> str:
        for old, new in names.items():
            value = value.replace(f"url(#{old})", f"url(#{new})")
            if value == f"#{old}":
                value = f"#{new}"
        return value

    for element in root.iter():
        for name, value in list(element.attrib.items()):
            if name == "id":
                element.set(name, names[value])
            elif "url(#" in value or value.startswith("#"):
                element.set(name, rewrite(value))
    root.set(
        "viewBox",
        root.get("viewBox") or f"0 0 {_n(icon.icon.width)} {_n(icon.icon.height)}",
    )
    root.set("x", _n(icon.x))
    root.set("y", _n(icon.y))
    # User units, like x and y: the outer viewBox already maps one unit to one
    # point, so a "pt" suffix here would scale the icon by 4/3 a second time.
    root.set("width", _n(icon.width))
    root.set("height", _n(icon.height))
    root.set("preserveAspectRatio", "xMidYMid meet")
    root.set("role", "img")
    root.set("aria-label", icon.icon.title)
    ElementTree.register_namespace("", "http://www.w3.org/2000/svg")
    ElementTree.register_namespace("xlink", "http://www.w3.org/1999/xlink")
    markup = ElementTree.tostring(root, encoding="unicode")
    tile = icon_tile_rect(icon)
    if tile is None:
        if not icon.dashed:
            return markup
        return (
            f'<rect x="{_n(icon.x - 2)}" y="{_n(icon.y - 2)}" '
            f'width="{_n(icon.width + 4)}" height="{_n(icon.height + 4)}" '
            f'rx="{_width(ICON_TILE_RADIUS)}" ry="{_width(ICON_TILE_RADIUS)}" '
            f'fill="none" stroke="#8A8886" stroke-width="1" '
            f'stroke-dasharray="3 2"/>\n{markup}'
        )
    return (
        f'<rect x="{_n(tile[0])}" y="{_n(tile[1])}" width="{_n(tile[2])}" '
        f'height="{_n(tile[3])}" rx="{_width(ICON_TILE_RADIUS)}" '
        f'ry="{_width(ICON_TILE_RADIUS)}" fill="#FFFFFF"/>\n{markup}'
    )


def _arrow_head(
    tip: Tuple[float, float],
    previous: Tuple[float, float],
    stroke: str,
    arrow: str,
) -> list[str]:
    """One arrowhead at ``tip``, pointing away from ``previous``."""
    dx = tip[0] - previous[0]
    dy = tip[1] - previous[1]
    length = math.hypot(dx, dy) or 1.0
    ux, uy = dx / length, dy / length
    base_x = tip[0] - ux * ARROW_LENGTH
    base_y = tip[1] - uy * ARROW_LENGTH
    left = (base_x - uy * ARROW_HALF_WIDTH, base_y + ux * ARROW_HALF_WIDTH)
    right = (base_x + uy * ARROW_HALF_WIDTH, base_y - ux * ARROW_HALF_WIDTH)
    if arrow == "open":
        points = " ".join(f"{_n(px)},{_n(py)}" for px, py in (left, tip, right))
        return [
            f'<polyline points="{points}" fill="none" stroke="{stroke}" stroke-width="1"/>'
        ]
    points = " ".join(f"{_n(px)},{_n(py)}" for px, py in (tip, left, right))
    return [f'<polygon points="{points}" fill="{stroke}"/>']


def _line_segment(line: SceneLine) -> list[str]:
    stroke = line_stroke(line)
    pattern = {"dashed": "4 3", "dotted": "1 2"}.get(line_dash(line))
    dash = f' stroke-dasharray="{pattern}"' if pattern else ""
    if line.points:
        points = " ".join(f"{_n(px)},{_n(py)}" for px, py in line_points(line))
        parts = [
            f'<polyline points="{points}" fill="none" stroke="{stroke}" '
            f'stroke-width="{_width(line.stroke_width)}"{dash}/>'
        ]
    else:
        parts = [
            f'<line x1="{_n(line.x1)}" y1="{_n(line.y1)}" x2="{_n(line.x2)}" '
            f'y2="{_n(line.y2)}" stroke="{stroke}" '
            f'stroke-width="{_width(line.stroke_width)}"{dash}/>'
        ]
    if line.arrow == "none":
        return parts
    previous = line.points[-1] if line.points else (line.x1, line.y1)
    parts.extend(
        _arrow_head((line.x2, line.y2), previous, stroke, str(line.arrow))
    )
    if line.bidirectional:
        following = line.points[0] if line.points else (line.x2, line.y2)
        parts.extend(
            _arrow_head((line.x1, line.y1), following, stroke, str(line.arrow))
        )
    return parts


def _line_label(line: SceneLine) -> list[str]:
    if not line.label or line.marker:
        return []
    mid_x, mid_y = line_label_center(line)
    widest = max(len(item.text) * item.size * 0.55 for item in line.label)
    total_height = sum(item.size * LINE_HEIGHT for item in line.label)
    parts = [
        f'<rect x="{_n(mid_x - widest / 2 - 2)}" y="{_n(mid_y - total_height / 2 - 1)}" '
        f'width="{_n(widest + 4)}" height="{_n(total_height + 2)}" fill="#FFFFFF"/>'
    ]
    parts.extend(
        _stacked_lines(line.label, mid_x, mid_y, "middle", DIAGRAM_STYLES["relation"]["text"])
    )
    return parts


def _pill(pill: ScenePill) -> list[str]:
    """A technology pill: an opaque rounded rectangle with its one text line."""
    radius = pill.radius or pill.h / 2
    return [
        f'<rect x="{_n(pill.x)}" y="{_n(pill.y)}" width="{_n(pill.w)}" '
        f'height="{_n(pill.h)}" rx="{_width(radius)}" ry="{_width(radius)}" '
        f'fill="{pill.fill}" stroke="{pill.stroke}" stroke-width="1"/>',
        _text_element(
            pill.text,
            pill.x + pill.w / 2,
            pill.y + pill.h / 2 + pill.text.size / 2 - 0.5,
            "middle",
            PILL_TEXT_COLOR,
        ),
    ]


def _line_marker(line: SceneLine) -> list[str]:
    """The numbered circle that replaced a relation label."""
    if not line.marker:
        return []
    centre_x, centre_y = line_label_center(line)
    fill = line.marker_fill or MARKER_FILL
    stroke = line.marker_stroke or MARKER_STROKE
    colour = line.marker_text_color or MARKER_TEXT_COLOR
    return [
        f'<circle cx="{_n(centre_x)}" cy="{_n(centre_y)}" r="{_n(MARKER_RADIUS)}" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="1"/>',
        _text_element(
            SceneText(str(line.marker), MARKER_TEXT_SIZE, bold=True),
            centre_x,
            centre_y + MARKER_TEXT_SIZE / 2 - 0.5,
            "middle",
            colour,
        ),
    ]


def _key(key) -> list[str]:
    """The numbered key under the figure, for labels drawn as markers."""
    return _stacked_lines_from(
        key.lines, key.x, key.y, "start", DIAGRAM_STYLES["boundary"]["text"]
    )


def _frame_shape(frame: SceneFrame) -> list[str]:
    stroke = frame_stroke(frame)
    dash = ' stroke-dasharray="5 3"' if frame.style == "dashed" else ""
    fill = frame.fill or "none"
    radius = (
        f' rx="{_width(frame.radius)}" ry="{_width(frame.radius)}"'
        if frame.radius
        else ""
    )
    parts = [
        f'<rect x="{_n(frame.x)}" y="{_n(frame.y)}" width="{_n(frame.w)}" '
        f'height="{_n(frame.h)}" fill="{fill}"{radius} '
        f'stroke="{stroke}" stroke-width="{_width(frame.stroke_width)}"{dash}/>'
    ]
    if frame.label_position == "left-header":
        divider_x = frame.x + LANE_HEADER_W
        parts.append(
            f'<line x1="{_n(divider_x)}" y1="{_n(frame.y)}" '
            f'x2="{_n(divider_x)}" y2="{_n(frame.y + frame.h)}" '
            f'stroke="{stroke}" stroke-width="{_width(frame.stroke_width)}"/>'
        )
    return parts


def _frame_label(frame: SceneFrame) -> list[str]:
    lines = frame_label_lines(frame)
    colour = frame_label_color(frame)
    parts: list[str] = []
    rect = frame_label_rect(frame)
    if rect is not None:
        fill = frame.label_fill or frame.fill or "#FFFFFF"
        parts.append(
            f'<rect x="{_n(rect[0])}" y="{_n(rect[1])}" width="{_n(rect[2])}" '
            f'height="{_n(rect[3])}" fill="{fill}"/>'
        )
    if frame.label_position == "left-header":
        parts.extend(
            _stacked_lines(lines, frame.x + 4, frame.y + frame.h / 2, "start", colour)
        )
        return parts
    if rect is None:
        return parts

    if frame.label_position == "top-left":
        cursor = frame.label_y if frame.label_y is not None else frame.y + 6
        baselines = []
        for line in lines:
            baselines.append(cursor + line.size)
            cursor += line.size * LINE_HEIGHT
    else:
        bottom = frame.y + frame.h - 6
        baselines = []
        cursor = bottom
        for line in reversed(lines):
            baselines.append(cursor)
            cursor -= line.size * LINE_HEIGHT
        baselines.reverse()
    label_x = rect[0] + 2.0
    parts.extend(
        _text_element(line, label_x, baseline, "start", line.color or colour)
        for line, baseline in zip(lines, baselines)
    )
    return parts


def _box_label(box: SceneBox) -> str:
    label = " ".join(item.text for item in box.text if item.bold).strip()
    if not label:
        # A start, end or event circle has no bold line, but its label is text.
        label = " ".join(item.text for item in box.text).strip()
    return label or box.id


def _scene_label(label: SceneLabel) -> list[str]:
    """A white label rectangle with its text, drawn above frames and lifelines."""
    stroke = label.stroke or "none"
    parts = [
        f'<rect x="{_n(label.x)}" y="{_n(label.y)}" width="{_n(label.w)}" '
        f'height="{_n(label.h)}" fill="{label.fill}" stroke="{stroke}" '
        f'stroke-width="{_width(label.stroke_width)}"/>'
    ]
    if label.align == "left":
        x = label.x + 4
        anchor = "start"
    else:
        x = label.x + label.w / 2
        anchor = "middle"
    parts.extend(
        _stacked_lines(label.text, x, label.y + label.h / 2, anchor, label.text_color)
    )
    return parts


def _legend_item(item: SceneLegendItem, number: int = 0) -> list[str]:
    """One legend entry: its real swatch, then its short label."""
    parts: list[str] = []
    if item.icon is not None:
        markup = _prefixed_svg(item.icon, 1000 + number)
        if markup:
            parts.append(markup)
    if item.swatch is not None:
        parts.extend(_shape(item.swatch))
        parts.extend(_decorations(item.swatch))
    if item.head is not None:
        parts.append(
            f'<circle cx="{_n(item.head.cx)}" cy="{_n(item.head.cy)}" r="{_n(item.head.r)}" '
            f'fill="{item.head.fill}" stroke="{item.head.stroke}" '
            f'stroke-width="{_width(item.head.stroke_width)}"/>'
        )
    if item.frame is not None:
        parts.extend(_frame_shape(item.frame))
    if item.line is not None:
        parts.extend(_line_segment(item.line))
    parts.extend(
        _stacked_lines(
            item.text,
            item.text_x,
            item.text_y,
            "start",
            DIAGRAM_STYLES["boundary"]["text"],
        )
    )
    return parts


def _legend(legend) -> list[str]:
    parts: list[str] = []
    for number, item in enumerate(legend.items, start=1):
        parts.extend(_legend_item(item, number))
    return parts


def scene_description(scene: Scene) -> str:
    """Plain words for the elements and relations, used by <desc> and DOCX alt text."""
    if getattr(scene, "alt", ""):
        return scene.alt
    elements = "Elements: " + ", ".join(
        f"{_box_label(box)} ({box.kind}{', external' if box.external else ''})"
        for box in scene.boxes
    )
    if scene.frames:
        elements += ". Boundaries: " + ", ".join(frame.label for frame in scene.frames)
    if scene.pills:
        elements += ". Line labels: " + ", ".join(
            f"{pill.text.text} on {pill.source} to {pill.target}" for pill in scene.pills
        )
    if not scene.lines:
        return elements + "."
    relations = "Relations: " + "; ".join(
        line_key_text(line) or "related" for line in scene.lines
    )
    return f"{elements}. {relations}."


def scene_to_svg(scene: Scene) -> str:
    """Render one scene as an inline SVG document."""
    title = scene.caption or "Diagram"
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {_n(scene.width)} {_n(scene.height)}" '
        f'width="{_n(scene.width)}pt" height="{_n(scene.height)}pt" role="img">',
        f"<title>{escape(title)}</title>",
        f"<desc>{escape(scene_description(scene))}</desc>",
        f'<g font-family="{escape(scene.font_family or FONT_FAMILY)}">',
    ]

    for frame in scene.frames:
        parts.extend(_frame_shape(frame))

    for line in scene.lines:
        parts.extend(_line_segment(line))

    for box in scene.boxes:
        parts.extend(_shape(box))
        parts.extend(_decorations(box))
        if box.label_below:
            parts.extend(
                _stacked_lines_from(
                    box.text,
                    box.x + box.w / 2,
                    box.y + box.h + 2,
                    "middle",
                    box_text_color(box),
                )
            )
        else:
            block_height = sum(line.size * LINE_HEIGHT for line in box.text)
            parts.extend(
                _stacked_lines(
                    box.text,
                    box.x + box.w / 2,
                    box_text_center(box, block_height),
                    "middle",
                    box_text_color(box),
                )
            )

    for circle in scene.circles:
        parts.append(
            f'<circle cx="{_n(circle.cx)}" cy="{_n(circle.cy)}" r="{_n(circle.r)}" '
            f'fill="{circle.fill}" stroke="{circle.stroke}" '
            f'stroke-width="{_width(circle.stroke_width)}"/>'
        )

    for number, icon in enumerate(scene.icons, start=1):
        markup = _prefixed_svg(icon, number)
        if markup:
            parts.append(markup)

    # Relation and frame labels go last so no box can cover them.
    for pill in scene.pills:
        parts.extend(_pill(pill))

    for line in scene.lines:
        parts.extend(_line_label(line))
        parts.extend(_line_marker(line))

    for frame in scene.frames:
        parts.extend(_frame_label(frame))

    for label in scene.labels:
        parts.extend(_scene_label(label))

    if scene.key is not None:
        parts.append('<g class="diagram-key">')
        parts.extend(_key(scene.key))
        parts.append("</g>")

    if scene.legend is not None:
        parts.append('<g class="diagram-legend">')
        parts.extend(_legend(scene.legend))
        parts.append("</g>")

    if scene.caption:
        parts.append(
            _text_element(
                SceneText(scene.caption, 10.0, bold=True),
                scene.width / 2,
                scene.height - 8,
                "middle",
                DIAGRAM_STYLES["boundary"]["text"],
            )
        )

    parts.append("</g>")
    parts.append("</svg>")
    return "\n".join(parts)
