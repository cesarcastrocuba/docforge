"""Data flow diagrams in Yourdon/DeMarco notation.

The grid, the automatic layout and most of the validation are the C4 ones: a
data flow diagram is mapped to a C4 diagram with the same ids and cells, laid
out once, and then drawn with the data flow shapes. Externals are grey-bordered
rectangles, processes are blue ellipses, stores are open on the right, and trust
boundaries are dashed red frames.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from docforge.diagrams.layout import (
    CAPTION_HEIGHT,
    CELL_H,
    CELL_W,
    LABEL_SIZE,
    LINE_HEIGHT,
    MARGIN,
    MAX_LABEL_LINES,
    Scene,
    SceneBox,
    SceneFrame,
    SceneText,
    TEXT_PAD,
    BoxOutline,
    boundary_type_text,
    place_line_labels,
    relation_lines,
    shift_frame,
    wrap_text,
)
from docforge.diagrams.model import (
    ELEMENT_ID_PATTERN,
    Boundary,
    Diagram,
    DiagramError,
    Element,
    Relation,
    describe_validation_errors,
    diagram_caption,
)

from docforge.diagrams.host import current_tokens, load_tokens

DATAFLOW_KINDS = frozenset({"external", "process", "store"})
DATAFLOW_KIND_TO_C4 = {
    "external": "system",
    "process": "container",
    "store": "database",
}

PROCESS_W = 120.0
# The ellipse's inscribed text area is narrower than its bounding box, so the
# label wraps where Word and LibreOffice wrap it inside the shape.
PROCESS_TEXT_W = 80.0
TRUST_STROKE = load_tokens().diagram["dataflow"]["trust"]["stroke"]
# An external entity and a data store are sized to their text, not to the cell:
# a full-cell store runs its bottom edge through the trust boundary label.
DATAFLOW_MIN_BOX_H = 34.0
DATAFLOW_BOX_PAD = 6.0

DATAFLOW_STYLES = load_tokens().diagram["dataflow"]
DATAFLOW_SHAPES = {"external": "rect", "process": "ellipse", "store": "store"}
DATAFLOW_OUTLINES = {
    kind: BoxOutline(shape=shape) for kind, shape in DATAFLOW_SHAPES.items()
}


class DataflowElement(BaseModel):
    """One external entity, process or data store on the grid."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., pattern=ELEMENT_ID_PATTERN)
    kind: str
    label: str = Field(..., min_length=1)
    at: Optional[List[int]] = Field(None, min_length=2, max_length=2)

    @field_validator("at")
    @classmethod
    def _non_negative(cls, value: Optional[List[int]]) -> Optional[List[int]]:
        if value is not None and any(coordinate < 0 for coordinate in value):
            raise ValueError("must be zero-based non-negative integers")
        return value


class DataflowDiagram(BaseModel):
    """A complete data flow diagram: its elements, trust boundaries and flows."""

    model_config = ConfigDict(extra="forbid")

    id: Optional[str] = None
    type: Literal["dataflow"] = "dataflow"
    # The text alternative screen readers announce; generated when omitted.
    alt: Optional[str] = Field(None, min_length=1, max_length=1000)
    title: Optional[str] = None
    style: Optional[Literal["classic", "outline", "cloud"]] = None
    layout: Optional[Literal["grid", "auto"]] = None
    legend: Optional[Literal["auto", "none"]] = None
    orientation: Literal["auto", "portrait", "landscape"] = "auto"
    # Phase 21 review: the smallest printed text asked for on a slide.
    min_text: Optional[float] = Field(None, gt=0, le=40)
    elements: List[DataflowElement] = Field(..., min_length=1)
    boundaries: List[Boundary] = Field(default_factory=list)
    relations: List[Relation] = Field(default_factory=list)

    def element_by_id(self, element_id: str) -> Optional[DataflowElement]:
        return next((element for element in self.elements if element.id == element_id), None)


DATAFLOW_MODELS = {
    "": DataflowDiagram,
    "elements": DataflowElement,
    "boundaries": Boundary,
    "relations": Relation,
}


def validate_dataflow_data(data: Dict[str, object]) -> DataflowDiagram:
    """Build the model from parsed YAML, with the same readable field errors."""
    try:
        return DataflowDiagram.model_validate(data)
    except ValidationError as error:
        raise DiagramError(describe_validation_errors(error, DATAFLOW_MODELS)) from error


def to_c4_diagram(diagram: DataflowDiagram) -> Diagram:
    """The same grid, boundaries and relations as C4, so its layout is reused."""
    elements = [
        Element(
            id=element.id,
            kind=DATAFLOW_KIND_TO_C4.get(element.kind, "container"),
            label=element.label,
            at=list(element.at) if element.at is not None else None,
        )
        for element in diagram.elements
    ]
    mapped = Diagram(
        type="c4-container",
        title=diagram.title,
        layout=diagram.layout,
        legend="none",
        elements=elements,
        boundaries=list(diagram.boundaries),
        relations=list(diagram.relations),
    )
    mapped._plain_boundaries = True
    return mapped


def from_c4_diagram(placed: Diagram, original: DataflowDiagram) -> DataflowDiagram:
    """Take the placed ``at`` values back onto the data flow elements."""
    positions = {element.id: element.at for element in placed.elements}
    elements = [
        element.model_copy(
            update={
                "at": list(positions[element.id])
                if positions.get(element.id) is not None
                else element.at
            }
        )
        for element in original.elements
    ]
    return original.model_copy(update={"elements": elements, "layout": "grid"})


def _dataflow_text(element: DataflowElement) -> Tuple[SceneText, ...]:
    width = PROCESS_TEXT_W if element.kind == "process" else CELL_W - 2 * TEXT_PAD
    lines = wrap_text(element.label, width, LABEL_SIZE)[:MAX_LABEL_LINES]
    return tuple(SceneText(line, LABEL_SIZE, bold=True) for line in lines)


def _text_box_height(text: Tuple[SceneText, ...]) -> float:
    """The height a text-sized box needs, never taller than the cell."""
    block = sum(line.size * LINE_HEIGHT for line in text)
    return min(CELL_H, max(DATAFLOW_MIN_BOX_H, block + 2 * TEXT_PAD + DATAFLOW_BOX_PAD))


def _element_box(element: DataflowElement, box: SceneBox) -> SceneBox:
    styles = current_tokens().diagram["dataflow"]
    style = styles.get(element.kind, styles["external"])
    shape = DATAFLOW_SHAPES.get(element.kind, "rect")
    text = _dataflow_text(element)
    if element.kind != "process":
        # Text-sized and centred in the cell: its outline is the shape a reader
        # sees, so a relation can end on it and a frame label never crosses it.
        height = _text_box_height(text)
        return SceneBox(
            id=element.id,
            kind=element.kind,
            x=box.x,
            y=box.y + (box.h - height) / 2,
            w=box.w,
            h=height,
            fill=style["fill"],
            stroke=style["stroke"],
            text=text,
            shape=shape,
            text_color=style["text"],
        )
    # A process fills the cell height; its ellipse is narrower than the cell.
    return SceneBox(
        id=element.id,
        kind=element.kind,
        x=box.x + (box.w - PROCESS_W) / 2,
        y=box.y,
        w=PROCESS_W,
        h=box.h,
        fill=style["fill"],
        stroke=style["stroke"],
        text=text,
        shape=shape,
        text_color=style["text"],
    )


def _with_scene_margins(scene: Scene) -> Scene:
    """Give the canvas MARGIN on all four sides, frames included.

    A trust boundary around an element in row 0 or column 0 starts at
    ``MARGIN - BOUNDARY_PAD``, so the C4 canvas would touch the top or left
    edge. The dataflow scene is the only one that needs this normalisation;
    phase 1-3 C4 output keeps its historical coordinates byte for byte.
    """
    left = min(
        [frame.x for frame in scene.frames]
        + [box.x for box in scene.boxes]
        + [circle.cx - circle.r for circle in scene.circles]
        or [MARGIN]
    )
    top = min(
        [frame.y for frame in scene.frames]
        + [box.y for box in scene.boxes]
        + [circle.cy - circle.r for circle in scene.circles]
        or [MARGIN]
    )
    dx = max(0.0, MARGIN - left)
    dy = max(0.0, MARGIN - top)
    if dx or dy:
        scene.frames = [
            shift_frame(frame, dx, dy) for frame in scene.frames
        ]
        scene.boxes = [
            replace(box, x=box.x + dx, y=box.y + dy) for box in scene.boxes
        ]
        scene.lines = [
            replace(
                line,
                x1=line.x1 + dx,
                y1=line.y1 + dy,
                x2=line.x2 + dx,
                y2=line.y2 + dy,
                points=tuple((x + dx, y + dy) for x, y in line.points),
                label_x=None if line.label_x is None else line.label_x + dx,
                label_y=None if line.label_y is None else line.label_y + dy,
            )
            for line in scene.lines
        ]
        scene.circles = [
            replace(circle, cx=circle.cx + dx, cy=circle.cy + dy)
            for circle in scene.circles
        ]

    right = max(
        [frame.x + frame.w for frame in scene.frames]
        + [box.x + box.w for box in scene.boxes]
        + [circle.cx + circle.r for circle in scene.circles]
        or [MARGIN]
    )
    bottom = max(
        [frame.y + frame.h for frame in scene.frames]
        + [box.y + box.h for box in scene.boxes]
        + [circle.cy + circle.r for circle in scene.circles]
        or [MARGIN]
    )
    scene.width = right + MARGIN
    scene.height = bottom + MARGIN + (CAPTION_HEIGHT if scene.caption else 0.0)
    return scene


def build_dataflow_scene(
    diagram: DataflowDiagram,
    caption: bool = True,
    *,
    region: Optional[Tuple[float, float]] = None,
) -> Scene:
    """Draw the reused C4 scene with the data flow shapes and trust boundaries."""
    # A local import: layout imports this module lazily for the same reason.
    from docforge.diagrams.layout import build_scene

    mapped = to_c4_diagram(diagram)
    scene = build_scene(mapped, caption=False, region=region)
    elements = {element.id: element for element in diagram.elements}
    boxes = {
        box.id: _element_box(elements[box.id], box) if box.id in elements else box
        for box in scene.boxes
    }
    scene.boxes = list(boxes.values())
    box_rects = {box.id: (box.x, box.y, box.w, box.h) for box in scene.boxes}
    original = {boundary.id: boundary for boundary in diagram.boundaries}
    scene.frames = [
        SceneFrame(
            id=frame.id,
            label=frame.label,
            x=frame.x,
            y=frame.y,
            w=frame.w,
            h=frame.h,
            style="dashed",
            label_position=frame.label_position,
            fill=frame.fill,
            sublabel=boundary_type_text(original[frame.id])
            if frame.id in original
            else None,
            stroke=current_tokens().diagram["dataflow"]["trust"]["stroke"],
        )
        for frame in scene.frames
    ]
    # Every element is drawn in another shape than its C4 cell, so the segment is
    # clipped again against the ellipse, the open store and the text-sized boxes.
    outlines = {
        element.id: DATAFLOW_OUTLINES.get(element.kind, BoxOutline())
        for element in diagram.elements
    }
    lines = relation_lines(mapped, boxes=box_rects, outlines=outlines)
    # The scene already clipped each line to the shape it touches; PowerPoint's
    # site snapping would move it and cross a process.
    scene.lines = [
        replace(line, glued=False)
        for line in place_line_labels(lines, scene.frames, scene.boxes)
    ]
    scene = _with_scene_margins(scene)
    if caption:
        scene.caption = diagram_caption(diagram)
        scene.height += CAPTION_HEIGHT
    from docforge.diagrams.legend import with_legend

    return with_legend(scene, diagram)


def place_dataflow(
    diagram: DataflowDiagram,
    *,
    region: Optional[Tuple[float, float]] = None,
) -> DataflowDiagram:
    """Place an automatic data flow diagram, ready to freeze by hand."""
    from docforge.diagrams.autolayout import place_diagram

    placed = place_diagram(to_c4_diagram(diagram), region=region)
    return from_c4_diagram(placed, diagram)


def check_dataflow(
    diagram: DataflowDiagram,
    *,
    region: Optional[Tuple[float, float]] = None,
):
    """The C4 rules plus the two data flow rules."""
    from docforge.diagrams.validate import check_diagram

    problems = []
    for element in diagram.elements:
        if element.kind not in DATAFLOW_KINDS:
            problems.append(
                _problem(
                    "diagram_kind",
                    f"element '{element.id}' has kind '{element.kind}'; allowed kinds: "
                    + ", ".join(sorted(DATAFLOW_KINDS)),
                )
            )

    problems.extend(
        problem
        for problem in check_diagram(to_c4_diagram(diagram), region=region)
        if problem.severity == "error"
    )

    known = {element.id: element for element in diagram.elements}
    for relation in diagram.relations:
        source = known.get(relation.from_)
        target = known.get(relation.to)
        if source is None or target is None:
            continue
        if source.kind == target.kind and source.kind in ("store", "external"):
            problems.append(
                _problem(
                    "diagram_dataflow_rule",
                    f"relation '{relation.from_}' -> '{relation.to}' joins two "
                    f"{'stores' if source.kind == 'store' else 'external entities'}; "
                    "data must pass through a process",
                )
            )

    from docforge.diagrams.validate import frame_label_box_problems

    problems.extend(
        _problem(problem.rule, problem.message)
        for problem in frame_label_box_problems(
            build_dataflow_scene(diagram, caption=False, region=region)
        )
    )

    for element in diagram.elements:
        if element.kind != "process":
            continue
        has_input = any(relation.to == element.id for relation in diagram.relations)
        has_output = any(relation.from_ == element.id for relation in diagram.relations)
        if not has_input or not has_output:
            missing = "input" if not has_input else "output"
            problems.append(
                _problem(
                    "diagram_dataflow_rule",
                    f"process '{element.id}' has no {missing}; a process transforms "
                    "an input flow into an output flow",
                )
            )
    return problems


def _problem(rule: str, message: str):
    from docforge.diagrams.validate import DiagramProblem

    return DiagramProblem(rule, message)
