"""Draw a laid-out Scene as native DrawingML shapes inside a Word document.

python-docx has no API for shapes, so the XML is generated with lxml through
python-docx's oxml layer. The whole diagram is one inline drawing canvas, so it
flows with the text instead of floating over it. Inside the canvas every straight
relation is a connector glued to its boxes' connection sites, as in PowerPoint,
so a reader can drag a box and its arrows follow; box text sits inside its box.
"""

from __future__ import annotations

import dataclasses
import hashlib
import math

from typing import Dict, Iterable, List, Optional, Sequence, Tuple, Union

from lxml import etree

from docforge.diagrams.layout import (
    DIAGRAM_STYLES,
    ICON_TILE_RADIUS,
    LANE_HEADER_W,
    LINE_HEIGHT,
    MARKER_FILL,
    MARKER_RADIUS,
    MARKER_STROKE,
    MARKER_TEXT_COLOR,
    MARKER_TEXT_SIZE,
    PILL_PAD_X,
    PILL_TEXT_COLOR,
    TEXT_PAD,
    Scene,
    SceneBox,
    SceneCircle,
    SceneDecoration,
    SceneFrame,
    SceneKey,
    SceneIcon,
    SceneLabel,
    SceneLegendItem,
    SceneLine,
    ScenePill,
    SceneText,
    box_text_center,
    box_text_color,
    can_cap_height,
    frame_label_color,
    frame_label_lines,
    frame_label_rect,
    frame_stroke,
    icon_tile_rect,
    line_dash,
    line_label_center,
    line_points,
    line_stroke,
    text_width,
)
from docforge.diagrams.svg import scene_description

EMU_PER_PT = 12700
CORNER_RADIUS_PT = 6.0
from docforge.diagrams.host import builtin_data  # noqa: E402

DIAGRAM_FONT = builtin_data()["type"]["pptx_family"]  # metrically compatible with the SVG's Liberation Sans

_NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "pic": "http://schemas.openxmlformats.org/drawingml/2006/picture",
    "wpg": "http://schemas.microsoft.com/office/word/2010/wordprocessingGroup",
    "wps": "http://schemas.microsoft.com/office/word/2010/wordprocessingShape",
    "wpc": "http://schemas.microsoft.com/office/word/2010/wordprocessingCanvas",
}

# Declared on the drawing element so the subtree serializes with Word's prefixes.
_NSMAP = {prefix: _NS[prefix] for prefix in ("wp", "a", "wpc", "wps")}

_SVG_BLIP_URI = "{96DAC541-7B7A-43D3-8B79-37D633B846F1}"
_ASVG_NS = "http://schemas.microsoft.com/office/drawing/2016/SVG/main"

_GRAPHIC_DATA_CANVAS = _NS["wpc"]


def _q(tag: str) -> str:
    """Qualify ``prefix:local`` with its namespace URI."""
    prefix, local = tag.split(":", 1)
    return f"{{{_NS[prefix]}}}{local}"


def _emu(points: float) -> int:
    return int(round(points * EMU_PER_PT))


class DiagramIds:
    """Deterministic DrawingML ids for one document.

    Word wants ``wp:docPr/@id`` and every ``wps:cNvPr/@id`` unique in the whole
    document, so both take their value from one counter. The builder owns it, so
    the same draft always yields the same ids.
    """

    def __init__(self, start: int = 1):
        self._next = start
        self._diagram_number = 1

    def next_id(self) -> int:
        value = self._next
        self._next += 1
        return value

    def next_diagram_number(self) -> int:
        """The human name of the drawing, not an id."""
        value = self._diagram_number
        self._diagram_number += 1
        return value


def _ids_for(builder_or_doc) -> DiagramIds:
    """The builder's counter, or one that continues a plain document's ids."""
    ids = getattr(builder_or_doc, "diagram_ids", None)
    if isinstance(ids, DiagramIds):
        return ids
    document = getattr(builder_or_doc, "doc", builder_or_doc)
    start = 1
    try:
        existing = [
            int(value)
            for value in document.element.body.xpath(
                ".//wp:docPr/@id | .//*[local-name()='cNvPr']/@id"
            )
            if str(value).isdigit()
        ]
        start = max(existing, default=0) + 1
    except (AttributeError, ValueError):
        start = 1
    return DiagramIds(start)


# XML building blocks


def _sub(parent, tag: str, **attributes: str):
    element = etree.SubElement(parent, _q(tag))
    for name, value in attributes.items():
        element.set(_q(name) if ":" in name else name, value)
    return element


def _transform(
    sp_pr,
    x: float,
    y: float,
    w: float,
    h: float,
    flip_h: bool = False,
    flip_v: bool = False,
):
    xfrm = _sub(sp_pr, "a:xfrm")
    if flip_h:
        xfrm.set("flipH", "1")
    if flip_v:
        xfrm.set("flipV", "1")
    _sub(xfrm, "a:off", x=str(_emu(x)), y=str(_emu(y)))
    _sub(xfrm, "a:ext", cx=str(_emu(w)), cy=str(_emu(h)))
    return xfrm


def _geometry(sp_pr, preset: str, adj: Optional[int] = None):
    geometry = _sub(sp_pr, "a:prstGeom", prst=preset)
    adjustments = etree.SubElement(geometry, _q("a:avLst"))
    if adj is not None:
        # Word rejects the whole document for a fractional guide value.
        if not isinstance(adj, int):
            raise TypeError(f"roundRect adjustment must be an int in 1/100000, got {adj!r}")
        guide = _sub(adjustments, "a:gd", name="adj")
        guide.set("fmla", f"val {adj}")


def _custom_geometry(
    sp_pr,
    points: Iterable[Tuple[float, float]],
    width: float,
    height: float,
    closed: bool = False,
    filled: bool = True,
    sites: Optional[Sequence[Tuple[float, float]]] = None,
) -> etree._Element:
    """A path through points relative to the shape's origin, in points.

    The text rectangle is the whole shape (``l t r b`` are the shape's own
    guides); an unfilled path is marked ``fill="none"`` so Word does not close it.
    ``sites`` are the connection sites, top, left, bottom, right, in points.
    """
    geometry = _custom_geometry_head(sp_pr, sites, width, height)
    path_list = etree.SubElement(geometry, _q("a:pathLst"))
    path = _sub(
        path_list, "a:path", w=str(max(1, _emu(width))), h=str(max(1, _emu(height)))
    )
    if not filled:
        path.set("fill", "none")
    points = list(points)
    move = etree.SubElement(path, _q("a:moveTo"))
    _sub(move, "a:pt", x=str(_emu(points[0][0])), y=str(_emu(points[0][1])))
    for x, y in points[1:]:
        line_to = etree.SubElement(path, _q("a:lnTo"))
        _sub(line_to, "a:pt", x=str(_emu(x)), y=str(_emu(y)))
    if closed:
        etree.SubElement(path, _q("a:close"))
    return geometry


# The connection-site angles of the four sides, in the order the preset
# rectangle lists them: top, left, bottom, right.
_SITE_ANGLES = ("16200000", "10800000", "5400000", "0")


def _site_coordinate(value: float, size: float, axis: str, guides, number: int) -> str:
    """A connection-site coordinate as a guide, proportional to the shape.

    Built-in guides name the edges and the centre; anything else is a guide
    defined as a fraction of the width or height. Numeric EMU positions are
    valid DrawingML, but LibreOffice misplaces glued connectors on them, and
    a fraction also keeps the site in place when the shape is resized.
    """
    fraction = value / size if size else 0.0
    names = {"x": ("l", "hc", "r"), "y": ("t", "vc", "b")}[axis]
    for target, name in zip((0.0, 0.5, 1.0), names):
        if abs(fraction - target) < 1e-6:
            return name
    name = f"site{number}{axis}"
    guide = _sub(guides, "a:gd", name=name)
    guide.set("fmla", f"*/ {'w' if axis == 'x' else 'h'} {round(fraction * 100000)} 100000")
    return name


def _custom_geometry_head(
    sp_pr,
    sites: Optional[Sequence[Tuple[float, float]]] = None,
    width: float = 0.0,
    height: float = 0.0,
):
    """Start an a:custGeom with its connection sites and a whole-shape text area.

    ``sites`` are top, left, bottom, right, in points from the shape's top-left
    corner of a ``width`` by ``height`` shape.
    """
    geometry = etree.SubElement(sp_pr, _q("a:custGeom"))
    etree.SubElement(geometry, _q("a:avLst"))
    guides = etree.SubElement(geometry, _q("a:gdLst"))
    etree.SubElement(geometry, _q("a:ahLst"))
    connections = etree.SubElement(geometry, _q("a:cxnLst"))
    for number, (angle, (x, y)) in enumerate(zip(_SITE_ANGLES, sites or ())):
        connection = _sub(connections, "a:cxn", ang=angle)
        _sub(
            connection,
            "a:pos",
            x=_site_coordinate(x, width, "x", guides, number),
            y=_site_coordinate(y, height, "y", guides, number),
        )
    _sub(geometry, "a:rect", l="l", t="t", r="r", b="b")
    return geometry


def _cylinder_geometry(sp_pr, width: float, height: float, radius: float) -> None:
    """A database cylinder as a freeform with its own four connection sites.

    The preset ``can`` numbers its connection sites differently from a
    rectangle, so a connector glued to "left" jumped to the top when a box was
    moved in Word. A freeform lists its sites explicitly: top, left, bottom,
    right. The cap is a second path filled a little lighter, as the preset does.
    """
    geometry = _custom_geometry_head(
        sp_pr,
        ((width / 2, 0.0), (0.0, height / 2), (width / 2, height), (width, height / 2)),
        width,
        height,
    )
    path_list = etree.SubElement(geometry, _q("a:pathLst"))
    w, h, r = str(_emu(width)), str(_emu(height)), _emu(radius)
    half = str(_emu(width / 2))

    body = _sub(path_list, "a:path", w=w, h=h)
    move = etree.SubElement(body, _q("a:moveTo"))
    _sub(move, "a:pt", x="0", y=str(r))
    line = etree.SubElement(body, _q("a:lnTo"))
    _sub(line, "a:pt", x="0", y=str(_emu(height) - r))
    _sub(body, "a:arcTo", wR=half, hR=str(r), stAng="10800000", swAng="-10800000")
    line = etree.SubElement(body, _q("a:lnTo"))
    _sub(line, "a:pt", x=w, y=str(r))
    _sub(body, "a:arcTo", wR=half, hR=str(r), stAng="0", swAng="-10800000")
    etree.SubElement(body, _q("a:close"))

    cap = _sub(path_list, "a:path", w=w, h=h, fill="lighten")
    move = etree.SubElement(cap, _q("a:moveTo"))
    _sub(move, "a:pt", x="0", y=str(r))
    _sub(cap, "a:arcTo", wR=half, hR=str(r), stAng="10800000", swAng="21600000")
    etree.SubElement(cap, _q("a:close"))


def _solid_fill(element, colour: str) -> None:
    fill = etree.SubElement(element, _q("a:solidFill"))
    _sub(fill, "a:srgbClr", val=colour.lstrip("#").upper())


def _no_fill(element) -> None:
    etree.SubElement(element, _q("a:noFill"))


def _outline(
    sp_pr,
    colour: Optional[str],
    dash: Optional[str] = None,
    arrow: Union[bool, str] = False,
    width: float = 1.0,
    both_ends: bool = False,
    reverse: bool = False,
) -> None:
    """The line properties; ``reverse`` puts a one-way arrow at the path's start."""
    line = _sub(sp_pr, "a:ln", w=str(_emu(width)))
    if colour:
        _solid_fill(line, colour)
    else:
        etree.SubElement(line, _q("a:noFill"))
    if dash:
        _sub(line, "a:prstDash", val=dash)
    if arrow is True or arrow == "filled":
        head_type = "triangle"
    elif arrow == "open":
        head_type = "arrow"
    else:
        head_type = None
    # DrawingML requires headEnd before tailEnd.
    if head_type and (both_ends or reverse):
        _sub(line, "a:headEnd", type=head_type)
    if head_type and (both_ends or not reverse):
        _sub(line, "a:tailEnd", type=head_type)


def _new_shape(parent, ids: DiagramIds, name: str, text_box: bool = False, connector: bool = False):
    """Start one wps:wsp in the order the schema requires: cNvPr, cNvSpPr|cNvCnPr, spPr."""
    shape = etree.SubElement(parent, _q("wps:wsp"))
    _sub(shape, "wps:cNvPr", id=str(ids.next_id()), name=name)
    if connector:
        etree.SubElement(shape, _q("wps:cNvCnPr"))
    else:
        shape_properties = etree.SubElement(shape, _q("wps:cNvSpPr"))
        if text_box:
            shape_properties.set("txBox", "1")
    sp_pr = etree.SubElement(shape, _q("wps:spPr"))
    return shape, sp_pr


def _finish_shape(
    shape,
    lines: Optional[Iterable[SceneText]] = None,
    colour: str = "#FFFFFF",
    factor: float = 1.0,
    inset_pt: float = 0.0,
    align: str = "center",
    wrap: str = "none",
) -> etree._Element:
    """Close one wps:wsp with its optional text box and the required bodyPr."""
    lines = list(lines) if lines else []
    if lines:
        text_box = etree.SubElement(shape, _q("wps:txbx"))
        content = etree.SubElement(text_box, _q("w:txbxContent"))
        for line in lines:
            paragraph = etree.SubElement(content, _q("w:p"))
            properties = etree.SubElement(paragraph, _q("w:pPr"))
            spacing = _sub(properties, "w:spacing", **{"w:before": "0", "w:after": "0"})
            spacing.set(_q("w:line"), "240")
            spacing.set(_q("w:lineRule"), "auto")
            _sub(properties, "w:jc", **{"w:val": align})

            run = etree.SubElement(paragraph, _q("w:r"))
            run_properties = etree.SubElement(run, _q("w:rPr"))
            _sub(
                run_properties,
                "w:rFonts",
                **{"w:ascii": diagram_font(), "w:hAnsi": diagram_font(), "w:cs": diagram_font()},
            )
            if line.bold:
                etree.SubElement(run_properties, _q("w:b"))
            etree.SubElement(run_properties, _q("w:noProof"))
            line_colour = line.color or colour
            _sub(run_properties, "w:color", **{"w:val": line_colour.lstrip("#").upper()})
            half_points = str(max(1, int(round(line.size * factor * 2))))
            _sub(run_properties, "w:sz", **{"w:val": half_points})
            _sub(run_properties, "w:szCs", **{"w:val": half_points})

            text = _sub(run, "w:t")
            text.text = line.text
            if line.text != line.text.strip():
                text.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")

    body = etree.SubElement(shape, _q("wps:bodyPr"))
    if lines:
        for side in ("lIns", "tIns", "rIns", "bIns"):
            body.set(side, str(_emu(inset_pt)))
        body.set("anchor", "ctr")
        body.set("wrap", wrap)
        # Word resizes an unwrapped text shape to its text (the box keeps its
        # top-left corner and shrinks to its longest line). Boxes wrap their
        # text ("square") and every text body says it never autofits.
        etree.SubElement(body, _q("a:noAutofit"))
    return body


def _corner_adj(radius: float, width: float, height: float) -> int:
    """The roundRect adjustment, in 1/100000 of the shorter side, for a corner radius."""
    shorter = max(min(width, height), 1.0)
    return max(0, min(50000, int(round(radius / shorter * 100000))))


def _rounded_adj(width: float, height: float) -> int:
    return _corner_adj(CORNER_RADIUS_PT, width, height)


def _frame_shape(group, ids: DiagramIds, frame: SceneFrame, factor: float) -> None:
    shape, sp_pr = _new_shape(group, ids, f"Boundary {frame.id}")
    _transform(
        sp_pr,
        frame.x * factor,
        frame.y * factor,
        frame.w * factor,
        frame.h * factor,
    )
    if frame.radius:
        _geometry(
            sp_pr,
            "roundRect",
            _corner_adj(frame.radius, frame.w, frame.h),
        )
    else:
        _geometry(sp_pr, "rect")
    if frame.fill:
        _solid_fill(sp_pr, frame.fill)
    else:
        _no_fill(sp_pr)
    _outline(
        sp_pr,
        frame_stroke(frame),
        dash="dash" if frame.style == "dashed" else None,
        width=frame.stroke_width,
    )
    _finish_shape(shape)


def _frame_divider(group, ids: DiagramIds, frame: SceneFrame, factor: float) -> None:
    """The header column line of a lane or of a left-header label."""
    x = frame.x + LANE_HEADER_W
    shape, sp_pr = _new_shape(group, ids, f"Boundary {frame.id} header", connector=True)
    _transform(sp_pr, x * factor, frame.y * factor, 0.0, frame.h * factor)
    _geometry(sp_pr, "straightConnector1")
    _outline(sp_pr, frame_stroke(frame), width=frame.stroke_width)
    _finish_shape(shape)


def _queue_markers(group, ids: DiagramIds, box: SceneBox, factor: float) -> None:
    """Three short white strokes at the right edge, as the SVG draws a queue."""
    marker_x = box.x + box.w - 14
    for offset in (-5.0, 0.0, 5.0):
        y = box.y + box.h / 2 + offset
        shape, sp_pr = _new_shape(group, ids, "Queue marker", connector=True)
        _transform(sp_pr, marker_x * factor, y * factor, 8.0 * factor, 0.0)
        _geometry(sp_pr, "straightConnector1")
        _outline(sp_pr, box.chrome_color or "#FFFFFF")
        _finish_shape(shape)


def _bucket_geometry(
    sp_pr,
    width: float,
    height: float,
    inset: float,
    radius: float,
    sites: Sequence[Tuple[float, float]],
) -> None:
    """An object-store bucket as one freeform, so its rims move with it.

    The body narrows from the full-width top rim to a bottom rim ``inset``
    narrower on each side. The top rim is a second path filled a little
    lighter, and the back half of the bottom rim is a stroke-only path.
    """
    geometry = _custom_geometry_head(sp_pr, sites, width, height)
    path_list = etree.SubElement(geometry, _q("a:pathLst"))
    w, h, r = str(_emu(width)), str(_emu(height)), _emu(radius)
    top_half = str(_emu(width / 2))
    bottom_half = str(_emu(width / 2 - inset))

    body = _sub(path_list, "a:path", w=w, h=h)
    move = etree.SubElement(body, _q("a:moveTo"))
    _sub(move, "a:pt", x="0", y=str(r))
    line = etree.SubElement(body, _q("a:lnTo"))
    _sub(line, "a:pt", x=str(_emu(inset)), y=str(_emu(height) - r))
    _sub(body, "a:arcTo", wR=bottom_half, hR=str(r), stAng="10800000", swAng="-10800000")
    line = etree.SubElement(body, _q("a:lnTo"))
    _sub(line, "a:pt", x=w, y=str(r))
    _sub(body, "a:arcTo", wR=top_half, hR=str(r), stAng="0", swAng="-10800000")
    etree.SubElement(body, _q("a:close"))

    rim = _sub(path_list, "a:path", w=w, h=h, fill="lighten")
    move = etree.SubElement(rim, _q("a:moveTo"))
    _sub(move, "a:pt", x="0", y=str(r))
    _sub(rim, "a:arcTo", wR=top_half, hR=str(r), stAng="10800000", swAng="21600000")
    etree.SubElement(rim, _q("a:close"))

    back = _sub(path_list, "a:path", w=w, h=h, fill="none")
    move = etree.SubElement(back, _q("a:moveTo"))
    _sub(move, "a:pt", x=str(_emu(inset)), y=str(_emu(height) - r))
    _sub(back, "a:arcTo", wR=bottom_half, hR=str(r), stAng="10800000", swAng="10800000")


def _decoration_shape(
    group, ids: DiagramIds, box: SceneBox, item: SceneDecoration, factor: float, number: int
) -> None:
    """One small primitive the layout put over a box, in Word's own shapes."""
    if item.kind == "text":
        _label_shape(
            group,
            ids,
            (SceneText(item.text, item.size, item.bold),),
            item.x + item.w / 2,
            item.y + item.h / 2,
            item.fill or "#FFFFFF",
            factor,
            align=item.align,
            fill=False,
            name=f"Element {box.id} glyph {number}",
        )
        return
    shape, sp_pr = _new_shape(
        group,
        ids,
        f"Element {box.id} decoration {number}",
        connector=item.kind == "line",
    )
    if item.kind == "line":
        _transform(sp_pr, item.x * factor, item.y * factor, item.w * factor, item.h * factor)
        _geometry(sp_pr, "straightConnector1")
        _outline(sp_pr, item.stroke or "#FFFFFF", width=item.stroke_width)
    else:
        _transform(sp_pr, item.x * factor, item.y * factor, item.w * factor, item.h * factor)
        _geometry(sp_pr, "ellipse" if item.kind == "ellipse" else "rect")
        if item.fill:
            _solid_fill(sp_pr, item.fill)
        else:
            _no_fill(sp_pr)
        _outline(
            sp_pr,
            item.stroke,
            width=item.stroke_width if item.stroke else 1.0,
        )
    _finish_shape(shape)


def _box_sites(box: SceneBox) -> Dict[str, Tuple[float, float]]:
    """The connection sites of a drawn box, in scene units, in its own list order.

    Every shape has top, left, bottom and right. An ellipse or circle also has
    the four diagonal sites the preset lists, so a diagonal arrow can glue
    where it meets the curve instead of crossing to a side.
    """
    x, y, w, h = box.x, box.y, box.w, box.h
    if box.shape == "circle":
        side = min(w, h)
        x += (w - side) / 2
        y += (h - side) / 2
        w = h = side
    if box.shape in ("ellipse", "circle"):
        cx, cy, dx, dy = x + w / 2, y + h / 2, w / 2 * math.sqrt(0.5), h / 2 * math.sqrt(0.5)
        return {
            "top": (cx, y),
            "top-left": (cx - dx, cy - dy),
            "left": (x, cy),
            "bottom-left": (cx - dx, cy + dy),
            "bottom": (cx, y + h),
            "bottom-right": (cx + dx, cy + dy),
            "right": (x + w, cy),
            "top-right": (cx + dx, cy - dy),
        }
    top = y
    left = right_inset = 0.0
    if box.shape == "folder":
        top = y + min(8.0, h * 0.14)
    elif box.shape == "bucket":
        left = right_inset = min(10.0, w * 0.12) / 2
    return {
        "top": (x + w / 2, top),
        "left": (x + left, y + h / 2),
        "bottom": (x + w / 2, y + h),
        "right": (x + w - right_inset, y + h / 2),
    }


# Where each site sits in the shape's own list. Preset rectangles, rounded
# rectangles and diamonds list top, left, bottom, right; the preset ellipse
# lists eight sites from the top going anticlockwise (checked against the
# preset definitions LibreOffice ships); the freeforms (cylinder, folder,
# bucket, store) list the four sides themselves.
_RECT_SITE_INDEX = {"top": 0, "left": 1, "bottom": 2, "right": 3}
_ELLIPSE_SITE_INDEX = {
    "top": 0,
    "top-left": 1,
    "left": 2,
    "bottom-left": 3,
    "bottom": 4,
    "bottom-right": 5,
    "right": 6,
    "top-right": 7,
}


def _site_index(box: SceneBox, side: str) -> int:
    if box.shape in ("ellipse", "circle"):
        return _ELLIPSE_SITE_INDEX[side]
    return _RECT_SITE_INDEX[side]


def _local_sites(box: SceneBox, factor: float) -> Tuple[Tuple[float, float], ...]:
    """The four sites relative to the box's own top-left corner, in points."""
    sites = _box_sites(box)
    return tuple(
        ((sites[side][0] - box.x) * factor, (sites[side][1] - box.y) * factor)
        for side in ("top", "left", "bottom", "right")
    )


def _box_shape(group, ids: DiagramIds, box: SceneBox, factor: float) -> etree._Element:
    """Draw one element and return its main shape (the one connectors glue to)."""
    x, y, w, h = box.x, box.y, box.w, box.h
    if box.shape == "circle":
        side = min(w, h)
        x += (w - side) / 2
        y += (h - side) / 2
        w = h = side
    width, height = w * factor, h * factor
    shape, sp_pr = _new_shape(group, ids, f"Element {box.id}")
    _transform(sp_pr, x * factor, y * factor, width, height)
    if box.shape == "can":
        _cylinder_geometry(
            sp_pr, width, height, can_cap_height(box.h, box.compact) / 2 * factor
        )
    elif box.shape in ("round", "queue", "web-browser", "mobile-app", "terminal"):
        _geometry(sp_pr, "roundRect", _rounded_adj(w, h))
    elif box.shape in ("ellipse", "circle"):
        _geometry(sp_pr, "ellipse")
    elif box.shape == "diamond":
        _geometry(sp_pr, "diamond")
    elif box.shape == "store":
        _custom_geometry(
            sp_pr,
            ((width, 0.0), (0.0, 0.0), (0.0, height), (width, height)),
            width,
            height,
            filled=False,
            sites=_local_sites(box, factor),
        )
    elif box.shape == "folder":
        tab = min(w * 0.42, 46.0) * factor
        tab_h = min(8.0, h * 0.14) * factor
        _custom_geometry(
            sp_pr,
            (
                (0.0, 0.0),
                (tab, 0.0),
                (tab + 6.0 * factor, tab_h),
                (width, tab_h),
                (width, height),
                (0.0, height),
            ),
            width,
            height,
            closed=True,
            sites=_local_sites(box, factor),
        )
    elif box.shape == "bucket":
        _bucket_geometry(
            sp_pr,
            width,
            height,
            min(10.0, w * 0.12) * factor,
            min(10.0, h * 0.16) * factor,
            _local_sites(box, factor),
        )
    else:
        _geometry(sp_pr, "rect")
    if box.shape == "store":
        _no_fill(sp_pr)
    elif box.fill and box.fill.lower() != "none":
        _solid_fill(sp_pr, box.fill)
    else:
        _no_fill(sp_pr)
    if box.stroke and box.stroke.lower() != "none":
        _outline(sp_pr, box.stroke, width=box.stroke_width)
    else:
        _outline(sp_pr, None, width=box.stroke_width)
    if box.text and not box.label_below:
        # The text stays inside the box, so it moves with it. Wrapping is on:
        # Word shrinks an unwrapped text shape to its text. The lines are
        # already wrapped to the box, so Word does not break them again.
        # A diamond's inscribed text area is narrow; dropping the pad lets a
        # short label stay on one line, as it does in SVG and PowerPoint.
        inset = 0.0 if box.shape == "diamond" else TEXT_PAD * factor
        body = _finish_shape(
            shape, box.text, box_text_color(box), factor, inset, wrap="square"
        )
        # Centre the block where the SVG does (below a cylinder's cap): a
        # centred text area moves by half of any extra top inset.
        block_height = sum(line.size * LINE_HEIGHT for line in box.text)
        shift = box_text_center(box, block_height) - (box.y + box.h / 2)
        if shift > 0:
            body.set("tIns", str(_emu(inset + 2 * shift * factor)))
    else:
        _finish_shape(shape)
    if box.text and box.label_below:
        block_height = sum(line.size * LINE_HEIGHT for line in box.text)
        _label_shape(
            group,
            ids,
            box.text,
            box.x + box.w / 2,
            box.y + box.h + 2 + block_height / 2,
            box_text_color(box),
            factor,
            fill=False,
        )
    if box.shape == "queue":
        _queue_markers(group, ids, box, factor)
    for number, item in enumerate(box.decorations, start=1):
        _decoration_shape(group, ids, box, item, factor, number)
    return shape


def _image_part(document, data: bytes, extension: str, content_type: str, sha256: str):
    """One media part named after the icon's hash, related to the document.

    The same icon used twice shares one part, so the package never stores the
    artwork twice and the bytes do not depend on the drawing order.
    """
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    from docx.opc.packuri import PackURI
    from docx.parts.image import ImagePart

    partname = PackURI(f"/word/media/icon-{sha256[:16]}.{extension}")
    for part in document.part.package.iter_parts():
        if part.partname == partname:
            return part
    part = ImagePart(partname, content_type, data)
    document.part.relate_to(part, RT.IMAGE)
    return part


def _icon_picture(
    group,
    ids: DiagramIds,
    icon: SceneIcon,
    factor: float,
    document=None,
) -> None:
    """Draw one icon as an SVG picture with its PNG fallback, as Word writes it.

    Word needs the raster fallback to print reliably; without one the icon is
    skipped (the scene already carries the warning). The aspect ratio is kept by
    the picture box, never by cropping the artwork.
    """
    if document is None or icon.icon.png is None:
        return
    tile = icon_tile_rect(icon)
    if tile is not None:
        tile_shape, tile_properties = _new_shape(group, ids, "Icon tile")
        _transform(
            tile_properties,
            tile[0] * factor,
            tile[1] * factor,
            tile[2] * factor,
            tile[3] * factor,
        )
        _geometry(
            tile_properties,
            "roundRect",
            _corner_adj(ICON_TILE_RADIUS, tile[2], tile[3]),
        )
        _solid_fill(tile_properties, "#FFFFFF")
        _outline(tile_properties, None)
        _finish_shape(tile_shape)
    if icon.dashed:
        outline_shape, outline_properties = _new_shape(group, ids, "Icon outline")
        _transform(
            outline_properties,
            (icon.x - 2) * factor,
            (icon.y - 2) * factor,
            (icon.width + 4) * factor,
            (icon.height + 4) * factor,
        )
        _geometry(
            outline_properties,
            "roundRect",
            _corner_adj(ICON_TILE_RADIUS, icon.width + 4, icon.height + 4),
        )
        _no_fill(outline_properties)
        _outline(outline_properties, "#8A8886", dash="dash")
        _finish_shape(outline_shape)
    svg_part = _image_part(
        document, icon.icon.svg, "svg", "image/svg+xml", icon.icon.sha256
    )
    png_sha = hashlib.sha256(icon.icon.png).hexdigest()
    png_part = _image_part(document, icon.icon.png, "png", "image/png", png_sha)
    from docx.opc.constants import RELATIONSHIP_TYPE as RT

    svg_rid = document.part.relate_to(svg_part, RT.IMAGE)
    png_rid = document.part.relate_to(png_part, RT.IMAGE)

    picture = etree.SubElement(
        group,
        _q("pic:pic"),
        nsmap={"pic": _NS["pic"], "r": _NS["r"]},
    )
    properties = _sub(picture, "pic:nvPicPr")
    _sub(properties, "pic:cNvPr", id=str(ids.next_id()), name=f"Icon {icon.icon.id}")
    _sub(properties, "pic:cNvPicPr")
    fill = _sub(picture, "pic:blipFill")
    blip = _sub(fill, "a:blip", **{"r:embed": png_rid})
    extensions = etree.SubElement(blip, _q("a:extLst"))
    extension = _sub(extensions, "a:ext", uri=_SVG_BLIP_URI)
    svg_blip = etree.SubElement(
        extension, f"{{{_ASVG_NS}}}svgBlip", nsmap={"asvg": _ASVG_NS}
    )
    svg_blip.set(_q("r:embed"), svg_rid)
    stretch = etree.SubElement(fill, _q("a:stretch"))
    etree.SubElement(stretch, _q("a:fillRect"))

    shape_properties = _sub(picture, "pic:spPr")
    transform = _sub(shape_properties, "a:xfrm")
    _sub(
        transform,
        "a:off",
        x=str(_emu(icon.x * factor)),
        y=str(_emu(icon.y * factor)),
    )
    _sub(
        transform,
        "a:ext",
        cx=str(_emu(icon.width * factor)),
        cy=str(_emu(icon.height * factor)),
    )
    geometry = _sub(shape_properties, "a:prstGeom", prst="rect")
    etree.SubElement(geometry, _q("a:avLst"))


def _circle_shape(
    group,
    ids: DiagramIds,
    circle: SceneCircle,
    factor: float,
    name: str = "Person head",
) -> None:
    diameter = circle.r * 2
    shape, sp_pr = _new_shape(group, ids, name)
    _transform(
        sp_pr,
        (circle.cx - circle.r) * factor,
        (circle.cy - circle.r) * factor,
        diameter * factor,
        diameter * factor,
    )
    _geometry(sp_pr, "ellipse")
    _solid_fill(sp_pr, circle.fill)
    _outline(sp_pr, circle.stroke, width=circle.stroke_width)
    _finish_shape(shape)


def _line_shape(group, ids: DiagramIds, line: SceneLine, factor: float) -> etree._Element:
    dash = {"dashed": "dash", "dotted": "sysDot"}.get(line_dash(line))
    if line.points:
        points = [(x * factor, y * factor) for x, y in line_points(line)]
        left = min(x for x, _ in points)
        top = min(y for _, y in points)
        width = max(x for x, _ in points) - left
        height = max(y for _, y in points) - top
        shape, sp_pr = _new_shape(group, ids, "Relation")
        _transform(sp_pr, left, top, width, height)
        _custom_geometry(
            sp_pr,
            ((x - left, y - top) for x, y in points),
            width,
            height,
        )
        _outline(
            sp_pr, line_stroke(line), dash=dash, arrow=line.arrow,
            both_ends=line.bidirectional, width=line.stroke_width,
        )
        _finish_shape(shape)
        return shape

    shape, sp_pr = _new_shape(group, ids, "Relation", connector=True)
    x = min(line.x1, line.x2) * factor
    y = min(line.y1, line.y2) * factor
    _transform(
        sp_pr,
        x,
        y,
        abs(line.x2 - line.x1) * factor,
        abs(line.y2 - line.y1) * factor,
        flip_h=line.x1 > line.x2,
        flip_v=line.y1 > line.y2,
    )
    _geometry(sp_pr, "straightConnector1")
    _outline(
        sp_pr, line_stroke(line), dash=dash, arrow=line.arrow,
        both_ends=line.bidirectional, width=line.stroke_width,
    )
    _finish_shape(shape)
    return shape


def _label_size(lines: Iterable[SceneText]) -> Tuple[float, float]:
    """Width and height of a stacked label block, as the SVG draws it."""
    lines = list(lines)
    widest = max((len(line.text) * line.size * 0.55 for line in lines), default=0.0)
    height = sum(line.size * LINE_HEIGHT for line in lines)
    return widest + 4.0, height + 2.0


def _label_shape(
    group,
    ids: DiagramIds,
    lines: Iterable[SceneText],
    centre_x: float,
    centre_y: float,
    colour: str,
    factor: float,
    align: str = "center",
    fill: bool = True,
    fill_color: str = "#FFFFFF",
    name: str = "Label",
) -> None:
    lines = list(lines)
    width, height = _label_size(lines)
    shape, sp_pr = _new_shape(group, ids, name, text_box=True)
    _transform(
        sp_pr,
        (centre_x - width / 2) * factor,
        (centre_y - height / 2) * factor,
        width * factor,
        height * factor,
    )
    _geometry(sp_pr, "rect")
    if fill:
        _solid_fill(sp_pr, fill_color)
    else:
        _no_fill(sp_pr)
    _outline(sp_pr, None)
    _finish_shape(shape, lines, colour, factor, 0.0, align=align)


def _relation_label_shape(group, ids: DiagramIds, line: SceneLine, factor: float) -> None:
    if not line.label or line.marker:
        return
    centre_x, centre_y = line_label_center(line)
    _label_shape(
        group,
        ids,
        line.label,
        centre_x,
        centre_y,
        DIAGRAM_STYLES["relation"]["text"],
        factor,
    )


def _pill_shape(group, ids: DiagramIds, pill: ScenePill, factor: float) -> None:
    """A technology pill: a rounded rectangle with its one text line."""
    shape, sp_pr = _new_shape(group, ids, "Technology pill", text_box=True)
    _transform(
        sp_pr,
        pill.x * factor,
        pill.y * factor,
        pill.w * factor,
        pill.h * factor,
    )
    _geometry(
        sp_pr, "roundRect", _corner_adj(pill.radius or pill.h / 2, pill.w, pill.h)
    )
    _solid_fill(sp_pr, pill.fill)
    _outline(sp_pr, pill.stroke, width=1.0)
    _finish_shape(shape, (pill.text,), PILL_TEXT_COLOR, factor, PILL_PAD_X * factor)


def _marker_shape(group, ids: DiagramIds, line: SceneLine, factor: float) -> None:
    """The numbered circle that replaced a relation label."""
    if not line.marker:
        return
    centre_x, centre_y = line_label_center(line)
    _circle_shape(
        group,
        ids,
        SceneCircle(
            cx=centre_x,
            cy=centre_y,
            r=MARKER_RADIUS,
            fill=line.marker_fill or MARKER_FILL,
            stroke=line.marker_stroke or MARKER_STROKE,
        ),
        factor,
        name=f"Relation marker {line.marker}",
    )
    _label_shape(
        group,
        ids,
        (SceneText(str(line.marker), MARKER_TEXT_SIZE, bold=True),),
        centre_x,
        centre_y,
        line.marker_text_color or MARKER_TEXT_COLOR,
        factor,
        fill=False,
        name=f"Relation marker {line.marker} text",
    )


def _key_shape(group, ids: DiagramIds, key: SceneKey, factor: float) -> None:
    """The numbered key under the figure, drawn left-aligned from its top-left."""
    width = max(
        (text_width(item.text, item.size) for item in key.lines), default=0.0
    )
    _label_shape(
        group,
        ids,
        key.lines,
        key.x + width / 2,
        key.y + key.h / 2,
        DIAGRAM_STYLES["boundary"]["text"],
        factor,
        align="left",
        fill=False,
        name="Diagram key",
    )


def _frame_label_shape(group, ids: DiagramIds, frame: SceneFrame, factor: float) -> None:
    rect = frame_label_rect(frame)
    if rect is None:
        return
    x, y, w, h = rect
    lines = frame_label_lines(frame)
    align = (
        "left"
        if frame.label_position == "left-header" or frame.sublabel
        else "center"
    )
    _label_shape(
        group,
        ids,
        lines,
        x + w / 2,
        y + h / 2,
        frame_label_color(frame),
        factor,
        align,
        fill=True,
        fill_color=frame.label_fill or frame.fill or "#FFFFFF",
    )


def _scene_label_shape(group, ids: DiagramIds, label: SceneLabel, factor: float) -> None:
    """A white label rectangle drawn above frames and lifelines."""
    shape, sp_pr = _new_shape(group, ids, f"Label {label.id}")
    _transform(
        sp_pr,
        label.x * factor,
        label.y * factor,
        label.w * factor,
        label.h * factor,
    )
    _geometry(sp_pr, "rect")
    if label.fill and label.fill.lower() != "none":
        _solid_fill(sp_pr, label.fill)
    else:
        _no_fill(sp_pr)
    _outline(sp_pr, label.stroke, width=label.stroke_width)
    _finish_shape(shape)
    if not label.text:
        return
    # The text goes in its own text box sized to the text, as for boxes.
    width, _ = _label_size(label.text)
    if label.align == "left":
        centre_x = label.x + 2 + width / 2  # text starts 4 pt in, as in the SVG
    else:
        centre_x = label.x + label.w / 2
    _label_shape(
        group,
        ids,
        label.text,
        centre_x,
        label.y + label.h / 2,
        label.text_color,
        factor,
        align="left" if label.align == "left" else "center",
        fill=False,
        name=f"Label {label.id} text",
    )


def _legend_item_shape(
    group,
    ids: DiagramIds,
    item: SceneLegendItem,
    factor: float,
    document=None,
) -> None:
    """One legend entry: its real swatch, then its label."""
    if item.icon is not None:
        _icon_picture(group, ids, item.icon, factor, document)
    if item.swatch is not None:
        _box_shape(group, ids, item.swatch, factor)
    if item.head is not None:
        _circle_shape(group, ids, item.head, factor)
    if item.frame is not None:
        _frame_shape(group, ids, item.frame, factor)
    if item.line is not None:
        _line_shape(group, ids, item.line, factor)
    _label_shape(
        group,
        ids,
        item.text,
        item.text_x + item.text_w / 2,
        item.text_y,
        DIAGRAM_STYLES["boundary"]["text"],
        factor,
        align="left",
        fill=False,
    )


def _group_bounds(group: etree._Element) -> Tuple[int, int, int, int]:
    """The EMU bounding box of the child shapes already drawn into a group."""
    left = top = None
    right = bottom = None
    for shape in group.xpath("./*[local-name()='wsp'] | ./*[local-name()='pic']"):
        xfrm = shape.xpath("./*[local-name()='spPr']/*[local-name()='xfrm']")
        if not xfrm:
            continue
        offset = xfrm[0].xpath("./*[local-name()='off']")[0]
        extent = xfrm[0].xpath("./*[local-name()='ext']")[0]
        x = int(offset.get("x"))
        y = int(offset.get("y"))
        x2 = x + int(extent.get("cx"))
        y2 = y + int(extent.get("cy"))
        left = x if left is None else min(left, x)
        top = y if top is None else min(top, y)
        right = x2 if right is None else max(right, x2)
        bottom = y2 if bottom is None else max(bottom, y2)
    if left is None:
        return 0, 0, 1, 1
    return left, top, right, bottom


def _nearest_side(point: Tuple[float, float], box: SceneBox) -> str:
    """The site nearest a scene endpoint (ties: the shape's list order)."""
    sites = _box_sites(box)
    order = list(sites)
    return min(
        order,
        key=lambda side: (
            math.hypot(point[0] - sites[side][0], point[1] - sites[side][1]),
            order.index(side),
        ),
    )


def _touches(point: Tuple[float, float], box: SceneBox, slack: float = 2.0) -> bool:
    """Whether a line endpoint lies on (or within ``slack`` of) a box."""
    return (
        box.x - slack <= point[0] <= box.x + box.w + slack
        and box.y - slack <= point[1] <= box.y + box.h + slack
    )


def _gluable(line: SceneLine, source: Optional[SceneBox], target: Optional[SceneBox]) -> bool:
    """Whether a relation's ends are on its two boxes, so Word can glue them.

    A line marked ``glued`` qualifies. A data-flow line is marked unglued
    because PowerPoint, with four sites per shape, would send a diagonal
    across a process; Word's ellipse has eight sites, so a line whose ends
    already touch both shapes is glued too. A sequence message ends on a
    lifeline, not on a participant box, and stays free.
    """
    if source is None or target is None or line.parallel or line.free:
        return False
    if line.glued:
        return True
    return _touches((line.x1, line.y1), source) and _touches((line.x2, line.y2), target)


def _glued_line(
    line: SceneLine, boxes: Dict[str, SceneBox]
) -> Optional[Tuple[SceneLine, str, str]]:
    """The site-to-site version of a straight relation, as PowerPoint glues it.

    Returns ``None`` for a line that keeps its scene geometry: elbows, parallel
    pairs, lines whose ends are not on their boxes, and a line that would reach
    a person from above (the head sits over the body's top site).
    """
    source = boxes.get(line.source)
    target = boxes.get(line.target)
    if line.points or not _gluable(line, source, target):
        return None
    start = _nearest_side((line.x1, line.y1), source)
    end = _nearest_side((line.x2, line.y2), target)
    if (source.kind == "person" and start == "top") or (target.kind == "person" and end == "top"):
        return None
    (x1, y1), (x2, y2) = _box_sites(source)[start], _box_sites(target)[end]
    return dataclasses.replace(line, x1=x1, y1=y1, x2=x2, y2=y2), start, end


def _elbow_through_sites(
    line: SceneLine, source: SceneBox, target: SceneBox
) -> Optional[Tuple[SceneLine, str, str, bool]]:
    """Re-route a one-bend line that leaves a shape between sites (a decision's
    slanted edge) so it starts on a site and still makes one clean bend.

    A side site leaves horizontally and turns onto the target's top or bottom;
    a top or bottom site leaves vertically and turns onto the target's facing
    side. The nearest start site that gives such a path wins.
    """
    sources = _box_sites(source)
    targets = _box_sites(target)
    start_point = (line.x1, line.y1)
    order = sorted(
        (side for side in ("top", "left", "bottom", "right") if side in sources),
        key=lambda side: math.hypot(
            start_point[0] - sources[side][0], start_point[1] - sources[side][1]
        ),
    )
    centre_x = target.x + target.w / 2
    centre_y = target.y + target.h / 2
    for side in order:
        sx, sy = sources[side]
        if side in ("left", "right"):
            end_side = "top" if centre_y > sy else "bottom"
            ex, ey = targets[end_side]
            ahead = ex > sx if side == "right" else ex < sx
            if ahead and abs(ey - sy) > 0.5:
                corner = (ex, sy)
                horizontal_first = True
                break
        else:
            end_side = "left" if centre_x > sx else "right"
            ex, ey = targets[end_side]
            ahead = ey > sy if side == "bottom" else ey < sy
            if ahead and abs(ex - sx) > 0.5:
                corner = (sx, ey)
                horizontal_first = False
                break
    else:
        return None
    routed = dataclasses.replace(line, x1=sx, y1=sy, x2=ex, y2=ey, points=(corner,))
    return routed, side, end_side, horizontal_first


def _glued_elbow(
    line: SceneLine, boxes: Dict[str, SceneBox]
) -> Optional[Tuple[SceneLine, str, str, bool]]:
    """A one-bend relation that Word can draw as a glued elbow connector.

    Returns ``(line, start_side, end_side, horizontal_first)``. The scene's own
    path is kept when it already runs from a site to a site; a path that leaves
    a shape between sites is re-routed through sites. Otherwise ``None``.
    """
    source = boxes.get(line.source)
    target = boxes.get(line.target)
    if len(line.points) != 1 or not _gluable(line, source, target):
        return None
    (bx, by) = line.points[0]
    start, end = (line.x1, line.y1), (line.x2, line.y2)
    if abs(by - start[1]) < 0.5 and abs(bx - end[0]) < 0.5:
        horizontal_first = True
    elif abs(bx - start[0]) < 0.5 and abs(by - end[1]) < 0.5:
        horizontal_first = False
    else:
        return _elbow_through_sites(line, source, target)
    if abs(end[0] - start[0]) < 0.5 or abs(end[1] - start[1]) < 0.5:
        return None
    start_side = _nearest_side(start, source)
    end_side = _nearest_side(end, target)
    for point, box, side in ((start, source, start_side), (end, target, end_side)):
        site = _box_sites(box)[side]
        if math.hypot(point[0] - site[0], point[1] - site[1]) > 1.0:
            return _elbow_through_sites(line, source, target)
    return line, start_side, end_side, horizontal_first


def _elbow_shape(
    group, ids: DiagramIds, line: SceneLine, factor: float, horizontal_first: bool
) -> etree._Element:
    """A one-bend relation as Word's elbow connector (bentConnector2).

    The preset runs right along the top, then down the right side. A
    horizontal-first path from start to end is that preset, flipped as needed.
    A vertical-first path is the horizontal-first path from end to start, so it
    is drawn reversed with the arrow at the path's start.
    """
    (sx, sy), (ex, ey) = (line.x1, line.y1), (line.x2, line.y2)
    reverse = not horizontal_first
    if reverse:
        (sx, sy), (ex, ey) = (ex, ey), (sx, sy)
    shape, sp_pr = _new_shape(group, ids, "Relation", connector=True)
    _transform(
        sp_pr,
        min(sx, ex) * factor,
        min(sy, ey) * factor,
        abs(ex - sx) * factor,
        abs(ey - sy) * factor,
        flip_h=sx > ex,
        flip_v=sy > ey,
    )
    _geometry(sp_pr, "bentConnector2")
    _outline(
        sp_pr,
        line_stroke(line),
        dash={"dashed": "dash", "dotted": "sysDot"}.get(line_dash(line)),
        arrow=line.arrow,
        both_ends=line.bidirectional,
        width=line.stroke_width,
        reverse=reverse,
    )
    _finish_shape(shape)
    return shape


def _glue(shape: etree._Element, start: Tuple[int, int], end: Tuple[int, int]) -> None:
    """Attach a connector's ends to two shapes' connection sites (id, index)."""
    properties = shape.find(_q("wps:cNvCnPr"))
    _sub(properties, "a:stCxn", id=str(start[0]), idx=str(start[1]))
    _sub(properties, "a:endCxn", id=str(end[0]), idx=str(end[1]))


def _canvas_bounds(canvas: etree._Element) -> Tuple[int, int, int, int]:
    """The EMU bounding box of the shapes drawn into the canvas."""
    return _group_bounds(canvas)


def _canvas_shape(
    ids: DiagramIds,
    scene: Scene,
    factor: float,
    name: str,
    descr: str,
    document_id: int,
    document=None,
) -> etree._Element:
    """The whole diagram as one inline Word drawing canvas.

    A canvas (not a group) is where Word keeps connectors glued: every straight
    relation is attached to its source and target connection sites, so it
    follows a box the reader drags. Box text sits inside its box and moves
    with it.
    """
    drawing = etree.Element(_q("w:drawing"), nsmap=_NSMAP)
    inline = _sub(drawing, "wp:inline")
    inline.set("distT", "0")
    inline.set("distB", "0")
    inline.set("distL", "0")
    inline.set("distR", "0")
    extent = _sub(inline, "wp:extent", cx="1", cy="1")
    _sub(inline, "wp:effectExtent", l="0", t="0", r="0", b="0")
    doc_pr = _sub(inline, "wp:docPr", id=str(document_id), name=name)
    doc_pr.set("descr", descr)
    etree.SubElement(inline, _q("wp:cNvGraphicFramePr"))

    graphic = etree.SubElement(inline, _q("a:graphic"))
    data = _sub(graphic, "a:graphicData", uri=_GRAPHIC_DATA_CANVAS)
    canvas = etree.SubElement(data, _q("wpc:wpc"))
    etree.SubElement(canvas, _q("wpc:bg"))
    etree.SubElement(canvas, _q("wpc:whole"))

    for scene_frame in scene.frames:
        _frame_shape(canvas, ids, scene_frame, factor)
        if scene_frame.label_position == "left-header":
            _frame_divider(canvas, ids, scene_frame, factor)

    # Boxes get their ids first, so connectors can name them, but are drawn
    # after the lines, as in the SVG.
    holder = etree.Element("holder")
    box_ids: Dict[str, int] = {}
    boxes: Dict[str, SceneBox] = {}
    for box in scene.boxes:
        shape = _box_shape(holder, ids, box, factor)
        box_ids[box.id] = int(shape.find(_q("wps:cNvPr")).get("id"))
        boxes[box.id] = box

    drawn_lines: List[SceneLine] = []
    for line in scene.lines:
        elbow = _glued_elbow(line, boxes)
        if elbow is not None:
            line, start, end, horizontal_first = elbow
            connector = _elbow_shape(canvas, ids, line, factor, horizontal_first)
            first, last = (line.source, start), (line.target, end)
            if not horizontal_first:
                first, last = last, first
            _glue(
                connector,
                (box_ids[first[0]], _site_index(boxes[first[0]], first[1])),
                (box_ids[last[0]], _site_index(boxes[last[0]], last[1])),
            )
            drawn_lines.append(line)
            continue
        glued = _glued_line(line, boxes)
        if glued is None:
            _line_shape(canvas, ids, line, factor)
            drawn_lines.append(line)
            continue
        site_line, start, end = glued
        connector = _line_shape(canvas, ids, site_line, factor)
        _glue(
            connector,
            (box_ids[line.source], _site_index(boxes[line.source], start)),
            (box_ids[line.target], _site_index(boxes[line.target], end)),
        )
        drawn_lines.append(site_line)
    canvas.extend(list(holder))

    for icon in scene.icons:
        _icon_picture(canvas, ids, icon, factor, document)

    for circle in scene.circles:
        _circle_shape(canvas, ids, circle, factor)
    # Labels last, so no shape can cover them; the order matches the SVG.
    for pill in scene.pills:
        _pill_shape(canvas, ids, pill, factor)
    for line in drawn_lines:
        _relation_label_shape(canvas, ids, line, factor)
        _marker_shape(canvas, ids, line, factor)
    for scene_frame in scene.frames:
        if scene_frame.label_position != "none":
            _frame_label_shape(canvas, ids, scene_frame, factor)
    for label in scene.labels:
        _scene_label_shape(canvas, ids, label, factor)
    if scene.key is not None:
        _key_shape(canvas, ids, scene.key, factor)
    if scene.legend is not None:
        for number, item in enumerate(scene.legend.items, start=1):
            start_index = len(canvas)
            _legend_item_shape(canvas, ids, item, factor, document)
            for child in canvas[start_index:]:
                shape_name = child.find(_q("wps:cNvPr"))
                if shape_name is not None:
                    shape_name.set("name", f"Diagram legend {number}: {shape_name.get('name')}")

    # Canvas children are placed from the canvas's top-left corner: move every
    # shape so the drawn bounds start at 0,0 and size the canvas to them.
    left, top, right, bottom = _canvas_bounds(canvas)
    for offset in canvas.xpath(
        "./*[local-name()='wsp']/*[local-name()='spPr']/*[local-name()='xfrm']/*[local-name()='off']"
        " | ./*[local-name()='pic']/*[local-name()='spPr']/*[local-name()='xfrm']/*[local-name()='off']"
    ):
        offset.set("x", str(int(offset.get("x")) - left))
        offset.set("y", str(int(offset.get("y")) - top))
    extent.set("cx", str(max(1, right - left)))
    extent.set("cy", str(max(1, bottom - top)))
    return drawing


def add_scene_paragraph(
    builder_or_doc,
    paragraph,
    scene: Scene,
    max_width_pt: float,
    max_height_pt: Optional[float] = None,
) -> None:
    """Draw ``scene`` as one inline drawing canvas inside ``paragraph``.

    ``builder_or_doc`` owns the id counter (a ``_DocxBuilder``) or is the document
    itself. The scene is scaled down to ``max_width_pt`` and, when given,
    ``max_height_pt``, never up, keeping its aspect ratio.
    """
    factor = 1.0
    if scene.width > 0 and max_width_pt > 0 and scene.width > max_width_pt:
        factor = max_width_pt / scene.width
    if max_height_pt is not None and scene.height > 0 and scene.height * factor > max_height_pt:
        factor = max_height_pt / scene.height

    ids = _ids_for(builder_or_doc)
    document_id = ids.next_id()
    drawing = _canvas_shape(
        ids,
        scene,
        factor,
        name=f"Diagram {ids.next_diagram_number()}",
        descr=scene_description(scene),
        document_id=document_id,
        document=getattr(builder_or_doc, "doc", builder_or_doc),
    )
    run = paragraph.add_run()
    run._r.append(drawing)


def diagram_font() -> str:
    from docforge.diagrams.host import current_tokens, platform_data
    family = current_tokens().type.docx_display_family
    return family if family != platform_data()["type"]["docx_display_family"] else DIAGRAM_FONT
