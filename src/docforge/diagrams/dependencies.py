"""Module dependency diagrams, as a graph or as a dependency structure matrix.

A module dependency diagram shows which modules of one system depend on which
others: the uses relation of David Parnas ("Designing software for ease of
extension and contraction", 1979) and the module uses style of the views and
beyond approach (Clements et al., *Documenting Software Architectures*, 2nd ed.,
2010, chapter 2). Two views of the same data:

- ``view: graph`` (the default) draws each module as a box and each dependency
  as an arrow from the module that depends to the module it depends on;
- ``view: dsm`` draws a dependency structure matrix (Steward, 1981; Sangal et
  al., "Using dependency models to manage complex software architecture",
  OOPSLA 2005): modules are numbered in rows and columns in the same order, and
  a mark in row A, column B means that A depends on B. The weight of a
  dependency (for example the number of calls or imports) is written in the
  cell when it is given.

Dependencies in a cycle are drawn in the alert colour in both views, and the
check reports each cycle. When ``layers`` lists the layers from top to bottom,
a dependency from a lower layer to a higher one is reported too. Place the modules
with ``at: [row, column]`` to draw one layer per row.

As for context maps, the graph's grid and automatic layout are the C4 ones.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Dict, List, Literal, Optional, Set, Tuple

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from docforge.diagrams.layout import (
    CAPTION_HEIGHT,
    MARGIN,
    Scene,
    SceneBox,
    SceneDecoration,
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
HEADER_FILL = "#E2E8F0"
ALERT = "#C53030"
ALERT_FILL = "#FED7D7"
NAME_SIZE = 10.0
SMALL_SIZE = 8.0
CELL = 24.0
ROW_LABEL_MAX = 220.0
BOX_W = 140.0
BOX_H = 44.0


class Module(BaseModel):
    """One module, package or component."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., pattern=ELEMENT_ID_PATTERN)
    label: str = Field(..., min_length=1)
    layer: Optional[str] = None
    at: Optional[List[int]] = Field(None, min_length=2, max_length=2)

    @field_validator("at")
    @classmethod
    def _non_negative(cls, value: Optional[List[int]]) -> Optional[List[int]]:
        if value is not None and any(coordinate < 0 for coordinate in value):
            raise ValueError("must be zero-based non-negative integers")
        return value


class Dependency(BaseModel):
    """Module ``from`` depends on module ``to``."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    from_: str = Field(..., alias="from")
    to: str
    weight: Optional[int] = Field(None, ge=1)
    label: Optional[str] = None


class DependencyDiagram(BaseModel):
    """The modules of one system and their dependencies."""

    model_config = ConfigDict(extra="forbid")

    id: Optional[str] = None
    type: Literal["module-dependencies"] = "module-dependencies"
    alt: Optional[str] = Field(None, min_length=1, max_length=1000)
    title: Optional[str] = None
    style: Optional[Literal["classic", "outline", "cloud"]] = None
    view: Literal["graph", "dsm"] = "graph"
    layout: Optional[Literal["grid", "auto"]] = None
    legend: Optional[Literal["auto", "none"]] = None
    orientation: Literal["auto", "portrait", "landscape"] = "auto"
    min_text: Optional[float] = Field(None, gt=0, le=40)
    layers: List[str] = Field(default_factory=list)
    # The note above the matrix, translatable: "Row depends on column".
    dsm_heading: str = Field("Row depends on column", min_length=1)
    modules: List[Module] = Field(..., min_length=1)
    dependencies: List[Dependency] = Field(default_factory=list)

    @property
    def elements(self) -> List[Module]:
        return self.modules

    @property
    def relations(self) -> List[Dependency]:
        return self.dependencies


MODELS = {"": DependencyDiagram, "modules": Module, "dependencies": Dependency}


def validate_dependencies_data(data: Dict[str, object]) -> DependencyDiagram:
    try:
        return DependencyDiagram.model_validate(data)
    except ValidationError as error:
        raise DiagramError(describe_validation_errors(error, MODELS)) from error


def cycles(diagram: DependencyDiagram) -> List[List[str]]:
    """The strongly connected groups of two or more modules, in module order (Tarjan)."""
    order = [module.id for module in diagram.modules]
    known = set(order)
    edges: Dict[str, List[str]] = {identifier: [] for identifier in order}
    for dependency in diagram.dependencies:
        if dependency.from_ in known and dependency.to in known and dependency.from_ != dependency.to:
            edges[dependency.from_].append(dependency.to)
    index: Dict[str, int] = {}
    low: Dict[str, int] = {}
    stack: List[str] = []
    on_stack: Set[str] = set()
    groups: List[List[str]] = []
    counter = [0]

    def visit(node: str) -> None:
        index[node] = low[node] = counter[0]
        counter[0] += 1
        stack.append(node)
        on_stack.add(node)
        for following in edges[node]:
            if following not in index:
                visit(following)
                low[node] = min(low[node], low[following])
            elif following in on_stack:
                low[node] = min(low[node], index[following])
        if low[node] == index[node]:
            group = []
            while True:
                member = stack.pop()
                on_stack.discard(member)
                group.append(member)
                if member == node:
                    break
            if len(group) > 1:
                groups.append(sorted(group, key=order.index))

    for node in order:
        if node not in index:
            visit(node)
    return sorted(groups, key=lambda group: order.index(group[0]))


def cyclic_pairs(diagram: DependencyDiagram) -> Set[Tuple[str, str]]:
    member_of = {member: number for number, group in enumerate(cycles(diagram)) for member in group}
    return {
        (dependency.from_, dependency.to)
        for dependency in diagram.dependencies
        if dependency.from_ in member_of and member_of.get(dependency.to) == member_of[dependency.from_]
    }


def _dependency_text(dependency: Dependency) -> str:
    if dependency.label:
        return dependency.label
    return str(dependency.weight) if dependency.weight else ""


def to_c4_diagram(diagram: DependencyDiagram) -> Diagram:
    elements = [
        Element(
            id=module.id,
            kind="component",
            label=module.label,
            at=list(module.at) if module.at is not None else None,
        )
        for module in diagram.modules
    ]
    known = {module.id for module in diagram.modules}
    relations = [
        Relation(**{"from": dependency.from_, "to": dependency.to, "label": _dependency_text(dependency) or " "})
        for dependency in diagram.dependencies
        if dependency.from_ != dependency.to and dependency.from_ in known and dependency.to in known
    ]
    mapped = Diagram(
        type="c4-component",
        title=diagram.title,
        layout=diagram.layout,
        legend="none",
        elements=elements,
        relations=relations,
    )
    mapped._plain_boundaries = True
    return mapped


def from_c4_diagram(placed: Diagram, original: DependencyDiagram) -> DependencyDiagram:
    positions = {element.id: element.at for element in placed.elements}
    modules = [
        module.model_copy(update={"at": list(positions[module.id]) if positions.get(module.id) is not None else module.at})
        for module in original.modules
    ]
    return original.model_copy(update={"modules": modules, "layout": "grid"})


def _module_box(module: Module, x: float, y: float, w: float, h: float, in_cycle: bool) -> SceneBox:
    lines = [SceneText(line, NAME_SIZE, bold=True) for line in wrap_text(module.label, w - 12, NAME_SIZE)[:2]]
    if module.layer:
        lines.append(SceneText(f"[{module.layer}]", SMALL_SIZE))
    return SceneBox(
        id=module.id, kind="module", x=x, y=y, w=w, h=h,
        fill=ALERT_FILL if in_cycle else FILL, stroke=ALERT if in_cycle else INK,
        shape="rect", text=tuple(lines), text_color=INK,
    )


def _graph_scene(diagram: DependencyDiagram, region) -> Scene:
    from docforge.diagrams.layout import build_scene

    mapped = to_c4_diagram(diagram)
    scene = build_scene(mapped, caption=False, region=region)
    modules = {module.id: module for module in diagram.modules}
    in_cycle = {member for group in cycles(diagram) for member in group}
    boxes: List[SceneBox] = []
    rects: Dict[str, Tuple[float, float, float, float]] = {}
    for box in scene.boxes:
        module = modules.get(box.id)
        if module is None:
            boxes.append(box)
            continue
        w, h = min(box.w, BOX_W), min(box.h, BOX_H + (12 if module.layer else 0))
        x, y = box.x + (box.w - w) / 2, box.y + (box.h - h) / 2
        rects[box.id] = (x, y, w, h)
        boxes.append(_module_box(module, x, y, w, h, box.id in in_cycle))
    scene.boxes = boxes
    cyclic = cyclic_pairs(diagram)
    lines = [
        replace(
            line,
            arrow="open",
            dashed=False,
            glued=False,
            stroke=ALERT if (line.source, line.target) in cyclic else INK,
            label=line.label if line.label_text.strip() else (),
            label_text=line.label_text.strip(),
        )
        for line in relation_lines(mapped, boxes=rects)
    ]
    scene.lines = list(place_line_labels(lines, scene.frames, scene.boxes))
    return scene


def _dsm_scene(diagram: DependencyDiagram, heading: str) -> Scene:
    modules = diagram.modules
    count = len(modules)
    names = [f"{number}  {module.label}" for number, module in enumerate(modules, start=1)]
    label_w = min(ROW_LABEL_MAX, max(text_width(name, NAME_SIZE) for name in names) + 16)
    left, top = MARGIN, MARGIN + 16
    grid_x = left + label_w
    width = grid_x + count * CELL + MARGIN
    height = top + (count + 1) * CELL + MARGIN
    position = {module.id: number for number, module in enumerate(modules)}
    cyclic = cyclic_pairs(diagram)
    cells: Dict[Tuple[int, int], Tuple[str, bool]] = {}
    for dependency in diagram.dependencies:
        if dependency.from_ not in position or dependency.to not in position or dependency.from_ == dependency.to:
            continue
        cell = (position[dependency.from_], position[dependency.to])
        mark = str(dependency.weight) if dependency.weight else "×"
        if cell in cells and dependency.weight and cells[cell][0].isdigit():
            mark = str(int(cells[cell][0]) + dependency.weight)
        cells[cell] = (mark, (dependency.from_, dependency.to) in cyclic)
    parts: List[SceneDecoration] = [
        SceneDecoration(kind="text", x=left, y=MARGIN - 2, w=label_w + count * CELL, h=14, text=heading, size=SMALL_SIZE, align="left", fill=MUTED),
        SceneDecoration(kind="rect", x=left, y=top, w=label_w, h=CELL, fill=HEADER_FILL, stroke=INK),
    ]
    for column in range(count):
        x = grid_x + column * CELL
        parts.append(SceneDecoration(kind="rect", x=x, y=top, w=CELL, h=CELL, fill=HEADER_FILL, stroke=INK))
        parts.append(SceneDecoration(kind="text", x=x, y=top + 6, w=CELL, h=12, text=str(column + 1), size=SMALL_SIZE, bold=True, fill=INK))
    for row in range(count):
        y = top + (row + 1) * CELL
        parts.append(SceneDecoration(kind="rect", x=left, y=y, w=label_w, h=CELL, fill=HEADER_FILL, stroke=INK))
        label = wrap_text(names[row], label_w - 8, NAME_SIZE)[0]
        parts.append(SceneDecoration(kind="text", x=left + 6, y=y + 6, w=label_w - 8, h=12, text=label, size=NAME_SIZE, align="left", fill=INK))
        for column in range(count):
            x = grid_x + column * CELL
            mark = cells.get((row, column))
            fill = HEADER_FILL if row == column else (ALERT_FILL if mark and mark[1] else "#FFFFFF")
            parts.append(SceneDecoration(kind="rect", x=x, y=y, w=CELL, h=CELL, fill=fill, stroke="#A0AEC0"))
            if mark:
                parts.append(
                    SceneDecoration(kind="text", x=x, y=y + 6, w=CELL, h=12, text=mark[0], size=SMALL_SIZE, bold=True, fill=ALERT if mark[1] else INK)
                )
    box = SceneBox(
        id=diagram.id or "dsm", kind="matrix", x=left, y=top, w=label_w + count * CELL, h=(count + 1) * CELL,
        fill="#FFFFFF", stroke=INK, shape="rect", text_color=INK, decorations=tuple(parts),
    )
    return Scene(width=width, height=height, boxes=[box])


def build_dependencies_scene(
    diagram: DependencyDiagram,
    caption: bool = True,
    *,
    region: Optional[Tuple[float, float]] = None,
) -> Scene:
    scene = _dsm_scene(diagram, diagram.dsm_heading) if diagram.view == "dsm" else _graph_scene(diagram, region)
    if caption:
        scene.caption = diagram_caption(diagram)
        scene.height += CAPTION_HEIGHT
    return scene


def place_dependencies(
    diagram: DependencyDiagram,
    *,
    region: Optional[Tuple[float, float]] = None,
) -> DependencyDiagram:
    if diagram.view == "dsm":
        return diagram
    from docforge.diagrams.autolayout import place_diagram

    placed = place_diagram(to_c4_diagram(diagram), region=region)
    return from_c4_diagram(placed, diagram)


def check_dependencies(
    diagram: DependencyDiagram,
    *,
    region: Optional[Tuple[float, float]] = None,
):
    """Unknown, repeated and self dependencies, cycles and upward layer dependencies."""
    from docforge.diagrams.validate import check_diagram

    rule = "diagram_dependency_rule"
    problems = []
    counts: Dict[str, int] = {}
    for module in diagram.modules:
        counts[module.id] = counts.get(module.id, 0) + 1
    for identifier, count in counts.items():
        if count > 1:
            problems.append(_problem("diagram_duplicate_id", f"module '{identifier}' is declared {count} times"))
    modules = {module.id: module for module in diagram.modules}
    pairs: Dict[Tuple[str, str], int] = {}
    for dependency in diagram.dependencies:
        for side in (dependency.from_, dependency.to):
            if side not in modules:
                problems.append(
                    _problem("diagram_unknown_element", f"dependency '{dependency.from_}' -> '{dependency.to}' names unknown module '{side}'")
                )
        if dependency.from_ == dependency.to:
            problems.append(_problem(rule, f"module '{dependency.from_}' depends on itself"))
        pair = (dependency.from_, dependency.to)
        pairs[pair] = pairs.get(pair, 0) + 1
    for (source, target), count in pairs.items():
        if count > 1:
            problems.append(_problem(rule, f"'{source}' -> '{target}' is listed {count} times; give one dependency a weight instead", "warning"))
    for group in cycles(diagram):
        problems.append(_problem(rule, f"dependency cycle between {', '.join(repr(member) for member in group)}", "warning"))
    if diagram.layers:
        rank = {name: number for number, name in enumerate(diagram.layers)}
        for module in diagram.modules:
            if module.layer and module.layer not in rank:
                problems.append(_problem(rule, f"module '{module.id}' is in layer '{module.layer}', which 'layers' does not list"))
        for dependency in diagram.dependencies:
            source, target = modules.get(dependency.from_), modules.get(dependency.to)
            if not source or not target or source.layer not in rank or target.layer not in rank:
                continue
            if rank[source.layer] > rank[target.layer]:
                problems.append(
                    _problem(
                        rule,
                        f"'{source.id}' ({source.layer}) depends on '{target.id}' ({target.layer}), a higher layer",
                        "warning",
                    )
                )
    elif any(module.layer for module in diagram.modules):
        problems.append(_problem(rule, "modules name layers but 'layers' does not list them from top to bottom", "warning"))
    if any(problem.severity == "error" for problem in problems) or diagram.view == "dsm":
        return problems
    problems.extend(
        problem
        for problem in check_diagram(to_c4_diagram(diagram), region=region)
        if problem.severity == "error"
    )
    return problems


def dependencies_visible_text(diagram: DependencyDiagram) -> List[str]:
    texts: List[str] = [diagram.title] if diagram.title else []
    for module in diagram.modules:
        texts.append(module.label)
        if module.layer:
            texts.append(module.layer)
    for dependency in diagram.dependencies:
        if dependency.label:
            texts.append(dependency.label)
    return texts


def dependencies_to_yaml(diagram: DependencyDiagram, include_layout: bool = True) -> str:
    from docforge.diagrams.extended5 import dump_extended

    data: Dict[str, object] = {"type": "module-dependencies"}
    if diagram.title:
        data["title"] = diagram.title
    if diagram.view != "graph":
        data["view"] = diagram.view
    if diagram.style:
        data["style"] = diagram.style
    if include_layout and diagram.layout:
        data["layout"] = diagram.layout
    if diagram.orientation != "auto":
        data["orientation"] = diagram.orientation
    if diagram.dsm_heading != "Row depends on column":
        data["dsm_heading"] = diagram.dsm_heading
    if diagram.layers:
        data["layers"] = list(diagram.layers)
    modules = []
    for module in diagram.modules:
        entry: Dict[str, object] = {"id": module.id, "label": module.label}
        if module.layer:
            entry["layer"] = module.layer
        if include_layout and module.at is not None:
            entry["at"] = list(module.at)
        modules.append(entry)
    data["modules"] = modules
    dependencies = []
    for dependency in diagram.dependencies:
        entry = {"from": dependency.from_, "to": dependency.to}
        if dependency.weight:
            entry["weight"] = dependency.weight
        if dependency.label:
            entry["label"] = dependency.label
        dependencies.append(entry)
    if dependencies:
        data["dependencies"] = dependencies
    return dump_extended(data)


def _problem(rule: str, message: str, severity: str = "error"):
    from docforge.diagrams.validate import DiagramProblem

    return DiagramProblem(rule, message, severity=severity)
