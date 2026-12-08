"""Layered views in the style of ArchiMate.

A ``layered-view`` draws the elements of an enterprise architecture in
horizontal bands, one per ArchiMate core layer, top to bottom: strategy,
business, application, technology and physical (*ArchiMate 3.2 Specification*,
The Open Group, 2023, chapter 3 and the layered viewpoint of chapter 13). Each
element names its ArchiMate element type, such as ``Business process`` or
``Application component``, which is written in the box above the name.
Relationships use the ArchiMate relationship types; each type keeps its line
style (dashed for realization, flow, access and influence) and the key under the
view names the types used.

The colours of the layers are the usual ArchiMate tool convention (yellow
business, blue application, green technology); the specification itself does
not fix colours. Boxes are rectangles: the specific ArchiMate icons are not
drawn, so the type is written instead.

The layout is automatic and deterministic. Elements keep their YAML order inside
a layer, except that each lower layer is ordered by the position of the elements
it serves or realizes above it (one barycentre pass), which keeps lines short.
"""

from __future__ import annotations

from typing import Dict, List, Literal, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from docforge.diagrams.layout import (
    CAPTION_HEIGHT,
    FRAME_LABEL_SIZE,
    LANE_HEADER_W,
    LEGEND_ENTRY_GAP,
    LEGEND_ROW_GAP,
    LEGEND_SIZE,
    LEGEND_SWATCH_GAP,
    LEGEND_SWATCH_H,
    LEGEND_SWATCH_W,
    LEGEND_TOP_GAP,
    MARGIN,
    RELATION_SIZE,
    Scene,
    SceneBox,
    SceneFrame,
    SceneLegend,
    SceneLegendItem,
    SceneLine,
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

LAYERS = ("strategy", "business", "application", "technology", "physical")
LAYER_NAMES = {
    "strategy": "Strategy",
    "business": "Business",
    "application": "Application",
    "technology": "Technology",
    "physical": "Physical",
}
# The customary ArchiMate tool colours (fill, stroke); the text stays dark.
LAYER_COLOURS = {
    "strategy": ("#F5DEAA", "#B8860B"),
    "business": ("#FFFFB5", "#B5A400"),
    "application": ("#B5FFFF", "#2E8B9A"),
    "technology": ("#C9E7B7", "#4F8A3A"),
    "physical": ("#C9E7B7", "#4F8A3A"),
}
LANE_FILL = "#FAFAFA"
TEXT_COLOUR = "#1A202C"

RELATIONSHIPS = (
    "composition",
    "aggregation",
    "assignment",
    "realization",
    "serving",
    "access",
    "influence",
    "triggering",
    "flow",
    "specialization",
    "association",
)
RELATIONSHIP_NAMES = {kind: kind.capitalize() for kind in RELATIONSHIPS}
DASHED = ("realization", "access", "influence", "flow")
ARROWS = {
    "composition": "none",
    "aggregation": "none",
    "assignment": "filled",
    "realization": "open",
    "serving": "open",
    "access": "open",
    "influence": "open",
    "triggering": "filled",
    "flow": "filled",
    "specialization": "open",
    "association": "none",
}

BOX_W = 150.0
BOX_H = 58.0
BOX_GAP = 34.0
LANE_PAD_Y = 22.0
LANE_GAP = 0.0
TYPE_SIZE = 8.0
NAME_SIZE = 10.0


class LayerElement(BaseModel):
    """One ArchiMate element in its layer."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., pattern=ELEMENT_ID_PATTERN)
    layer: Literal["strategy", "business", "application", "technology", "physical"]
    label: str = Field(..., min_length=1)
    kind: Optional[str] = Field(None, description="ArchiMate element type, such as Business process")

    @property
    def at(self) -> None:
        """Layered views are always laid out automatically; there is no grid cell."""
        return None


class LayerRelation(BaseModel):
    """One ArchiMate relationship between two elements."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    from_: str = Field(..., alias="from", pattern=ELEMENT_ID_PATTERN)
    to: str = Field(..., pattern=ELEMENT_ID_PATTERN)
    kind: Literal[RELATIONSHIPS] = "serving"  # type: ignore[valid-type]
    label: Optional[str] = None


class LayeredDiagram(BaseModel):
    """A complete layered view."""

    model_config = ConfigDict(extra="forbid")

    id: Optional[str] = None
    type: Literal["layered-view"] = "layered-view"
    alt: Optional[str] = Field(None, min_length=1, max_length=1000)
    title: Optional[str] = None
    style: Optional[Literal["classic", "outline", "cloud"]] = None
    layout: Optional[Literal["auto"]] = None
    legend: Optional[Literal["auto", "none"]] = None
    orientation: Literal["auto", "portrait", "landscape"] = "auto"
    min_text: Optional[float] = Field(None, gt=0, le=40)
    elements: List[LayerElement] = Field(..., min_length=1)
    relations: List[LayerRelation] = Field(default_factory=list)


LAYERED_MODELS = {"": LayeredDiagram, "elements": LayerElement, "relations": LayerRelation}


def validate_layered_data(data: Dict[str, object]) -> LayeredDiagram:
    try:
        return LayeredDiagram.model_validate(data)
    except ValidationError as error:
        raise DiagramError(describe_validation_errors(error, LAYERED_MODELS)) from error


def used_layers(diagram: LayeredDiagram) -> List[str]:
    present = {element.layer for element in diagram.elements}
    return [layer for layer in LAYERS if layer in present]


def layer_order(diagram: LayeredDiagram) -> Dict[str, List[LayerElement]]:
    """The elements of each layer, left to right."""
    columns: Dict[str, float] = {}
    ordered: Dict[str, List[LayerElement]] = {}
    for layer in used_layers(diagram):
        members = [element for element in diagram.elements if element.layer == layer]
        if columns:
            def barycentre(element: LayerElement, index: int) -> Tuple[float, int]:
                linked = [
                    columns[relation.to] if relation.from_ == element.id else columns[relation.from_]
                    for relation in diagram.relations
                    if (relation.from_ == element.id and relation.to in columns)
                    or (relation.to == element.id and relation.from_ in columns)
                ]
                return (sum(linked) / len(linked) if linked else float(index), index)

            members = [
                element
                for _, element in sorted(
                    ((barycentre(element, index), element) for index, element in enumerate(members)),
                    key=lambda pair: pair[0],
                )
            ]
        for index, element in enumerate(members):
            columns[element.id] = float(index)
        ordered[layer] = members
    return ordered


def _box_text(element: LayerElement) -> Tuple[SceneText, ...]:
    width = BOX_W - 2 * TEXT_PAD
    lines: List[SceneText] = []
    if element.kind:
        lines.append(SceneText(f"«{element.kind}»", TYPE_SIZE, color="#4A5568"))
    lines.extend(SceneText(line, NAME_SIZE, bold=True) for line in wrap_text(element.label, width, NAME_SIZE)[:2])
    return tuple(lines)


def _gap(diagram: LayeredDiagram) -> float:
    """The gap between boxes, wide enough for a label on a line inside a layer."""
    layer = {element.id: element.layer for element in diagram.elements}
    widths = [
        text_width(relation.label, RELATION_SIZE) + 2 * TEXT_PAD + 24
        for relation in diagram.relations
        if relation.label and layer.get(relation.from_) == layer.get(relation.to)
    ]
    return max([BOX_GAP, *widths])


def build_layered_scene(diagram: LayeredDiagram, caption: bool = True) -> Scene:
    order = layer_order(diagram)
    widest = max(len(members) for members in order.values())
    gap = _gap(diagram)
    lane_w = LANE_HEADER_W + gap + widest * (BOX_W + gap)
    frames: List[SceneFrame] = []
    boxes: List[SceneBox] = []
    rects: Dict[str, Tuple[float, float, float, float]] = {}
    top = MARGIN
    lane_h = BOX_H + 2 * LANE_PAD_Y
    for layer, members in order.items():
        frames.append(
            SceneFrame(
                id=f"layer-{layer}",
                label=LAYER_NAMES[layer],
                x=MARGIN,
                y=top,
                w=lane_w,
                h=lane_h,
                style="lane",
                label_position="left-header",
                fill=LANE_FILL,
                stroke="#A0AEC0",
            )
        )
        # Centre a short layer under the widest one.
        offset = (widest - len(members)) * (BOX_W + gap) / 2
        for index, element in enumerate(members):
            x = MARGIN + LANE_HEADER_W + gap + offset + index * (BOX_W + gap)
            y = top + LANE_PAD_Y
            fill, stroke = LAYER_COLOURS[layer]
            boxes.append(
                SceneBox(
                    id=element.id,
                    kind="layer-element",
                    x=x,
                    y=y,
                    w=BOX_W,
                    h=BOX_H,
                    fill=fill,
                    stroke=stroke,
                    text=_box_text(element),
                    shape="round",
                    text_color=TEXT_COLOUR,
                )
            )
            rects[element.id] = (x, y, BOX_W, BOX_H)
        top += lane_h + LANE_GAP
    drawn = [relation for relation in diagram.relations if relation.from_ in rects and relation.to in rects]
    ports = _ports(drawn, rects)
    lines = [_relation_line(index, relation, rects, ports) for index, relation in enumerate(drawn)]
    scene = Scene(width=MARGIN * 2 + lane_w, height=top + MARGIN, frames=frames, boxes=boxes, lines=lines)
    if caption:
        scene.caption = diagram_caption(diagram)
        scene.height += CAPTION_HEIGHT
    return _with_relation_legend(scene, diagram)


def _ports(
    relations: Sequence[LayerRelation], rects: Dict[str, Tuple[float, float, float, float]]
) -> Dict[Tuple[int, str], float]:
    """Spread the lines that meet one box edge evenly along it.

    Without this, every line into a box would land on its centre and the
    arrowheads would merge into one. Lines on one edge are ordered by the x of
    their other end, so they do not cross just before the box.
    """
    edges: Dict[Tuple[str, str], List[Tuple[float, int, str]]] = {}
    for index, relation in enumerate(relations):
        sx, sy, sw, _ = rects[relation.from_]
        tx, ty, tw, _ = rects[relation.to]
        if abs(sy - ty) < 1:
            continue
        down = sy < ty
        edges.setdefault((relation.from_, "bottom" if down else "top"), []).append((tx + tw / 2, index, "source"))
        edges.setdefault((relation.to, "top" if down else "bottom"), []).append((sx + sw / 2, index, "target"))
    ports: Dict[Tuple[int, str], float] = {}
    for (element_id, _), members in edges.items():
        x, _, w, _ = rects[element_id]
        members.sort()
        for position, (_, index, end) in enumerate(members):
            ports[(index, end)] = x + w * (position + 1) / (len(members) + 1)
    return ports


def _relation_line(
    index: int,
    relation: LayerRelation,
    rects: Dict[str, Tuple[float, float, float, float]],
    ports: Dict[Tuple[int, str], float],
) -> SceneLine:
    sx, sy, sw, sh = rects[relation.from_]
    tx, ty, tw, th = rects[relation.to]
    points: Tuple[Tuple[float, float], ...] = ()
    if abs(sy - ty) < 1:
        # Same layer: side to side.
        if sx < tx:
            x1, x2 = sx + sw, tx
        else:
            x1, x2 = sx, tx + tw
        y1 = y2 = sy + sh / 2
    else:
        x1 = ports.get((index, "source"), sx + sw / 2)
        x2 = ports.get((index, "target"), tx + tw / 2)
        if sy < ty:
            y1, y2 = sy + sh, ty
        else:
            y1, y2 = sy, ty + th
        if abs(x1 - x2) > 1:
            # Stagger the horizontal run of each line inside the gap under
            # the upper box so parallel runs do not overlap.
            upper = min(y1, y2)
            step = (index % 3 - 1) * 6.0
            middle = upper + LANE_PAD_Y + step
            points = ((x1, middle), (x2, middle))
    label = (SceneText(relation.label, RELATION_SIZE),) if relation.label else ()
    return SceneLine(
        x1=x1,
        y1=y1,
        x2=x2,
        y2=y2,
        label=label,
        arrow=ARROWS[relation.kind],
        source=relation.from_,
        target=relation.to,
        dashed=relation.kind in DASHED,
        points=points,
        glued=False,
        stroke="#4A5568",
        label_text=relation.label or "",
    )


def _with_relation_legend(scene: Scene, diagram: LayeredDiagram) -> Scene:
    from docforge.diagrams.legend import legend_mode

    kinds = [kind for kind in RELATIONSHIPS if any(relation.kind == kind for relation in diagram.relations)]
    if legend_mode(diagram) != "auto" or not kinds:
        return scene
    bottom = scene.height - MARGIN - (CAPTION_HEIGHT if scene.caption else 0.0)
    top = bottom + LEGEND_TOP_GAP
    x = MARGIN
    items: List[SceneLegendItem] = []
    for kind in kinds:
        label = RELATIONSHIP_NAMES[kind]
        widest = text_width(label, LEGEND_SIZE)
        line = SceneLine(
            x1=x,
            y1=top + LEGEND_SWATCH_H / 2,
            x2=x + LEGEND_SWATCH_W,
            y2=top + LEGEND_SWATCH_H / 2,
            arrow=ARROWS[kind],
            dashed=kind in DASHED,
            glued=False,
            stroke="#4A5568",
        )
        items.append(
            SceneLegendItem(
                label=label,
                text=(SceneText(label, LEGEND_SIZE),),
                text_x=x + LEGEND_SWATCH_W + LEGEND_SWATCH_GAP,
                text_y=top + LEGEND_SWATCH_H / 2,
                text_w=widest,
                line=line,
            )
        )
        x += LEGEND_SWATCH_W + LEGEND_SWATCH_GAP + widest + LEGEND_ENTRY_GAP
    width = x - MARGIN - LEGEND_ENTRY_GAP
    scene.legend = SceneLegend(x=MARGIN, y=top, w=width, h=LEGEND_SWATCH_H, items=tuple(items))
    scene.width = max(scene.width, width + 2 * MARGIN)
    scene.height += LEGEND_TOP_GAP + LEGEND_SWATCH_H
    return scene


def place_layered(diagram: LayeredDiagram) -> LayeredDiagram:
    """A layered view is always automatic; there is nothing to freeze."""
    return diagram


def check_layered(diagram: LayeredDiagram):
    problems = []
    seen: Dict[str, int] = {}
    for element in diagram.elements:
        seen[element.id] = seen.get(element.id, 0) + 1
    for identifier, count in seen.items():
        if count > 1:
            problems.append(_problem("diagram_duplicate_id", f"element '{identifier}' is declared {count} times"))
    layers = {element.id: element.layer for element in diagram.elements}
    for relation in diagram.relations:
        for side in (relation.from_, relation.to):
            if side not in layers:
                problems.append(
                    _problem(
                        "diagram_unknown_element",
                        f"relation '{relation.from_}' -> '{relation.to}' names unknown element '{side}'",
                    )
                )
        if relation.from_ == relation.to:
            problems.append(_problem("diagram_layered_rule", f"element '{relation.from_}' is related to itself"))
    order = layer_order(diagram) if not any(p.rule == "diagram_duplicate_id" for p in problems) else {}
    for layer, members in order.items():
        if len(members) > 6:
            problems.append(
                _problem(
                    "diagram_layered_rule",
                    f"layer '{layer}' has {len(members)} elements; a layered view stays readable with six "
                    "or fewer per layer, so split the view",
                    severity="warning",
                )
            )
    for element in diagram.elements:
        lines = wrap_text(element.label, BOX_W - 2 * TEXT_PAD, NAME_SIZE)
        if len(lines) > 2:
            problems.append(
                _problem(
                    "diagram_text_overflow",
                    f"element '{element.id}' label needs {len(lines)} lines; two fit, so shorten it",
                    severity="warning",
                )
            )
    return problems


def layered_visible_text(diagram: LayeredDiagram) -> List[str]:
    texts: List[str] = [diagram.title] if diagram.title else []
    texts.extend(LAYER_NAMES[layer] for layer in used_layers(diagram))
    for element in diagram.elements:
        texts.append(element.label)
        if element.kind:
            texts.append(element.kind)
    for relation in diagram.relations:
        if relation.label:
            texts.append(relation.label)
    return texts


def layered_to_yaml(diagram: LayeredDiagram) -> str:
    from docforge.diagrams.extended5 import dump_extended

    data: Dict[str, object] = {"type": "layered-view"}
    if diagram.title:
        data["title"] = diagram.title
    if diagram.legend:
        data["legend"] = diagram.legend
    if diagram.orientation != "auto":
        data["orientation"] = diagram.orientation
    elements: List[Dict[str, object]] = []
    for element in diagram.elements:
        entry: Dict[str, object] = {"id": element.id, "layer": element.layer, "label": element.label}
        if element.kind:
            entry["kind"] = element.kind
        elements.append(entry)
    data["elements"] = elements
    if diagram.relations:
        relations: List[Dict[str, object]] = []
        for relation in diagram.relations:
            entry = {"from": relation.from_, "to": relation.to, "kind": relation.kind}
            if relation.label:
                entry["label"] = relation.label
            relations.append(entry)
        data["relations"] = relations
    return dump_extended(data)


def _problem(rule: str, message: str, severity: str = "error"):
    from docforge.diagrams.validate import DiagramProblem

    return DiagramProblem(rule, message, severity=severity)
