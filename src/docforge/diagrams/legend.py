"""The key (legend) drawn under a diagram, built from what the scene uses.

The legend is part of the ``Scene``, so the three emitters draw the same
swatches and labels with native shapes and none of them decides a position. It
adds height below the diagram and never moves an element: the key sits above the
caption, wrapping into rows inside the diagram width.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Dict, List, Optional, Tuple

from docforge.diagrams.layout import (
    CAPTION_HEIGHT,
    KEY_ENTRY_GAP,
    KEY_SIZE,
    KEY_TOP_GAP,
    LEGEND_ENTRY_GAP,
    LEGEND_ROW_GAP,
    LEGEND_SIZE,
    LEGEND_SWATCH_GAP,
    LEGEND_SWATCH_H,
    LEGEND_SWATCH_W,
    LEGEND_TOP_GAP,
    LINE_HEIGHT,
    MARGIN,
    MIN_KEY_WIDTH,
    Scene,
    SceneBox,
    SceneCircle,
    SceneFrame,
    SceneKey,
    SceneIcon,
    SceneLegend,
    SceneLegendItem,
    SceneLine,
    SceneText,
    box_decorations,
    line_key_text,
    line_dash,
    marker_lines,
    scene_content_bounds,
    shift_scene,
    text_width,
    uses_new_layout,
    wrap_text,
)
from docforge.diagrams.model import ELEMENT_SHAPE_NAMES, ELEMENT_TYPE_NAMES

# Which types show the key unless the diagram says otherwise.
DEFAULT_LEGEND: Dict[str, str] = {
    "c4-context": "auto",
    "c4-container": "auto",
    "c4-component": "auto",
    "deployment": "auto",
    "sequence": "none",
    "swimlane": "none",
    "dataflow": "none",
    "capability-map": "auto",
    "units": "auto",
    "context-map": "none",
    "layered-view": "auto",
    "value-stream": "none",
    "class-diagram": "none",
    "er-diagram": "none",
    "state-machine": "none",
    "module-dependencies": "none",
}


def legend_mode(diagram) -> str:
    """``auto`` or ``none`` for this diagram, with its type's default."""
    explicit = getattr(diagram, "legend", None)
    if explicit in ("auto", "none"):
        return str(explicit)
    return DEFAULT_LEGEND.get(getattr(diagram, "type", ""), "none")


def _element_label(kind: str, external: bool, shape: str) -> str:
    name = ELEMENT_TYPE_NAMES.get(kind, kind.replace("-", " ").title())
    if shape in ELEMENT_SHAPE_NAMES:
        return f"{name} ({ELEMENT_SHAPE_NAMES[shape]})"
    if external:
        return f"External {name}"
    return name


def _line_label(line: SceneLine) -> str:
    if line.bidirectional:
        # A two-headed arrow has its own convention: symmetric, neither side calls.
        return "Bidirectional relationship"
    if line.dashed:
        return "Asynchronous relation" if line.arrow != "none" else "Dashed line"
    if line.arrow == "none":
        return "Line"
    return "Relationship"


def _frame_label(frame: SceneFrame) -> Optional[str]:
    if frame.style == "lane":
        return None
    if frame.label_position == "top-left":
        return "Deployment node"
    if frame.style == "dashed" and frame.stroke:
        return "Trust boundary"
    return "Boundary"


def _text(label: str) -> Tuple[SceneText, ...]:
    return (SceneText(label, LEGEND_SIZE),)


def _retired_ids(diagram) -> set:
    """Elements a transition view draws retired: dashed like an external one,
    but named for what they are, so the key does not call them external."""
    from docforge.diagrams.infra import RETIRED_PREFIX

    return {
        element.id
        for element in getattr(diagram, "elements", None) or []
        if getattr(element, "external", False) and str(element.label).startswith(RETIRED_PREFIX)
    }


def _element_items(scene: Scene, diagram=None) -> List[SceneLegendItem]:
    """One entry per element style actually drawn, in drawing order."""
    retired = _retired_ids(diagram)
    seen: List[Tuple[str, bool, str, bool]] = []
    items: List[SceneLegendItem] = []
    for box in scene.boxes:
        is_retired = box.id in retired
        key = (box.kind, box.external, box.shape, is_retired)
        if key in seen:
            continue
        seen.append(key)
        if is_retired:
            name = _element_label(box.kind, False, box.shape)
            label = f"Retired {name[:1].lower()}{name[1:]}"
        else:
            label = _element_label(box.kind, box.external, box.shape)
        items.append(
            SceneLegendItem(
                label=label,
                text=_text(label),
                text_x=0.0,
                text_y=0.0,
                text_w=text_width(label, LEGEND_SIZE),
                swatch=box,
            )
        )
    return items


def _frame_items(scene: Scene) -> List[SceneLegendItem]:
    seen: List[Tuple[str, str, Optional[str]]] = []
    items: List[SceneLegendItem] = []
    for frame in scene.frames:
        label = _frame_label(frame)
        if label is None:
            continue
        key = (frame.style, frame.label_position, frame.stroke)
        if key in seen:
            continue
        seen.append(key)
        items.append(
            SceneLegendItem(
                label=label,
                text=_text(label),
                text_x=0.0,
                text_y=0.0,
                text_w=text_width(label, LEGEND_SIZE),
                frame=SceneFrame(
                    id=frame.id,
                    label=frame.label,
                    x=0.0,
                    y=0.0,
                    w=LEGEND_SWATCH_W,
                    h=LEGEND_SWATCH_H,
                    style=frame.style,
                    label_position="none",
                    stroke=frame.stroke,
                    stroke_width=frame.stroke_width,
                    label_color=frame.label_color,
                    label_fill=frame.label_fill,
                ),
            )
        )
    return items


def _line_items(scene: Scene) -> List[SceneLegendItem]:
    seen: List[Tuple[str, str, bool]] = []
    items: List[SceneLegendItem] = []
    for line in scene.lines:
        key = (line_dash(line), str(line.arrow), line.bidirectional)
        if key in seen:
            continue
        seen.append(key)
        label = _line_label(line)
        items.append(
            SceneLegendItem(
                label=label,
                text=_text(label),
                text_x=0.0,
                text_y=0.0,
                text_w=text_width(label, LEGEND_SIZE),
                line=SceneLine(
                    0.0,
                    LEGEND_SWATCH_H / 2,
                    LEGEND_SWATCH_W,
                    LEGEND_SWATCH_H / 2,
                    dashed=line.dashed,
                    dash=line_dash(line),
                    arrow=line.arrow,
                    stroke=line.stroke,
                    bidirectional=line.bidirectional,
                    glued=False,
                ),
            )
        )
    return items


def _line_kind_items(diagram, scene: Scene) -> List[SceneLegendItem]:
    """One key entry per named line kind the figure actually uses."""
    kinds = getattr(diagram, "lines", None) or {}
    if not kinds:
        return []
    from docforge.diagrams.theme import line_tone_stroke

    seen: List[str] = []
    items: List[SceneLegendItem] = []
    for relation in getattr(diagram, "relations", ()):
        key = getattr(relation, "line", None)
        if not key or key in seen or key not in kinds:
            continue
        seen.append(key)
        kind = kinds[key]
        label = kind.label
        items.append(
            SceneLegendItem(
                label=label,
                text=_text(label),
                text_x=0.0,
                text_y=0.0,
                text_w=text_width(label, LEGEND_SIZE),
                line=SceneLine(
                    0.0,
                    LEGEND_SWATCH_H / 2,
                    LEGEND_SWATCH_W,
                    LEGEND_SWATCH_H / 2,
                    dashed=kind.line_dash != "solid",
                    dash=kind.line_dash,
                    arrow="none",
                    stroke=line_tone_stroke(diagram, kind.tone),
                    glued=False,
                    tone=key,
                ),
            )
        )
    return items


def _swatch(item: SceneLegendItem, x: float, y: float) -> SceneLegendItem:
    """Place one entry's swatch at ``x, y``, keeping the real shape and colours."""
    has_symbol = any(
        value is not None
        for value in (item.swatch, item.frame, item.icon, item.line, item.head)
    )
    text_x = x + LEGEND_SWATCH_W + LEGEND_SWATCH_GAP if has_symbol else x
    entry_height = item.height or LEGEND_SWATCH_H
    common = {
        "label": item.label,
        "text": item.text,
        "text_x": text_x,
        "text_y": y + entry_height / 2,
        "text_w": item.text_w,
        "height": entry_height,
    }
    if item.swatch is not None:
        source = item.swatch
        height = LEGEND_SWATCH_H - 6.0 if source.kind == "person" else LEGEND_SWATCH_H
        top = y + (LEGEND_SWATCH_H - height if source.kind == "person" else 0.0)
        swatch = SceneBox(
            id="legend-swatch",
            kind=source.kind,
            x=x,
            y=top,
            w=LEGEND_SWATCH_W,
            h=height,
            fill=source.fill,
            stroke=source.stroke,
            external=source.external,
            shape=source.shape,
            text_color=source.text_color,
            chrome_color=source.chrome_color,
        )
        swatch = replace(
            swatch,
            decorations=box_decorations(source.kind, source.shape, swatch, compact=True),
        )
        head = None
        if source.kind == "person":
            head = SceneCircle(
                cx=x + LEGEND_SWATCH_W / 2,
                cy=y + 2.5,
                r=2.5,
                fill=source.fill,
                stroke=source.stroke,
                stroke_width=source.stroke_width,
            )
        return SceneLegendItem(**common, swatch=swatch, head=head)
    if item.frame is not None:
        frame = SceneFrame(
            id=item.frame.id,
            label=item.frame.label,
            x=x,
            y=y + 1.0,
            w=LEGEND_SWATCH_W,
            h=LEGEND_SWATCH_H - 2.0,
            style=item.frame.style,
            label_position="none",
            stroke=item.frame.stroke,
            stroke_width=item.frame.stroke_width,
            label_color=item.frame.label_color,
            label_fill=item.frame.label_fill,
        )
        return SceneLegendItem(**common, frame=frame)
    if item.icon is not None:
        source = item.icon
        intrinsic_w = float(getattr(source.icon, "width", 0) or 1)
        intrinsic_h = float(getattr(source.icon, "height", 0) or 1)
        scale = min(LEGEND_SWATCH_W / intrinsic_w, LEGEND_SWATCH_H / intrinsic_h)
        width, height = intrinsic_w * scale, intrinsic_h * scale
        icon = SceneIcon(
            x + (LEGEND_SWATCH_W - width) / 2,
            y + (LEGEND_SWATCH_H - height) / 2,
            width,
            height,
            source.icon,
        )
        return SceneLegendItem(**common, icon=icon)
    if item.line is not None:
        line = SceneLine(
            x,
            y + LEGEND_SWATCH_H / 2,
            x + LEGEND_SWATCH_W,
            y + LEGEND_SWATCH_H / 2,
            dashed=bool(item.line.dashed),
            dash=item.line.dash,
            arrow=item.line.arrow,
            stroke=item.line.stroke,
            bidirectional=item.line.bidirectional,
            glued=False,
        )
        return SceneLegendItem(**common, line=line)
    # Plain text only (the "Icons:" label): no symbol, so no line is drawn.
    return SceneLegendItem(**common)


def _icon_items(scene: Scene) -> List[SceneLegendItem]:
    """One row named "Icons:", then every icon the scene uses in first-use order."""
    if not scene.icons:
        return []
    items = [
        SceneLegendItem(
            label="Icons:",
            text=_text("Icons:"),
            text_x=0.0,
            text_y=0.0,
            text_w=text_width("Icons:", LEGEND_SIZE),
            row_break=True,
        )
    ]
    seen: List[str] = []
    for icon in scene.icons:
        identity = getattr(icon.icon, "id", "")
        if identity in seen:
            continue
        seen.append(identity)
        title = getattr(icon.icon, "title", "") or identity
        items.append(
            SceneLegendItem(
                label=title,
                text=_text(title),
                text_x=0.0,
                text_y=0.0,
                text_w=text_width(title, LEGEND_SIZE),
                icon=icon,
            )
        )
    return items


def _place_rows(
    items: List[SceneLegendItem],
    available: float,
    diagram=None,
    left: float = MARGIN,
) -> SceneLegend:
    """Lay entries out in rows inside ``available`` width, from ``left``.

    Returns the entries at relative ``y`` positions starting at zero; the caller
    attaches or moves the block.
    """
    x = left
    y = 0.0
    placed: List[SceneLegendItem] = []
    row_width = 0.0
    width = 0.0
    row_height = 0.0
    for item in items:
        if item.row_break and x > left:
            width = max(width, row_width)
            x = left
            y += row_height + LEGEND_ROW_GAP
            row_width = 0.0
            row_height = 0.0
        symbol_width = (
            LEGEND_SWATCH_W + LEGEND_SWATCH_GAP
            if any(
                value is not None
                for value in (item.swatch, item.frame, item.icon, item.line, item.head)
            )
            else 0.0
        )
        # A named line kind's label wraps to the figure's width instead of
        # widening the figure (phase 14 R6). A default diagram keeps the
        # historical single-line entry, so its bytes never move.
        if item.line is not None and item.line.tone and uses_new_layout(diagram):
            wrap_width = max(
                available - symbol_width - LEGEND_ENTRY_GAP, 40.0
            )
            if item.text_w > wrap_width:
                broken = wrap_text(item.label, wrap_width, LEGEND_SIZE) or [item.label]
                item = replace(
                    item,
                    text=tuple(SceneText(line, LEGEND_SIZE) for line in broken),
                    text_w=max(text_width(line, LEGEND_SIZE) for line in broken),
                )
        entry_height = max(
            LEGEND_SWATCH_H,
            len(item.text) * LEGEND_SIZE * LINE_HEIGHT,
        )
        item = replace(item, height=entry_height)
        entry_width = symbol_width + item.text_w + LEGEND_ENTRY_GAP
        if x > left and x + entry_width - LEGEND_ENTRY_GAP > left + available:
            width = max(width, row_width)
            x = left
            y += row_height + LEGEND_ROW_GAP
            row_width = 0.0
            row_height = 0.0
        placed.append(_swatch(item, x, y))
        x += entry_width
        row_width = x - left - LEGEND_ENTRY_GAP
        row_height = max(row_height, entry_height)
    width = max(width, row_width)
    height = y + row_height
    return SceneLegend(x=left, y=0.0, w=width, h=height, items=tuple(placed))


def build_legend(
    scene: Scene, diagram=None, only_line_kinds: bool = False
) -> Optional[SceneLegend]:
    """Every swatch the scene uses, wrapped into rows under it.

    With ``only_line_kinds`` the key holds just the named line kinds: a coloured
    line still needs its explanation when the diagram asks for ``legend: none``.
    """
    if only_line_kinds:
        items = _line_kind_items(diagram, scene)
    else:
        items = (
            _element_items(scene, diagram)
            + _frame_items(scene)
            + _line_kind_items(diagram, scene)
            + _line_items(scene)
            + _icon_items(scene)
        )
    if not items:
        return None
    available = max(scene.width - 2 * MARGIN, LEGEND_SWATCH_W + 60.0)
    return _place_rows(items, available, diagram, left=MARGIN)


def with_legend(scene: Scene, diagram) -> Scene:
    """Attach the key below the diagram and grow the canvas, above the caption.

    The diagram's own geometry is untouched: only the height changes. Without
    the key (``legend: none``) the scene keeps its exact previous numbers, unless
    the figure uses a named line kind: that colour needs its key, so the line
    kinds alone are still drawn.
    """
    from docforge.diagrams.economy import key_notes

    scene = with_line_key(scene, notes=key_notes(diagram))
    only_line_kinds = legend_mode(diagram) != "auto"
    legend = build_legend(scene, diagram, only_line_kinds=only_line_kinds)
    if legend is None:
        return scene
    return _attach_legend(scene, legend)


def _attach_legend(scene: Scene, legend: SceneLegend) -> Scene:
    """Place an already wrapped key under the drawing, above the caption."""
    _, _, _, content_bottom = scene_content_bounds(
        scene.frames, scene.boxes, scene.circles, scene.lines, scene.pills
    )
    bottom = content_bottom
    if scene.key is not None:
        # A numbered step key is already under the drawing; the line-kind key
        # goes below it, never on top of it.
        bottom = max(bottom, scene.key.y + scene.key.h)
    top = bottom + LEGEND_TOP_GAP
    items = tuple(
        SceneLegendItem(
            label=item.label,
            text=item.text,
            text_x=item.text_x,
            text_y=item.text_y + top,
            text_w=item.text_w,
            swatch=_shifted_box(item.swatch, top),
            head=_shifted_circle(item.head, top),
            line=_shifted_line(item.line, top),
            frame=_shifted_frame(item.frame, top),
            icon=_shifted_icon(item.icon, top),
            row_break=item.row_break,
            height=item.height,
        )
        for item in legend.items
    )
    scene.legend = SceneLegend(
        x=legend.x, y=top, w=legend.w, h=legend.h, items=items
    )
    # A very narrow diagram cannot hold one entry; widen the canvas rather than
    # let the key stick out past the diagram.
    scene.width = max(scene.width, legend.x + legend.w + MARGIN)
    scene.height += LEGEND_TOP_GAP + legend.h
    return scene


def with_line_kind_legend(scene: Scene, diagram) -> Scene:
    """Attach only the named line kinds, for a style with no generic legend."""
    legend = build_legend(scene, diagram, only_line_kinds=True)
    if legend is None:
        return scene
    return _attach_legend(scene, legend)


def build_line_key(
    scene: Scene, parentheses: bool = False, notes: Tuple[str, ...] = ()
) -> Optional[SceneKey]:
    """The numbered key for relation labels that became markers, under a figure.

    ``parentheses`` writes the relation technology as ``(HTTPS)`` instead of
    ``[HTTPS]``, the cloud-style key "1  Label (technology)". ``notes`` are
    plain key lines a pill rewrite adds after the steps (phase 16 R5).
    """
    markers = marker_lines(scene.lines)
    if not markers and not notes:
        return None
    available = max(scene.width - 2 * MARGIN, MIN_KEY_WIDTH)
    lines: List[SceneText] = []
    width = 0.0
    texts = [
        f"{line.marker}  {line_key_text(line, parentheses=parentheses)}" for line in markers
    ] + list(notes)
    for text in texts:
        wrapped = wrap_text(text, available, KEY_SIZE) or [text]
        for broken in wrapped:
            lines.append(SceneText(broken, KEY_SIZE))
            width = max(width, text_width(broken, KEY_SIZE))
    height = len(lines) * KEY_SIZE * LINE_HEIGHT + KEY_ENTRY_GAP
    return SceneKey(x=MARGIN, y=0.0, w=width, h=height, lines=tuple(lines))


def with_line_key(
    scene: Scene, parentheses: bool = False, notes: Tuple[str, ...] = ()
) -> Scene:
    """Attach the marker key under the drawing, above the legend and caption."""
    key = build_line_key(scene, parentheses=parentheses, notes=notes)
    if key is None:
        return scene
    # Below every frame, box and marker, with the same gap in every scene: the
    # compact margin is not the MARGIN the old subtraction assumed (phase 14 R5).
    _, _, _, content_bottom = scene_content_bounds(
        scene.frames, scene.boxes, scene.circles, scene.lines, scene.pills
    )
    top = content_bottom + KEY_TOP_GAP
    scene.key = SceneKey(x=key.x, y=top, w=key.w, h=key.h, lines=key.lines)
    scene.height += KEY_TOP_GAP + key.h
    return scene


def _shifted_box(
    box: Optional[SceneBox], dy: float, dx: float = 0.0
) -> Optional[SceneBox]:
    if box is None:
        return None
    shifted = replace(box, x=box.x + dx, y=box.y + dy)
    return replace(
        shifted,
        decorations=box_decorations(
            shifted.kind, shifted.shape, shifted, compact=True
        ),
    )


def _shifted_circle(
    circle: Optional[SceneCircle], dy: float, dx: float = 0.0
) -> Optional[SceneCircle]:
    if circle is None:
        return None
    return SceneCircle(
        cx=circle.cx + dx, cy=circle.cy + dy, r=circle.r, fill=circle.fill,
        stroke=circle.stroke, stroke_width=circle.stroke_width,
    )


def _shifted_line(
    line: Optional[SceneLine], dy: float, dx: float = 0.0
) -> Optional[SceneLine]:
    if line is None:
        return None
    return SceneLine(
        line.x1 + dx,
        line.y1 + dy,
        line.x2 + dx,
        line.y2 + dy,
        dashed=line.dashed,
        dash=line.dash,
        arrow=line.arrow,
        stroke=line.stroke,
        bidirectional=line.bidirectional,
        glued=line.glued,
        stroke_width=line.stroke_width,
        tone=line.tone,
        free=line.free,
    )


def _shifted_icon(
    icon: Optional[SceneIcon], dy: float, dx: float = 0.0
) -> Optional[SceneIcon]:
    if icon is None:
        return None
    return SceneIcon(
        icon.x + dx,
        icon.y + dy,
        icon.width,
        icon.height,
        icon.icon,
        tile=icon.tile,
        box_width=icon.box_width,
        box_height=icon.box_height,
    )


def _shifted_frame(
    frame: Optional[SceneFrame], dy: float, dx: float = 0.0
) -> Optional[SceneFrame]:
    if frame is None:
        return None
    return SceneFrame(
        id=frame.id,
        label=frame.label,
        x=frame.x + dx,
        y=frame.y + dy,
        w=frame.w,
        h=frame.h,
        style=frame.style,
        label_position="none",
        stroke=frame.stroke,
        stroke_width=frame.stroke_width,
        label_color=frame.label_color,
        label_fill=frame.label_fill,
    )


# ---- Key position (phase 15 R2) ----

# Room between the drawing and a key block that sits beside or above it.
KEY_BLOCK_GAP = 8.0


def key_position(diagram) -> str:
    """Where the key sits: ``bottom`` (the historical place), ``top-left`` or ``right``."""
    position = getattr(diagram, "key", "bottom") or "bottom"
    # ``auto`` is settled before layout; without a region it means bottom.
    return "bottom" if position == "auto" else position


def _block_items(scene: Scene) -> List[SceneLegendItem]:
    """The block a non-bottom key draws: the numbered key, then the legend."""
    items: List[SceneLegendItem] = []
    if scene.key is not None:
        for line in scene.key.lines:
            items.append(
                SceneLegendItem(
                    label=line.text,
                    text=(line,),
                    text_x=0.0,
                    text_y=0.0,
                    text_w=text_width(line.text, line.size),
                    height=max(LEGEND_SWATCH_H, line.size * LINE_HEIGHT),
                )
            )
    if scene.legend is not None:
        items.extend(scene.legend.items)
    return items


def _has_symbol(item: SceneLegendItem) -> bool:
    return any(
        value is not None
        for value in (item.swatch, item.frame, item.icon, item.line, item.head)
    )


def _wrapped_entry(item: SceneLegendItem, text_limit: float) -> SceneLegendItem:
    """Re-wrap one entry to a narrower limit, from its raw label."""
    if item.text_w <= text_limit or not item.label:
        return item
    size = item.text[0].size if item.text else LEGEND_SIZE
    broken = wrap_text(item.label, max(text_limit, 40.0), size) or [item.label]
    return replace(
        item,
        text=tuple(SceneText(line, size) for line in broken),
        text_w=max(text_width(line, size) for line in broken),
    )


def _place_columns(
    items: List[SceneLegendItem], available_height: float, wrap_width: float
) -> SceneLegend:
    """Lay entries out in columns, each no taller than the available height.

    The block wraps to the scene height, not its width (phase 15 R2): a key to
    the right of a wide, short figure grows sideways instead of taller.
    """
    prepared: List[SceneLegendItem] = [
        _wrapped_entry(
            item,
            wrap_width
            - (
                LEGEND_SWATCH_W + LEGEND_SWATCH_GAP
                if _has_symbol(item)
                else 0.0
            ),
        )
        for item in items
    ]
    columns: List[List[SceneLegendItem]] = []
    current: List[SceneLegendItem] = []
    used = 0.0
    for item in prepared:
        height = item.height or LEGEND_SWATCH_H
        if current and used + height > available_height:
            columns.append(current)
            current = []
            used = 0.0
        current.append(item)
        used += height + LEGEND_ROW_GAP
    if current:
        columns.append(current)

    placed: List[SceneLegendItem] = []
    x = 0.0
    tallest = 0.0
    for column in columns:
        y = 0.0
        column_width = 0.0
        for item in column:
            height = item.height or LEGEND_SWATCH_H
            item = replace(item, height=height)
            placed.append(_swatch(item, x, y))
            column_width = max(
                column_width,
                item.text_w
                + (
                    LEGEND_SWATCH_W + LEGEND_SWATCH_GAP
                    if _has_symbol(item)
                    else 0.0
                ),
            )
            y += height + LEGEND_ROW_GAP
        tallest = max(tallest, y - LEGEND_ROW_GAP)
        x += column_width + LEGEND_ENTRY_GAP
    width = x - LEGEND_ENTRY_GAP if columns else 0.0
    return SceneLegend(x=0.0, y=0.0, w=width, h=tallest, items=tuple(placed))


def _move_legend(legend: SceneLegend, dx: float, dy: float) -> SceneLegend:
    """Move every entry of an already placed legend."""
    items = tuple(
        replace(
            item,
            text_x=item.text_x + dx,
            text_y=item.text_y + dy,
            swatch=_shifted_box(item.swatch, dy, dx),
            head=_shifted_circle(item.head, dy, dx),
            line=_shifted_line(item.line, dy, dx),
            frame=_shifted_frame(item.frame, dy, dx),
            icon=_shifted_icon(item.icon, dy, dx),
        )
        for item in legend.items
    )
    return SceneLegend(
        x=legend.x + dx, y=legend.y + dy, w=legend.w, h=legend.h, items=items
    )


def apply_key_position(scene: Scene, diagram) -> Scene:
    """Move the key off the bottom when the diagram asks for it (phase 15 R2).

    ``top-left`` puts the block above the first row and moves the drawing down by
    the block's height; ``right`` puts it beside the drawing, top aligned, and
    wraps it to the scene height so a height-limited figure keeps its size. The
    default ``bottom`` never reaches this function, so the historical geometry is
    untouched.
    """
    position = key_position(diagram)
    if position == "bottom":
        return scene
    if scene.key is None and scene.legend is None:
        return scene
    items = _block_items(scene)
    left, top, right, bottom = scene_content_bounds(
        scene.frames, scene.boxes, scene.circles, scene.lines, scene.pills
    )
    caption = CAPTION_HEIGHT if scene.caption else 0.0
    # The key was already appended under the drawing; take it back out.
    scene.key = None
    scene.legend = None
    scene.height = bottom + MARGIN + caption
    if position == "top-left":
        block = _place_rows(
            items,
            max(right - left, LEGEND_SWATCH_W + 60.0),
            diagram,
            left=0.0,
        )
        gap = block.h + KEY_BLOCK_GAP
        scene = shift_scene(scene, 0.0, gap)
        scene.legend = _move_legend(block, left, top)
        scene.height = bottom + gap + MARGIN + caption
        scene.width = max(scene.width, left + block.w + MARGIN)
        return scene
    # ``right``: wrap to the content height, top aligned beside the drawing.
    available_height = max(bottom - top, LEGEND_SWATCH_H)
    block = _place_columns(
        items, available_height, max(LEGEND_SWATCH_W + 60.0, scene.width * 0.5)
    )
    x = right + KEY_BLOCK_GAP
    scene.legend = _move_legend(block, x, top)
    scene.width = max(scene.width, x + block.w + MARGIN)
    return scene
