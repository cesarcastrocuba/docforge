"""Export a laid-out Scene to draw.io (``.drawio`` mxfile) and import draw.io back (R5, R9)."""

from __future__ import annotations

import base64
import html
import re
from typing import Dict, List, Optional, Sequence, Tuple
from xml.etree import ElementTree
from xml.sax.saxutils import escape, quoteattr

from docforge.diagrams.icons import drawio_shape_for_icon, resolve_icon
from docforge.diagrams.layout import (
    DIAGRAM_STYLES,
    PILL_TEXT_COLOR,
    Scene,
    SceneBox,
    SceneFrame,
    SceneLine,
    ScenePill,
    SceneText,
    box_text_color,
    frame_label_color,
    frame_label_lines,
    frame_stroke,
    line_dash,
    line_stroke,
)


# Custom data draw.io keeps under "Edit Data": the model each cell came from,
# so an import gives back the same elements, frames and relations (R5 and R9).
DATA_PREFIX = "docforge_"
_OPEN = re.compile(r"<mxCell id=(\"[^\"]*\"|'[^']*') value=(\"[^\"]*\"|'[^']*') ")


def _data_attributes(data: Dict[str, object]) -> str:
    parts = []
    for key, value in data.items():
        if value is None or value is False or value == "" or value == []:
            continue
        if value is True:
            value = "1"
        elif isinstance(value, (list, tuple)):
            value = ",".join(str(item) for item in value)
        parts.append(f" {DATA_PREFIX}{key}={quoteattr(str(value))}")
    return "".join(parts)


def _with_data(cell: str, data: Dict[str, object]) -> str:
    """Wrap one ``<mxCell>`` in an ``<object>`` that carries its model fields."""
    if not data:
        return cell
    match = _OPEN.search(cell)
    if match is None:
        return cell
    opening = f"<object id={match.group(1)} label={match.group(2)}{_data_attributes(data)}>"
    body = cell[: match.start()] + opening + "<mxCell " + cell[match.end():]
    return body.rstrip()[: -len("</mxCell>")] + "</mxCell></object>"


def _model_data(diagram: object):
    """Element, frame and relation fields of the diagram, by id and by pair."""
    elements, frames, relations = {}, {}, {}
    for element in getattr(diagram, "elements", ()) or ():
        elements[element.id] = {
            "kind": getattr(element, "kind", None),
            "label": getattr(element, "label", None),
            "technology": getattr(element, "technology", None),
            "description": getattr(element, "description", None),
            "external": getattr(element, "external", False),
            "icon": getattr(element, "icon", None),
            "at": getattr(element, "at", None),
            "size": None if getattr(element, "size", "normal") == "normal" else element.size,
        }
    for frame in list(getattr(diagram, "nodes", ()) or ()) + list(getattr(diagram, "boundaries", ()) or ()):
        frames[frame.id] = {
            "frame": True,
            "label": frame.label,
            "technology": getattr(frame, "technology", None),
            "kind": getattr(frame, "kind", None),
            "icon": getattr(frame, "icon", None),
        }
    for relation in getattr(diagram, "relations", ()) or ():
        relations.setdefault((relation.from_, relation.to), []).append({
            "label": relation.label,
            "technology": getattr(relation, "technology", None),
            "bidirectional": getattr(relation, "bidirectional", False),
        })
    return elements, frames, relations


def _n(value: float) -> str:
    return f"{value:.1f}"


def _width(value: float) -> str:
    return f"{value:g}"


def _style_str(pairs: Sequence[Tuple[str, object]]) -> str:
    return ";".join(f"{key}={value}" for key, value in pairs if value is not None) + ";"


def _enclosing_frame(
    x: float,
    y: float,
    w: float,
    h: float,
    frames: Sequence[SceneFrame],
    exclude_id: Optional[str] = None,
    by_centre: bool = False,
) -> Optional[SceneFrame]:
    """The smallest-area frame that encloses the given rectangle or its centre."""
    cx = x + w / 2.0
    cy = y + h / 2.0
    area = w * h
    best: Optional[SceneFrame] = None
    best_area: float = float("inf")
    for candidate in frames:
        if candidate.id == exclude_id:
            continue
        cand_area = candidate.w * candidate.h
        if by_centre:
            inside = (
                candidate.x <= cx <= candidate.x + candidate.w
                and candidate.y <= cy <= candidate.y + candidate.h
            )
        else:
            if cand_area <= area + 1e-3:
                continue
            inside = (
                x >= candidate.x - 1.0
                and y >= candidate.y - 1.0
                and x + w <= candidate.x + candidate.w + 1.0
                and y + h <= candidate.y + candidate.h + 1.0
            )
        if inside and cand_area < best_area:
            best = candidate
            best_area = cand_area
    return best


def _box_html_value(box: SceneBox) -> str:
    """Format a SceneBox's wrapped SceneText lines into clean HTML for draw.io."""
    if not box.text:
        return ""
    bold_parts: List[str] = []
    bracket_line: Optional[str] = None
    rest_parts: List[str] = []
    index = 0
    total = len(box.text)
    while index < total and box.text[index].bold:
        bold_parts.append(box.text[index].text.strip())
        index += 1
    if index < total and box.text[index].text.strip().startswith("[") and box.text[index].text.strip().endswith("]"):
        bracket_line = box.text[index].text.strip()
        index += 1
    while index < total:
        text = box.text[index].text.strip()
        if text:
            rest_parts.append(text)
        index += 1

    lines: List[str] = []
    if bold_parts:
        lines.append(f"<b>{html.escape(' '.join(bold_parts))}</b>")
    if bracket_line:
        lines.append(html.escape(bracket_line))
    if rest_parts:
        lines.append(html.escape(" ".join(rest_parts)))
    return "<br>".join(lines)


def _frame_html_value(frame: SceneFrame) -> str:
    label = f"<b>{html.escape(frame.label)}</b>"
    if frame.sublabel:
        return f"{label}<br>{html.escape(frame.sublabel)}"
    return label


def _resolve_box_icon(box: SceneBox, diagram: object) -> Tuple[Optional[str], Optional[bytes]]:
    """Return ``(drawio_shape, svg_bytes)`` for a box's vendor icon, if any."""
    element = None
    if diagram is not None:
        for candidate in getattr(diagram, "elements", ()) or ():
            if getattr(candidate, "id", None) == box.id:
                element = candidate
                break

    explicit_icon = getattr(element, "icon", None) if element is not None else None
    if explicit_icon == "none":
        return None, None

    if explicit_icon:
        shape = drawio_shape_for_icon(explicit_icon)
        if shape:
            return shape, None
        if (
            box.icon is not None
            and getattr(box.icon.icon, "svg", None)
            and (
                getattr(box.icon.icon, "id", None) == explicit_icon
                or getattr(box.icon.icon, "pack", "") != "generic"
                or explicit_icon.startswith("generic/")
            )
        ):
            return None, box.icon.icon.svg
        resolved = resolve_icon(explicit_icon)
        if resolved is not None:
            return None, resolved.svg
        return None, None

    if box.icon is not None and getattr(box.icon, "icon", None) is not None:
        icon_obj = box.icon.icon
        icon_pack = getattr(icon_obj, "pack", "")
        has_theme = diagram is not None and getattr(diagram, "icon_theme", None) is not None
        # Cloud style attaches generic/* fallbacks when no vendor icon was set.
        if diagram is not None and not has_theme and icon_pack == "generic":
            return None, None
        icon_id = getattr(icon_obj, "id", None)
        shape = drawio_shape_for_icon(icon_id)
        if shape:
            return shape, None
        svg_bytes = getattr(icon_obj, "svg", None)
        if svg_bytes:
            return None, svg_bytes

    return None, None


def _box_style(
    box: SceneBox,
    drawio_shape: Optional[str],
    svg_bytes: Optional[bytes],
) -> str:
    font_size = _width(box.text[0].size) if box.text else "11"
    font_color = box_text_color(box)
    fill = box.fill if box.fill else "none"
    stroke = box.stroke if box.stroke else "none"
    stroke_w = _width(box.stroke_width)
    label_outside = box.label_below or fill == "none"

    if drawio_shape:
        # The index holds draw.io's own style for the product, read from its
        # sidebars: an Azure image path, or an AWS resource icon with its colours.
        prefix = "image;aspect=fixed;" if drawio_shape.startswith("image=") else ""
        pairs: List[Tuple[str, object]] = [
            ("html", 1),
            ("whiteSpace", "wrap"),
            ("aspect", "fixed"),
            ("fontSize", font_size),
            ("fontColor", font_color),
        ]
        if label_outside:
            pairs.extend([
                ("verticalLabelPosition", "bottom"),
                ("verticalAlign", "top"),
                ("align", "center"),
            ])
        return prefix + drawio_shape.rstrip(";") + ";" + _style_str(pairs)

    if svg_bytes:
        encoded = base64.b64encode(svg_bytes).decode("ascii")
        # In mxGraph style strings ';' separates keys, so omit ';base64' before ','.
        pairs = [
            ("shape", "image"),
            ("image", f"data:image/svg+xml,{encoded}"),
            ("html", 1),
            ("whiteSpace", "wrap"),
            ("imageAspect", 1),
            ("fontSize", font_size),
            ("fontColor", font_color),
            ("verticalLabelPosition", "bottom"),
            ("verticalAlign", "top"),
            ("align", "center"),
        ]
        if box.external:
            pairs.append(("dashed", 1))
        return _style_str(pairs)

    pairs = []
    if box.kind == "database" or box.shape in ("can", "bucket"):
        pairs.extend([
            ("shape", "cylinder3"),
            ("boundedLbl", 1),
            ("backgroundOutline", 1),
            ("size", 10),
        ])
    elif box.kind == "queue" or box.shape == "queue":
        pairs.extend([
            ("shape", "process"),
            ("backgroundOutline", 1),
        ])
    elif box.kind == "person":
        pairs.extend([
            ("shape", "umlActor"),
        ])
        if label_outside:
            pairs.extend([
                ("verticalLabelPosition", "bottom"),
                ("verticalAlign", "top"),
            ])
    elif box.shape in ("ellipse", "circle"):
        pairs.append(("ellipse", ""))
    elif box.shape == "diamond":
        pairs.append(("rhombus", ""))
    elif box.shape in ("rect", "node", "store", "folder"):
        pairs.append(("rounded", 0))
    else:
        pairs.extend([("rounded", 1), ("arcSize", 6)])

    pairs.extend([
        ("whiteSpace", "wrap"),
        ("html", 1),
        ("fillColor", fill),
        ("strokeColor", stroke),
        ("strokeWidth", stroke_w),
        ("fontSize", font_size),
        ("fontColor", font_color),
    ])
    if box.external and fill == "#FFFFFF":
        pairs.append(("dashed", 1))
    if label_outside and box.kind != "person":
        pairs.extend([
            ("verticalLabelPosition", "bottom"),
            ("verticalAlign", "top"),
            ("align", "center"),
        ])
    raw = _style_str(pairs)
    return raw.replace("ellipse=;", "ellipse;").replace("rhombus=;", "rhombus;")


def _frame_style(frame: SceneFrame) -> str:
    lines = frame_label_lines(frame)
    font_size = _width(lines[0].size) if lines else "9"
    font_color = frame_label_color(frame)
    fill = frame.fill if frame.fill else "none"
    stroke = frame_stroke(frame)
    stroke_w = _width(frame.stroke_width)

    if frame.label_position == "left-header":
        pairs: List[Tuple[str, object]] = [
            ("swimlane", ""),
            ("horizontal", 0),
            ("startSize", 28),
            ("collapsible", 0),
            ("whiteSpace", "wrap"),
            ("html", 1),
            ("fillColor", fill),
            ("strokeColor", stroke),
            ("strokeWidth", stroke_w),
            ("fontColor", font_color),
            ("fontSize", font_size),
        ]
        if frame.style == "dashed":
            pairs.append(("dashed", 1))
        return _style_str(pairs).replace("swimlane=;", "swimlane;")

    pairs = [
        ("container", 1),
        ("collapsible", 0),
        ("whiteSpace", "wrap"),
        ("html", 1),
        ("rounded", 1 if frame.radius > 0 else 0),
        ("fillColor", fill),
        ("strokeColor", stroke),
        ("strokeWidth", stroke_w),
        ("fontColor", font_color),
        ("fontSize", font_size),
        ("align", "left"),
    ]
    if frame.style == "dashed":
        pairs.append(("dashed", 1))
    if frame.label_position == "bottom-left":
        pairs.extend([
            ("verticalAlign", "bottom"),
            ("spacingLeft", 6),
            ("spacingBottom", 4),
        ])
    else:
        pairs.extend([
            ("verticalAlign", "top"),
            ("spacingLeft", 6),
            ("spacingTop", 4),
        ])
    return _style_str(pairs)


def _edge_label_and_style(
    line: SceneLine,
    pill: Optional[ScenePill],
    box_by_id: Dict[str, SceneBox],
) -> Tuple[str, str]:
    stroke = line_stroke(line)
    dash_mode = line_dash(line)
    pairs: List[Tuple[str, object]] = [
        ("html", 1),
        ("rounded", 0),
        ("strokeColor", stroke),
        ("strokeWidth", _width(line.stroke_width)),
    ]
    if dash_mode == "dashed":
        pairs.append(("dashed", 1))
    elif dash_mode == "dotted":
        pairs.extend([("dashed", 1), ("dashPattern", "1 2")])

    if line.arrow == "none":
        pairs.append(("endArrow", "none"))
    elif line.arrow == "open":
        pairs.extend([("endArrow", "open"), ("endFill", 0)])
    else:
        pairs.extend([("endArrow", "block"), ("endFill", 1)])

    if line.bidirectional:
        if line.arrow == "open":
            pairs.extend([("startArrow", "open"), ("startFill", 0)])
        else:
            pairs.extend([("startArrow", "block"), ("startFill", 1)])

    src_box = box_by_id.get(line.source) if line.source else None
    tgt_box = box_by_id.get(line.target) if line.target else None
    if src_box is not None and src_box.w > 0 and src_box.h > 0:
        exit_x = (line.x1 - src_box.x) / src_box.w
        exit_y = (line.y1 - src_box.y) / src_box.h
        if -0.25 <= exit_x <= 1.25 and -0.25 <= exit_y <= 1.25:
            pairs.extend([
                ("exitX", f"{exit_x:.3f}"),
                ("exitY", f"{exit_y:.3f}"),
                ("exitDx", 0),
                ("exitDy", 0),
                ("exitPerimeter", 0),
            ])
    if tgt_box is not None and tgt_box.w > 0 and tgt_box.h > 0:
        entry_x = (line.x2 - tgt_box.x) / tgt_box.w
        entry_y = (line.y2 - tgt_box.y) / tgt_box.h
        if -0.25 <= entry_x <= 1.25 and -0.25 <= entry_y <= 1.25:
            pairs.extend([
                ("entryX", f"{entry_x:.3f}"),
                ("entryY", f"{entry_y:.3f}"),
                ("entryDx", 0),
                ("entryDy", 0),
                ("entryPerimeter", 0),
            ])

    label_html = ""
    if pill is not None:
        label_html = html.escape(pill.text.text)
        pairs.extend([
            ("labelBackgroundColor", pill.fill),
            ("labelBorderColor", pill.stroke),
            ("fontSize", _width(pill.text.size)),
            ("fontColor", PILL_TEXT_COLOR),
        ])
    elif line.label and not line.marker:
        if line.label_text:
            label_html = html.escape(line.label_text)
            has_tech_bracket = any(item.text.strip().startswith("[") for item in line.label)
            if line.label_technology and has_tech_bracket:
                label_html = f"{label_html}<br>{html.escape(f'[{line.label_technology}]')}"
        else:
            words: List[str] = []
            tech: Optional[str] = None
            for item in line.label:
                piece = item.text.strip()
                if piece.startswith("[") and piece.endswith("]"):
                    tech = piece
                elif piece:
                    words.append(piece)
            label_html = html.escape(" ".join(words))
            if tech:
                label_html = f"{label_html}<br>{html.escape(tech)}" if label_html else html.escape(tech)
        pairs.extend([
            ("labelBackgroundColor", "#FFFFFF"),
            ("fontSize", _width(line.label[0].size)),
            ("fontColor", DIAGRAM_STYLES["relation"]["text"]),
        ])
    elif line.marker and line.label_text:
        label_html = html.escape(line.label_text)
        if line.label_technology:
            label_html = f"{label_html}<br>{html.escape(f'[{line.label_technology}]')}"
        pairs.extend([
            ("labelBackgroundColor", "#FFFFFF"),
            ("fontSize", "9"),
            ("fontColor", DIAGRAM_STYLES["relation"]["text"]),
        ])

    return label_html, _style_str(pairs)


def _declared_parents(diagram: object) -> Optional[Dict[str, str]]:
    """Map each contained member id to its immediate container id from the model."""
    if diagram is None:
        return None
    containers = (
        getattr(diagram, "boundaries", None)
        or getattr(diagram, "nodes", None)
        or getattr(diagram, "lanes", None)
    )
    if containers is None:
        return None
    parents: Dict[str, str] = {}
    for container in containers:
        cid = getattr(container, "id", None)
        members = getattr(container, "contains", None) or [
            getattr(step, "id", "") for step in getattr(container, "steps", ())
        ]
        if cid:
            for member in members:
                if member:
                    parents[member] = cid
    return parents


def scene_to_drawio(scene: Scene, diagram: object = None) -> str:
    """Render one laid-out :class:`Scene` as an uncompressed ``.drawio`` mxfile."""
    page_name = scene.caption or getattr(diagram, "title", None) or "Diagram"
    page_w = max(int(round(scene.width)), 100)
    page_h = max(int(round(scene.height)), 100)

    is_sequence = getattr(diagram, "type", None) == "sequence"
    frames_sorted = sorted(scene.frames, key=lambda item: item.w * item.h, reverse=True)
    frame_by_id = {frame.id: frame for frame in frames_sorted}
    declared = _declared_parents(diagram)

    frame_parent: Dict[str, Optional[SceneFrame]] = {}
    for frame in frames_sorted:
        if is_sequence:
            frame_parent[frame.id] = None
        elif declared is not None:
            pid = declared.get(frame.id)
            frame_parent[frame.id] = frame_by_id.get(pid) if pid else None
        else:
            frame_parent[frame.id] = _enclosing_frame(
                frame.x, frame.y, frame.w, frame.h, frames_sorted, exclude_id=frame.id
            )

    box_by_id = {box.id: box for box in scene.boxes}
    element_data, frame_data, relation_data = _model_data(diagram)
    layer = '        <mxCell id="1" parent="0"/>'
    if diagram is not None and getattr(diagram, "type", None):
        layer = (
            f'        <object id="1" label=""{_data_attributes({"type": diagram.type, "title": getattr(diagram, "title", None)})}>'
            '<mxCell parent="0"/></object>'
        )
    cells: List[str] = [
        '        <mxCell id="0"/>',
        layer,
    ]

    for frame in frames_sorted:
        parent = frame_parent.get(frame.id)
        parent_id = parent.id if parent is not None else "1"
        rel_x = frame.x - (parent.x if parent is not None else 0.0)
        rel_y = frame.y - (parent.y if parent is not None else 0.0)
        value = _frame_html_value(frame)
        style = _frame_style(frame)
        cells.append(_with_data(
            f"        <mxCell id={quoteattr(frame.id)} value={quoteattr(value)} "
            f"style={quoteattr(style)} vertex=\"1\" parent={quoteattr(parent_id)}>\n"
            f"          <mxGeometry x=\"{_n(rel_x)}\" y=\"{_n(rel_y)}\" "
            f"width=\"{_n(frame.w)}\" height=\"{_n(frame.h)}\" as=\"geometry\"/>\n"
            f"        </mxCell>"
        , frame_data.get(frame.id, {})))

    for box in scene.boxes:
        if is_sequence:
            parent = None
        elif declared is not None:
            pid = declared.get(box.id)
            parent = frame_by_id.get(pid) if pid else None
        else:
            parent = _enclosing_frame(
                box.x, box.y, box.w, box.h, frames_sorted, by_centre=True
            )
        parent_id = parent.id if parent is not None else "1"
        rel_x = box.x - (parent.x if parent is not None else 0.0)
        rel_y = box.y - (parent.y if parent is not None else 0.0)
        drawio_shape, svg_bytes = _resolve_box_icon(box, diagram)
        value = _box_html_value(box)
        style = _box_style(box, drawio_shape, svg_bytes)
        cells.append(_with_data(
            f"        <mxCell id={quoteattr(box.id)} value={quoteattr(value)} "
            f"style={quoteattr(style)} vertex=\"1\" parent={quoteattr(parent_id)}>\n"
            f"          <mxGeometry x=\"{_n(rel_x)}\" y=\"{_n(rel_y)}\" "
            f"width=\"{_n(box.w)}\" height=\"{_n(box.h)}\" as=\"geometry\"/>\n"
            f"        </mxCell>"
        , element_data.get(box.id, {})))

    remaining_pills = list(scene.pills)
    for index, line in enumerate(scene.lines, start=1):
        matched_pill: Optional[ScenePill] = None
        if line.source and line.target:
            for pill_idx, candidate in enumerate(remaining_pills):
                if candidate.source == line.source and candidate.target == line.target:
                    matched_pill = remaining_pills.pop(pill_idx)
                    break

        label_html, style = _edge_label_and_style(line, matched_pill, box_by_id)
        edge_id = f"edge-{index}"
        src_attr = f" source={quoteattr(line.source)}" if line.source in box_by_id else ""
        tgt_attr = f" target={quoteattr(line.target)}" if line.target in box_by_id else ""
        geom_lines = [
            '          <mxGeometry relative="1" as="geometry">',
            f'            <mxPoint x="{_n(line.x1)}" y="{_n(line.y1)}" as="sourcePoint"/>',
            f'            <mxPoint x="{_n(line.x2)}" y="{_n(line.y2)}" as="targetPoint"/>',
        ]
        if line.points:
            geom_lines.append('            <Array as="points">')
            for px, py in line.points:
                geom_lines.append(f'              <mxPoint x="{_n(px)}" y="{_n(py)}"/>')
            geom_lines.append("            </Array>")
        geom_lines.append("          </mxGeometry>")
        geom_block = "\n".join(geom_lines)
        relation = None
        pending = relation_data.get((line.source, line.target))
        if pending:
            relation = pending.pop(0)
        cells.append(_with_data(
            f"        <mxCell id={quoteattr(edge_id)} value={quoteattr(label_html)} "
            f"style={quoteattr(style)} edge=\"1\" parent=\"1\"{src_attr}{tgt_attr}>\n"
            f"{geom_block}\n"
            f"        </mxCell>", relation or {}))

    for index, label in enumerate(scene.labels, start=1):
        text_val = "<br>".join(html.escape(item.text) for item in label.text)
        font_size = _width(label.text[0].size) if label.text else "9"
        style = _style_str([
            ("text", ""),
            ("html", 1),
            ("whiteSpace", "wrap"),
            ("fillColor", label.fill),
            ("strokeColor", label.stroke or "none"),
            ("fontColor", label.text_color),
            ("fontSize", font_size),
            ("align", label.align),
        ]).replace("text=;", "text;")
        cells.append(
            f"        <mxCell id={quoteattr(f'label-{index}')} value={quoteattr(text_val)} "
            f"style={quoteattr(style)} vertex=\"1\" connectable=\"0\" parent=\"1\">\n"
            f"          <mxGeometry x=\"{_n(label.x)}\" y=\"{_n(label.y)}\" "
            f"width=\"{_n(label.w)}\" height=\"{_n(label.h)}\" as=\"geometry\"/>\n"
            f"        </mxCell>"
        )

    root_body = "\n".join(cells)
    xml_out = (
        '<mxfile compressed="false" version="24.0.0">\n'
        f'  <diagram id="page-1" name={quoteattr(page_name)}>\n'
        f'    <mxGraphModel dx="{page_w}" dy="{page_h}" grid="1" gridSize="10" '
        f'guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" '
        f'pageScale="1" pageWidth="{page_w}" pageHeight="{page_h}" background="#ffffff">\n'
        "      <root>\n"
        f"{root_body}\n"
        "      </root>\n"
        "    </mxGraphModel>\n"
        "  </diagram>\n"
        "</mxfile>\n"
    )
    # Sanity-check well-formed XML before returning.
    ElementTree.fromstring(xml_out)
    return xml_out
