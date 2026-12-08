"""Value stream diagrams in the BIZBOK and TOGAF style.

A ``value-stream`` draws the stages that create a value item for a stakeholder,
left to right, as the *Guide to the Business Architecture Body of Knowledge*
(BIZBOK Guide, Business Architecture Guild, part 2.3) and the TOGAF Series Guide
*Value Streams* (G178, The Open Group, 2017) describe them. The triggering
stakeholder starts the stream and the value item for that stakeholder ends it.
Each stage names the value it adds and, below it, the business capabilities that
enable it, which is the value stream to capability cross-mapping of both guides.

BIZBOK draws stages as chevrons. The shared scene has no chevron shape, so a
stage is a box and the flow between stages is an arrow; the order and the
cross-mapping are what the guides require.
"""

from __future__ import annotations

from typing import Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from docforge.diagrams.layout import (
    CAPTION_HEIGHT,
    MARGIN,
    Scene,
    SceneBox,
    SceneLine,
    SceneText,
    TEXT_PAD,
    wrap_text,
)
from docforge.diagrams.model import (
    ELEMENT_ID_PATTERN,
    DiagramError,
    describe_validation_errors,
    diagram_caption,
)

STAGE_W = 118.0
STAGE_H = 72.0
STAGE_GAP = 24.0
END_W = 96.0
CAP_H = 34.0
CAP_GAP = 8.0
CAP_TOP_GAP = 22.0
STAGE_SIZE = 10.0
SMALL_SIZE = 8.0
CAP_SIZE = 8.5

STAGE_FILL, STAGE_STROKE = "#DCE8F7", "#2B6CB0"
END_FILL, END_STROKE = "#FFF4D6", "#B7791F"
CAP_FILL, CAP_STROKE = "#FFFFFF", "#718096"
LINE_COLOUR = "#4A5568"
TEXT_COLOUR = "#1A202C"
MUTED = "#4A5568"


class ValueStage(BaseModel):
    """One value stream stage and the capabilities that enable it."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., pattern=ELEMENT_ID_PATTERN)
    label: str = Field(..., min_length=1)
    value: Optional[str] = Field(None, description="The value the stage adds")
    stakeholder: Optional[str] = Field(None, description="The participating stakeholder")
    capabilities: List[str] = Field(default_factory=list)

    @property
    def at(self) -> None:
        """Stages are always laid out automatically; there is no grid cell."""
        return None


class ValueStreamDiagram(BaseModel):
    """A complete value stream: trigger, stages and value item."""

    model_config = ConfigDict(extra="forbid")

    id: Optional[str] = None
    type: Literal["value-stream"] = "value-stream"
    alt: Optional[str] = Field(None, min_length=1, max_length=1000)
    title: Optional[str] = None
    style: Optional[Literal["classic", "outline", "cloud"]] = None
    layout: Optional[Literal["auto"]] = None
    legend: Optional[Literal["auto", "none"]] = None
    orientation: Literal["auto", "portrait", "landscape"] = "auto"
    min_text: Optional[float] = Field(None, gt=0, le=40)
    trigger: Optional[str] = Field(None, description="The triggering stakeholder")
    value_item: Optional[str] = Field(None, description="The value item the stream delivers")
    trigger_heading: str = Field("Triggering stakeholder", min_length=1)
    value_heading: str = Field("Value item", min_length=1)
    stages: List[ValueStage] = Field(..., min_length=1)


VALUE_STREAM_MODELS = {"": ValueStreamDiagram, "stages": ValueStage}


def validate_value_stream_data(data: Dict[str, object]) -> ValueStreamDiagram:
    try:
        return ValueStreamDiagram.model_validate(data)
    except ValidationError as error:
        raise DiagramError(describe_validation_errors(error, VALUE_STREAM_MODELS)) from error


def _stage_text(stage: ValueStage) -> Tuple[SceneText, ...]:
    width = STAGE_W - 2 * TEXT_PAD
    lines = [SceneText(line, STAGE_SIZE, bold=True) for line in wrap_text(stage.label, width, STAGE_SIZE)[:2]]
    if stage.stakeholder:
        lines.extend(
            SceneText(line, SMALL_SIZE, color=MUTED) for line in wrap_text(stage.stakeholder, width, SMALL_SIZE)[:2]
        )
    return tuple(lines)


def _end_text(heading: str, body: str) -> Tuple[SceneText, ...]:
    width = END_W - 2 * TEXT_PAD
    lines = [SceneText(heading, SMALL_SIZE, color=MUTED)]
    lines.extend(SceneText(line, STAGE_SIZE, bold=True) for line in wrap_text(body, width, STAGE_SIZE)[:3])
    return tuple(lines)


def _arrow(x1: float, x2: float, y: float, source: str, target: str) -> SceneLine:
    return SceneLine(
        x1=x1,
        y1=y,
        x2=x2,
        y2=y,
        arrow="filled",
        source=source,
        target=target,
        glued=False,
        stroke=LINE_COLOUR,
    )


def build_value_stream_scene(diagram: ValueStreamDiagram, caption: bool = True) -> Scene:
    boxes: List[SceneBox] = []
    lines: List[SceneLine] = []
    x = MARGIN
    top = MARGIN
    middle = top + STAGE_H / 2
    previous: Optional[Tuple[str, float]] = None
    if diagram.trigger:
        boxes.append(
            SceneBox(
                id="vs-trigger",
                kind="value-trigger",
                x=x,
                y=top,
                w=END_W,
                h=STAGE_H,
                fill=END_FILL,
                stroke=END_STROKE,
                text=_end_text(diagram.trigger_heading, diagram.trigger),
                shape="ellipse",
                text_color=TEXT_COLOUR,
            )
        )
        previous = ("vs-trigger", x + END_W)
        x += END_W + STAGE_GAP
    deepest = top + STAGE_H
    for stage in diagram.stages:
        if previous is not None:
            lines.append(_arrow(previous[1], x, middle, previous[0], stage.id))
        boxes.append(
            SceneBox(
                id=stage.id,
                kind="value-stage",
                x=x,
                y=top,
                w=STAGE_W,
                h=STAGE_H,
                fill=STAGE_FILL,
                stroke=STAGE_STROKE,
                text=_stage_text(stage),
                shape="rect",
                stroke_width=1.5,
                text_color=TEXT_COLOUR,
            )
        )
        cap_y = top + STAGE_H + CAP_TOP_GAP
        for index, capability in enumerate(stage.capabilities):
            boxes.append(
                SceneBox(
                    id=f"{stage.id}-cap-{index + 1}",
                    kind="value-capability",
                    x=x + 8,
                    y=cap_y,
                    w=STAGE_W - 16,
                    h=CAP_H,
                    fill=CAP_FILL,
                    stroke=CAP_STROKE,
                    text=tuple(
                        SceneText(line, CAP_SIZE)
                        for line in wrap_text(capability, STAGE_W - 16 - 2 * TEXT_PAD, CAP_SIZE)[:2]
                    ),
                    shape="round",
                    text_color=TEXT_COLOUR,
                )
            )
            cap_y += CAP_H + CAP_GAP
        if stage.capabilities:
            lines.append(
                SceneLine(
                    x1=x + STAGE_W / 2,
                    y1=top + STAGE_H,
                    x2=x + STAGE_W / 2,
                    y2=top + STAGE_H + CAP_TOP_GAP,
                    arrow="none",
                    dashed=True,
                    source=stage.id,
                    target=f"{stage.id}-cap-1",
                    glued=False,
                    stroke=CAP_STROKE,
                )
            )
        deepest = max(deepest, cap_y - CAP_GAP)
        previous = (stage.id, x + STAGE_W)
        x += STAGE_W + STAGE_GAP
    if diagram.value_item and previous is not None:
        lines.append(_arrow(previous[1], x, middle, previous[0], "vs-value"))
        boxes.append(
            SceneBox(
                id="vs-value",
                kind="value-item",
                x=x,
                y=top,
                w=END_W,
                h=STAGE_H,
                fill=END_FILL,
                stroke=END_STROKE,
                text=_end_text(diagram.value_heading, diagram.value_item),
                shape="ellipse",
                text_color=TEXT_COLOUR,
            )
        )
        x += END_W + STAGE_GAP
    scene = Scene(width=x - STAGE_GAP + MARGIN, height=deepest + MARGIN, boxes=boxes, lines=lines)
    if caption:
        scene.caption = diagram_caption(diagram)
        scene.height += CAPTION_HEIGHT
    return scene


def place_value_stream(diagram: ValueStreamDiagram) -> ValueStreamDiagram:
    """A value stream is always automatic; there is nothing to freeze."""
    return diagram


def check_value_stream(diagram: ValueStreamDiagram):
    problems = []
    seen: Dict[str, int] = {}
    for stage in diagram.stages:
        seen[stage.id] = seen.get(stage.id, 0) + 1
    for identifier, count in seen.items():
        if count > 1:
            problems.append(_problem("diagram_duplicate_id", f"stage '{identifier}' is declared {count} times"))
    if not diagram.value_item:
        problems.append(
            _problem(
                "diagram_value_stream_rule",
                "a value stream ends in the value item it delivers; add value_item",
                severity="warning",
            )
        )
    if not diagram.trigger:
        problems.append(
            _problem(
                "diagram_value_stream_rule",
                "a value stream starts with its triggering stakeholder; add trigger",
                severity="warning",
            )
        )
    if len(diagram.stages) > 8:
        problems.append(
            _problem(
                "diagram_value_stream_rule",
                f"the stream has {len(diagram.stages)} stages; keep a value stream to eight or fewer "
                "and decompose a stage into its own stream",
                severity="warning",
            )
        )
    for stage in diagram.stages:
        if len(wrap_text(stage.label, STAGE_W - 2 * TEXT_PAD, STAGE_SIZE)) > 2:
            problems.append(
                _problem(
                    "diagram_text_overflow",
                    f"stage '{stage.id}' label needs more than two lines; shorten it",
                    severity="warning",
                )
            )
    return problems


def value_stream_visible_text(diagram: ValueStreamDiagram) -> List[str]:
    texts: List[str] = [diagram.title] if diagram.title else []
    if diagram.trigger:
        texts.extend([diagram.trigger_heading, diagram.trigger])
    for stage in diagram.stages:
        texts.append(stage.label)
        if stage.stakeholder:
            texts.append(stage.stakeholder)
        texts.extend(stage.capabilities)
    if diagram.value_item:
        texts.extend([diagram.value_heading, diagram.value_item])
    return texts


def value_stream_to_yaml(diagram: ValueStreamDiagram) -> str:
    from docforge.diagrams.extended5 import dump_extended

    data: Dict[str, object] = {"type": "value-stream"}
    if diagram.title:
        data["title"] = diagram.title
    if diagram.orientation != "auto":
        data["orientation"] = diagram.orientation
    if diagram.trigger:
        data["trigger"] = diagram.trigger
    if diagram.value_item:
        data["value_item"] = diagram.value_item
    if diagram.trigger_heading != "Triggering stakeholder":
        data["trigger_heading"] = diagram.trigger_heading
    if diagram.value_heading != "Value item":
        data["value_heading"] = diagram.value_heading
    stages: List[Dict[str, object]] = []
    for stage in diagram.stages:
        entry: Dict[str, object] = {"id": stage.id, "label": stage.label}
        if stage.value:
            entry["value"] = stage.value
        if stage.stakeholder:
            entry["stakeholder"] = stage.stakeholder
        if stage.capabilities:
            entry["capabilities"] = list(stage.capabilities)
        stages.append(entry)
    data["stages"] = stages
    return dump_extended(data)


def _problem(rule: str, message: str, severity: str = "error"):
    from docforge.diagrams.validate import DiagramProblem

    return DiagramProblem(rule, message, severity=severity)
