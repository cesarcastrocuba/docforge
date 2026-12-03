"""Draw a laid-out Scene with native PowerPoint shapes and connectors.

The layout is reused unchanged: this emitter only scales the scene into a slide
region and maps every box, frame, line and label to the closest preset shape.
"""

from __future__ import annotations

import math
from typing import Dict, Optional, Sequence, Tuple

from lxml import etree
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.opc.packuri import PackURI
from pptx.oxml.ns import qn
from pptx.oxml.shapes.picture import CT_Picture
from pptx.parts.image import ImagePart
from pptx.util import Emu, Pt

from docforge.diagrams.layout import (
    CAN_CAP_RY,
    can_radius,
    CHAR_WIDTH_FACTOR,
    DIAGRAM_STYLES,
    ICON_TILE_RADIUS,
    LABEL_BELOW_WIDTH,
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
    SceneDecoration,
    SceneFrame,
    SceneKey,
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
    icon_tile_rect,
    line_dash,
    line_label_center,
    line_points,
    line_stroke,
    scene_min_font_size as layout_min_font_size,
    text_width,
)

EMU_PER_PT = 12700
CORNER_RADIUS_PT = 6.0
MIN_DIAGRAM_FONT_PT = 8.0
_SVG_BLIP_URI = "{96DAC541-7B7A-43D3-8B79-37D633B846F1}"
_ASVG_NS = "http://schemas.microsoft.com/office/drawing/2016/SVG/main"

# Connection sites of a rectangular preset, in the order DrawingML uses.
SITE_TOP, SITE_LEFT, SITE_BOTTOM, SITE_RIGHT = 0, 1, 2, 3

_BOX_SHAPES = {
    "rect": MSO_SHAPE.RECTANGLE,
    "round": MSO_SHAPE.ROUNDED_RECTANGLE,
    "can": MSO_SHAPE.CAN,
    "queue": MSO_SHAPE.ROUNDED_RECTANGLE,
    "ellipse": MSO_SHAPE.OVAL,
    "circle": MSO_SHAPE.OVAL,
    "diamond": MSO_SHAPE.DIAMOND,
    "store": MSO_SHAPE.RECTANGLE,
    "node": MSO_SHAPE.RECTANGLE,
    "web-browser": MSO_SHAPE.ROUNDED_RECTANGLE,
    "mobile-app": MSO_SHAPE.ROUNDED_RECTANGLE,
    "terminal": MSO_SHAPE.ROUNDED_RECTANGLE,
    "folder": MSO_SHAPE.RECTANGLE,
    "bucket": MSO_SHAPE.RECTANGLE,
}
FREEFORM_SHAPES = frozenset({"folder", "bucket"})


def _emu(value: float) -> int:
    """Points to EMU, through python-pptx so the rounding matches its shapes."""
    return int(Pt(value))


def _rgb(color: str) -> RGBColor:
    return RGBColor.from_string(color.lstrip("#").upper())


def fit_scale(scene: Scene, region: Tuple[int, int, int, int]) -> float:
    """The factor that fits a scene in a region (in EMU), keeping its aspect ratio."""
    if scene.width <= 0 or scene.height <= 0:
        return 1.0
    width_pt = region[2] / EMU_PER_PT
    height_pt = region[3] / EMU_PER_PT
    return min(width_pt / scene.width, height_pt / scene.height)


def scene_min_font_size(scene: Scene) -> float:
    """The smallest font size the scene draws, in scene points."""
    return layout_min_font_size(scene)


def _origin(scene: Scene, region: Tuple[int, int, int, int], scale: float) -> Tuple[int, int]:
    """Top-left corner of the scaled scene, centred in the region."""
    left = region[0] + (region[2] - _emu(scene.width * scale)) // 2
    top = region[1] + (region[3] - _emu(scene.height * scale)) // 2
    return left, top


def _set_line_width(shape: object, width_pt: float) -> None:
    shape.line.width = Pt(max(width_pt, 0.25))


def _no_theme_effects(shape: object) -> None:
    """Drop the theme style, or LibreOffice draws a drop shadow in the PDF."""
    style = shape._element.find(qn("p:style"))
    if style is not None:
        shape._element.remove(style)
    shape.shadow.inherit = False


def _fill_text(
    text_frame: object,
    lines: Sequence[SceneText],
    scale: float,
    color: str,
    margin_pt: float = 0.0,
    align: object = PP_ALIGN.CENTER,
) -> None:
    """Write the already wrapped lines, one paragraph each, as the scene says."""
    text_frame.word_wrap = False
    text_frame.auto_size = MSO_AUTO_SIZE.NONE
    text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    text_frame.margin_left = Pt(margin_pt)
    text_frame.margin_right = Pt(margin_pt)
    text_frame.margin_top = Pt(margin_pt)
    text_frame.margin_bottom = Pt(margin_pt)
    for position, line in enumerate(lines):
        paragraph = text_frame.paragraphs[0] if position == 0 else text_frame.add_paragraph()
        paragraph.alignment = align
        run = paragraph.add_run()
        run.text = line.text
        run.font.size = Pt(line.size * scale)
        run.font.bold = line.bold
        run.font.color.rgb = _rgb(line.color or color)


def _add_textbox(
    slide: object,
    x: float,
    y: float,
    width: float,
    height: float,
    lines: Sequence[SceneText],
    scale: float,
    left: int,
    top: int,
    color: str,
    fill: Optional[str] = None,
    margin_pt: float = 0.0,
    align: object = PP_ALIGN.CENTER,
) -> object:
    box = slide.shapes.add_textbox(
        Emu(left + _emu(x * scale)),
        Emu(top + _emu(y * scale)),
        Emu(_emu(width * scale)),
        Emu(_emu(height * scale)),
    )
    if fill and fill.lower() != "none":
        box.fill.solid()
        box.fill.fore_color.rgb = _rgb(fill)
    else:
        box.fill.background()
    box.line.fill.background()
    _fill_text(box.text_frame, lines, scale, color, margin_pt, align)
    return box


def _rounded_adjustment(box: SceneBox) -> float:
    """The roundRect adjustment that gives a 6 pt corner at any scale."""
    smaller = min(box.w, box.h)
    if smaller <= 0:
        return 0.0
    return min(0.5, CORNER_RADIUS_PT / smaller)


def _box_bounds(box: SceneBox, scale: float, left: int, top: int) -> Tuple[int, int, int, int]:
    """The drawn shape bounds in EMU, shared by boxes and connector sites."""
    return (
        left + _emu(box.x * scale),
        top + _emu(box.y * scale),
        _emu(box.w * scale),
        _emu(box.h * scale),
    )


def _draw_store_edges(
    slide: object, box: SceneBox, scale: float, left: int, top: int
) -> None:
    """The three open edges of a data store, as plain straight lines."""
    edges = (
        (box.x, box.y, box.x + box.w, box.y),
        (box.x, box.y, box.x, box.y + box.h),
        (box.x, box.y + box.h, box.x + box.w, box.y + box.h),
    )
    for number, (x1, y1, x2, y2) in enumerate(edges, start=1):
        edge = slide.shapes.add_connector(
            MSO_CONNECTOR.STRAIGHT,
            Emu(left + _emu(x1 * scale)),
            Emu(top + _emu(y1 * scale)),
            Emu(left + _emu(x2 * scale)),
            Emu(top + _emu(y2 * scale)),
        )
        edge.name = f"Diagram {box.id} edge {number}"
        edge.line.color.rgb = _rgb(box.stroke)
        _set_line_width(edge, scale * box.stroke_width)
        _no_theme_effects(edge)


def _draw_queue_markers(
    slide: object, box: SceneBox, scale: float, left: int, top: int
) -> None:
    """Three short white strokes at the right edge, as the SVG draws a queue."""
    marker_x = box.x + box.w - 14
    for number, offset in enumerate((-5.0, 0.0, 5.0), start=1):
        y = box.y + box.h / 2 + offset
        marker = slide.shapes.add_connector(
            MSO_CONNECTOR.STRAIGHT,
            Emu(left + _emu(marker_x * scale)),
            Emu(top + _emu(y * scale)),
            Emu(left + _emu((marker_x + 8.0) * scale)),
            Emu(top + _emu(y * scale)),
        )
        marker.name = f"Diagram {box.id} marker {number}"
        marker.line.color.rgb = _rgb(box.chrome_color or "#FFFFFF")
        _set_line_width(marker, scale)
        _no_theme_effects(marker)


def _draw_freeform_box(
    slide: object, box: SceneBox, scale: float, left: int, top: int
) -> Tuple[object, Tuple[int, int, int, int]]:
    """A folder's tab or a bucket's tapered cylinder, as one closed freeform."""
    if box.shape == "folder":
        tab = min(box.w * 0.42, 46.0)
        tab_h = min(8.0, box.h * 0.14)
        corners = (
            (box.x, box.y),
            (box.x + tab, box.y),
            (box.x + tab + 6.0, box.y + tab_h),
            (box.x + box.w, box.y + tab_h),
            (box.x + box.w, box.y + box.h),
            (box.x, box.y + box.h),
        )
    else:
        inset = min(10.0, box.w * 0.12)
        radius = 10.0
        corners = (
            (box.x, box.y + radius),
            (box.x + inset, box.y + box.h - radius),
            (box.x + box.w - inset, box.y + box.h - radius),
            (box.x + box.w, box.y + radius),
            (box.x + box.w, box.y + radius),
            (box.x, box.y + radius),
        )
    points = [
        (left + _emu(x * scale), top + _emu(y * scale)) for x, y in corners
    ]
    builder = slide.shapes.build_freeform(points[0][0], points[0][1], scale=1.0)
    builder.add_line_segments(points[1:], close=True)
    shape = builder.convert_to_shape()
    shape.name = f"Diagram {box.id}"
    shape.fill.solid()
    shape.fill.fore_color.rgb = _rgb(box.fill)
    shape.line.color.rgb = _rgb(box.stroke)
    _set_line_width(shape, scale * box.stroke_width)
    _no_theme_effects(shape)
    if box.shape == "bucket":
        radius = 10.0
        _draw_bucket_rims(slide, box, scale, left, top, radius, inset)
    return shape, _box_bounds(box, scale, left, top)


def _draw_bucket_rims(
    slide: object, box: SceneBox, scale: float, left: int, top: int, radius: float, inset: float
) -> None:
    """The top and bottom curves of an object-store cylinder."""
    rims = (
        (box.x, box.w, 0.0),
        (box.x + inset, box.w - 2 * inset, box.h - 2 * radius),
    )
    for number, (x, width, offset) in enumerate(rims, start=1):
        rim = slide.shapes.add_shape(
            MSO_SHAPE.OVAL,
            Emu(left + _emu(x * scale)),
            Emu(top + _emu((box.y + offset) * scale)),
            Emu(_emu(width * scale)),
            Emu(_emu(2 * radius * scale)),
        )
        rim.name = f"Diagram {box.id} rim {number}"
        rim.fill.solid()
        rim.fill.fore_color.rgb = _rgb(box.fill)
        rim.line.color.rgb = _rgb(box.stroke)
        _set_line_width(rim, scale * box.stroke_width)
        _no_theme_effects(rim)


def _draw_decoration(
    slide: object, box: SceneBox, item: SceneDecoration, scale: float, left: int, top: int, number: int
) -> None:
    """One small primitive the layout put over a box."""
    if item.kind == "line":
        shape = slide.shapes.add_connector(
            MSO_CONNECTOR.STRAIGHT,
            Emu(left + _emu(item.x * scale)),
            Emu(top + _emu(item.y * scale)),
            Emu(left + _emu((item.x + item.w) * scale)),
            Emu(top + _emu((item.y + item.h) * scale)),
        )
    elif item.kind == "rect":
        shape = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE,
            Emu(left + _emu(item.x * scale)),
            Emu(top + _emu(item.y * scale)),
            Emu(_emu(item.w * scale)),
            Emu(_emu(item.h * scale)),
        )
    elif item.kind == "ellipse":
        shape = slide.shapes.add_shape(
            MSO_SHAPE.OVAL,
            Emu(left + _emu(item.x * scale)),
            Emu(top + _emu(item.y * scale)),
            Emu(_emu(item.w * scale)),
            Emu(_emu(item.h * scale)),
        )
    else:
        height = item.size * LINE_HEIGHT + 2.0
        label = _add_textbox(
            slide,
            item.x,
            item.y,
            item.w,
            height,
            (SceneText(item.text, item.size, item.bold),),
            scale,
            left,
            top,
            item.fill or "#FFFFFF",
            margin_pt=0.0,
            align=PP_ALIGN.LEFT if item.align == "left" else PP_ALIGN.CENTER,
        )
        label.name = f"Diagram {box.id} glyph {number}"
        return
    shape.name = f"Diagram {box.id} decoration {number}"
    if item.kind == "line":
        shape.line.color.rgb = _rgb(item.stroke or "#FFFFFF")
        _set_line_width(shape, scale * item.stroke_width)
    else:
        if item.fill:
            shape.fill.solid()
            shape.fill.fore_color.rgb = _rgb(item.fill)
        else:
            shape.fill.background()
        if item.stroke:
            shape.line.color.rgb = _rgb(item.stroke)
            _set_line_width(shape, scale * item.stroke_width)
        else:
            shape.line.fill.background()
    _no_theme_effects(shape)


def _image_part(package, data: bytes, extension: str, content_type: str, sha256: str):
    """One media part named after the icon's hash, shared by every occurrence."""
    partname = PackURI(f"/ppt/media/icon-{sha256[:16]}.{extension}")
    for part in package.iter_parts():
        if part.partname == partname:
            return part
    return ImagePart(
        partname, content_type, package, data, f"icon-{sha256[:16]}.{extension}"
    )


def _icon_picture(
    slide: object, icon: SceneIcon, scale: float, left: int, top: int
) -> Optional[object]:
    """Draw one icon as an SVG picture with its PNG fallback, as PowerPoint does.

    The main ``a:blip`` embed is the PNG, and the ``asvg:svgBlip`` extension
    carries the vector artwork. Without a PNG fallback the icon is skipped; the
    scene already records the warning.
    """
    if icon.icon.png is None:
        return None
    tile = icon_tile_rect(icon)
    if tile is not None:
        tile_shape = slide.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE,
            Emu(left + _emu(tile[0] * scale)),
            Emu(top + _emu(tile[1] * scale)),
            Emu(_emu(tile[2] * scale)),
            Emu(_emu(tile[3] * scale)),
        )
        tile_shape.name = "Icon tile"
        tile_shape.adjustments[0] = min(
            0.5, ICON_TILE_RADIUS / max(min(tile[2], tile[3]), 1.0)
        )
        tile_shape.fill.solid()
        tile_shape.fill.fore_color.rgb = _rgb("#FFFFFF")
        tile_shape.line.fill.background()
        _no_theme_effects(tile_shape)
    if icon.dashed:
        outline = slide.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE,
            Emu(left + _emu((icon.x - 2) * scale)),
            Emu(top + _emu((icon.y - 2) * scale)),
            Emu(_emu((icon.width + 4) * scale)),
            Emu(_emu((icon.height + 4) * scale)),
        )
        outline.name = "Icon outline"
        outline.adjustments[0] = min(
            0.5, ICON_TILE_RADIUS / max(min(icon.width + 4, icon.height + 4), 1.0)
        )
        outline.fill.background()
        outline.line.color.rgb = _rgb("#8A8886")
        outline.line.dash_style = MSO_LINE.DASH
        _set_line_width(outline, scale)
        _no_theme_effects(outline)
    import hashlib

    package = slide.part.package
    png_sha = hashlib.sha256(icon.icon.png).hexdigest()
    png_part = _image_part(package, icon.icon.png, "png", "image/png", png_sha)
    svg_part = _image_part(
        package, icon.icon.svg, "svg", "image/svg+xml", icon.icon.sha256
    )
    png_rid = slide.part.relate_to(png_part, RT.IMAGE)
    svg_rid = slide.part.relate_to(svg_part, RT.IMAGE)
    picture = CT_Picture.new_pic(
        slide.shapes._next_shape_id,
        f"Icon {icon.icon.id}",
        icon.icon.title,
        png_rid,
        left + _emu(icon.x * scale),
        top + _emu(icon.y * scale),
        _emu(icon.width * scale),
        _emu(icon.height * scale),
    )
    blip = picture.blipFill.blip
    extensions = etree.SubElement(blip, qn("a:extLst"))
    extension = etree.SubElement(extensions, qn("a:ext"))
    extension.set("uri", _SVG_BLIP_URI)
    svg_blip = etree.SubElement(
        extension, f"{{{_ASVG_NS}}}svgBlip", nsmap={"asvg": _ASVG_NS}
    )
    svg_blip.set(qn("r:embed"), svg_rid)
    slide.shapes._spTree.append(picture)
    return picture


def _shift_text_below_icon(shape: object, box: SceneBox, scale: float) -> None:
    """Move a centred text block down by half the icon space, as the scene does.

    A spanned cloud element centres its icon and label as one unit instead of
    pinning the icon to the box top; the text then takes the scene's own centre
    (``box_text_center``), so a relation that leaves under the label never
    strikes through it in PowerPoint.
    """
    if box.icon is None:
        return
    if box.spanned:
        block_height = sum(line.size * LINE_HEIGHT for line in box.text)
        shift = box_text_center(box, block_height) - (box.y + box.h / 2)
        shape.text_frame.margin_top = Pt((TEXT_PAD + 2 * shift) * scale)
        return
    space = box.icon.y + box.icon.height - box.y
    shape.text_frame.margin_top = Pt(TEXT_PAD * scale + space * scale)


def _draw_box(
    slide: object, box: SceneBox, scale: float, left: int, top: int
) -> Tuple[object, Tuple[int, int, int, int]]:
    left_emu, top_emu, width_emu, height_emu = _box_bounds(box, scale, left, top)
    if box.shape in FREEFORM_SHAPES:
        shape, bounds = _draw_freeform_box(slide, box, scale, left, top)
        _fill_text(shape.text_frame, box.text, scale, box_text_color(box), TEXT_PAD * scale)
        _shift_text_below_icon(shape, box, scale)
        for number, item in enumerate(box.decorations, start=1):
            _draw_decoration(slide, box, item, scale, left, top, number)
        return shape, bounds
    if box.shape == "circle":
        side = min(width_emu, height_emu)
        left_emu += (width_emu - side) // 2
        top_emu += (height_emu - side) // 2
        width_emu = height_emu = side
    shape = slide.shapes.add_shape(
        _BOX_SHAPES[box.shape],
        Emu(left_emu),
        Emu(top_emu),
        Emu(width_emu),
        Emu(height_emu),
    )
    if box.shape in ("round", "queue"):
        shape.adjustments[0] = _rounded_adjustment(box)
    elif box.shape == "can":
        # Match the SVG cylinder so a relation ends on the cap it draws. Only a
        # compact element uses the flat cap; every other box keeps the
        # historical radius, including a short legend swatch.
        radius = can_radius(box.h, True) if box.compact else CAN_CAP_RY
        shape.adjustments[0] = min(0.5, radius / (min(box.w, box.h) or 1.0))
    shape.name = f"Diagram {box.id}"
    if box.shape == "store":
        shape.fill.background()
        shape.line.fill.background()
    else:
        if box.fill and box.fill.lower() != "none":
            shape.fill.solid()
            shape.fill.fore_color.rgb = _rgb(box.fill)
        else:
            shape.fill.background()
        if box.stroke and box.stroke.lower() != "none":
            shape.line.color.rgb = _rgb(box.stroke)
            _set_line_width(shape, scale * box.stroke_width)
        else:
            shape.line.fill.background()
    _no_theme_effects(shape)
    if box.label_below:
        block_height = sum(line.size * LINE_HEIGHT for line in box.text)
        label = _add_textbox(
            slide,
            box.x + box.w / 2 - LABEL_BELOW_WIDTH / 2,
            box.y + box.h + 2,
            LABEL_BELOW_WIDTH,
            block_height,
            box.text,
            scale,
            left,
            top,
            box_text_color(box),
        )
        label.name = f"Diagram {box.id} label"
    else:
        _fill_text(shape.text_frame, box.text, scale, box_text_color(box), TEXT_PAD * scale)
        _shift_text_below_icon(shape, box, scale)
    if box.shape == "store":
        _draw_store_edges(slide, box, scale, left, top)
    if box.shape == "queue":
        _draw_queue_markers(slide, box, scale, left, top)
    for number, item in enumerate(box.decorations, start=1):
        _draw_decoration(slide, box, item, scale, left, top, number)
    return shape, (left_emu, top_emu, width_emu, height_emu)


def _draw_frame(slide: object, frame: SceneFrame, scale: float, left: int, top: int) -> object:
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE if frame.radius else MSO_SHAPE.RECTANGLE,
        Emu(left + _emu(frame.x * scale)),
        Emu(top + _emu(frame.y * scale)),
        Emu(_emu(frame.w * scale)),
        Emu(_emu(frame.h * scale)),
    )
    if frame.radius:
        shape.adjustments[0] = min(
            0.5,
            frame.radius / max(min(frame.w, frame.h), 1.0),
        )
    shape.name = f"Diagram boundary {frame.id}"
    if frame.fill:
        shape.fill.solid()
        shape.fill.fore_color.rgb = _rgb(frame.fill)
    else:
        shape.fill.background()
    shape.line.color.rgb = _rgb(frame_stroke(frame))
    shape.line.dash_style = MSO_LINE.DASH if frame.style == "dashed" else MSO_LINE.SOLID
    _set_line_width(shape, scale * frame.stroke_width)
    _no_theme_effects(shape)
    return shape


def _draw_frame_divider(
    slide: object, frame: SceneFrame, scale: float, left: int, top: int
) -> object:
    """The header column line of a lane or of a left-header label."""
    divider = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT,
        Emu(left + _emu((frame.x + LANE_HEADER_W) * scale)),
        Emu(top + _emu(frame.y * scale)),
        Emu(left + _emu((frame.x + LANE_HEADER_W) * scale)),
        Emu(top + _emu((frame.y + frame.h) * scale)),
    )
    divider.name = f"Diagram boundary {frame.id} header"
    divider.line.color.rgb = _rgb(frame_stroke(frame))
    _set_line_width(divider, scale * frame.stroke_width)
    _no_theme_effects(divider)
    return divider


def _draw_frame_label(slide: object, frame: SceneFrame, scale: float, left: int, top: int) -> object:
    rect = frame_label_rect(frame)
    if rect is None:
        raise ValueError(f"frame '{frame.id}' has no label to draw")
    x, y, width, height = rect
    label = _add_textbox(
        slide,
        x,
        y,
        width,
        height,
        frame_label_lines(frame),
        scale,
        left,
        top,
        frame_label_color(frame),
        fill=frame.label_fill or frame.fill or "#FFFFFF",
        margin_pt=2.0,
        align=PP_ALIGN.LEFT,
    )
    label.name = f"Diagram boundary {frame.id} label"
    return label


def _draw_scene_label(
    slide: object, label: SceneLabel, scale: float, left: int, top: int
) -> object:
    """A white label rectangle, above frames and lifelines."""
    box = _add_textbox(
        slide,
        label.x,
        label.y,
        label.w,
        label.h,
        label.text,
        scale,
        left,
        top,
        label.text_color,
        fill=label.fill,
        align=PP_ALIGN.LEFT if label.align == "left" else PP_ALIGN.CENTER,
    )
    box.name = f"Diagram label {label.id}"
    if label.stroke:
        box.line.color.rgb = _rgb(label.stroke)
        _set_line_width(box, scale * label.stroke_width)
    return box


def _draw_circle(
    slide: object,
    cx: float,
    cy: float,
    r: float,
    fill: str,
    scale: float,
    left: int,
    top: int,
    stroke: Optional[str] = None,
    stroke_width: float = 1.0,
) -> object:
    shape = slide.shapes.add_shape(
        MSO_SHAPE.OVAL,
        Emu(left + _emu((cx - r) * scale)),
        Emu(top + _emu((cy - r) * scale)),
        Emu(_emu(2 * r * scale)),
        Emu(_emu(2 * r * scale)),
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = _rgb(fill)
    shape.line.color.rgb = _rgb(stroke or fill)
    _set_line_width(shape, scale * stroke_width)
    _no_theme_effects(shape)
    return shape


def _connection_site(point: Tuple[float, float], box: SceneBox) -> int:
    """The rectangular connection site nearest to a scene endpoint."""
    center_x = box.x + box.w / 2
    center_y = box.y + box.h / 2
    sites = [
        (SITE_TOP, (center_x, box.y)),
        (SITE_LEFT, (box.x, center_y)),
        (SITE_BOTTOM, (center_x, box.y + box.h)),
        (SITE_RIGHT, (box.x + box.w, center_y)),
    ]
    return min(sites, key=lambda site: (math.hypot(point[0] - site[1][0], point[1] - site[1][1]), site[0]))[0]


def _site_point(bounds: Tuple[int, int, int, int], site: int) -> Tuple[int, int]:
    """The EMU point of one connection site, measured on the drawn shape."""
    left, top, width, height = bounds
    if site == SITE_TOP:
        return left + width // 2, top
    if site == SITE_LEFT:
        return left, top + height // 2
    if site == SITE_BOTTOM:
        return left + width // 2, top + height
    return left + width, top + height // 2


def _line_points(
    relation: SceneLine,
    scale: float,
    left: int,
    top: int,
    boxes_by_id: Dict[str, SceneBox],
    bounds_by_id: Dict[str, Tuple[int, int, int, int]],
) -> Tuple[Tuple[int, int], Tuple[int, int], Optional[int], Optional[int]]:
    """Connector endpoints: site to site when glued, scene geometry otherwise."""
    begin = (left + _emu(relation.x1 * scale), top + _emu(relation.y1 * scale))
    end = (left + _emu(relation.x2 * scale), top + _emu(relation.y2 * scale))
    source = boxes_by_id.get(relation.source)
    target = boxes_by_id.get(relation.target)
    if (
        relation.points
        or relation.parallel
        or relation.free
        or not relation.glued
        or source is None
        or target is None
    ):
        return begin, end, None, None
    start_site = _connection_site((relation.x1, relation.y1), source)
    end_site = _connection_site((relation.x2, relation.y2), target)
    return (
        _site_point(bounds_by_id[relation.source], start_site),
        _site_point(bounds_by_id[relation.target], end_site),
        start_site,
        end_site,
    )


def _attach(connector: object, start: int, start_id: int, end: int, end_id: int) -> None:
    """Write stCxn/endCxn directly, so the connector keeps its drawn geometry."""
    properties = connector._element.nvCxnSpPr.cNvCxnSpPr
    start_element = etree.SubElement(properties, qn("a:stCxn"))
    start_element.set("id", str(start_id))
    start_element.set("idx", str(start))
    end_element = etree.SubElement(properties, qn("a:endCxn"))
    end_element.set("id", str(end_id))
    end_element.set("idx", str(end))


def _arrow_end(connector: object, arrow: str, both_ends: bool = False) -> None:
    if arrow == "none":
        return
    line = connector.line._get_or_add_ln()
    head_type = "triangle" if arrow == "filled" else "arrow"
    # DrawingML requires headEnd before tailEnd.
    if both_ends:
        head = etree.SubElement(line, qn("a:headEnd"))
        head.set("type", head_type)
    tail = etree.SubElement(line, qn("a:tailEnd"))
    tail.set("type", head_type)


def _dash_style(line: SceneLine):
    """The PowerPoint dash for a named line kind's pattern, or ``None``."""
    return {
        "dashed": MSO_LINE.DASH,
        "dotted": MSO_LINE.ROUND_DOT,
    }.get(line_dash(line))


def _style_line(connector: object, relation: SceneLine, scale: float) -> None:
    connector.line.color.rgb = _rgb(line_stroke(relation))
    _set_line_width(connector, scale * relation.stroke_width)
    dash = _dash_style(relation)
    if dash is not None:
        connector.line.dash_style = dash
    _arrow_end(connector, relation.arrow, relation.bidirectional)
    _no_theme_effects(connector)


def _draw_polyline(
    slide: object,
    relation: SceneLine,
    number: int,
    scale: float,
    left: int,
    top: int,
) -> object:
    """A polyline as one freeform; it is never glued to its boxes."""
    points = [
        (left + _emu(x * scale), top + _emu(y * scale))
        for x, y in line_points(relation)
    ]
    builder = slide.shapes.build_freeform(points[0][0], points[0][1], scale=1.0)
    builder.add_line_segments(points[1:], close=False)
    shape = builder.convert_to_shape()
    shape.name = f"Diagram relation {number}"
    shape.fill.background()
    shape.line.color.rgb = _rgb(line_stroke(relation))
    _set_line_width(shape, scale * relation.stroke_width)
    dash = _dash_style(relation)
    if dash is not None:
        shape.line.dash_style = dash
    _arrow_end(shape, relation.arrow, relation.bidirectional)
    _no_theme_effects(shape)
    return shape


def _draw_line(
    slide: object,
    relation: SceneLine,
    number: int,
    begin: Tuple[int, int],
    end: Tuple[int, int],
    start_site: Optional[int],
    end_site: Optional[int],
    shapes_by_id: Dict[str, object],
    scale: float,
    left: int,
    top: int,
) -> object:
    if relation.points:
        return _draw_polyline(slide, relation, number, scale, left, top)
    connector = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT, Emu(begin[0]), Emu(begin[1]), Emu(end[0]), Emu(end[1])
    )
    connector.name = f"Diagram relation {number}"
    _style_line(connector, relation, scale)

    if start_site is not None and end_site is not None:
        _attach(
            connector,
            start_site,
            shapes_by_id[relation.source].shape_id,
            end_site,
            shapes_by_id[relation.target].shape_id,
        )
    return connector


def _draw_line_label(
    slide: object,
    relation: SceneLine,
    number: int,
    begin: Tuple[int, int],
    end: Tuple[int, int],
    scale: float,
    left: int,
    top: int,
) -> object:
    if relation.points or relation.label_x is not None or relation.label_y is not None:
        centre_x, centre_y = line_label_center(relation)
        middle_x = left + _emu(centre_x * scale)
        middle_y = top + _emu(centre_y * scale)
    else:
        # Preserve the phase 2 arithmetic for a plain straight relation label.
        middle_x = (begin[0] + end[0]) / 2 + _emu(relation.label_dx * scale)
        middle_y = (begin[1] + end[1]) / 2 + _emu(relation.label_dy * scale)
    widest = max(len(line.text) * line.size * CHAR_WIDTH_FACTOR for line in relation.label)
    block_height = sum(line.size * LINE_HEIGHT for line in relation.label)
    width = _emu((widest + 4) * scale)
    height = _emu((block_height + 2) * scale)
    label = slide.shapes.add_textbox(
        Emu(int(round(middle_x - width / 2))),
        Emu(int(round(middle_y - height / 2))),
        Emu(width),
        Emu(height),
    )
    label.name = f"Diagram relation {number} label"
    label.fill.solid()
    label.fill.fore_color.rgb = _rgb("#FFFFFF")
    label.line.fill.background()
    _fill_text(
        label.text_frame,
        relation.label,
        scale,
        DIAGRAM_STYLES["relation"]["text"],
    )
    return label


def _draw_pill(
    slide: object, pill: ScenePill, number: int, scale: float, left: int, top: int
) -> None:
    """A technology pill: a rounded rectangle with its one text line."""
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE,
        Emu(left + _emu(pill.x * scale)),
        Emu(top + _emu(pill.y * scale)),
        Emu(_emu(pill.w * scale)),
        Emu(_emu(pill.h * scale)),
    )
    shape.adjustments[0] = min(
        0.5, (pill.radius or pill.h / 2) / max(min(pill.w, pill.h), 1.0)
    )
    shape.name = f"Diagram relation {number} pill"
    shape.fill.solid()
    shape.fill.fore_color.rgb = _rgb(pill.fill)
    shape.line.color.rgb = _rgb(pill.stroke)
    _set_line_width(shape, scale)
    _no_theme_effects(shape)
    _fill_text(
        shape.text_frame,
        (pill.text,),
        scale,
        PILL_TEXT_COLOR,
        PILL_PAD_X * scale,
    )


def _draw_marker(
    slide: object, relation: SceneLine, scale: float, left: int, top: int
) -> None:
    """The numbered circle that replaced a relation label."""
    centre_x, centre_y = line_label_center(relation)
    marker = _draw_circle(
        slide,
        centre_x,
        centre_y,
        MARKER_RADIUS,
        relation.marker_fill or MARKER_FILL,
        scale,
        left,
        top,
        stroke=relation.marker_stroke or MARKER_STROKE,
    )
    marker.name = f"Diagram relation marker {relation.marker}"
    text = _add_textbox(
        slide,
        centre_x - MARKER_RADIUS,
        centre_y - MARKER_RADIUS,
        2 * MARKER_RADIUS,
        2 * MARKER_RADIUS,
        (SceneText(str(relation.marker), MARKER_TEXT_SIZE, bold=True),),
        scale,
        left,
        top,
        relation.marker_text_color or MARKER_TEXT_COLOR,
    )
    text.name = f"Diagram relation marker {relation.marker} text"


def _draw_key(
    slide: object, key: SceneKey, scale: float, left: int, top: int
) -> None:
    """The numbered key under the figure, left-aligned from its top-left."""
    width = max((text_width(item.text, item.size) for item in key.lines), default=0.0)
    box = _add_textbox(
        slide,
        key.x,
        key.y,
        width,
        key.h,
        key.lines,
        scale,
        left,
        top,
        DIAGRAM_STYLES["boundary"]["text"],
        align=PP_ALIGN.LEFT,
    )
    box.name = "Diagram key"


def _draw_legend_item(
    slide: object, item: SceneLegendItem, number: int, scale: float, left: int, top: int
) -> None:
    """One legend entry: the real shape, then the label the layout placed."""
    if item.icon is not None:
        picture = _icon_picture(slide, item.icon, scale, left, top)
        if picture is not None:
            picture.nvPicPr.cNvPr.name = f"Diagram legend {number} icon"
    if item.swatch is not None:
        swatch, _ = _draw_box(slide, item.swatch, scale, left, top)
        swatch.name = f"Diagram legend {number} swatch"
    if item.head is not None:
        head = _draw_circle(
            slide,
            item.head.cx,
            item.head.cy,
            item.head.r,
            item.head.fill,
            scale,
            left,
            top,
            stroke=item.head.stroke,
            stroke_width=item.head.stroke_width,
        )
        head.name = f"Diagram legend {number} head"
    if item.frame is not None:
        frame = _draw_frame(slide, item.frame, scale, left, top)
        frame.name = f"Diagram legend {number} frame"
    if item.line is not None:
        start = (left + _emu(item.line.x1 * scale), top + _emu(item.line.y1 * scale))
        end = (left + _emu(item.line.x2 * scale), top + _emu(item.line.y2 * scale))
        connector = slide.shapes.add_connector(
            MSO_CONNECTOR.STRAIGHT, Emu(start[0]), Emu(start[1]), Emu(end[0]), Emu(end[1])
        )
        connector.name = f"Diagram legend {number} relation"
        _style_line(connector, item.line, scale)
    height = sum(line.size * LINE_HEIGHT for line in item.text) + 2.0
    label = _add_textbox(
        slide,
        item.text_x,
        item.text_y - height / 2,
        item.text_w + 4.0,
        height,
        item.text,
        scale,
        left,
        top,
        DIAGRAM_STYLES["boundary"]["text"],
        margin_pt=0.0,
        align=PP_ALIGN.LEFT,
    )
    label.name = f"Diagram legend {number} label"


def draw_scene_on_slide(slide: object, scene: Scene, region: Tuple[int, int, int, int]) -> None:
    """Draw one scene in a slide region (left, top, width, height in EMU)."""
    scale = fit_scale(scene, region)
    left, top = _origin(scene, region, scale)

    for frame in scene.frames:
        _draw_frame(slide, frame, scale, left, top)
        if frame.label_position == "left-header":
            _draw_frame_divider(slide, frame, scale, left, top)

    shapes_by_id: Dict[str, object] = {}
    boxes_by_id: Dict[str, SceneBox] = {}
    bounds_by_id: Dict[str, Tuple[int, int, int, int]] = {}
    for box in scene.boxes:
        shapes_by_id[box.id], bounds_by_id[box.id] = _draw_box(slide, box, scale, left, top)
        boxes_by_id[box.id] = box

    person_ids = [box.id for box in scene.boxes if box.kind == "person"]
    for position, circle in enumerate(scene.circles):
        head = _draw_circle(
            slide,
            circle.cx,
            circle.cy,
            circle.r,
            circle.fill,
            scale,
            left,
            top,
            stroke=circle.stroke,
            stroke_width=circle.stroke_width,
        )
        if position < len(person_ids):
            head.name = f"Diagram {person_ids[position]} head"

    points_by_number: Dict[int, Tuple[Tuple[int, int], Tuple[int, int]]] = {}
    for icon in scene.icons:
        _icon_picture(slide, icon, scale, left, top)

    for number, relation in enumerate(scene.lines, start=1):
        begin, end, start_site, end_site = _line_points(
            relation, scale, left, top, boxes_by_id, bounds_by_id
        )
        points_by_number[number] = (begin, end)
        _draw_line(
            slide,
            relation,
            number,
            begin,
            end,
            start_site,
            end_site,
            shapes_by_id,
            scale,
            left,
            top,
        )

    # Labels last, so no box or connector can cover them.
    for number, pill in enumerate(scene.pills, start=1):
        _draw_pill(slide, pill, number, scale, left, top)
    for number, relation in enumerate(scene.lines, start=1):
        if relation.label and not relation.marker:
            begin, end = points_by_number[number]
            _draw_line_label(
                slide, relation, number, begin, end, scale, left, top
            )
        elif relation.marker:
            _draw_marker(slide, relation, scale, left, top)

    for frame in scene.frames:
        if frame.label_position != "none":
            _draw_frame_label(slide, frame, scale, left, top)

    for label in scene.labels:
        _draw_scene_label(slide, label, scale, left, top)

    if scene.key is not None:
        _draw_key(slide, scene.key, scale, left, top)

    if scene.legend is not None:
        for number, item in enumerate(scene.legend.items, start=1):
            _draw_legend_item(slide, item, number, scale, left, top)
