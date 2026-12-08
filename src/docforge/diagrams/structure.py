"""Class diagrams (UML) and entity-relationship diagrams (crow's foot).

Two structural diagram types share one grid layout and one set of line-end
markers, drawn as decorations so that every emitter draws them the same way:

- ``class-diagram`` follows the UML 2.5.1 class notation (OMG, *Unified Modeling
  Language* 2.5.1, 2017, clauses 9 and 11): a class box with a name compartment
  (and an optional «stereotype»), an attribute compartment and an operation
  compartment; association, directed association, aggregation (hollow diamond
  at the whole), composition (filled diamond at the whole), generalization
  (hollow triangle at the parent), realization (dashed, hollow triangle at the
  interface) and dependency (dashed, open arrow at the supplier); multiplicities
  at each end.
- ``er-diagram`` follows the Information Engineering (crow's foot) notation of
  James Martin and Clive Finkelstein: an entity box with its attributes and
  their primary and foreign keys; at each end of a relationship, the outer
  symbol is the minimum (a circle for zero, a bar for one) and the inner symbol,
  next to the entity, the maximum (a bar for one, a crow's foot for many).
  Non-identifying relationships may be dashed.

The layout is a grid: automatic (rows of up to three, or four for nine or more
boxes) or placed with ``at: [row, column]`` on every box. Columns and rows size
to their widest and tallest box. Lines are straight between box borders.
"""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Dict, List, Literal, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from docforge.diagrams.layout import (
    CAPTION_HEIGHT,
    MARGIN,
    RELATION_SIZE,
    Scene,
    SceneBox,
    SceneDecoration,
    SceneLine,
    SceneText,
    TEXT_PAD,
    place_line_labels,
    text_width,
)
from docforge.diagrams.model import (
    ELEMENT_ID_PATTERN,
    DiagramError,
    describe_validation_errors,
    diagram_caption,
)

INK = "#2D3748"
MUTED = "#4A5568"
FILL = "#F7FAFC"
HEADER_FILL = "#E2E8F0"
NAME_SIZE = 10.0
SMALL_SIZE = 8.0
MEMBER_SIZE = 8.5
LINE_H = 12.0
PAD = 6.0
MIN_W = 130.0
MAX_W = 230.0
GAP_X = 80.0
GAP_Y = 70.0
MAX_MEMBERS = 12
MARKER = 22.0

CLASS_RELATIONS = (
    "association",
    "directed-association",
    "aggregation",
    "composition",
    "generalization",
    "realization",
    "dependency",
)
RELATION_ALIASES = {
    "inheritance": "generalization",
    "extends": "generalization",
    "implements": "realization",
    "uses": "dependency",
    "navigable": "directed-association",
    "has": "aggregation",
    "owns": "composition",
}
CARDINALITIES = ("one", "zero-or-one", "one-or-many", "zero-or-many", "many")
CARDINALITY_ALIASES = {
    "1": "one",
    "1..1": "one",
    "exactly-one": "one",
    "0..1": "zero-or-one",
    "1..*": "one-or-many",
    "1..n": "one-or-many",
    "0..*": "zero-or-many",
    "0..n": "zero-or-many",
    "*": "zero-or-many",
    "n": "many",
}


class StructureBox(BaseModel):
    """One class or entity."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., pattern=ELEMENT_ID_PATTERN)
    name: str = Field(..., min_length=1)
    stereotype: Optional[str] = None
    attributes: List[str] = Field(default_factory=list)
    operations: List[str] = Field(default_factory=list)
    at: Optional[List[int]] = Field(None, min_length=2, max_length=2)

    @property
    def label(self) -> str:
        """The name, as generic diagram code reads an element's label."""
        return self.name

    @field_validator("attributes", "operations", mode="before")
    @classmethod
    def _lines(cls, value):
        if value is None:
            return []
        if isinstance(value, str):
            return [part.strip() for part in value.split(";") if part.strip()]
        return [str(item) for item in value]


class ClassRelation(BaseModel):
    """One UML relationship between two classes."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    from_: str = Field(..., alias="from")
    to: str
    kind: str = "association"
    label: Optional[str] = None
    from_multiplicity: Optional[str] = None
    to_multiplicity: Optional[str] = None

    @field_validator("kind", mode="before")
    @classmethod
    def _kind(cls, value):
        word = str(value or "association").strip().lower().replace(" ", "-").replace("_", "-")
        word = RELATION_ALIASES.get(word, word)
        if word not in CLASS_RELATIONS:
            raise ValueError(f"kind must be one of {', '.join(CLASS_RELATIONS)}")
        return word

    @field_validator("from_multiplicity", "to_multiplicity", mode="before")
    @classmethod
    def _text(cls, value):
        return None if value is None else str(value)


class ErRelation(BaseModel):
    """One relationship between two entities, with a cardinality at each end."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    from_: str = Field(..., alias="from")
    to: str
    from_cardinality: str = "one"
    to_cardinality: str = "zero-or-many"
    label: Optional[str] = None
    identifying: bool = True

    @field_validator("from_cardinality", "to_cardinality", mode="before")
    @classmethod
    def _cardinality(cls, value):
        word = str(value if value is not None else "one").strip().lower().replace(" ", "-").replace("_", "-")
        word = CARDINALITY_ALIASES.get(word, word)
        if word not in CARDINALITIES:
            raise ValueError(f"cardinality must be one of {', '.join(CARDINALITIES)} (or 1, 0..1, 1..*, 0..*)")
        return word


class _StructureDiagram(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: Optional[str] = None
    alt: Optional[str] = Field(None, min_length=1, max_length=1000)
    title: Optional[str] = None
    style: Optional[Literal["classic", "outline", "cloud"]] = None
    layout: Optional[Literal["grid", "auto"]] = None
    legend: Optional[Literal["auto", "none"]] = None
    orientation: Literal["auto", "portrait", "landscape"] = "auto"
    min_text: Optional[float] = Field(None, gt=0, le=40)

    @property
    def elements(self) -> List[StructureBox]:
        return self.boxes()

    def boxes(self) -> List[StructureBox]:  # pragma: no cover - overridden
        raise NotImplementedError


class ClassDiagram(_StructureDiagram):
    """A UML class diagram."""

    type: Literal["class-diagram"] = "class-diagram"
    classes: List[StructureBox] = Field(..., min_length=1)
    relations: List[ClassRelation] = Field(default_factory=list)

    def boxes(self) -> List[StructureBox]:
        return self.classes


class ErDiagram(_StructureDiagram):
    """An entity-relationship diagram in crow's foot notation."""

    type: Literal["er-diagram"] = "er-diagram"
    entities: List[StructureBox] = Field(..., min_length=1)
    relations: List[ErRelation] = Field(default_factory=list)

    def boxes(self) -> List[StructureBox]:
        return self.entities

    @model_validator(mode="after")
    def _no_operations(self):
        for entity in self.entities:
            if entity.operations:
                raise ValueError(f"entity '{entity.id}' has operations; an entity lists attributes only")
        return self


MODELS = {
    "class-diagram": {"": ClassDiagram, "classes": StructureBox, "relations": ClassRelation},
    "er-diagram": {"": ErDiagram, "entities": StructureBox, "relations": ErRelation},
}


def validate_structure_data(data: Dict[str, object]):
    kind = str(data.get("type"))
    model = MODELS[kind][""]
    try:
        return model.model_validate(data)
    except ValidationError as error:
        raise DiagramError(describe_validation_errors(error, MODELS[kind])) from error


# --- boxes -----------------------------------------------------------------


def _key_and_name(attribute: str) -> Tuple[str, str]:
    """``PK id`` -> (``PK``, ``id``); the key column of an entity."""
    head, _, rest = attribute.partition(" ")
    if head.upper().replace(",", "") in ("PK", "FK", "PKFK", "UK") and rest:
        return head.upper(), rest.strip()
    return "", attribute


def _box_size(diagram, box: StructureBox) -> Tuple[float, float, List[List[str]]]:
    """Width, height and the compartments (header, attributes, operations)."""
    header = ([f"«{box.stereotype}»"] if box.stereotype else []) + [box.name]
    compartments = [header, box.attributes[:MAX_MEMBERS]]
    if diagram.type == "class-diagram":
        compartments.append(box.operations[:MAX_MEMBERS])
    widths = [text_width(box.name, NAME_SIZE)]
    if box.stereotype:
        widths.append(text_width(f"«{box.stereotype}»", SMALL_SIZE))
    key_w = _key_width(diagram, box)
    for line in compartments[1]:
        widths.append(key_w + text_width(_key_and_name(line)[1] if key_w else line, MEMBER_SIZE))
    for line in compartments[2] if len(compartments) > 2 else []:
        widths.append(text_width(line, MEMBER_SIZE))
    width = min(MAX_W, max(MIN_W, max(widths) + 2 * PAD))
    height = len(header) * LINE_H + 2 * PAD
    for members in compartments[1:]:
        height += max(1, len(members)) * LINE_H + 2 * PAD - 4
    return width, height, compartments


def _key_width(diagram, box: StructureBox) -> float:
    if diagram.type != "er-diagram":
        return 0.0
    return 26.0 if any(_key_and_name(line)[0] for line in box.attributes) else 0.0


def _box(diagram, box: StructureBox, x: float, y: float, w: float, h: float, compartments) -> SceneBox:
    decorations: List[SceneDecoration] = []
    header = compartments[0]
    header_h = len(header) * LINE_H + 2 * PAD
    decorations.append(SceneDecoration(kind="rect", x=x, y=y, w=w, h=header_h, fill=HEADER_FILL, stroke=INK))
    cursor = y + PAD
    for index, line in enumerate(header):
        last = index == len(header) - 1
        decorations.append(
            SceneDecoration(
                kind="text",
                x=x,
                y=cursor,
                w=w,
                h=LINE_H,
                text=line,
                size=NAME_SIZE if last else SMALL_SIZE,
                bold=last,
                fill=INK if last else MUTED,
            )
        )
        cursor += LINE_H
    cursor = y + header_h
    key_w = _key_width(diagram, box)
    for members in compartments[1:]:
        cursor += PAD - 2
        for line in members:
            key, name = _key_and_name(line) if key_w else ("", line)
            if key:
                decorations.append(
                    SceneDecoration(kind="text", x=x + PAD, y=cursor, w=key_w, h=LINE_H, text=key, size=SMALL_SIZE, bold=True, align="left", fill=MUTED)
                )
            decorations.append(
                SceneDecoration(
                    kind="text", x=x + PAD + key_w, y=cursor, w=w - 2 * PAD - key_w, h=LINE_H,
                    text=name, size=MEMBER_SIZE, align="left", fill=INK, bold=key.startswith("PK"),
                )
            )
            cursor += LINE_H
        if not members:
            cursor += LINE_H
        cursor += PAD - 2
        if cursor < y + h - 1:
            decorations.append(SceneDecoration(kind="line", x=x, y=cursor, w=w, h=0, stroke=INK))
    return SceneBox(
        id=box.id,
        kind="structure",
        x=x,
        y=y,
        w=w,
        h=h,
        fill=FILL,
        stroke=INK,
        shape="rect",
        text_color=INK,
        decorations=tuple(decorations),
    )


def grid_positions(diagram) -> Dict[str, Tuple[int, int]]:
    """Row and column of every box: its ``at``, else rows filled left to right."""
    boxes = diagram.boxes()
    if all(box.at is not None for box in boxes):
        return {box.id: (box.at[0], box.at[1]) for box in boxes}
    columns = 4 if len(boxes) >= 9 else min(3, len(boxes))
    return {box.id: (index // columns, index % columns) for index, box in enumerate(boxes)}


# --- lines and markers ----------------------------------------------------


def _border_point(rect: Tuple[float, float, float, float], towards: Tuple[float, float]) -> Tuple[float, float]:
    x, y, w, h = rect
    cx, cy = x + w / 2, y + h / 2
    dx, dy = towards[0] - cx, towards[1] - cy
    if dx == 0 and dy == 0:
        return cx, cy
    scale = min(
        (w / 2) / abs(dx) if dx else math.inf,
        (h / 2) / abs(dy) if dy else math.inf,
    )
    return cx + dx * scale, cy + dy * scale


def _segment(rects, source: str, target: str) -> Tuple[Tuple[float, float], Tuple[float, float]]:
    sx, sy, sw, sh = rects[source]
    tx, ty, tw, th = rects[target]
    centre_s = (sx + sw / 2, sy + sh / 2)
    centre_t = (tx + tw / 2, ty + th / 2)
    # Straight across when the boxes overlap in one direction.
    if sy < ty + th and ty < sy + sh:
        middle = (max(sy, ty) + min(sy + sh, ty + th)) / 2
        centre_s, centre_t = (centre_s[0], middle), (centre_t[0], middle)
    elif sx < tx + tw and tx < sx + sw:
        middle = (max(sx, tx) + min(sx + sw, tx + tw)) / 2
        centre_s, centre_t = (middle, centre_s[1]), (middle, centre_t[1])
    return _border_point(rects[source], centre_t), _border_point(rects[target], centre_s)


def _unit(start, end) -> Tuple[float, float]:
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = math.hypot(dx, dy) or 1.0
    return dx / length, dy / length


def _line(a, b, stroke=INK, width=1.0) -> SceneDecoration:
    return SceneDecoration(kind="line", x=a[0], y=a[1], w=b[0] - a[0], h=b[1] - a[1], stroke=stroke, stroke_width=width)


def _at(point, unit, along: float, across: float = 0.0):
    return (point[0] + unit[0] * along - unit[1] * across, point[1] + unit[1] * along + unit[0] * across)


def end_marker(kind: str, point, unit) -> Tuple[List[SceneDecoration], float]:
    """The decorations of one line end and how far the line stays away from the box.

    ``point`` is on the box border and ``unit`` points away from the box.
    """
    parts: List[SceneDecoration] = []
    if kind == "open-arrow":
        tip = point
        parts += [_line(tip, _at(tip, unit, 10, 5)), _line(tip, _at(tip, unit, 10, -5))]
        return parts, 0.0
    if kind == "triangle":
        base_l, base_r = _at(point, unit, 12, 7), _at(point, unit, 12, -7)
        parts += [_line(point, base_l), _line(point, base_r), _line(base_l, base_r)]
        return parts, 12.0
    if kind in ("hollow-diamond", "filled-diamond"):
        far = _at(point, unit, 18)
        side_l, side_r = _at(point, unit, 9, 5), _at(point, unit, 9, -5)
        if kind == "filled-diamond":
            steps = 18
            for step in range(steps + 1):
                along = 18 * step / steps
                half = 5 * (1 - abs(along - 9) / 9)
                parts.append(_line(_at(point, unit, along, half), _at(point, unit, along, -half), width=1.2))
        parts += [_line(point, side_l), _line(side_l, far), _line(far, side_r), _line(side_r, point)]
        return parts, 18.0
    # Crow's foot: ``kind`` is a cardinality.
    maximum_many = kind in ("one-or-many", "zero-or-many", "many")
    minimum_zero = kind in ("zero-or-one", "zero-or-many")
    if maximum_many:
        joint = _at(point, unit, 12)
        parts += [_line(joint, _at(point, unit, 0, 7)), _line(joint, _at(point, unit, 0, -7)), _line(joint, point)]
    else:
        parts.append(_line(_at(point, unit, 8, 6), _at(point, unit, 8, -6)))
    if kind == "many":
        parts.append(_line(point, _at(point, unit, 16)))
        return parts, 16.0
    if minimum_zero:
        parts.append(_line(point, _at(point, unit, 14)))
        centre = _at(point, unit, 18)
        parts.append(SceneDecoration(kind="ellipse", x=centre[0] - 4, y=centre[1] - 4, w=8, h=8, fill="#FFFFFF", stroke=INK))
        return parts, 22.0
    parts.append(_line(_at(point, unit, 16, 6), _at(point, unit, 16, -6)))
    parts.append(_line(point, _at(point, unit, 16)))
    return parts, 16.0


CLASS_ENDS = {
    # kind: (marker at the source, marker at the target, dashed)
    "association": (None, None, False),
    "directed-association": (None, "open-arrow", False),
    "aggregation": ("hollow-diamond", None, False),
    "composition": ("filled-diamond", None, False),
    "generalization": (None, "triangle", False),
    "realization": (None, "triangle", True),
    "dependency": (None, "open-arrow", True),
}


def _multiplicity(text: str, point, unit) -> SceneDecoration:
    spot = _at(point, unit, 14, 9)
    width = text_width(text, SMALL_SIZE) + 4
    return SceneDecoration(kind="text", x=spot[0] - width / 2, y=spot[1] - 6, w=width, h=12, text=text, size=SMALL_SIZE, fill=MUTED)


def build_structure_scene(diagram, caption: bool = True) -> Scene:
    boxes = diagram.boxes()
    sizes = {box.id: _box_size(diagram, box) for box in boxes}
    cells = grid_positions(diagram)
    rows = sorted({cell[0] for cell in cells.values()})
    columns = sorted({cell[1] for cell in cells.values()})
    column_w = {column: max(sizes[i][0] for i, cell in cells.items() if cell[1] == column) for column in columns}
    row_h = {row: max(sizes[i][1] for i, cell in cells.items() if cell[0] == row) for row in rows}
    x_of, cursor = {}, MARGIN
    for column in columns:
        x_of[column] = cursor
        cursor += column_w[column] + GAP_X
    width = cursor - GAP_X + MARGIN
    y_of, cursor = {}, MARGIN
    for row in rows:
        y_of[row] = cursor
        cursor += row_h[row] + GAP_Y
    height = cursor - GAP_Y + MARGIN
    rects: Dict[str, Tuple[float, float, float, float]] = {}
    scene_boxes: Dict[str, SceneBox] = {}
    for box in boxes:
        w, h, compartments = sizes[box.id]
        row, column = cells[box.id]
        x = x_of[column] + (column_w[column] - w) / 2
        y = y_of[row]
        rects[box.id] = (x, y, w, h)
        scene_boxes[box.id] = _box(diagram, box, x, y, w, h, compartments)
    extra: Dict[str, List[SceneDecoration]] = {box.id: [] for box in boxes}
    lines: List[SceneLine] = []
    for relation in diagram.relations:
        if relation.from_ not in rects or relation.to not in rects or relation.from_ == relation.to:
            continue
        start, end = _segment(rects, relation.from_, relation.to)
        out_of_source, out_of_target = _unit(start, end), _unit(end, start)
        dashed = False
        if diagram.type == "class-diagram":
            source_kind, target_kind, dashed = CLASS_ENDS[relation.kind]
            source_texts = relation.from_multiplicity
            target_texts = relation.to_multiplicity
        else:
            source_kind, target_kind = relation.from_cardinality, relation.to_cardinality
            dashed = not relation.identifying
            source_texts = target_texts = None
        inset_source = inset_target = 0.0
        if source_kind:
            parts, inset_source = end_marker(source_kind, start, out_of_source)
            extra[relation.from_] += parts
        if target_kind:
            parts, inset_target = end_marker(target_kind, end, out_of_target)
            extra[relation.to] += parts
        if source_texts:
            extra[relation.from_].append(_multiplicity(source_texts, start, out_of_source))
        if target_texts:
            extra[relation.to].append(_multiplicity(target_texts, end, out_of_target))
        a = _at(start, out_of_source, inset_source)
        b = _at(end, out_of_target, inset_target)
        lines.append(
            SceneLine(
                x1=a[0],
                y1=a[1],
                x2=b[0],
                y2=b[1],
                label=(SceneText(relation.label, RELATION_SIZE),) if relation.label else (),
                arrow="none",
                source=relation.from_,
                target=relation.to,
                dashed=dashed,
                glued=False,
                stroke=INK,
                label_text=relation.label or "",
            )
        )
    final_boxes = [
        replace(scene_boxes[box.id], decorations=scene_boxes[box.id].decorations + tuple(extra[box.id]))
        for box in boxes
    ]
    scene = Scene(width=width, height=height, boxes=final_boxes)
    scene.lines = list(place_line_labels(lines, [], final_boxes))
    if caption:
        scene.caption = diagram_caption(diagram)
        scene.height += CAPTION_HEIGHT
    return scene


def place_structure(diagram):
    """Freeze the automatic grid as ``at`` values."""
    cells = grid_positions(diagram)
    field = "classes" if diagram.type == "class-diagram" else "entities"
    placed = [box.model_copy(update={"at": list(cells[box.id])}) for box in diagram.boxes()]
    return diagram.model_copy(update={field: placed, "layout": "grid"})


def check_structure(diagram):
    problems = []
    boxes = diagram.boxes()
    counts: Dict[str, int] = {}
    for box in boxes:
        counts[box.id] = counts.get(box.id, 0) + 1
    for identifier, count in counts.items():
        if count > 1:
            problems.append(_problem("diagram_duplicate_id", f"'{identifier}' is declared {count} times"))
    known = set(counts)
    placed = [box.at is not None for box in boxes]
    if any(placed) and not all(placed):
        problems.append(_problem("diagram_layout_mixed", "place every box with 'at', or none"))
    elif all(placed):
        cells: Dict[Tuple[int, int], str] = {}
        for box in boxes:
            cell = (box.at[0], box.at[1])
            if cell in cells:
                problems.append(_problem("diagram_overlap", f"'{box.id}' and '{cells[cell]}' share cell {list(cell)}"))
            cells[cell] = box.id
    rule = "diagram_class_rule" if diagram.type == "class-diagram" else "diagram_er_rule"
    for relation in diagram.relations:
        for side in (relation.from_, relation.to):
            if side not in known:
                problems.append(
                    _problem("diagram_unknown_element", f"relation '{relation.from_}' -> '{relation.to}' names unknown '{side}'")
                )
        if relation.from_ == relation.to:
            problems.append(_problem(rule, f"'{relation.from_}' is related to itself; a self-association is not drawn"))
    if diagram.type == "class-diagram":
        parents: Dict[str, List[str]] = {}
        for relation in diagram.relations:
            if relation.kind == "generalization":
                parents.setdefault(relation.from_, []).append(relation.to)
        for child in parents:
            seen, stack = set(), list(parents[child])
            while stack:
                current = stack.pop()
                if current == child:
                    problems.append(_problem(rule, f"generalization cycle through '{child}'"))
                    break
                if current not in seen:
                    seen.add(current)
                    stack.extend(parents.get(current, []))
        for relation in diagram.relations:
            if relation.kind in ("generalization", "realization") and (relation.from_multiplicity or relation.to_multiplicity):
                problems.append(
                    _problem(rule, f"{relation.kind} '{relation.from_}' -> '{relation.to}' has a multiplicity; only associations have one", "warning")
                )
    else:
        for entity in boxes:
            if not any(_key_and_name(line)[0].startswith("PK") for line in entity.attributes):
                problems.append(_problem(rule, f"entity '{entity.id}' has no primary key (mark an attribute 'PK')", "warning"))
    for box in boxes:
        if len(box.attributes) > MAX_MEMBERS or len(box.operations) > MAX_MEMBERS:
            problems.append(
                _problem("diagram_text_overflow", f"'{box.id}' lists more than {MAX_MEMBERS} members in a compartment; only {MAX_MEMBERS} are drawn", "warning")
            )
        width = _box_size(diagram, box)[0]
        longest = max([text_width(line, MEMBER_SIZE) + _key_width(diagram, box) for line in box.attributes + box.operations] + [0])
        if longest + 2 * PAD > MAX_W and width >= MAX_W:
            problems.append(_problem("diagram_text_overflow", f"'{box.id}' has a member too long for the box; shorten it", "warning"))
    if not any(problem.severity == "error" for problem in problems):
        problems.extend(_crossings(diagram))
    return problems


def _crossings(diagram):
    """Straight lines that pass through a third box: place the boxes with ``at`` to clear them."""
    scene = build_structure_scene(diagram, caption=False)
    rects = {box.id: (box.x + 2, box.y + 2, box.w - 4, box.h - 4) for box in scene.boxes}
    problems = []
    for line in scene.lines:
        for identifier, (x, y, w, h) in rects.items():
            if identifier in (line.source, line.target):
                continue
            if any(
                x < line.x1 + (line.x2 - line.x1) * step / 40 < x + w
                and y < line.y1 + (line.y2 - line.y1) * step / 40 < y + h
                for step in range(1, 40)
            ):
                problems.append(
                    _problem(
                        "diagram_line_crosses_element",
                        f"relation '{line.source}' -> '{line.target}' passes through '{identifier}'; "
                        "place the boxes with 'at' so the line stays clear",
                        "warning",
                    )
                )
    return problems


def structure_visible_text(diagram) -> List[str]:
    texts: List[str] = [diagram.title] if diagram.title else []
    for box in diagram.boxes():
        texts.append(box.name)
        if box.stereotype:
            texts.append(box.stereotype)
        texts.extend(_key_and_name(line)[1] for line in box.attributes)
        texts.extend(box.operations)
    for relation in diagram.relations:
        if relation.label:
            texts.append(relation.label)
        for attribute in ("from_multiplicity", "to_multiplicity"):
            value = getattr(relation, attribute, None)
            if value:
                texts.append(value)
    return texts


def structure_to_yaml(diagram, include_layout: bool = True) -> str:
    from docforge.diagrams.extended5 import dump_extended

    data: Dict[str, object] = {"type": diagram.type}
    if diagram.title:
        data["title"] = diagram.title
    if include_layout and diagram.layout:
        data["layout"] = diagram.layout
    if diagram.orientation != "auto":
        data["orientation"] = diagram.orientation
    entries = []
    for box in diagram.boxes():
        entry: Dict[str, object] = {"id": box.id, "name": box.name}
        if box.stereotype:
            entry["stereotype"] = box.stereotype
        if box.attributes:
            entry["attributes"] = list(box.attributes)
        if box.operations:
            entry["operations"] = list(box.operations)
        if include_layout and box.at is not None:
            entry["at"] = list(box.at)
        entries.append(entry)
    data["classes" if diagram.type == "class-diagram" else "entities"] = entries
    relations = []
    for relation in diagram.relations:
        entry = {"from": relation.from_, "to": relation.to}
        if diagram.type == "class-diagram":
            entry["kind"] = relation.kind
            if relation.from_multiplicity:
                entry["from_multiplicity"] = relation.from_multiplicity
            if relation.to_multiplicity:
                entry["to_multiplicity"] = relation.to_multiplicity
        else:
            entry["from_cardinality"] = relation.from_cardinality
            entry["to_cardinality"] = relation.to_cardinality
            if not relation.identifying:
                entry["identifying"] = False
        if relation.label:
            entry["label"] = relation.label
        relations.append(entry)
    if relations:
        data["relations"] = relations
    return dump_extended(data)


def _problem(rule: str, message: str, severity: str = "error"):
    from docforge.diagrams.validate import DiagramProblem

    return DiagramProblem(rule, message, severity=severity)


def used_relation_kinds(diagram) -> Sequence[str]:
    if diagram.type != "class-diagram":
        return ()
    return [kind for kind in CLASS_RELATIONS if any(relation.kind == kind for relation in diagram.relations)]
