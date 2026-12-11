"""Capability maps: nested business capabilities coloured by a heat value.

The notation follows business capability modelling as described by the BIZBOK
Guide and TOGAF: level 1 capabilities are columns, level 2 capabilities are
boxes inside a column, and level 3 capabilities are boxes inside a level 2
capability. ArchiMate draws the same hierarchy as nested elements. The layout is
automatic and deterministic: no ``at`` coordinates are needed or accepted.

Each capability carries a ``heat`` value from 1 to 5. The diagram colours every
level with the same five-step scale and draws a key under the drawing, so a
reader can compare maturity (CMMI levels 1 to 5), strategic importance or
investment at a glance.
"""

from __future__ import annotations

from typing import Dict, List, Literal, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from docforge.diagrams.layout import (
    CAPTION_HEIGHT,
    FRAME_LABEL_SIZE,
    LEGEND_ENTRY_GAP,
    LEGEND_SIZE,
    LEGEND_SWATCH_GAP,
    LEGEND_SWATCH_H,
    LEGEND_SWATCH_W,
    LEGEND_TOP_GAP,
    MARGIN,
    Scene,
    SceneBox,
    SceneFrame,
    SceneLegend,
    SceneLegendItem,
    SceneText,
    TEXT_PAD,
    text_width,
    wrap_text,
)
from docforge.diagrams.model import (
    ELEMENT_ID_PATTERN,
    DiagramError,
    describe_validation_errors,
    diagram_caption,
)
from docforge.diagrams.host import current_tokens

CAPABILITY_HEAT_SCALES = ("maturity", "importance", "investment")

CAP_COL_W = 220.0
CAP_COL_GAP = 20.0
CAP_L1_HEADER = 30.0
CAP_L2_HEADER = 26.0
CAP_L3_H = 38.0
CAP_L3_GAP = 8.0
CAP_L2_GAP = 10.0
CAP_PAD = 10.0
CAP_L3_PAD = CAP_PAD
CAP_L3_COLUMNS = 2

CAP_BOX_SIZE = 9.0
CAP_MAX_BOX_LINES = 3

# CMMI levels 1 to 5, and the wording used for the other two heat scales.
HEAT_LABELS: Dict[str, Tuple[str, ...]] = {
    "maturity": (
        "Initial",
        "Managed",
        "Defined",
        "Quantitatively managed",
        "Optimizing",
    ),
    "importance": ("Low", "Moderate", "High", "Very high", "Critical"),
    "investment": ("Minimal", "Low", "Moderate", "High", "Strategic"),
}


class Capability(BaseModel):
    """One business capability at level 1, 2 or 3."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., pattern=ELEMENT_ID_PATTERN)
    name: str = Field(..., min_length=1)
    level: int = 1
    parent: Optional[str] = Field(None, pattern=ELEMENT_ID_PATTERN)
    heat: int = 3
    owner: Optional[str] = None
    applications: List[str] = Field(default_factory=list)

    @field_validator("applications", mode="before")
    @classmethod
    def _list_from_text(cls, value):
        if value is None:
            return []
        if isinstance(value, str):
            return [item.strip() for item in value.replace(";", ",").split(",") if item.strip()]
        return value


class CapabilityDiagram(BaseModel):
    """A complete capability map: its capabilities and the heat scale."""

    model_config = ConfigDict(extra="forbid")

    id: Optional[str] = None
    type: Literal["capability-map"] = "capability-map"
    # The text alternative screen readers announce; generated when omitted.
    alt: Optional[str] = Field(None, min_length=1, max_length=1000)
    title: Optional[str] = None
    style: Optional[Literal["classic", "outline", "cloud"]] = None
    heat_scale: Literal["maturity", "importance", "investment"] = "maturity"
    legend: Optional[Literal["auto", "none"]] = None
    orientation: Literal["auto", "portrait", "landscape"] = "auto"
    # Phase 21 review: ``min_text`` asks for printed text of that size on a
    # slide; ``wrap`` starts a new row of level 1 columns after that many.
    min_text: Optional[float] = Field(None, gt=0, le=40)
    wrap: Optional[int] = Field(None, ge=1)
    capabilities: List[Capability] = Field(..., min_length=1)

    def capability_by_id(self, capability_id: str) -> Optional[Capability]:
        return next(
            (item for item in self.capabilities if item.id == capability_id), None
        )


CAPABILITY_MODELS = {
    "": CapabilityDiagram,
    "capabilities": Capability,
}


def validate_capability_data(data: Dict[str, object]) -> CapabilityDiagram:
    """Build the model from parsed YAML, with the same readable field errors."""
    if data.get("type") != "capability-map":
        raise DiagramError("type must be 'capability-map'")
    try:
        return CapabilityDiagram.model_validate(data)
    except ValidationError as error:
        raise DiagramError(describe_validation_errors(error, CAPABILITY_MODELS)) from error


def capability_columns(
    diagram: CapabilityDiagram,
) -> List[Tuple[Capability, List[Capability]]]:
    """The level 1 columns, each with its level 2 capabilities.

    Capabilities that cannot be reached from a root (an unknown parent, a cycle
    or a fourth level) get a column of their own instead of disappearing from
    the drawing. Validation reports them; the map still shows what the data
    declares.
    """
    known = {item.id for item in diagram.capabilities}
    children: Dict[str, List[Capability]] = {}
    for item in diagram.capabilities:
        if item.parent in known:
            children.setdefault(item.parent, []).append(item)

    roots = [item for item in diagram.capabilities if not item.parent or item.parent not in known]
    columns: List[Tuple[Capability, List[Capability]]] = []
    visited: set[str] = set()
    for root in roots:
        level_two = children.get(root.id, [])
        columns.append((root, level_two))
        visited.add(root.id)
        for item in level_two:
            visited.add(item.id)
            visited.update(child.id for child in children.get(item.id, []))
    for item in diagram.capabilities:
        if item.id not in visited:
            columns.append((item, []))
    return columns


def _heat_style(level: int) -> Dict[str, str]:
    key = f"heat{min(5, max(1, int(level)))}"
    styles = current_tokens().diagram.get("capability", {})
    return styles.get(key) or styles.get("heat3") or {
        "fill": "#FFFFFF",
        "stroke": "#444444",
        "text": "#222222",
    }


def heat_label(scale: str, level: int) -> str:
    """The wording of one heat step in a scale, such as ``2 Managed``."""
    labels = HEAT_LABELS.get(scale, HEAT_LABELS["maturity"])
    return f"{level} {labels[level - 1]}"


def _box_text(name: str, width: float) -> Tuple[SceneText, ...]:
    lines = wrap_text(name, max(10.0, width - 2 * TEXT_PAD), CAP_BOX_SIZE)
    return tuple(SceneText(line, CAP_BOX_SIZE) for line in lines)


def _level_two_height(level_three: Sequence[Capability]) -> float:
    if not level_three:
        return CAP_L2_HEADER + 14.0
    rows = (len(level_three) + CAP_L3_COLUMNS - 1) // CAP_L3_COLUMNS
    return CAP_L2_HEADER + rows * CAP_L3_H + (rows - 1) * CAP_L3_GAP + CAP_PAD


def _level_two_width() -> float:
    return CAP_COL_W - 2 * CAP_PAD


def build_capability_scene(diagram: CapabilityDiagram, caption: bool = True) -> Scene:
    """Lay out the nested capability boxes and attach the heat key."""
    columns = capability_columns(diagram)
    frames: List[SceneFrame] = []
    boxes: List[SceneBox] = []
    content_bottom = MARGIN
    level_two_width = _level_two_width()
    per_row = diagram.wrap or max(1, len(columns))
    heights = []
    for root, level_two in columns:
        inner = sum(
            _level_two_height(
                [child for child in diagram.capabilities if child.parent == item.id]
            )
            + CAP_L2_GAP
            for item in level_two
        )
        heights.append(
            CAP_L1_HEADER + inner - CAP_L2_GAP + CAP_PAD
            if level_two
            else CAP_L1_HEADER + 14.0
        )
    row_tops: List[float] = []
    top = 0.0
    for start in range(0, len(columns), per_row):
        row_tops.append(top)
        top += max(heights[start : start + per_row]) + CAP_COL_GAP
    # Both sides of a level 2 container keep the same inner padding. The level
    # 3 grid is sized from those two edges, never from the container's width.
    for index, (root, level_two) in enumerate(columns):
        offset = row_tops[index // per_row]
        x = MARGIN + (index % per_row) * (CAP_COL_W + CAP_COL_GAP)
        content_left = x + CAP_PAD + CAP_L3_PAD
        content_right = x + CAP_COL_W - CAP_PAD - CAP_L3_PAD
        box_area_width = content_right - content_left
        box_width = (box_area_width - CAP_L3_GAP) / CAP_L3_COLUMNS
        cursor = MARGIN + offset + CAP_L1_HEADER
        level_two_rows: List[Tuple[Capability, float]] = []
        for item in level_two:
            height = _level_two_height(
                [child for child in diagram.capabilities if child.parent == item.id]
            )
            level_two_rows.append((item, height))
            cursor += height + CAP_L2_GAP
        if level_two_rows:
            column_bottom = cursor - CAP_L2_GAP + CAP_PAD
        else:
            column_bottom = MARGIN + offset + CAP_L1_HEADER + 14.0
        content_bottom = max(content_bottom, column_bottom)

        style = _heat_style(root.heat)
        frames.append(
            SceneFrame(
                id=root.id,
                label=root.name,
                x=x,
                y=MARGIN + offset,
                w=CAP_COL_W,
                h=column_bottom - MARGIN - offset,
                style="solid",
                label_position="top-left",
                fill=style["fill"],
                stroke=style["stroke"],
                stroke_width=1.25,
                label_color=style["text"],
                label_fill=style["fill"],
            )
        )

        level_two_top = MARGIN + offset + CAP_L1_HEADER
        for item, height in level_two_rows:
            item_style = _heat_style(item.heat)
            frames.append(
                SceneFrame(
                    id=item.id,
                    label=item.name,
                    x=x + CAP_PAD,
                    y=level_two_top,
                    w=level_two_width,
                    h=height,
                    style="solid",
                    label_position="top-left",
                    fill=item_style["fill"],
                    stroke=item_style["stroke"],
                    stroke_width=1.0,
                    label_color=item_style["text"],
                    label_fill=item_style["fill"],
                )
            )
            children = [
                child for child in diagram.capabilities if child.parent == item.id
            ]
            for position, child in enumerate(children):
                row = position // CAP_L3_COLUMNS
                column = position % CAP_L3_COLUMNS
                full_width = (
                    column == 0
                    and position == len(children) - 1
                    and len(children) % CAP_L3_COLUMNS == 1
                )
                width = box_area_width if full_width else box_width
                box_x = content_left + column * (box_width + CAP_L3_GAP)
                box_y = level_two_top + CAP_L2_HEADER + row * (CAP_L3_H + CAP_L3_GAP)
                child_style = _heat_style(child.heat)
                boxes.append(
                    SceneBox(
                        id=child.id,
                        kind="capability",
                        x=box_x,
                        y=box_y,
                        w=width,
                        h=CAP_L3_H,
                        fill=child_style["fill"],
                        stroke=child_style["stroke"],
                        text=_box_text(child.name, width),
                        shape="rect",
                        text_color=child_style["text"],
                        stroke_width=1.0,
                    )
                )
            level_two_top += height + CAP_L2_GAP

    left = MARGIN
    width = (
        max(
            [frame.x + frame.w for frame in frames] + [box.x + box.w for box in boxes],
            default=left + CAP_COL_W,
        )
        + MARGIN
    )
    height = content_bottom + MARGIN
    scene = Scene(width=width, height=height, frames=frames, boxes=boxes)

    if caption:
        scene.caption = diagram_caption(diagram)
        scene.height += CAPTION_HEIGHT

    return _with_heat_legend(scene, diagram)


def _with_heat_legend(scene: Scene, diagram: CapabilityDiagram) -> Scene:
    """Draw the five heat swatches under the map, above the caption."""
    from docforge.diagrams.legend import legend_mode

    if legend_mode(diagram) != "auto":
        return scene

    bottom = scene.height - MARGIN - (CAPTION_HEIGHT if scene.caption else 0.0)
    top = bottom + LEGEND_TOP_GAP
    x = MARGIN
    items: List[SceneLegendItem] = []
    for level in range(1, 6):
        style = _heat_style(level)
        label = heat_label(diagram.heat_scale, level)
        text = (SceneText(label, LEGEND_SIZE),)
        widest = text_width(label, LEGEND_SIZE)
        swatch = SceneBox(
            id=f"legend-heat-{level}",
            kind="capability",
            x=x,
            y=top,
            w=LEGEND_SWATCH_W,
            h=LEGEND_SWATCH_H,
            fill=style["fill"],
            stroke=style["stroke"],
            shape="rect",
            text_color=style["text"],
            stroke_width=1.0,
        )
        items.append(
            SceneLegendItem(
                label=label,
                text=text,
                text_x=x + LEGEND_SWATCH_W + LEGEND_SWATCH_GAP,
                text_y=top + LEGEND_SWATCH_H / 2,
                text_w=widest,
                swatch=swatch,
            )
        )
        x += LEGEND_SWATCH_W + LEGEND_SWATCH_GAP + widest + LEGEND_ENTRY_GAP

    width = x - MARGIN - LEGEND_ENTRY_GAP
    scene.legend = SceneLegend(
        x=MARGIN, y=top, w=width, h=LEGEND_SWATCH_H, items=tuple(items)
    )
    scene.width = max(scene.width, width + 2 * MARGIN)
    scene.height += LEGEND_TOP_GAP + LEGEND_SWATCH_H
    return scene


def place_capability_map(diagram: CapabilityDiagram) -> CapabilityDiagram:
    """A capability map is always automatic; there is nothing to freeze."""
    return diagram


def _problem(rule: str, message: str):
    from docforge.diagrams.validate import DiagramProblem

    return DiagramProblem(rule, message)


def _cycle_problem(diagram: CapabilityDiagram) -> List:
    by_id = {item.id: item for item in diagram.capabilities}
    problems = []
    for item in diagram.capabilities:
        seen = {item.id}
        parent = item.parent
        while parent and parent in by_id:
            if parent in seen:
                problems.append(
                    _problem(
                        "diagram_node_cycle",
                        f"capability '{item.id}' has a cycle in its parents",
                    )
                )
                break
            seen.add(parent)
            parent = by_id[parent].parent
    return problems


def check_capability_map(diagram: CapabilityDiagram):
    """The capability rules. Every problem is an error in the drawing."""
    problems = []
    seen: set[str] = set()
    by_id = {item.id: item for item in diagram.capabilities}
    for item in diagram.capabilities:
        if item.id in seen:
            problems.append(
                _problem("diagram_duplicate_id", f"duplicate capability id '{item.id}'")
            )
        seen.add(item.id)

    for item in diagram.capabilities:
        if item.parent and item.parent not in by_id:
            problems.append(
                _problem(
                    "diagram_unknown_reference",
                    f"capability '{item.id}' names unknown parent '{item.parent}'",
                )
            )
        if item.level not in (1, 2, 3):
            problems.append(
                _problem(
                    "diagram_capability_level",
                    f"capability '{item.id}' has level {item.level}; the map draws "
                    "levels 1 to 3",
                )
            )
        elif item.parent and item.parent in by_id:
            parent = by_id[item.parent]
            if item.level != parent.level + 1:
                problems.append(
                    _problem(
                        "diagram_capability_level",
                        f"capability '{item.id}' is level {item.level} but its parent "
                        f"'{parent.id}' is level {parent.level}; a child is exactly one "
                        "level below its parent",
                    )
                )
        elif item.level != 1:
            problems.append(
                _problem(
                    "diagram_capability_level",
                    f"capability '{item.id}' is level {item.level} without a parent; "
                    "only a level 1 capability has no parent",
                )
            )
        if not 1 <= item.heat <= 5:
            problems.append(
                _problem(
                    "diagram_capability_heat",
                    f"capability '{item.id}' has heat {item.heat}; the heat scale is 1 to 5",
                )
            )

    problems.extend(_cycle_problem(diagram))
    problems.extend(_text_problems(diagram))
    return problems


def _text_problems(diagram: CapabilityDiagram):
    problems = []
    scene = build_capability_scene(diagram, caption=False)
    for frame in scene.frames:
        if text_width(frame.label, FRAME_LABEL_SIZE) > frame.w - 12.0:
            problems.append(
                _problem(
                    "diagram_text_overflow",
                    f"capability '{frame.id}' name is wider than its box",
                )
            )
    for box in scene.boxes:
        if len(box.text) > CAP_MAX_BOX_LINES:
            problems.append(
                _problem(
                    "diagram_text_overflow",
                    f"capability '{box.id}' name needs {len(box.text)} lines, "
                    f"but at most {CAP_MAX_BOX_LINES} fit",
                )
            )
    return problems
