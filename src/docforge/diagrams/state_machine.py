"""State machine diagrams in the UML notation.

A state machine shows the states of one object or component and the
transitions between them (OMG, *Unified Modeling Language* 2.5.1, 2017,
clause 14, behavior state machines). The notation drawn here:

- a state is a rounded rectangle with its name and, under a line, its internal
  behaviours written ``entry / action``, ``do / activity`` and ``exit / action``;
- the initial pseudostate is a small filled circle, the final state a circle
  with a filled dot inside (a bull's eye) and a choice pseudostate a diamond;
- a transition is a solid line with an open arrowhead at the target, labelled
  ``trigger [guard] / effect``; a transition from a state to itself is drawn as
  a loop on the state's top-right corner, labelled above it.

Composite states, regions, history and fork/join pseudostates are not drawn:
show a composite state's inside as a second diagram.

As for context maps, the grid and the automatic layout are the C4 ones: the
machine becomes a C4 diagram with the same ids, is laid out once and is then
drawn with its own shapes and labels.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from docforge.diagrams.layout import (
    CAPTION_HEIGHT,
    RELATION_SIZE,
    BoxOutline,
    Scene,
    SceneBox,
    SceneDecoration,
    SceneLine,
    SceneText,
    place_line_labels,
    relation_lines,
    text_width,
    wrap_text,
)
from docforge.diagrams.model import (
    ELEMENT_ID_PATTERN,
    Diagram,
    DiagramError,
    Element,
    Relation,
    describe_validation_errors,
    diagram_caption,
)

INK = "#2D3748"
MUTED = "#4A5568"
FILL = "#F7FAFC"
NAME_SIZE = 10.0
ACTIVITY_SIZE = 8.5
LINE_H = 12.0
PAD = 6.0
STATE_W = 150.0
STATE_MIN_H = 40.0
PSEUDO = 20.0
CHOICE = 28.0
LOOP = 18.0
MAX_ACTIVITY_LINES = 4

STATE_KINDS = ("state", "initial", "final", "choice")
KIND_ALIASES = {"start": "initial", "end": "final", "decision": "choice", "junction": "choice"}


class MachineState(BaseModel):
    """One state or pseudostate."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., pattern=ELEMENT_ID_PATTERN)
    label: Optional[str] = None
    kind: Literal["state", "initial", "final", "choice"] = "state"
    entry: Optional[str] = None
    do: Optional[str] = None
    exit: Optional[str] = None
    at: Optional[List[int]] = Field(None, min_length=2, max_length=2)

    @field_validator("kind", mode="before")
    @classmethod
    def _kind(cls, value):
        word = str(value or "state").strip().lower()
        return KIND_ALIASES.get(word, word)

    @field_validator("at")
    @classmethod
    def _non_negative(cls, value: Optional[List[int]]) -> Optional[List[int]]:
        if value is not None and any(coordinate < 0 for coordinate in value):
            raise ValueError("must be zero-based non-negative integers")
        return value

    @model_validator(mode="after")
    def _shape_rules(self):
        if self.kind == "state" and not self.label:
            raise ValueError(f"state '{self.id}' needs a label")
        if self.kind != "state" and (self.entry or self.do or self.exit):
            raise ValueError(f"{self.kind} '{self.id}' is a pseudostate; only a state has entry, do or exit behaviour")
        return self

    @property
    def name(self) -> str:
        return self.label or ""

    def activities(self) -> List[str]:
        return [f"{word} / {text}" for word, text in (("entry", self.entry), ("do", self.do), ("exit", self.exit)) if text]


class MachineTransition(BaseModel):
    """A transition: ``trigger [guard] / effect``."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    from_: str = Field(..., alias="from")
    to: str
    trigger: Optional[str] = None
    guard: Optional[str] = None
    effect: Optional[str] = None
    label: Optional[str] = None

    @field_validator("trigger", "guard", "effect", "label", mode="before")
    @classmethod
    def _text(cls, value):
        if value is None:
            return None
        text = str(value).strip()
        return text or None

    @field_validator("guard")
    @classmethod
    def _bare_guard(cls, value: Optional[str]) -> Optional[str]:
        if value and value.startswith("[") and value.endswith("]"):
            return value[1:-1].strip() or None
        return value

    def text(self) -> str:
        if self.label:
            return self.label
        text = self.trigger or ""
        if self.guard:
            text = f"{text} [{self.guard}]".strip()
        if self.effect:
            text = f"{text} / {self.effect}".strip()
        return text


class StateMachineDiagram(BaseModel):
    """A complete state machine: its states and transitions."""

    model_config = ConfigDict(extra="forbid")

    id: Optional[str] = None
    type: Literal["state-machine"] = "state-machine"
    alt: Optional[str] = Field(None, min_length=1, max_length=1000)
    title: Optional[str] = None
    style: Optional[Literal["classic", "outline", "cloud"]] = None
    layout: Optional[Literal["grid", "auto"]] = None
    legend: Optional[Literal["auto", "none"]] = None
    orientation: Literal["auto", "portrait", "landscape"] = "auto"
    min_text: Optional[float] = Field(None, gt=0, le=40)
    states: List[MachineState] = Field(..., min_length=1)
    transitions: List[MachineTransition] = Field(default_factory=list)

    @property
    def elements(self) -> List[MachineState]:
        return self.states

    @property
    def relations(self) -> List[MachineTransition]:
        return self.transitions


MODELS = {"": StateMachineDiagram, "states": MachineState, "transitions": MachineTransition}


def validate_state_machine_data(data: Dict[str, object]) -> StateMachineDiagram:
    try:
        return StateMachineDiagram.model_validate(data)
    except ValidationError as error:
        raise DiagramError(describe_validation_errors(error, MODELS)) from error


def to_c4_diagram(diagram: StateMachineDiagram) -> Diagram:
    """The same grid and lines as a C4 container diagram, so its layout is reused."""
    elements = [
        Element(id=state.id, kind="container", label=state.label or state.id, at=list(state.at) if state.at is not None else None)
        for state in diagram.states
    ]
    known = {state.id for state in diagram.states}
    relations = [
        Relation(**{"from": transition.from_, "to": transition.to, "label": transition.text() or " "})
        for transition in diagram.transitions
        if transition.from_ != transition.to and transition.from_ in known and transition.to in known
    ]
    mapped = Diagram(
        type="c4-container",
        title=diagram.title,
        layout=diagram.layout,
        legend="none",
        elements=elements,
        relations=relations,
    )
    mapped._plain_boundaries = True
    return mapped


def from_c4_diagram(placed: Diagram, original: StateMachineDiagram) -> StateMachineDiagram:
    positions = {element.id: element.at for element in placed.elements}
    states = [
        state.model_copy(update={"at": list(positions[state.id]) if positions.get(state.id) is not None else state.at})
        for state in original.states
    ]
    return original.model_copy(update={"states": states, "layout": "grid"})


def _state_size(state: MachineState) -> Tuple[float, float]:
    if state.kind in ("initial", "final"):
        return PSEUDO, PSEUDO
    if state.kind == "choice":
        return CHOICE, CHOICE
    lines = len(_activity_lines(state))
    height = 2 * PAD + LINE_H * min(2, len(wrap_text(state.name, STATE_W - 2 * PAD, NAME_SIZE)))
    if lines:
        height += PAD + lines * LINE_H
    return STATE_W, max(STATE_MIN_H, height)


def _activity_lines(state: MachineState) -> List[str]:
    lines: List[str] = []
    for text in state.activities():
        lines.extend(wrap_text(text, STATE_W - 2 * PAD, ACTIVITY_SIZE))
    return lines[:MAX_ACTIVITY_LINES]


def _state_box(state: MachineState, x: float, y: float, w: float, h: float) -> SceneBox:
    if state.kind == "initial":
        return SceneBox(id=state.id, kind="state", x=x, y=y, w=w, h=h, fill=INK, stroke=INK, shape="circle", text_color=INK)
    if state.kind == "final":
        inner = 6.0
        dot = SceneDecoration(kind="ellipse", x=x + inner / 2 + 1, y=y + inner / 2 + 1, w=w - inner - 2, h=h - inner - 2, fill=INK, stroke=INK)
        return SceneBox(id=state.id, kind="state", x=x, y=y, w=w, h=h, fill="#FFFFFF", stroke=INK, shape="circle", text_color=INK, decorations=(dot,))
    if state.kind == "choice":
        text = (SceneText(state.label, RELATION_SIZE),) if state.label else ()
        return SceneBox(
            id=state.id, kind="state", x=x, y=y, w=w, h=h, fill="#FFFFFF", stroke=INK,
            shape="diamond", text=text, label_below=bool(text), text_color=INK,
        )
    decorations: List[SceneDecoration] = []
    cursor = y + PAD
    names = wrap_text(state.name, w - 2 * PAD, NAME_SIZE)[:2]
    activities = _activity_lines(state)
    if not activities:
        cursor = y + (h - len(names) * LINE_H) / 2
    for line in names:
        decorations.append(SceneDecoration(kind="text", x=x, y=cursor, w=w, h=LINE_H, text=line, size=NAME_SIZE, bold=True, fill=INK))
        cursor += LINE_H
    if activities:
        cursor += PAD / 2
        decorations.append(SceneDecoration(kind="line", x=x, y=cursor, w=w, h=0, stroke=INK))
        cursor += PAD / 2
        for line in activities:
            decorations.append(
                SceneDecoration(kind="text", x=x + PAD, y=cursor, w=w - 2 * PAD, h=LINE_H, text=line, size=ACTIVITY_SIZE, align="left", fill=MUTED)
            )
            cursor += LINE_H
    return SceneBox(
        id=state.id, kind="state", x=x, y=y, w=w, h=h, fill=FILL, stroke=INK, shape="round",
        text_color=INK, decorations=tuple(decorations),
    )


def _self_loop(transition: MachineTransition, rect: Tuple[float, float, float, float]) -> Tuple[SceneLine, Optional[SceneDecoration]]:
    """A loop on the top-right corner, and its label above the loop."""
    x, y, w, h = rect
    start = (x + w - 22.0, y)
    end = (x + w, y + min(18.0, h / 2))
    points = ((start[0], y - LOOP), (x + w + LOOP, y - LOOP), (x + w + LOOP, end[1]))
    line = SceneLine(
        x1=start[0], y1=start[1], x2=end[0], y2=end[1], points=points,
        arrow="open", source=transition.from_, target=transition.to, glued=False, stroke=INK,
    )
    text = transition.text()
    if not text:
        return line, None
    width = text_width(text, RELATION_SIZE) + 4
    label = SceneDecoration(
        kind="text", x=x + w + LOOP - width, y=y - LOOP - LINE_H - 1, w=width, h=LINE_H,
        text=text, size=RELATION_SIZE, align="right", fill=INK,
    )
    return line, label


def build_state_machine_scene(
    diagram: StateMachineDiagram,
    caption: bool = True,
    *,
    region: Optional[Tuple[float, float]] = None,
) -> Scene:
    """Draw the reused C4 scene with UML state shapes and open arrows."""
    from docforge.diagrams.layout import build_scene

    mapped = to_c4_diagram(diagram)
    scene = build_scene(mapped, caption=False, region=region)
    states = {state.id: state for state in diagram.states}
    boxes: List[SceneBox] = []
    rects: Dict[str, Tuple[float, float, float, float]] = {}
    for box in scene.boxes:
        state = states.get(box.id)
        if state is None:
            boxes.append(box)
            continue
        w, h = _state_size(state)
        x = box.x + (box.w - w) / 2
        y = box.y + (box.h - h) / 2
        rects[box.id] = (x, y, w, h)
        boxes.append(_state_box(state, x, y, w, h))
    scene.boxes = boxes
    outlines = {
        state.id: BoxOutline(shape={"initial": "circle", "final": "circle", "choice": "diamond"}.get(state.kind, "rect"))
        for state in diagram.states
    }
    lines = [
        replace(
            line,
            arrow="open",
            dashed=False,
            glued=False,
            stroke=INK,
            label=line.label if line.label_text.strip() else (),
            label_text=line.label_text.strip(),
        )
        for line in relation_lines(mapped, boxes=rects, outlines=outlines)
    ]
    loops: List[SceneLine] = []
    loop_labels: Dict[str, List[SceneDecoration]] = {}
    for transition in diagram.transitions:
        if transition.from_ != transition.to or transition.from_ not in rects:
            continue
        line, label = _self_loop(transition, rects[transition.from_])
        loops.append(line)
        if label is not None:
            loop_labels.setdefault(transition.from_, []).append(label)
            scene.width = max(scene.width, label.x + label.w + 4)
    scene.boxes = [
        replace(box, decorations=box.decorations + tuple(loop_labels.get(box.id, ())))
        for box in scene.boxes
    ]
    scene.lines = list(place_line_labels(lines, scene.frames, scene.boxes)) + loops
    if caption:
        scene.caption = diagram_caption(diagram)
        scene.height += CAPTION_HEIGHT
    return scene


def place_state_machine(
    diagram: StateMachineDiagram,
    *,
    region: Optional[Tuple[float, float]] = None,
) -> StateMachineDiagram:
    from docforge.diagrams.autolayout import place_diagram

    placed = place_diagram(to_c4_diagram(diagram), region=region)
    return from_c4_diagram(placed, diagram)


def check_state_machine(
    diagram: StateMachineDiagram,
    *,
    region: Optional[Tuple[float, float]] = None,
):
    """UML well-formedness: one initial, no way out of a final, guarded choices, reachability."""
    from docforge.diagrams.validate import check_diagram

    rule = "diagram_state_machine_rule"
    problems = []
    counts: Dict[str, int] = {}
    for state in diagram.states:
        counts[state.id] = counts.get(state.id, 0) + 1
    for identifier, count in counts.items():
        if count > 1:
            problems.append(_problem("diagram_duplicate_id", f"state '{identifier}' is declared {count} times"))
    states = {state.id: state for state in diagram.states}
    outgoing: Dict[str, List[MachineTransition]] = {state.id: [] for state in diagram.states}
    incoming: Dict[str, List[MachineTransition]] = {state.id: [] for state in diagram.states}
    for transition in diagram.transitions:
        unknown = [side for side in (transition.from_, transition.to) if side not in states]
        for side in unknown:
            problems.append(
                _problem("diagram_unknown_element", f"transition '{transition.from_}' -> '{transition.to}' names unknown state '{side}'")
            )
        if unknown:
            continue
        outgoing[transition.from_].append(transition)
        incoming[transition.to].append(transition)
    initials = [state for state in diagram.states if state.kind == "initial"]
    if len(initials) > 1:
        problems.append(_problem(rule, f"{len(initials)} initial pseudostates; a state machine region has one"))
    if not initials:
        problems.append(_problem(rule, "no initial pseudostate; add one so the reader sees where the machine starts", "warning"))
    for state in diagram.states:
        out, into = outgoing[state.id], incoming[state.id]
        if state.kind == "initial":
            if into:
                problems.append(_problem(rule, f"initial pseudostate '{state.id}' has an incoming transition"))
            if len(out) != 1:
                problems.append(_problem(rule, f"initial pseudostate '{state.id}' needs exactly one outgoing transition, not {len(out)}"))
            for transition in out:
                if transition.trigger or transition.guard:
                    problems.append(_problem(rule, f"the transition out of initial '{state.id}' has a trigger or guard; it may only have an effect"))
        elif state.kind == "final":
            if out:
                problems.append(_problem(rule, f"final state '{state.id}' has an outgoing transition"))
        elif state.kind == "choice":
            if len(out) < 2:
                problems.append(_problem(rule, f"choice '{state.id}' needs at least two outgoing transitions"))
            unguarded = [transition for transition in out if not transition.guard and not transition.label]
            if len(unguarded) > 1 or (out and len(unguarded) == len(out)):
                problems.append(_problem(rule, f"choice '{state.id}' has unguarded outgoing transitions; give each a guard (one may be [else])", "warning"))
        elif not out and state.kind == "state":
            problems.append(_problem(rule, f"state '{state.id}' has no outgoing transition; connect it to a final state if the machine ends there", "warning"))
    seen_keys: Dict[Tuple[str, str, str], int] = {}
    for transition in diagram.transitions:
        if transition.from_ not in states or states[transition.from_].kind != "state" or not transition.trigger:
            continue
        key = (transition.from_, transition.trigger, transition.guard or "")
        seen_keys[key] = seen_keys.get(key, 0) + 1
    for (source, trigger, guard), count in seen_keys.items():
        if count > 1:
            problems.append(
                _problem(rule, f"state '{source}' has {count} transitions on '{trigger}'{f' [{guard}]' if guard else ''}; the machine would be non-deterministic", "warning")
            )
    if len(initials) == 1:
        reached, stack = {initials[0].id}, [initials[0].id]
        while stack:
            current = stack.pop()
            for transition in outgoing.get(current, []):
                if transition.to not in reached:
                    reached.add(transition.to)
                    stack.append(transition.to)
        for state in diagram.states:
            if state.id not in reached:
                problems.append(_problem(rule, f"state '{state.id}' cannot be reached from the initial pseudostate", "warning"))
    if any(problem.severity == "error" for problem in problems):
        return problems
    problems.extend(
        problem
        for problem in check_diagram(to_c4_diagram(diagram), region=region)
        if problem.severity == "error"
    )
    return problems


def state_machine_visible_text(diagram: StateMachineDiagram) -> List[str]:
    texts: List[str] = [diagram.title] if diagram.title else []
    for state in diagram.states:
        if state.label:
            texts.append(state.label)
        texts.extend(state.activities())
    for transition in diagram.transitions:
        if transition.text():
            texts.append(transition.text())
    return texts


def state_machine_to_yaml(diagram: StateMachineDiagram, include_layout: bool = True) -> str:
    from docforge.diagrams.extended5 import dump_extended

    data: Dict[str, object] = {"type": "state-machine"}
    if diagram.title:
        data["title"] = diagram.title
    if diagram.style:
        data["style"] = diagram.style
    if include_layout and diagram.layout:
        data["layout"] = diagram.layout
    if diagram.orientation != "auto":
        data["orientation"] = diagram.orientation
    states = []
    for state in diagram.states:
        entry: Dict[str, object] = {"id": state.id}
        if state.kind != "state":
            entry["kind"] = state.kind
        for attribute in ("label", "entry", "do", "exit"):
            value = getattr(state, attribute)
            if value:
                entry[attribute] = value
        if include_layout and state.at is not None:
            entry["at"] = list(state.at)
        states.append(entry)
    data["states"] = states
    transitions = []
    for transition in diagram.transitions:
        entry = {"from": transition.from_, "to": transition.to}
        for attribute in ("trigger", "guard", "effect", "label"):
            value = getattr(transition, attribute)
            if value:
                entry[attribute] = value
        transitions.append(entry)
    if transitions:
        data["transitions"] = transitions
    return dump_extended(data)


def _problem(rule: str, message: str, severity: str = "error"):
    from docforge.diagrams.validate import DiagramProblem

    return DiagramProblem(rule, message, severity=severity)
