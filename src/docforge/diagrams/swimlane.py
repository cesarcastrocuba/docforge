"""Swimlane diagrams: a process drawn as steps across the roles that own them.

One band per lane, one cell per step column. The columns come from a
deterministic longest path over the flows (cycles broken in YAML order), or from
the optional ``at`` on a step. Flows run straight inside a lane and as an elbow
through the gap between two columns when they change lanes.
"""

from __future__ import annotations

from typing import Dict, List, Literal, Optional, Set, Tuple

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from docforge.diagrams.layout import (
    CAPTION_HEIGHT,
    FRAME_LABEL_SIZE,
    LABEL_BELOW_WIDTH,
    LANE_HEADER_W,
    LINE_HEIGHT,
    MARGIN,
    Scene,
    SceneBox,
    SceneFrame,
    SceneLine,
    SceneText,
    TEXT_PAD,
    outline_point,
    wrap_text,
)
from docforge.diagrams.model import (
    ELEMENT_ID_PATTERN,
    DiagramError,
    describe_validation_errors,
    diagram_caption,
)

SWIMLANE_KINDS = frozenset({"start", "end", "task", "decision", "event"})
SWIMLANE_LABELLED_KINDS = frozenset({"task", "decision", "event"})
SWIMLANE_DIRECTIONS = ("LR", "TB")

SWIMLANE_MARGIN = MARGIN
SWIMLANE_BAND_H = 96.0
SWIMLANE_STEP_W = 120.0
SWIMLANE_STEP_H = 56.0
SWIMLANE_CELL_H = 64.0
SWIMLANE_DIAMOND_W = 90.0
SWIMLANE_DIAMOND_H = 64.0
SWIMLANE_CIRCLE_D = 28.0
SWIMLANE_PAD = 12.0
# The gap after every column, so an elbow always has a free corridor, even on
# the last column. The band is a little wider than its last step because of it.
SWIMLANE_STEP_GAP = 40.0

SWIMLANE_LABEL_SIZE = 10.0
SWIMLANE_DECISION_SIZE = 9.0
SWIMLANE_EVENT_SIZE = 9.0
SWIMLANE_FLOW_SIZE = 8.0
SWIMLANE_FLOW_LABEL_WIDTH = 110.0
SWIMLANE_DECISION_TEXT_W = 45.0

MAX_TASK_LINES = 3
MAX_DECISION_LINES = 2
MAX_EVENT_LINES = 2

from docforge.diagrams.host import current_tokens, load_tokens  # noqa: E402

LANE_FILLS = tuple(load_tokens().diagram["swimlane"][k]["fill"] for k in ("lane_even", "lane_odd"))

from docforge.diagrams.host import load_tokens  # noqa: E402

SWIMLANE_STYLES = {k: {**v, "width": {"start": 1.0, "end": 2.0, "task": 1.0, "decision": 1.5, "event": 1.0}.get(k, 1.0)} for k,v in load_tokens().diagram["swimlane"].items()}


class SwimlaneLane(BaseModel):
    """One role band: its id and the label in the header column."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., pattern=ELEMENT_ID_PATTERN)
    label: str = Field(..., min_length=1)


class SwimlaneStep(BaseModel):
    """One step, owned by one lane, with its shape kind."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., pattern=ELEMENT_ID_PATTERN)
    lane: str = Field(..., pattern=ELEMENT_ID_PATTERN)
    kind: str
    label: Optional[str] = None
    at: Optional[int] = Field(None, ge=0)

    @field_validator("label")
    @classmethod
    def _label_size(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and not value.strip():
            raise ValueError("must not be empty when it is given")
        return value

    @model_validator(mode="after")
    def _label_required(self) -> "SwimlaneStep":
        if self.kind in SWIMLANE_LABELLED_KINDS and not self.label:
            raise ValueError(f"kind '{self.kind}' needs a label")
        return self


class SwimlaneFlow(BaseModel):
    """A directed hand-off between two steps."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    from_: str = Field(..., alias="from", pattern=ELEMENT_ID_PATTERN)
    to: str = Field(..., pattern=ELEMENT_ID_PATTERN)
    label: Optional[str] = None


class SwimlaneDiagram(BaseModel):
    """A complete swimlane: its lanes, steps and flows."""

    model_config = ConfigDict(extra="forbid")

    id: Optional[str] = None
    type: Literal["swimlane"] = "swimlane"
    # The text alternative screen readers announce; generated when omitted.
    alt: Optional[str] = Field(None, min_length=1, max_length=1000)
    title: Optional[str] = None
    style: Optional[Literal["classic", "outline", "cloud"]] = None
    direction: str = "LR"
    legend: Optional[Literal["auto", "none"]] = None
    orientation: Literal["auto", "portrait", "landscape"] = "auto"
    lanes: List[SwimlaneLane] = Field(..., min_length=1)
    steps: List[SwimlaneStep] = Field(..., min_length=1)
    flows: List[SwimlaneFlow] = Field(default_factory=list)


SWIMLANE_MODELS = {
    "": SwimlaneDiagram,
    "lanes": SwimlaneLane,
    "steps": SwimlaneStep,
    "flows": SwimlaneFlow,
}


def validate_swimlane_data(data: Dict[str, object]) -> SwimlaneDiagram:
    """Build the model from parsed YAML, with the same readable field errors."""
    if data.get("type") != "swimlane":
        raise DiagramError("type must be 'swimlane'")
    if data.get("direction") not in (None, *SWIMLANE_DIRECTIONS):
        raise DiagramError("direction must be 'LR' or 'TB'")
    try:
        return SwimlaneDiagram.model_validate(data)
    except ValidationError as error:
        raise DiagramError(describe_validation_errors(error, SWIMLANE_MODELS)) from error


def lane_by_id(diagram: SwimlaneDiagram) -> Dict[str, SwimlaneLane]:
    return {lane.id: lane for lane in diagram.lanes}


def step_by_id(diagram: SwimlaneDiagram) -> Dict[str, SwimlaneStep]:
    return {step.id: step for step in diagram.steps}


# Columns


def _edges(diagram: SwimlaneDiagram) -> List[Tuple[int, int]]:
    index = {step.id: position for position, step in enumerate(diagram.steps)}
    edges: List[Tuple[int, int]] = []
    for flow in diagram.flows:
        source = index.get(flow.from_)
        target = index.get(flow.to)
        if source is None or target is None or source == target:
            continue
        edges.append((source, target))
    return edges


def _acyclic_edges(count: int, edges: List[Tuple[int, int]]) -> List[Tuple[int, int]]:
    """Drop the flow that closes a cycle, found by a DFS in YAML order."""
    adjacency: Dict[int, List[Tuple[int, int]]] = {}
    for position, (source, target) in enumerate(edges):
        adjacency.setdefault(source, []).append((position, target))

    kept = [True] * len(edges)
    state = [0] * count  # 0 unvisited, 1 on the stack, 2 done

    def visit(node: int) -> None:
        state[node] = 1
        for position, target in adjacency.get(node, []):
            if state[target] == 1:
                kept[position] = False
            elif state[target] == 0:
                visit(target)
        state[node] = 2

    for node in range(count):
        if state[node] == 0:
            visit(node)
    return [edge for position, edge in enumerate(edges) if kept[position]]


def swimlane_columns(diagram: SwimlaneDiagram) -> Dict[str, int]:
    """The column of each step: a pinned ``at``, else the longest path."""
    count = len(diagram.steps)
    edges = _acyclic_edges(count, _edges(diagram))
    predecessors: Dict[int, List[int]] = {}
    for source, target in edges:
        predecessors.setdefault(target, []).append(source)

    ranks = [0] * count
    for _ in range(count):
        changed = False
        for node in range(count):
            for predecessor in predecessors.get(node, []):
                candidate = ranks[predecessor] + 1
                if candidate > ranks[node]:
                    ranks[node] = candidate
                    changed = True
        if not changed:
            break

    for node, step in enumerate(diagram.steps):
        if step.at is not None:
            ranks[node] = step.at

    # Empty columns are removed, exactly as the grid layout does with cells.
    used = sorted(set(ranks))
    compact = {value: position for position, value in enumerate(used)}
    return {
        step.id: compact[ranks[node]] for node, step in enumerate(diagram.steps)
    }


# Geometry


def _lane_pitch(diagram: SwimlaneDiagram) -> float:
    if diagram.direction == "TB":
        return LANE_HEADER_W + 2 * SWIMLANE_PAD + SWIMLANE_STEP_W
    return SWIMLANE_STEP_W + SWIMLANE_STEP_GAP


def _flow_pitch(diagram: SwimlaneDiagram) -> float:
    if diagram.direction == "TB":
        return SWIMLANE_CELL_H + SWIMLANE_STEP_GAP
    return SWIMLANE_STEP_W + SWIMLANE_STEP_GAP


def swimlane_cell(
    diagram: SwimlaneDiagram, step: SwimlaneStep, columns: Dict[str, int]
) -> Tuple[float, float, float, float]:
    """The full cell of a step: x, y, width and height in points."""
    lane_index = next(
        (position for position, lane in enumerate(diagram.lanes) if lane.id == step.lane),
        0,
    )
    column = columns[step.id]
    if diagram.direction == "TB":
        x = SWIMLANE_MARGIN + lane_index * _lane_pitch(diagram)
        y = SWIMLANE_MARGIN + SWIMLANE_PAD + column * _flow_pitch(diagram)
        return x, y, LANE_HEADER_W + 2 * SWIMLANE_PAD + SWIMLANE_STEP_W, SWIMLANE_CELL_H
    x = SWIMLANE_MARGIN + LANE_HEADER_W + SWIMLANE_PAD + column * _flow_pitch(diagram)
    y = SWIMLANE_MARGIN + lane_index * SWIMLANE_BAND_H
    return x, y, SWIMLANE_STEP_W, SWIMLANE_BAND_H


def _step_size(step: SwimlaneStep) -> Tuple[float, float]:
    if step.kind == "decision":
        return SWIMLANE_DIAMOND_W, SWIMLANE_DIAMOND_H
    if step.kind in ("start", "end", "event"):
        return SWIMLANE_CIRCLE_D, SWIMLANE_CIRCLE_D
    return SWIMLANE_STEP_W, SWIMLANE_STEP_H


def _step_shape(step: SwimlaneStep) -> str:
    if step.kind == "decision":
        return "diamond"
    if step.kind in ("start", "end", "event"):
        return "circle"
    return "round"


def step_boxes(diagram: SwimlaneDiagram) -> Dict[str, Tuple[float, float, float, float]]:
    """The drawn box of each step, centred in its cell."""
    columns = swimlane_columns(diagram)
    boxes: Dict[str, Tuple[float, float, float, float]] = {}
    for step in diagram.steps:
        cell_x, cell_y, cell_w, cell_h = swimlane_cell(diagram, step, columns)
        width, height = _step_size(step)
        center_x, center_y = _cell_centre(diagram, cell_x, cell_y, cell_w, cell_h)
        boxes[step.id] = (
            center_x - width / 2,
            center_y - height / 2,
            width,
            height,
        )
    return boxes


def _cell_centre(
    diagram: SwimlaneDiagram, cell_x: float, cell_y: float, cell_w: float, cell_h: float
) -> Tuple[float, float]:
    if diagram.direction == "TB":
        return cell_x + LANE_HEADER_W + SWIMLANE_PAD + SWIMLANE_STEP_W / 2, cell_y + cell_h / 2
    return cell_x + cell_w / 2, cell_y + cell_h / 2


def _step_text(step: SwimlaneStep) -> Tuple[SceneText, ...]:
    if not step.label or step.kind in ("start", "end"):
        return ()
    if step.kind == "decision":
        lines = wrap_text(step.label, SWIMLANE_DECISION_TEXT_W, SWIMLANE_DECISION_SIZE)
        return tuple(SceneText(line, SWIMLANE_DECISION_SIZE) for line in lines)
    if step.kind == "event":
        lines = wrap_text(
            step.label, LABEL_BELOW_WIDTH - 2 * TEXT_PAD, SWIMLANE_EVENT_SIZE
        )
        return tuple(SceneText(line, SWIMLANE_EVENT_SIZE) for line in lines)
    lines = wrap_text(step.label, SWIMLANE_STEP_W - 2 * TEXT_PAD, SWIMLANE_LABEL_SIZE)
    return tuple(SceneText(line, SWIMLANE_LABEL_SIZE) for line in lines)


def _lane_position(diagram: SwimlaneDiagram, lane_id: str) -> int:
    return next(
        (index for index, lane in enumerate(diagram.lanes) if lane.id == lane_id), 0
    )


def _side_point(
    box: Tuple[float, float, float, float], side: str, shape: str = "rect"
) -> Tuple[float, float]:
    """Where a flow leaves or enters a step: the shape's outline, on that side."""
    x, y, w, h = box
    toward = {
        "left": (x - 1.0, y + h / 2),
        "right": (x + w + 1.0, y + h / 2),
        "top": (x + w / 2, y - 1.0),
        "bottom": (x + w / 2, y + h + 1.0),
    }[side]
    return outline_point(box, toward[0], toward[1], shape)


def _diamond_edge_point(
    box: Tuple[float, float, float, float], side: str, offset: float
) -> Tuple[float, float]:
    """A point on a diamond edge, ``offset`` along it from the vertex."""
    x, y, w, h = box
    cx, cy = x + w / 2, y + h / 2
    if side in ("left", "right"):
        reach = max(-(h / 2 - 4), min(h / 2 - 4, offset))
        inset = (w / 2) * abs(reach) / (h / 2)
        return (x + w - inset if side == "right" else x + inset), cy + reach
    reach = max(-(w / 2 - 4), min(w / 2 - 4, offset))
    inset = (h / 2) * abs(reach) / (w / 2)
    return cx + reach, (y + h - inset if side == "bottom" else y + inset)


def _entry_side(
    direction: str, same_lane: bool, forward: bool, source_lane: int, target_lane: int
) -> str:
    """The target edge a flow enters: the side facing where it comes from."""
    if direction == "LR":
        if same_lane:
            return "left" if forward else "right"
        return "top" if source_lane < target_lane else "bottom"
    if same_lane:
        return "top" if forward else "bottom"
    return "left" if source_lane < target_lane else "right"


def _start_side(
    direction: str, same_lane: bool, forward: bool, source_lane: int, target_lane: int
) -> str:
    """The source edge a non-decision flow leaves from."""
    if direction == "LR":
        return "right" if forward else "left"
    if same_lane:
        return "bottom" if forward else "top"
    return "right" if source_lane < target_lane else "left"


def _decision_side(
    direction: str, same_lane: bool, forward: bool, source_lane: int, target_lane: int
) -> str:
    """A branch leaves a diamond towards its lane, or towards its target."""
    if same_lane:
        if direction == "LR":
            return "right" if forward else "left"
        return "bottom" if forward else "top"
    if direction == "LR":
        return "bottom" if source_lane < target_lane else "top"
    return "right" if source_lane < target_lane else "left"


def _corridor_x(
    diagram: SwimlaneDiagram, source_lane: int, target_lane: int
) -> float:
    """The vertical run of a horizontal-to-horizontal elbow, inside the source band."""
    if target_lane >= source_lane:
        return SWIMLANE_MARGIN + (source_lane + 1) * _lane_pitch(diagram) - 8.0
    return SWIMLANE_MARGIN + source_lane * _lane_pitch(diagram) + 8.0


def _route(
    start: Tuple[float, float],
    start_side: str,
    end: Tuple[float, float],
    entry_side: str,
    corridor: float,
) -> Tuple[Tuple[float, float], ...]:
    """Orthogonal waypoints between an exit point and an entry point."""
    horizontal_start = start_side in ("left", "right")
    horizontal_end = entry_side in ("left", "right")
    if horizontal_start and horizontal_end:
        if abs(start[1] - end[1]) < 0.01:
            return ()
        return ((corridor, start[1]), (corridor, end[1]))
    if not horizontal_start and not horizontal_end:
        if abs(start[0] - end[0]) < 0.01:
            return ()
        middle = (start[1] + end[1]) / 2
        return ((start[0], middle), (end[0], middle))
    if horizontal_start:
        return ((end[0], start[1]),)
    return ((start[0], end[1]),)


def _decision_route(
    start: Tuple[float, float],
    end: Tuple[float, float],
    entry_side: str,
) -> Tuple[Tuple[float, float], ...]:
    """A branch route whose first segment is clear of the diamond's edge.

    The first segment follows the axis the target edge needs, so a branch that
    enters a top or bottom edge starts horizontally and stays inside its band;
    feeding the label off a vertical exit would put it on the lane border.
    """
    if entry_side in ("top", "bottom"):
        if abs(start[1] - end[1]) < 0.01 or abs(start[0] - end[0]) < 0.01:
            return ()
        return ((end[0], start[1]),)
    if abs(start[1] - end[1]) < 0.01 or abs(start[0] - end[0]) < 0.01:
        return ()
    return ((start[0], end[1]),)


def _decision_label_center(
    start: Tuple[float, float],
    first: Tuple[float, float],
    label: Tuple[SceneText, ...],
    branch: int,
    start_side: str,
) -> Tuple[float, float]:
    """Place a branch label 12 pt along the first segment, off the line."""
    dx = first[0] - start[0]
    dy = first[1] - start[1]
    widest = max(len(item.text) * item.size * 0.55 for item in label)
    height = sum(item.size * LINE_HEIGHT for item in label)
    horizontal = abs(dx) >= abs(dy) and dx
    if horizontal and start_side == "bottom":
        side = 1.0  # below a line that leaves the lower slope
    elif horizontal and start_side == "top":
        side = -1.0  # above a line that leaves the upper slope
    else:
        # Branch 0 goes on one side of the line, branch 1 on the other.
        side = -1.0 if branch % 2 == 0 else 1.0
    if horizontal:
        along = 1.0 if dx > 0 else -1.0
        return (
            start[0] + along * (12.0 + widest / 2),
            start[1] + side * (height / 2 + 4.0),
        )
    if dy:
        along = 1.0 if dy > 0 else -1.0
        return (
            start[0] + side * (widest / 2 + 4.0),
            start[1] + along * (12.0 + height / 2),
        )
    return start


def _flow_lines(diagram: SwimlaneDiagram) -> List[SceneLine]:
    boxes = step_boxes(diagram)
    columns = swimlane_columns(diagram)
    steps = step_by_id(diagram)
    lane_positions = {
        step.id: _lane_position(diagram, step.lane) for step in diagram.steps
    }

    parts = []
    for flow in diagram.flows:
        source = boxes.get(flow.from_)
        target = boxes.get(flow.to)
        if source is None or target is None:
            continue
        parts.append((flow, steps[flow.from_], steps[flow.to], source, target))

    # A diamond can send several branches out; spread their exit points so the
    # first segments never lie on top of each other.
    outgoing: Dict[str, List[int]] = {}
    for index, (flow, source_step, _, _, _) in enumerate(parts):
        if source_step.kind == "decision":
            outgoing.setdefault(source_step.id, []).append(index)
    branch_order: Dict[int, int] = {}
    decision_exit: Dict[int, Tuple[str, Tuple[float, float]]] = {}
    rotation = (
        ("right", "bottom", "top", "left")
        if diagram.direction == "LR"
        else ("bottom", "right", "left", "top")
    )
    for indexes in outgoing.values():
        grouped: Dict[str, List[int]] = {}
        used_sides: Set[str] = set()
        for order, index in enumerate(indexes):
            branch_order[index] = order
            flow, source_step, target_step, _, _ = parts[index]
            forward = columns[target_step.id] >= columns[source_step.id]
            side = _decision_side(
                diagram.direction,
                source_step.lane == target_step.lane,
                forward,
                lane_positions[source_step.id],
                lane_positions[target_step.id],
            )
            if side in used_sides:
                # A second branch towards the same way leaves by another edge,
                # so their first segments cannot lie on top of each other.
                start = rotation.index(side)
                for step in range(1, len(rotation)):
                    candidate = rotation[(start + step) % len(rotation)]
                    if candidate not in used_sides:
                        side = candidate
                        break
            used_sides.add(side)
            grouped.setdefault(side, []).append(index)
        for side, members in grouped.items():
            for position, index in enumerate(members):
                offset = (position - (len(members) - 1) / 2) * 20.0
                if side in ("top", "bottom") and len(members) == 1:
                    # Leave the slope, not the vertex: the first horizontal run
                    # and its label then sit clear of the band border.
                    source = parts[index][3]
                    target = parts[index][4]
                    offset = 20.0 if target[0] >= source[0] else -20.0
                point = _diamond_edge_point(parts[index][3], side, offset)
                decision_exit[index] = (side, point)

    lines: List[SceneLine] = []
    for index, (flow, source_step, target_step, source, target) in enumerate(parts):
        same_lane = source_step.lane == target_step.lane
        source_lane = lane_positions[source_step.id]
        target_lane = lane_positions[target_step.id]
        forward = columns[target_step.id] >= columns[source_step.id]

        entry_side = _entry_side(
            diagram.direction, same_lane, forward, source_lane, target_lane
        )
        end = _side_point(target, entry_side, _step_shape(target_step))
        if index in decision_exit:
            start_side, start = decision_exit[index]
        else:
            start_side = _start_side(
                diagram.direction, same_lane, forward, source_lane, target_lane
            )
            start = _side_point(source, start_side, _step_shape(source_step))

        # An event's label sits under its circle, so a downward vertical exit
        # would run through it. Connect sideways and turn inside the band.
        if (
            diagram.direction == "TB"
            and same_lane
            and source_step.kind == "event"
            and forward
        ):
            start_side = "right"
            start = _side_point(source, "right", _step_shape(source_step))
            entry_side = "left"
            end = _side_point(target, "left", _step_shape(target_step))

        corridor = _corridor_x(diagram, source_lane, target_lane)
        if source_step.kind == "decision":
            points = _decision_route(start, end, entry_side)
        else:
            points = _route(start, start_side, end, entry_side, corridor)

        label = ()
        if flow.label:
            label = tuple(
                SceneText(line, SWIMLANE_FLOW_SIZE)
                for line in wrap_text(
                    flow.label, SWIMLANE_FLOW_LABEL_WIDTH, SWIMLANE_FLOW_SIZE
                )
            )
        label_x = label_y = None
        if label and source_step.kind == "decision":
            first = points[0] if points else end
            label_x, label_y = _decision_label_center(
                start, first, label, branch_order.get(index, 0), start_side
            )

        lines.append(
            SceneLine(
                start[0],
                start[1],
                end[0],
                end[1],
                label=label,
                arrow="filled",
                source=flow.from_,
                target=flow.to,
                points=points,
                label_x=label_x,
                label_y=label_y,
            )
        )
    return lines


def build_swimlane_scene(diagram: SwimlaneDiagram, caption: bool = True) -> Scene:
    """Lay out a swimlane as lane frames, step boxes and orthogonal flows."""
    columns = swimlane_columns(diagram)
    columns_count = max(columns.values(), default=0) + 1
    flow_pitch = _flow_pitch(diagram)
    lane_pitch = _lane_pitch(diagram)

    frames: List[SceneFrame] = []
    if diagram.direction == "TB":
        band_w = LANE_HEADER_W + 2 * SWIMLANE_PAD + SWIMLANE_STEP_W
        band_h = 2 * SWIMLANE_PAD + columns_count * flow_pitch
        for index, lane in enumerate(diagram.lanes):
            frames.append(
                SceneFrame(
                    id=lane.id,
                    label=lane.label,
                    x=SWIMLANE_MARGIN + index * lane_pitch,
                    y=SWIMLANE_MARGIN,
                    w=band_w,
                    h=band_h,
                    style="lane",
                    label_position="left-header",
                    fill=current_tokens().diagram["swimlane"]["lane_even" if index % 2 == 0 else "lane_odd"]["fill"],
                )
            )
        width = 2 * SWIMLANE_MARGIN + len(diagram.lanes) * lane_pitch
        height = 2 * SWIMLANE_MARGIN + band_h
    else:
        band_w = LANE_HEADER_W + 2 * SWIMLANE_PAD + columns_count * flow_pitch
        band_h = SWIMLANE_BAND_H
        for index, lane in enumerate(diagram.lanes):
            frames.append(
                SceneFrame(
                    id=lane.id,
                    label=lane.label,
                    x=SWIMLANE_MARGIN,
                    y=SWIMLANE_MARGIN + index * SWIMLANE_BAND_H,
                    w=band_w,
                    h=band_h,
                    style="lane",
                    label_position="left-header",
                    fill=current_tokens().diagram["swimlane"]["lane_even" if index % 2 == 0 else "lane_odd"]["fill"],
                )
            )
        width = 2 * SWIMLANE_MARGIN + band_w
        height = 2 * SWIMLANE_MARGIN + len(diagram.lanes) * SWIMLANE_BAND_H

    boxes: List[SceneBox] = []
    boxes_by_id: Dict[str, Tuple[float, float, float, float]] = step_boxes(diagram)
    for step in diagram.steps:
        x, y, w, h = boxes_by_id[step.id]
        styles = current_tokens().diagram["swimlane"]
        style = styles.get(step.kind, styles["task"])
        boxes.append(
            SceneBox(
                id=step.id,
                kind=step.kind,
                x=x,
                y=y,
                w=w,
                h=h,
                fill=str(style["fill"]),
                stroke=str(style["stroke"]),
                text=_step_text(step),
                shape=_step_shape(step),
                stroke_width={"start": 1.0, "end": 2.0, "task": 1.0, "decision": 1.5, "event": 1.0}.get(step.kind, 1.0),
                text_color=str(style["text"]),
                label_below=step.kind == "event",
            )
        )

    lines = _flow_lines(diagram)
    caption_text = diagram_caption(diagram) if caption else None
    if caption_text:
        height += CAPTION_HEIGHT
    scene = Scene(
        width=width,
        height=height,
        frames=frames,
        lines=lines,
        boxes=boxes,
        caption=caption_text,
    )
    from docforge.diagrams.legend import with_legend

    return with_legend(scene, diagram)


def place_swimlane(diagram: SwimlaneDiagram) -> SwimlaneDiagram:
    """Fill the computed column into every step, as ``--print-layout`` freezes it."""
    columns = swimlane_columns(diagram)
    steps = [
        step if step.at == columns[step.id] else step.model_copy(update={"at": columns[step.id]})
        for step in diagram.steps
    ]
    return diagram.model_copy(update={"steps": steps})


# Validation


def _intersects(
    first: Tuple[float, float, float, float], second: Tuple[float, float, float, float]
) -> bool:
    return (
        first[0] < second[0] + second[2]
        and second[0] < first[0] + first[2]
        and first[1] < second[1] + second[3]
        and second[1] < first[1] + first[3]
    )


def _segment_intersects_rect(
    x1: float, y1: float, x2: float, y2: float, rect: Tuple[float, float, float, float]
) -> bool:
    """Liang-Barsky test: does the segment enter the rectangle's interior?"""
    left, top, width, height = rect
    if width <= 0 or height <= 0:
        return False
    right, bottom = left + width, top + height
    dx, dy = x2 - x1, y2 - y1
    low, high = 0.0, 1.0
    for direction, distance in (
        (-dx, x1 - left),
        (dx, right - x1),
        (-dy, y1 - top),
        (dy, bottom - y1),
    ):
        if direction == 0:
            if distance < 0:
                return False
            continue
        ratio = distance / direction
        if direction < 0:
            low = max(low, ratio)
        else:
            high = min(high, ratio)
        if low > high:
            return False
    return True


def _problem(rule: str, message: str):
    from docforge.diagrams.validate import DiagramProblem

    return DiagramProblem(rule, message)


def check_swimlane(diagram: SwimlaneDiagram):
    """Every rule a swimlane must satisfy. All of them are errors."""
    problems = []
    from docforge.diagrams.validate import frame_label_box_problems

    problems.extend(
        _problem(problem.rule, problem.message)
        for problem in frame_label_box_problems(build_swimlane_scene(diagram, caption=False))
    )
    lanes = lane_by_id(diagram)
    steps = step_by_id(diagram)

    seen: Set[str] = set()
    for lane in diagram.lanes:
        if lane.id in seen:
            problems.append(
                _problem(
                    "diagram_duplicate_id",
                    f"duplicate id '{lane.id}' (lanes and steps share one namespace)",
                )
            )
        seen.add(lane.id)
    for step in diagram.steps:
        if step.id in seen:
            problems.append(
                _problem(
                    "diagram_duplicate_id",
                    f"duplicate id '{step.id}' (lanes and steps share one namespace)",
                )
            )
        seen.add(step.id)

    for step in diagram.steps:
        if step.kind not in SWIMLANE_KINDS:
            problems.append(
                _problem(
                    "diagram_kind",
                    f"step '{step.id}' has kind '{step.kind}'; allowed kinds: "
                    + ", ".join(sorted(SWIMLANE_KINDS)),
                )
            )
        if step.lane not in lanes:
            problems.append(
                _problem(
                    "diagram_unknown_reference",
                    f"step '{step.id}' names unknown lane '{step.lane}'",
                )
            )

    for flow in diagram.flows:
        for step_id in (flow.from_, flow.to):
            if step_id not in steps:
                problems.append(
                    _problem(
                        "diagram_unknown_reference",
                        f"flow '{flow.from_}' -> '{flow.to}' names unknown step '{step_id}'",
                    )
                )

    outgoing: Dict[str, int] = {}
    for flow in diagram.flows:
        outgoing[flow.from_] = outgoing.get(flow.from_, 0) + 1
        source = steps.get(flow.from_)
        target = steps.get(flow.to)
        if target is not None and target.kind == "start":
            problems.append(
                _problem(
                    "diagram_flow_direction",
                    f"flow '{flow.from_}' -> '{flow.to}' enters start step '{flow.to}'",
                )
            )
        if source is not None and source.kind == "end":
            problems.append(
                _problem(
                    "diagram_flow_direction",
                    f"flow '{flow.from_}' -> '{flow.to}' leaves end step '{flow.from_}'",
                )
            )

    for step in diagram.steps:
        if step.kind == "decision" and outgoing.get(step.id, 0) < 2:
            problems.append(
                _problem(
                    "diagram_decision",
                    f"decision '{step.id}' has {outgoing.get(step.id, 0)} outgoing flow(s); "
                    "a decision needs at least two, one per outcome",
                )
            )

    columns = swimlane_columns(diagram)
    occupied: Dict[Tuple[str, int], str] = {}
    for step in diagram.steps:
        cell = (step.lane, columns[step.id])
        if cell in occupied:
            problems.append(
                _problem(
                    "diagram_overlap",
                    f"steps '{occupied[cell]}' and '{step.id}' share lane "
                    f"'{cell[0]}' and column {cell[1]}",
                )
            )
        else:
            occupied[cell] = step.id

    problems.extend(_overflow_problems(diagram))
    problems.extend(_crossing_problems(diagram))
    return problems


def _overflow_problems(diagram: SwimlaneDiagram):
    problems = []
    columns_count = max(swimlane_columns(diagram).values(), default=0) + 1
    if diagram.direction == "TB":
        band_h = 2 * SWIMLANE_PAD + columns_count * _flow_pitch(diagram)
    else:
        band_h = SWIMLANE_BAND_H
    for lane in diagram.lanes:
        label_lines = wrap_text(lane.label, LANE_HEADER_W - 8, FRAME_LABEL_SIZE)
        needed = len(label_lines) * FRAME_LABEL_SIZE * LINE_HEIGHT
        if needed > band_h - 8:
            problems.append(
                _problem(
                    "diagram_text_overflow",
                    f"lane '{lane.id}' label needs {needed:.0f} pt of height, "
                    f"but only {band_h - 8:.0f} pt fit in its band",
                )
            )

    for step in diagram.steps:
        if not step.label:
            continue
        lines = _step_text(step)
        limit = (
            MAX_DECISION_LINES
            if step.kind == "decision"
            else MAX_EVENT_LINES
            if step.kind == "event"
            else MAX_TASK_LINES
        )
        if len(lines) > limit:
            problems.append(
                _problem(
                    "diagram_text_overflow",
                    f"step '{step.id}' label needs {len(lines)} lines, "
                    f"but at most {limit} fit in its {step.kind}",
                )
            )
    return problems


def _crossing_problems(diagram: SwimlaneDiagram):
    from docforge.diagrams.layout import line_points

    problems = []
    boxes = step_boxes(diagram)
    for line in _flow_lines(diagram):
        points = line_points(line)
        for step in diagram.steps:
            if step.id in (line.source, line.target):
                continue
            rect = boxes[step.id]
            shrunk = (rect[0] + 1, rect[1] + 1, rect[2] - 2, rect[3] - 2)
            for (x1, y1), (x2, y2) in zip(points, points[1:]):
                if _segment_intersects_rect(x1, y1, x2, y2, shrunk):
                    problems.append(
                        _problem(
                            "diagram_line_crosses_element",
                            f"flow '{line.source}' -> '{line.target}' passes through "
                            f"step '{step.id}'; move it to another column",
                        )
                    )
                    break
    return problems
