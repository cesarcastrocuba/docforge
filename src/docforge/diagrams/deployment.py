"""Deployment diagrams: C4 elements inside nested deployment nodes.

A deployment node is a solid frame with a top-left label and its technology as a
sublabel; nodes may nest. The nested frames reuse the variable gutters of the
grid layout, so an outer node always keeps ``BOUNDARY_PAD`` of room per level.
"""

from __future__ import annotations

import math
import re
from collections import defaultdict
from dataclasses import dataclass, replace
from typing import Dict, List, Literal, Optional, Tuple, Union

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, field_validator

from docforge.diagrams.icon_ids import ICON_FIELD_PATTERN

from docforge.diagrams.layout import (
    BOUNDARY_PAD,
    CAPTION_HEIGHT,
    CELL_W,
    DIAGRAM_STYLES,
    FRAME_LABEL_SIZE,
    FRAME_HEADER_GAP,
    FRAME_LABEL_BLOCK_PAD,
    FRAME_LABEL_INSET,
    FRAME_SUBLABEL_SIZE,
    GAP_X,
    LINE_HEIGHT,
    MARGIN,
    PERSON_HEAD_DIAMETER,
    Scene,
    SceneBox,
    SceneCircle,
    SceneFrame,
    box_decorations,
    box_text_lines,
    boundary_pad,
    clear_frame_headers,
    compact_frame_label,
    element_boxes,
    element_cells,
    element_shape,
    element_text_width,
    frame_label_rect,
    frames_compact,
    line_points,
    place_line_labels,
    scene_content_bounds,
    scene_margin,
    relation_lines,
    shift_frame,
    uses_new_layout,
    with_icons,
    wrap_text,
)
from docforge.diagrams.model import (
    ELEMENT_ID_PATTERN,
    ELEMENT_TYPE_NAMES,
    Boundary,
    Diagram,
    DiagramError,
    Element,
    LineKind,
    Relation,
    diagram_caption,
    line_kind_yaml,
    relation_yaml,
    dump_yaml,
    layout_mixed_message,
    layout_mode,
    validate_frame_tracks,
    validate_icon_pins,
    validate_track_gaps,
)

DEPLOYMENT_KINDS = frozenset({"container", "database", "queue", "system", "person"})

FRAME_STYLE = "solid"
FRAME_LABEL_POSITION = "top-left"

# The width a row of top-level blocks fills before it starts a new row: the
# portrait text width in the layout's own measure, which is the widest grid
# diagram that still prints cleanly on a portrait page (three columns).
DEPLOYMENT_ROW_WIDTH = 3 * CELL_W + 2 * GAP_X + 2 * MARGIN

# How much narrower than the landscape text width a root row may be planned
# (phase 10f R2): the row is measured at this scale so the whole figure still
# prints at a readable size instead of stacking every root in one column. The
# value is conservative because the C4 cell is wider than the cloud cell.
LANDSCAPE_ROW_SCALE = 0.55


def deployment_available_width(diagram) -> float:
    """The width a row of root blocks may fill, from the diagram's orientation.

    The numbers are the page text widths :mod:`docforge.diagrams.page` uses for
    the fit check, so a landscape diagram packs its roots across the landscape
    page instead of the portrait one. The figure may be printed at
    :data:`LANDSCAPE_ROW_SCALE`, so the row uses the width at that scale: the
    roots share the page while every label keeps its readable size.
    """
    if getattr(diagram, "orientation", "auto") == "landscape":
        from docforge.diagrams.page import DEFAULT_GEOMETRY

        return DEFAULT_GEOMETRY.landscape_text_width / LANDSCAPE_ROW_SCALE
    return DEPLOYMENT_ROW_WIDTH


def deployment_nested_width(diagram) -> float:
    """The width one node's own members fill.

    A landscape root row can only hold several roots when each subtree stays
    narrow, so the members inside a node are packed in the widest measure that
    still lets the two largest root blocks share a root row. Portrait keeps the
    historical measure.
    """
    if getattr(diagram, "orientation", "auto") != "landscape":
        return DEPLOYMENT_ROW_WIDTH
    root_columns = _available_columns(deployment_available_width(diagram))
    node_by_id = {node.id: node for node in diagram.nodes}
    element_ids = {element.id for element in diagram.elements}
    members = _root_members(diagram)
    candidates = [
        columns * CELL_W + (columns - 1) * GAP_X + 2 * MARGIN
        for columns in (5, 4, 3, 2, 1)
    ]
    fallback = candidates[-1]
    for width in candidates:
        blocks = [
            _block_for(diagram, member, node_by_id, element_ids, width)
            for member in members
        ]
        widest = sorted((block.width for block in blocks), reverse=True)[:2]
        if len(widest) < 2 or sum(widest) <= root_columns:
            return width
    return fallback


class DeploymentNode(BaseModel):
    """A deployment node, which may hold elements and other nodes."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., pattern=ELEMENT_ID_PATTERN)
    label: str = Field(..., min_length=1)
    technology: Optional[str] = None
    contains: List[str] = Field(..., min_length=1)
    icon: Optional[str] = Field(None, pattern=ICON_FIELD_PATTERN)
    # The whole grid tracks the node covers, as [first, last] (phase 15 R6).
    columns: Optional[List[int]] = Field(None, min_length=2, max_length=2)
    rows: Optional[List[int]] = Field(None, min_length=2, max_length=2)

    @field_validator("columns", "rows")
    @classmethod
    def _tracks(cls, value: Optional[List[int]]) -> Optional[List[int]]:
        return validate_frame_tracks(value)


class DeploymentDiagram(BaseModel):
    """A deployment diagram: elements, the nodes that hold them, and relations."""

    model_config = ConfigDict(extra="forbid")

    id: Optional[str] = None
    type: Literal["deployment"]
    title: Optional[str] = None
    style: Optional[Literal["classic", "outline", "cloud"]] = None
    layout: Optional[Literal["grid", "auto"]] = None
    direction: Literal["TB", "LR"] = "TB"
    # See Diagram.arrange: ``flow`` orders root and nested blocks by the reading
    # direction instead of packing them left to right.
    arrange: Literal["layers", "flow"] = "layers"
    legend: Optional[Literal["auto", "none"]] = None
    icons: Optional[Dict[str, str]] = None
    icon_theme: Optional[Union[str, List[str]]] = None
    orientation: Literal["auto", "portrait", "landscape"] = "auto"
    relation_labels: Literal["shown", "hidden", "technology"] = "shown"
    key: Literal["bottom", "top-left", "right", "auto"] = "bottom"
    # Phase 16 R3-R5: the smallest text the diagram must print at on a region,
    # how technology pills are shortened, and a key line naming each port.
    min_text: Optional[float] = Field(None, gt=0, le=40)
    pills: Optional[
        Union[Literal["full", "port", "auto"], List[Literal["port", "auto"]]]
    ] = None
    port_key: bool = False
    # Phase 18: bundled lines, two-way pairs as one line, and the block whose
    # labels and arrow directions this one must agree with.
    bundles: Literal["auto", "none"] = "none"
    merge_reverse: bool = False
    compare_with: Optional[str] = None
    # Diagram metadata the Azure Well-Architected guide asks for, printed after
    # the caption: "· v1.2 · updated 2026-12-02 · Platform team".
    version: Optional[str] = Field(None, min_length=1, max_length=20)
    updated: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    author: Optional[str] = Field(None, min_length=1, max_length=60)
    # ``aa`` darkens any text or fill pair under WCAG AA (contrast.py).
    contrast: Optional[Literal["aa"]] = None
    # Alt text that replaces the generated description (SVG <desc>, Word descr).
    alt: Optional[str] = Field(None, min_length=1, max_length=1000)
    # ``open`` draws open arrowheads, as the AWS conventions prefer.
    arrows: Optional[Literal["open", "filled"]] = None

    @field_validator("version", "updated", mode="before")
    @classmethod
    def _metadata_text(cls, value):
        # YAML reads 2026-12-02 as a date and 1.2 as a number.
        if value is None or isinstance(value, str):
            return value
        if hasattr(value, "isoformat"):
            return value.isoformat()
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return str(value)
        return value
    frames: Optional[Literal["compact", "normal"]] = None
    # See Diagram.spacing, Diagram.fit and Diagram.row_gaps (phase 15 R4, R5).
    spacing: Literal["compact", "normal", "wide", "auto"] = "normal"
    fit: Optional[Literal["region", "none"]] = None
    row_gaps: Dict[int, float] = Field(default_factory=dict)
    column_gaps: Dict[int, float] = Field(default_factory=dict)
    lines: Dict[str, LineKind] = Field(default_factory=dict)
    elements: List[Element] = Field(..., min_length=1)
    nodes: List[DeploymentNode] = Field(default_factory=list)
    relations: List[Relation] = Field(default_factory=list)
    # The author wrote ``direction``; the row packer may only try the transposed
    # direction when they did not.
    _direction_explicit: bool = PrivateAttr(default=False)
    _key_notes: Tuple[str, ...] = PrivateAttr(default=())
    # The diagram uses a phase 16 field, so pills may widen their gaps (R6).
    _room: bool = PrivateAttr(default=False)
    # Notes the view expansion raised (phase 17), reported by the checks.
    _infra_notes: Tuple[Tuple[str, str, str], ...] = PrivateAttr(default=())

    @field_validator("icons")
    @classmethod
    def _icon_pins(cls, value):
        return validate_icon_pins(value)

    @field_validator("row_gaps", "column_gaps")
    @classmethod
    def _track_gaps(cls, value):
        return validate_track_gaps(value)

    @field_validator("lines")
    @classmethod
    def _line_keys(cls, value):
        pattern = re.compile(ELEMENT_ID_PATTERN)
        for key in value:
            if not pattern.fullmatch(key):
                raise ValueError(
                    f"line key '{key}' must start with a letter and use lower case "
                    "letters, digits, '-' or '_'"
                )
        return value

    @property
    def allowed_kinds(self) -> frozenset[str]:
        return DEPLOYMENT_KINDS

    def element_by_id(self, element_id: str) -> Optional[Element]:
        return next((element for element in self.elements if element.id == element_id), None)


# Containment


def node_parents(diagram: DeploymentDiagram) -> Dict[str, Optional[str]]:
    """The parent node of every node, or None when it sits at the root."""
    parents: Dict[str, Optional[str]] = {node.id: None for node in diagram.nodes}
    for node in diagram.nodes:
        for member in node.contains:
            if member in parents:
                parents[member] = node.id
    return parents


def element_parents(diagram: DeploymentDiagram) -> Dict[str, Optional[str]]:
    """The node that holds each element, or None when it sits at the root."""
    parents: Dict[str, Optional[str]] = {element.id: None for element in diagram.elements}
    for node in diagram.nodes:
        for member in node.contains:
            if member in parents:
                parents[member] = node.id
    return parents


def node_depths(diagram: DeploymentDiagram) -> Dict[str, int]:
    """How many nodes contain each node; root nodes have depth zero."""
    parents = node_parents(diagram)
    depths: Dict[str, int] = {}
    for node in diagram.nodes:
        depth = 0
        seen = {node.id}
        current = parents.get(node.id)
        while current is not None and current not in seen:
            seen.add(current)
            depth += 1
            current = parents.get(current)
        depths[node.id] = depth
    return depths


def node_element_ids(diagram: DeploymentDiagram) -> Dict[str, Tuple[str, ...]]:
    """Every element a node holds, directly or through a nested node."""
    nodes = {node.id: node for node in diagram.nodes}
    elements = {element.id for element in diagram.elements}
    resolved: Dict[str, Tuple[str, ...]] = {}

    def collect(node_id: str, stack: frozenset) -> Tuple[str, ...]:
        if node_id in resolved:
            return resolved[node_id]
        node = nodes.get(node_id)
        if node is None or node_id in stack:
            return ()
        members: List[str] = []
        for member in node.contains:
            if member in elements:
                members.append(member)
            elif member in nodes:
                members.extend(collect(member, stack | {node_id}))
        resolved[node_id] = tuple(dict.fromkeys(members))
        return resolved[node_id]

    for node in diagram.nodes:
        collect(node.id, frozenset())
    return resolved


def translated_diagram(diagram: DeploymentDiagram) -> Diagram:
    """The grid diagram that shares cells, frames and relations with the nodes."""
    return Diagram(
        type="c4-container",
        title=diagram.title,
        layout="grid",
        direction=diagram.direction,
        icons=diagram.icons,
        icon_theme=diagram.icon_theme,
        relation_labels=diagram.relation_labels,
        frames=diagram.frames,
        spacing=getattr(diagram, "spacing", "normal"),
        fit=getattr(diagram, "fit", None),
        row_gaps=dict(getattr(diagram, "row_gaps", {}) or {}),
        column_gaps=dict(getattr(diagram, "column_gaps", {}) or {}),
        lines=dict(diagram.lines),
        elements=list(diagram.elements),
        boundaries=[
            Boundary(id=node.id, label=node.label, contains=list(node.contains))
            for node in diagram.nodes
        ],
        relations=list(diagram.relations),
    )


# Automatic layout


@dataclass(frozen=True)
class _Block:
    """A placed subtree: element cells relative to the block's top-left cell."""

    cells: Dict[str, Tuple[int, int]]
    width: int
    height: int


def _flow_offsets(
    blocks: List[_Block], links: List[Tuple[int, int]]
) -> List[Tuple[int, int]]:
    """Place blocks by the flow convention: inputs, main block, extras underneath.

    Sources go in the first column in document order, the block with the most
    elements goes beside them, and a block reached through exactly one placed
    block goes on the next row under it. Siblings share that row; a chain (the
    event platform under the cluster, the third-party services under the hub)
    stacks one row per step.
    """
    count = len(blocks)
    if count == 1:
        return [(0, 0)]

    outgoing: Dict[int, set] = defaultdict(set)
    incoming: Dict[int, set] = defaultdict(set)
    for source, target in links:
        if source == target:
            continue
        outgoing[source].add(target)
        incoming[target].add(source)

    sources = [index for index in range(count) if not incoming[index] and outgoing[index]]
    if not sources:
        sources = [index for index in range(count) if not incoming[index]] or [0]
    main = max(range(count), key=lambda index: (len(blocks[index].cells), -index))

    rects: Dict[int, Tuple[int, int, int, int]] = {}

    def free(row: int, column: int, height: int, width: int) -> bool:
        return not any(
            row < other_row + other_height
            and other_row < row + height
            and column < other_column + other_width
            and other_column < column + width
            for other_row, other_column, other_height, other_width in rects.values()
        )

    def put(index: int, row: int, column: int) -> None:
        height = max(1, blocks[index].height)
        width = max(1, blocks[index].width)
        while not free(row, column, height, width):
            row += 1
        rects[index] = (row, column, height, width)

    row = 0
    for index in sources:
        put(index, row, 0)
        row = rects[index][0] + rects[index][2]
    if main not in sources:
        column = max((c + w for _, c, _, w in rects.values()), default=0)
        put(main, 0, column)

    placed = set(rects)
    next_column: Dict[int, int] = {}
    while len(rects) < count:
        progress = False
        for index in range(count):
            if index in rects:
                continue
            anchors = (outgoing[index] | incoming[index]) & placed
            if len(anchors) != 1:
                continue
            anchor = next(iter(anchors))
            anchor_row, anchor_column, anchor_height, _ = rects[anchor]
            height = max(1, blocks[index].height)
            width = max(1, blocks[index].width)
            column = next_column.get(anchor, anchor_column)
            while not free(anchor_row + anchor_height, column, height, width):
                column += 1
            rects[index] = (anchor_row + anchor_height, column, height, width)
            next_column[anchor] = column + width
            placed.add(index)
            progress = True
            break
        if not progress:
            column = max((c + w for _, c, _, w in rects.values()), default=0)
            for index in range(count):
                if index not in rects:
                    put(index, 0, column)
                    placed.add(index)
                    break
    return [(rects[index][0], rects[index][1]) for index in range(count)]


def _arrange(
    diagram: DeploymentDiagram,
    blocks: List[_Block],
    links: List[Tuple[int, int]],
    available_width: float = DEPLOYMENT_ROW_WIDTH,
    prefer_widest: bool = False,
    flow: bool = False,
) -> List[Tuple[int, int]]:
    """Pack member blocks into rows that fill the available width.

    The blocks are ordered so that related members sit next to each other, then
    placed left to right until the next block would cross the available width,
    which is the portrait text width in the layout's own measure by default. The
    score is the same one the C4 candidates use, applied to the block graph.
    With ``prefer_widest`` the widest blocks take the first row, so two large
    root frames share it instead of each being paired with a small one.
    ``flow`` ignores the width and follows the reading direction instead.
    """
    from docforge.diagrams.autolayout import auto_positions, placement_score

    if flow:
        return _flow_offsets(blocks, links)
    if len(blocks) == 1:
        return [(0, 0)]

    elements = [
        Element(id=f"b{index}", kind="container", label=f"Block {index}")
        for index in range(len(blocks))
    ]
    relations: List[Relation] = []
    for position, (source, target) in enumerate(links):
        if source != target:
            relations.append(
                Relation(from_=f"b{source}", to=f"b{target}", label=f"link {position}")
            )
    synthetic = Diagram(
        type="c4-container",
        layout="auto",
        direction=diagram.direction,
        elements=elements,
        relations=relations,
    )
    layered = auto_positions(synthetic)
    orders = [
        sorted(range(len(blocks)), key=lambda index: layered[f"b{index}"]),
        list(range(len(blocks))),
        _adjacent_order(len(blocks), links),
    ]
    if prefer_widest:
        widest = _widest_order(blocks)
        columns = _available_columns(available_width)
        offsets = _fill_rows(blocks, widest, columns)
        return _place_wrapped_rows_by_proximity(blocks, links, offsets, columns)

    best: Optional[List[Tuple[int, int]]] = None
    best_cost: Optional[int] = None
    best_rows: Optional[int] = None
    for order in orders:
        offsets = _fill_rows(blocks, order, _available_columns(available_width))
        positions = {
            f"b{index}": offsets[index] for index in range(len(blocks))
        }
        cost = placement_score(synthetic, positions)
        rows = len({offset[0] for offset in offsets})
        if best_cost is None or cost < best_cost or (cost == best_cost and rows < best_rows):
            best_cost = cost
            best = offsets
            best_rows = rows
    return best or [(0, 0)] * len(blocks)


def _widest_order(blocks: List[_Block]) -> List[int]:
    """Widest block first, then document order, so large roots share a row."""
    return sorted(range(len(blocks)), key=lambda index: (-blocks[index].width, index))


def _place_wrapped_rows_by_proximity(
    blocks: List[_Block],
    links: List[Tuple[int, int]],
    offsets: List[Tuple[int, int]],
    columns: int,
) -> List[Tuple[int, int]]:
    """Place every wrapped root row under the block it links to most.

    The first row is the widest blocks, packed left to right. A later row keeps
    its vertical band but each block slides to the horizontal centre of the
    earlier-row block with the strongest link to it, because that is where its
    relations are shortest and its lines stop crossing foreign frames. Blocks
    with no link keep the packed order.
    """
    weights: Dict[Tuple[int, int], int] = {}
    for source, target in links:
        if source == target:
            continue
        weights[(source, target)] = weights.get((source, target), 0) + 1
        weights[(target, source)] = weights.get((target, source), 0) + 1

    rows: Dict[int, List[int]] = {}
    for index, (row, _) in enumerate(offsets):
        rows.setdefault(row, []).append(index)
    ordered_rows = sorted(rows)
    if not ordered_rows:
        return offsets

    def strongest_target(index: int, earlier: set) -> Optional[int]:
        best: Optional[int] = None
        best_weight = 0
        for other in sorted(earlier):
            weight = weights.get((index, other), 0)
            if weight > best_weight:
                best = other
                best_weight = weight
        return best

    placed = set(rows[ordered_rows[0]])
    result = list(offsets)
    for row in ordered_rows[1:]:
        members = rows[row]
        ranked = sorted(
            members,
            key=lambda index: (
                _target_centre(index, strongest_target(index, placed), offsets, blocks),
                index,
            ),
        )
        cursor = 0
        occupied: List[Tuple[int, int]] = []
        row_offsets: Dict[int, Tuple[int, int]] = {}
        for index in ranked:
            width = max(1, blocks[index].width)
            target = strongest_target(index, placed)
            if target is None:
                start = cursor
            else:
                centre = offsets[target][1] + max(1, blocks[target].width) / 2
                start = int(round(centre - width / 2))
            start = _nearest_free_column(start, width, columns, occupied)
            row_offsets[index] = (row, start)
            occupied.append((start, start + width))
            cursor = max(cursor, start + width)
        for index, offset in row_offsets.items():
            result[index] = offset
        placed.update(members)
    return result


def _slot_is_free(
    start: int, width: int, columns: int, occupied: List[Tuple[int, int]]
) -> bool:
    """True when a block can sit at ``start`` without sharing an occupied column."""
    return 0 <= start <= columns - width and not any(
        start < right and left < start + width for left, right in occupied
    )


def _nearest_free_column(
    start: int, width: int, columns: int, occupied: List[Tuple[int, int]]
) -> int:
    """The free slot nearest ``start`` that still fits the available columns."""
    start = max(0, min(start, columns - width))

    def free(candidate: int) -> bool:
        return _slot_is_free(candidate, width, columns, occupied)

    if free(start):
        return start
    for distance in range(1, columns + 1):
        for candidate in (start - distance, start + distance):
            if free(candidate):
                return candidate
    return start


def _target_centre(
    index: int,
    target: Optional[int],
    offsets: List[Tuple[int, int]],
    blocks: List[_Block],
) -> float:
    """The horizontal centre a wrapped block wants, for a stable row order."""
    if target is None:
        return float(offsets[index][1])
    return offsets[target][1] + max(1, blocks[target].width) / 2


def _available_columns(width: float) -> int:
    """How many one-cell blocks fit in a row of that width, gaps included."""
    return max(1, int((width - 2 * MARGIN + GAP_X) // (CELL_W + GAP_X)))


def _fill_rows(
    blocks: List[_Block], order: List[int], available: int
) -> List[Tuple[int, int]]:
    """Give every block a top-left cell, starting a new row when the width ends."""
    offsets: List[Tuple[int, int]] = [(0, 0)] * len(blocks)
    row = column = row_height = 0
    for index in order:
        width = max(1, blocks[index].width)
        if column and column + width > available:
            row += row_height
            column = 0
            row_height = 0
        offsets[index] = (row, column)
        column += width
        row_height = max(row_height, max(1, blocks[index].height))
    return offsets


def _adjacent_order(count: int, links: List[Tuple[int, int]]) -> List[int]:
    """Start with the most connected block and keep adding its closest partner."""
    degree: Dict[int, int] = {index: 0 for index in range(count)}
    neighbours: Dict[int, List[int]] = {index: [] for index in range(count)}
    for source, target in links:
        if source == target:
            continue
        degree[source] += 1
        degree[target] += 1
        neighbours[source].append(target)
        neighbours[target].append(source)
    if not any(degree.values()):
        return list(range(count))
    first = max(range(count), key=lambda index: (degree[index], -index))
    order = [first]
    placed = {first}
    while len(order) < count:
        current = order[-1]
        candidates = [index for index in neighbours[current] if index not in placed]
        if candidates:
            nxt = max(candidates, key=lambda index: (degree[index], -index))
        else:
            remaining = [index for index in range(count) if index not in placed]
            nxt = max(remaining, key=lambda index: (degree[index], -index))
        order.append(nxt)
        placed.add(nxt)
    return order


def _root_members(diagram: DeploymentDiagram) -> List[str]:
    parents = {**element_parents(diagram), **node_parents(diagram)}
    members = [element.id for element in diagram.elements if parents.get(element.id) is None]
    members.extend(node.id for node in diagram.nodes if parents.get(node.id) is None)
    return members


def _block_for(
    diagram: DeploymentDiagram,
    member_id: str,
    node_by_id: Dict[str, DeploymentNode],
    element_ids: set,
    available_width: float = DEPLOYMENT_ROW_WIDTH,
    stack: Tuple[str, ...] = (),
    flow: bool = False,
) -> _Block:
    """One member block, recursing from the innermost node out."""
    if member_id in element_ids:
        return _Block({member_id: (0, 0)}, 1, 1)
    node = node_by_id.get(member_id)
    if node is None:
        raise DiagramError(f"unknown element or node '{member_id}'")
    if member_id in stack:
        raise DiagramError(f"node '{member_id}' contains itself through a cycle")

    members = list(node.contains)
    blocks = [
        _block_for(
            diagram,
            member,
            node_by_id,
            element_ids,
            available_width,
            stack + (member_id,),
            flow,
        )
        for member in members
    ]
    member_of_element: Dict[str, int] = {}
    for index, block in enumerate(blocks):
        for element_id in block.cells:
            member_of_element[element_id] = index
    links = [
        (member_of_element[relation.from_], member_of_element[relation.to])
        for relation in diagram.relations
        if relation.from_ in member_of_element
        and relation.to in member_of_element
        and member_of_element[relation.from_] != member_of_element[relation.to]
    ]
    offsets = _arrange(diagram, blocks, links, available_width, flow=flow)

    cells: Dict[str, Tuple[int, int]] = {}
    width = height = 0
    for index, block in enumerate(blocks):
        offset_y, offset_x = offsets[index]
        for element_id, (row, column) in block.cells.items():
            cells[element_id] = (offset_y + row, offset_x + column)
        width = max(width, offset_x + block.width)
        height = max(height, offset_y + block.height)
    return _Block(cells, width, height)


def _place_region_rows_by_element_links(
    diagram: DeploymentDiagram,
    blocks: List[_Block],
    offsets: List[Tuple[int, int]],
    columns: int,
) -> List[Tuple[int, int]]:
    """Align wrapped root rows with linked element columns and same-row partners."""
    rows: Dict[int, List[int]] = {}
    for index, (row, _) in enumerate(offsets):
        rows.setdefault(row, []).append(index)
    ordered_rows = sorted(rows)
    if len(ordered_rows) <= 1:
        return offsets

    elem_to_block = {
        eid: idx for idx, block in enumerate(blocks) for eid in block.cells
    }
    result = list(offsets)
    placed_blocks = set(rows[ordered_rows[0]])

    def elem_col(block_idx: int, element_id: str) -> int:
        return result[block_idx][1] + blocks[block_idx].cells[element_id][1]

    def target_cols(block_idx: int, pool: set) -> List[int]:
        cols: List[int] = []
        for rel in diagram.relations:
            sb = elem_to_block.get(rel.from_)
            tb = elem_to_block.get(rel.to)
            if sb == block_idx and tb in pool:
                cols.append(elem_col(tb, rel.to) - blocks[block_idx].cells[rel.from_][1])
            elif tb == block_idx and sb in pool:
                cols.append(elem_col(sb, rel.from_) - blocks[block_idx].cells[rel.to][1])
        return cols

    for row in ordered_rows[1:]:
        members = list(rows[row])
        linked = [m for m in members if target_cols(m, placed_blocks)]
        unlinked = [m for m in members if m not in linked]
        linked.sort(
            key=lambda m: (
                sum(target_cols(m, placed_blocks)) / len(target_cols(m, placed_blocks)),
                m,
            )
        )
        occupied: List[Tuple[int, int]] = []
        spill: Dict[int, List[Tuple[int, int]]] = {}
        cursor = 0
        row_placed: set = set()

        def place(member: int, want: int) -> Tuple[int, int]:
            """Place a member in this row, or in a new row when no column is free."""
            width = max(1, blocks[member].width)
            start = _nearest_free_column(want, width, columns, occupied)
            if _slot_is_free(start, width, columns, occupied):
                occupied.append((start, start + width))
                return row, start
            # The row is full: wrap the block below every block placed so far.
            new_row = max(
                [r + max(1, block.height) for block, (r, _) in zip(blocks, result)]
                + [row + 1]
            )
            slots = spill.setdefault(new_row, [])
            start = _nearest_free_column(0, width, columns, slots)
            if not _slot_is_free(start, width, columns, slots):
                start = max(0, min(start, columns - width))
            slots.append((start, start + width))
            return new_row, start

        for member in linked:
            width = max(1, blocks[member].width)
            tcols = target_cols(member, placed_blocks)
            want = int(round(sum(tcols) / len(tcols)))
            monotonic = max(cursor, min(want, columns - width))
            placed_row, start = place(member, monotonic)
            result[member] = (placed_row, start)
            cursor = max(cursor, start + width)
            row_placed.add(member)

        remaining = list(unlinked)
        while remaining:
            pool = placed_blocks | row_placed
            with_partner = [m for m in remaining if target_cols(m, pool)]
            batch = with_partner if with_partner else [remaining[0]]
            batch.sort(
                key=lambda m: (
                    sum(target_cols(m, pool)) / len(target_cols(m, pool))
                    if target_cols(m, pool)
                    else float(cursor),
                    m,
                )
            )
            member = batch[0]
            remaining.remove(member)
            width = max(1, blocks[member].width)
            tcols = target_cols(member, pool)
            if tcols:
                partner_col = int(round(sum(tcols) / len(tcols)))
                want = max(cursor, min(partner_col + 1, columns - width))
            else:
                want = cursor
            placed_row, start = place(member, want)
            result[member] = (placed_row, start)
            cursor = max(cursor, start + width)
            row_placed.add(member)

        placed_blocks |= row_placed
    return result


def _region_deployment_positions(
    diagram: DeploymentDiagram,
    region: Tuple[float, float],
    node_by_id: Dict[str, DeploymentNode],
    element_ids: set,
    members: List[str],
) -> Dict[str, Tuple[int, int]]:
    """Choose root and nested column widths that best match a slide region's aspect ratio."""
    region_w = max(120.0, float(region[0]))
    region_h = max(80.0, float(region[1]))
    is_cloud_style = getattr(diagram, "style", None) == "cloud"
    cell_w, gap_x, cell_h, gap_y = (
        (124.0, 40.0, 84.0, 60.0) if is_cloud_style else (CELL_W, GAP_X, 100.0, 84.0)
    )
    max_cols = min(max(len(diagram.elements), 4), 10)
    best_positions: Optional[Dict[str, Tuple[int, int]]] = None
    best_key: Optional[Tuple[float, float, int]] = None

    for root_cols in range(1, max_cols + 1):
        root_w = root_cols * CELL_W + (root_cols - 1) * GAP_X + 2 * MARGIN
        for nested_cols in range(1, min(root_cols, 5) + 1):
            nested_w = nested_cols * CELL_W + (nested_cols - 1) * GAP_X + 2 * MARGIN
            blocks = [
                _block_for(diagram, member, node_by_id, element_ids, nested_w)
                for member in members
            ]
            member_of_element: Dict[str, int] = {}
            for index, block in enumerate(blocks):
                for element_id in block.cells:
                    member_of_element[element_id] = index
            links = [
                (member_of_element[relation.from_], member_of_element[relation.to])
                for relation in diagram.relations
                if relation.from_ in member_of_element
                and relation.to in member_of_element
                and member_of_element[relation.from_] != member_of_element[relation.to]
            ]
            prefer_widest = region_w >= region_h * 1.15 and root_cols >= 4
            if prefer_widest and len(blocks) > 1:
                raw_offsets = _fill_rows(
                    blocks, _widest_order(blocks), _available_columns(root_w)
                )
                offsets = _place_region_rows_by_element_links(
                    diagram, blocks, raw_offsets, _available_columns(root_w)
                )
            else:
                offsets = _arrange(
                    diagram, blocks, links, root_w, prefer_widest=False
                )
            positions: Dict[str, Tuple[int, int]] = {}
            for index, block in enumerate(blocks):
                offset_y, offset_x = offsets[index]
                for element_id, (row, column) in block.cells.items():
                    positions[element_id] = (offset_y + row, offset_x + column)
            if not positions:
                continue
            rows = [r for r, _ in positions.values()]
            cols = [c for _, c in positions.values()]
            rows_used = max(rows) - min(rows) + 1
            cols_used = max(cols) - min(cols) + 1
            est_w = cols_used * cell_w + max(0, cols_used - 1) * gap_x + 2 * MARGIN + 32.0
            est_h = rows_used * cell_h + max(0, rows_used - 1) * gap_y + 2 * MARGIN + 44.0
            fit = min(region_w / est_w, region_h / est_h)
            aspect_err = abs(math.log((est_w / est_h) / (region_w / region_h)))
            key = (round(fit, 3), -round(aspect_err, 3), min(nested_cols, 3))
            if best_key is None or key > best_key:
                best_key = key
                best_positions = positions

    return best_positions or {}


def deployment_positions(
    diagram: DeploymentDiagram,
    available_width: Optional[float] = None,
    *,
    region: Optional[Tuple[float, float]] = None,
) -> Dict[str, Tuple[int, int]]:
    """Compute ``at`` for every element, keeping each node's members together.

    ``available_width`` is the width the root blocks may fill; by default it
    follows the diagram's page orientation. When ``region`` (width_pt, height_pt)
    is given (such as on a presentation slide), ``orientation`` is ignored and
    root/member blocks wrap to match the region's aspect ratio.
    """
    node_by_id = {node.id: node for node in diagram.nodes}
    element_ids = {element.id for element in diagram.elements}
    members = _root_members(diagram)
    flow = getattr(diagram, "arrange", "layers") == "flow"
    if region is not None and available_width is None and not flow:
        return _region_deployment_positions(
            diagram, region, node_by_id, element_ids, members
        )
    width = (
        deployment_available_width(diagram)
        if available_width is None
        else available_width
    )
    blocks = [
        _block_for(
            diagram,
            member,
            node_by_id,
            element_ids,
            deployment_nested_width(diagram),
            flow=flow,
        )
        for member in members
    ]
    member_of_element: Dict[str, int] = {}
    for index, block in enumerate(blocks):
        for element_id in block.cells:
            member_of_element[element_id] = index
    links = [
        (member_of_element[relation.from_], member_of_element[relation.to])
        for relation in diagram.relations
        if relation.from_ in member_of_element
        and relation.to in member_of_element
        and member_of_element[relation.from_] != member_of_element[relation.to]
    ]
    offsets = _arrange(
        diagram,
        blocks,
        links,
        width,
        prefer_widest=getattr(diagram, "orientation", "auto") == "landscape",
        flow=flow,
    )
    positions: Dict[str, Tuple[int, int]] = {}
    for index, block in enumerate(blocks):
        offset_y, offset_x = offsets[index]
        for element_id, (row, column) in block.cells.items():
            positions[element_id] = (offset_y + row, offset_x + column)
    if flow and diagram.direction == "TB":
        positions = {
            element_id: (column, row)
            for element_id, (row, column) in positions.items()
        }
    return positions


def place_deployment(
    diagram: DeploymentDiagram,
    available_width: Optional[float] = None,
    *,
    region: Optional[Tuple[float, float]] = None,
) -> DeploymentDiagram:
    """Return a deployment diagram with its elements placed.

    The width defaults to :func:`deployment_available_width`, so every call
    site honours ``orientation: landscape`` without threading a number by hand.
    On slides ``region`` overrides page orientation.
    """
    mode = layout_mode(diagram)
    if mode is None:
        raise DiagramError(layout_mixed_message(diagram))
    if mode == "grid":
        return diagram
    positions = deployment_positions(diagram, available_width, region=region)
    elements = [
        element.model_copy(update={"at": list(positions[element.id])})
        for element in diagram.elements
    ]
    return diagram.model_copy(update={"elements": elements, "layout": "grid"})


# Frames


def _node_header_height(
    node: DeploymentNode, compact: bool = False, width: Optional[float] = None
) -> float:
    """The height a node's top-left label and sublabel reserve above the pad.

    A compact header is the one line "Label · technology"; it wraps to the
    frame's inner width like the drawn label does, so the reserve follows the
    number of lines actually drawn (phase 14 review 3).
    """
    if compact:
        # Phase 14 R4: the header sits in the frame's own top padding, so only
        # its text plus a 4 pt gap is needed.
        label, _ = compact_frame_label(node.label, node.technology)
        lines = 1
        if width is not None:
            inner = max(width - 2 * FRAME_LABEL_INSET, CELL_W / 2)
            lines = max(1, len(wrap_text(label, inner, FRAME_LABEL_SIZE)))
        return (
            FRAME_LABEL_SIZE * LINE_HEIGHT * lines
            + FRAME_HEADER_GAP
            + FRAME_LABEL_BLOCK_PAD
            # The label background starts one point above label_y and ends one
            # point below the text, so the band must include that point or the
            # background touches the first row (phase 14 review 3).
            + 1.0
        )
    return (FRAME_LABEL_SIZE + FRAME_SUBLABEL_SIZE) * LINE_HEIGHT


# The label rectangle adds 1 pt above and below the text, and the frame label
# starts 6 pt below the frame top. This small reserve keeps the gutter clear of
# those insets, so a two-line relation label never touches a header. Longer
# labels still need the diagram_label_overlap check.
HEADER_LABEL_CLEARANCE = 4.0


def _frame_headers(
    diagram: DeploymentDiagram,
    widths: Optional[Dict[str, float]] = None,
) -> Dict[str, float]:
    """The header height each deployment node reserves in a row gap."""
    compact = frames_compact(diagram)
    pad = boundary_pad(diagram)
    widths = widths or {}
    return {
        node.id: (
            max(
                0.0,
                _node_header_height(
                    node, compact=True, width=widths.get(node.id)
                )
                - pad,
            )
            if compact
            else _node_header_height(node) + HEADER_LABEL_CLEARANCE
        )
        for node in diagram.nodes
    }


def _node_widths(
    diagram: DeploymentDiagram,
    cells: Dict[str, Tuple[float, float, float, float]],
    pad: float,
) -> Dict[str, float]:
    """The drawn width of every frame, from the member boxes and the pad."""
    nodes = {node.id: node for node in diagram.nodes}
    element_ids = {element.id for element in diagram.elements}
    widths: Dict[str, float] = {}

    def extent(node_id: str, stack: frozenset) -> Optional[Tuple[float, float]]:
        node = nodes.get(node_id)
        if node is None or node_id in stack:
            return None
        edges: List[Tuple[float, float]] = []
        for member in node.contains:
            if member in element_ids and member in cells:
                cell = cells[member]
                edges.append((cell[0], cell[0] + cell[2]))
            elif member in nodes:
                child = extent(member, stack | {node_id})
                if child is not None:
                    edges.append(child)
        if not edges:
            return None
        bounds = (
            min(edge[0] for edge in edges) - pad,
            max(edge[1] for edge in edges) + pad,
        )
        widths[node_id] = bounds[1] - bounds[0]
        return bounds

    for node in diagram.nodes:
        extent(node.id, frozenset())
    return widths


def _node_rects(
    diagram: DeploymentDiagram,
    cells: Dict[str, Tuple[float, float, float, float]],
    pad: float = BOUNDARY_PAD,
    margin: float = MARGIN,
) -> Dict[str, Tuple[float, float, float, float]]:
    """Nested frame rects: each level adds BOUNDARY_PAD around its contents.

    A node that declares ``columns:``/``rows:`` covers those whole grid tracks
    instead of only its members (phase 15 R6).
    """
    from docforge.diagrams.layout import (
        frame_covers_tracks,
        frame_track_rect,
        track_block_edges,
    )

    nodes = {node.id: node for node in diagram.nodes}
    element_ids = {element.id for element in diagram.elements}
    rects: Dict[str, Tuple[float, float, float, float]] = {}
    row_edges, column_edges = (
        track_block_edges(diagram, margin=margin, pad=pad)
        if frame_covers_tracks(diagram)
        else ({}, {})
    )

    def rect(node_id: str, stack: frozenset) -> Optional[Tuple[float, float, float, float]]:
        if node_id in rects:
            return rects[node_id]
        node = nodes[node_id]
        if node_id in stack:
            return None
        boxes: List[Tuple[float, float, float, float]] = []
        for member in node.contains:
            if member in element_ids:
                boxes.append(cells[member])
            elif member in nodes:
                child = rect(member, stack | {node_id})
                if child is not None:
                    boxes.append(child)
        if not boxes:
            return None
        member_left = min(box[0] for box in boxes)
        member_right = max(box[0] + box[2] for box in boxes)
        member_top = min(box[1] for box in boxes)
        member_bottom = max(box[1] + box[3] for box in boxes)
        declared = frame_track_rect(node, row_edges, column_edges)
        if declared is not None and getattr(node, "columns", None):
            member_left = min(declared[0], member_left)
            member_right = max(declared[2], member_right)
        if declared is not None and getattr(node, "rows", None):
            member_top = min(declared[1], member_top)
            member_bottom = max(declared[3], member_bottom)
        left = member_left - pad
        right = member_right + pad
        if frames_compact(diagram):
            # The compact header doubles as the top pad, but it does not grow
            # with ``spacing:``; a wide diagram keeps the full pad on top too.
            top = member_top - max(
                pad, _node_header_height(node, compact=True, width=right - left)
            )
        else:
            top = member_top - pad - _node_header_height(node)
        bottom = member_bottom + pad
        rects[node_id] = (left, top, right - left, bottom - top)
        return rects[node_id]

    for node in diagram.nodes:
        rect(node.id, frozenset())
    return rects


def _sublabel(node: DeploymentNode) -> str:
    if node.technology:
        return f"[Deployment Node: {node.technology}]"
    return "[Deployment Node]"


def build_deployment_scene(
    diagram: DeploymentDiagram,
    caption: bool = True,
    *,
    region: Optional[Tuple[float, float]] = None,
) -> Scene:
    """Draw the placed deployment diagram as one scene."""
    diagram = place_deployment(diagram, region=region)
    translated = translated_diagram(diagram)
    headers = _frame_headers(diagram)
    margin = scene_margin(diagram, caption)
    pad = boundary_pad(diagram)
    compact_header = frames_compact(diagram)
    if compact_header:
        # A compact header wraps to the drawn frame width, which is the extent
        # of the member boxes plus the pad. Measure it once at that width and
        # re-lay the rows, so the reserve and the drawn header agree (phase 14
        # review 3).
        probe = element_cells(
            translated,
            headers,
            reserve_relation_labels=True,
            margin=margin,
            pad=pad,
        )
        headers = _frame_headers(diagram, _node_widths(diagram, probe, pad))
    cells = element_cells(
        translated,
        headers,
        reserve_relation_labels=True,
        margin=margin,
        pad=pad,
    )
    rects = _node_rects(diagram, cells, pad=pad, margin=margin)
    depths = node_depths(diagram)

    frames = []
    for node in sorted(
        (node for node in diagram.nodes if node.id in rects),
        key=lambda node: (depths[node.id], diagram.nodes.index(node)),
    ):
        label, sublabel = (
            compact_frame_label(node.label, node.technology)
            if compact_header
            else (node.label, _sublabel(node))
        )
        frames.append(
            SceneFrame(
                id=node.id,
                label=label,
                x=rects[node.id][0],
                y=rects[node.id][1],
                w=rects[node.id][2],
                h=rects[node.id][3],
                style=FRAME_STYLE,
                label_position=FRAME_LABEL_POSITION,
                sublabel=sublabel,
            )
        )
    from docforge.diagrams.layout import align_root_frame_tops

    frames = align_root_frame_tops(frames, diagram)

    boxes: List[SceneBox] = []
    circles: List[SceneCircle] = []
    boxes_by_id = element_boxes(
        translated,
        headers,
        reserve_relation_labels=True,
        margin=margin,
        pad=pad,
    )
    for element in diagram.elements:
        x, y, width, height = boxes_by_id[element.id]
        style = DIAGRAM_STYLES["external"] if element.external else DIAGRAM_STYLES[element.kind]
        box = SceneBox(
            id=element.id,
            kind=element.kind,
            x=x,
            y=y,
            w=width,
            h=height,
            fill=style["fill"],
            stroke=style["fill"],
            text=box_text_lines(element, element_text_width(element, width)),
            external=element.external,
            shape=element_shape(element),
            compact=getattr(element, "size", "normal") == "small",
            spanned=list(getattr(element, "span", [1, 1])) != [1, 1],
        )
        box = replace(box, decorations=box_decorations(element.kind, box.shape, box))
        boxes.append(box)
        if element.kind == "person":
            cell = cells[element.id]
            circles.append(
                SceneCircle(
                    cx=cell[0] + cell[2] / 2,
                    cy=cell[1] + PERSON_HEAD_DIAMETER / 2,
                    r=PERSON_HEAD_DIAMETER / 2,
                    fill=style["fill"],
                    stroke=style["fill"],
                )
            )

    from docforge.diagrams.layout import (
        label_obstacle_boxes,
        long_diagonal_pairs,
        with_frame_icons,
        route_box_lines,
        separate_parallel_lines,
    )
    from docforge.diagrams.routing import route_frame_lines

    frames_with_icons = with_frame_icons(frames, diagram)
    lines = relation_lines(translated, headers, boxes=boxes_by_id)
    if uses_new_layout(diagram):
        # A straight relation into a frame clears its header label instead of
        # detouring around it (phase 14 R1).
        frames_with_icons = clear_frame_headers(lines, frames_with_icons, boxes)
        frames = frames_with_icons
    force_orthogonal = (
        long_diagonal_pairs(lines, diagram) if uses_new_layout(diagram) else set()
    )
    lines = route_frame_lines(
        lines,
        boxes,
        frames_with_icons,
        strict_frames=uses_new_layout(diagram),
        force_orthogonal=force_orthogonal,
    )
    lines = route_box_lines(
        lines, boxes, frames_with_icons, strict_frames=uses_new_layout(diagram)
    )
    if not uses_new_layout(diagram):
        lines = separate_parallel_lines(lines)
    lines = place_line_labels(
        lines, frames_with_icons, label_obstacle_boxes(boxes)
    )

    # Nested frames extend beyond the element cells, so shift everything to the
    # right and down until the outermost frame sits on the margin.
    min_left = min(
        [frame.x for frame in frames] + [box.x for box in boxes] + [margin]
    )
    min_top = min(
        [frame.y for frame in frames] + [box.y for box in boxes] + [margin]
    )
    for frame in frames:
        label = frame_label_rect(frame)
        if label is not None:
            min_left = min(min_left, label[0])
            min_top = min(min_top, label[1])
    if uses_new_layout(diagram):
        # A phase 13/14 route never leaves the canvas: a track just outside a
        # frame's margin still belongs to the figure (phase 14 review 3). A
        # default diagram keeps its historical canvas exactly.
        for line in lines:
            for point in line_points(line):
                min_left = min(min_left, point[0])
                min_top = min(min_top, point[1])
    shift_x = margin - min_left if min_left < margin else 0.0
    shift_y = margin - min_top if min_top < margin else 0.0
    if shift_x or shift_y:
        frames = [
            shift_frame(frame, shift_x, shift_y) for frame in frames
        ]
        boxes = [
            replace(box, x=box.x + shift_x, y=box.y + shift_y) for box in boxes
        ]
        circles = [
            replace(circle, cx=circle.cx + shift_x, cy=circle.cy + shift_y)
            for circle in circles
        ]
        lines = [
            replace(
                line,
                x1=line.x1 + shift_x,
                y1=line.y1 + shift_y,
                x2=line.x2 + shift_x,
                y2=line.y2 + shift_y,
                points=tuple(
                    (x + shift_x, y + shift_y) for x, y in line.points
                ),
                label_x=None if line.label_x is None else line.label_x + shift_x,
                label_y=None if line.label_y is None else line.label_y + shift_y,
            )
            for line in lines
        ]

    left, top, right, bottom = scene_content_bounds(frames, boxes, circles, lines)
    width = right + margin
    height = bottom + margin
    caption_text = diagram_caption(diagram) if caption else None
    if caption_text:
        height += CAPTION_HEIGHT

    scene = Scene(
        width=width,
        height=height,
        frames=frames,
        lines=lines,
        boxes=boxes,
        circles=circles,
        caption=caption_text,
    )
    from docforge.diagrams.layout import with_pills
    from docforge.diagrams.legend import with_legend

    scene = with_pills(scene, diagram)
    return with_legend(with_icons(scene, diagram), diagram)


# Validation


@dataclass(frozen=True)
class DeploymentProblem:
    """One rule that a deployment diagram breaks."""

    rule: str
    message: str
    severity: str = "error"
    ids: Tuple[str, ...] = ()


def _intersects(
    first: Tuple[float, float, float, float], second: Tuple[float, float, float, float]
) -> bool:
    return (
        first[0] < second[0] + second[2]
        and second[0] < first[0] + first[2]
        and first[1] < second[1] + second[3]
        and second[1] < first[1] + first[3]
    )


def structural_problems(diagram: DeploymentDiagram) -> List[DeploymentProblem]:
    problems: List[DeploymentProblem] = []
    element_ids = {element.id for element in diagram.elements}
    node_ids = {node.id for node in diagram.nodes}
    known = element_ids | node_ids

    for element in diagram.elements:
        if element.kind not in DEPLOYMENT_KINDS:
            allowed = ", ".join(sorted(DEPLOYMENT_KINDS))
            problems.append(
                DeploymentProblem(
                    "diagram_kind",
                    f"element '{element.id}' has kind '{element.kind}', "
                    f"which is not allowed for deployment; allowed kinds: {allowed}",
                )
            )

    seen: set = set()
    for identifier in [element.id for element in diagram.elements] + [
        node.id for node in diagram.nodes
    ]:
        if identifier in seen:
            problems.append(
                DeploymentProblem(
                    "diagram_duplicate_id",
                    f"duplicate id '{identifier}' (elements and nodes share one namespace)",
                )
            )
        seen.add(identifier)

    parent_of: Dict[str, str] = {}
    for node in diagram.nodes:
        for member in node.contains:
            if member not in known:
                problems.append(
                    DeploymentProblem(
                        "diagram_unknown_reference",
                        f"node '{node.id}' contains unknown element or node '{member}'",
                    )
                )
                continue
            if member == node.id:
                problems.append(
                    DeploymentProblem(
                        "diagram_node_cycle",
                        f"node '{node.id}' contains itself",
                    )
                )
                continue
            if member in parent_of and parent_of[member] != node.id:
                problems.append(
                    DeploymentProblem(
                        "diagram_node_parent",
                        f"'{member}' is inside both node '{parent_of[member]}' and node '{node.id}'",
                    )
                )
            parent_of[member] = node.id

    from docforge.diagrams.validate import bidirectional_problems

    problems.extend(
        DeploymentProblem(problem.rule, problem.message, problem.severity, problem.ids)
        for problem in bidirectional_problems(diagram)
    )

    nodes = {node.id: node for node in diagram.nodes}
    state: Dict[str, int] = {}

    def visit(node_id: str) -> None:
        state[node_id] = 1
        for member in nodes[node_id].contains:
            if member not in nodes:
                continue
            if state.get(member) == 1:
                problems.append(
                    DeploymentProblem(
                        "diagram_node_cycle",
                        f"node '{node_id}' contains '{member}' through a cycle",
                    )
                )
            elif state.get(member, 0) == 0:
                visit(member)
        state[node_id] = 2

    for node in diagram.nodes:
        if state.get(node.id, 0) == 0:
            visit(node.id)
    return problems


def _geometry_problems(
    diagram: DeploymentDiagram,
    *,
    region: Optional[Tuple[float, float]] = None,
) -> List[DeploymentProblem]:
    problems: List[DeploymentProblem] = []
    translated = translated_diagram(diagram)
    margin = scene_margin(diagram, False)
    pad = boundary_pad(diagram)
    cells = element_cells(
        translated,
        _frame_headers(diagram),
        reserve_relation_labels=True,
        margin=margin,
        pad=pad,
    )
    rects = _node_rects(diagram, cells, pad=pad, margin=margin)
    resolved = node_element_ids(diagram)

    for node in diagram.nodes:
        rect = rects.get(node.id)
        if rect is None:
            continue
        contained = set(resolved.get(node.id, ()))
        for element in diagram.elements:
            if element.id in contained or element.id not in cells:
                continue
            if _intersects(rect, cells[element.id]):
                problems.append(
                    DeploymentProblem(
                        "diagram_boundary_overlap",
                        f"node '{node.id}' covers element '{element.id}', "
                        "which it does not contain (measured in the classic style)",
                    )
                )

    # Sibling frame intersections are reported by ``frame_overlap_problems`` on
    # the drawn scene, which names the style it measured.

    scene = build_deployment_scene(diagram, caption=False, region=region)
    from docforge.diagrams.validate import (
        frame_label_box_problems,
        frame_overlap_problems,
        line_crossing_problems,
        pill_problems,
        scene_label_problems,
        scene_line_crossing_problems,
        scene_line_frame_gap_problems,
        overflow_problems,
    )

    frame_problems = frame_overlap_problems(
        scene,
        "classic",
        minimum_pad=boundary_pad(diagram),
        sibling_gap=frames_compact(diagram),
    )
    if frames_compact(diagram):
        frame_problems += scene_line_frame_gap_problems(scene, "classic")
    if uses_new_layout(diagram):
        # R9: an observation on the new layout only, so a default diagram keeps
        # its historical check output.
        frame_problems += line_crossing_problems(scene)
    problems.extend(
        DeploymentProblem(
            problem.rule, problem.message, problem.severity, problem.ids
        )
        for problem in frame_problems
        + scene_line_crossing_problems(scene, "classic")
        + scene_label_problems(
            scene,
            header_width_rule=(
                "diagram_frame_header_truncated"
                if frames_compact(diagram)
                else None
            ),
        )
        + frame_label_box_problems(scene)
        + pill_problems(scene)
        + overflow_problems(
            translated,
            frozenset(
                (line.source, line.target) for line in scene.lines if line.marker
            ),
        )
    )
    return problems


def icon_problems_for(diagram) -> List[DeploymentProblem]:
    """Icon references in a deployment diagram, with their own severity."""
    from docforge.diagrams.icons import diagram_icon_problems

    return [
        DeploymentProblem(problem.code, problem.message, problem.severity)
        for problem in diagram_icon_problems(diagram)
    ]


def check_deployment(
    diagram: DeploymentDiagram,
    *,
    region: Optional[Tuple[float, float]] = None,
) -> List[DeploymentProblem]:
    """Check a placed deployment diagram; geometry runs only when it is sound."""
    mode = layout_mode(diagram)
    icons = icon_problems_for(diagram)
    if mode is None:
        return [
            DeploymentProblem("diagram_layout_mixed", layout_mixed_message(diagram))
        ] + icons
    if getattr(diagram, "style", None) == "cloud":
        from docforge.diagrams.cloud import check_cloud_deployment

        return check_cloud_deployment(diagram, region=region)
    problems = structural_problems(diagram)
    if problems:
        return problems + icons
    if mode == "auto":
        try:
            diagram = place_deployment(diagram, region=region)
        except DiagramError as error:
            return [DeploymentProblem("diagram_syntax", str(error))] + icons
    return _geometry_problems(diagram, region=region) + icons


# YAML and visible text


def _element_data(element: Element) -> Dict[str, object]:
    data: Dict[str, object] = {
        "id": element.id,
        "kind": element.kind,
        "label": element.label,
    }
    if element.technology:
        data["technology"] = element.technology
    if element.description:
        data["description"] = element.description
    if element.external:
        data["external"] = True
    if element.shape:
        data["shape"] = element.shape
    if element.icon:
        data["icon"] = element.icon
    if element.at is not None:
        data["at"] = list(element.at)
    if getattr(element, "size", "normal") != "normal":
        data["size"] = element.size
    if list(getattr(element, "span", [1, 1])) != [1, 1]:
        data["span"] = list(element.span)
    if getattr(element, "role", None):
        data["role"] = element.role
    return data


def deployment_to_yaml(diagram: DeploymentDiagram, include_layout: bool = True) -> str:
    """Serialise a deployment diagram in the stable key order of the other types."""
    data: Dict[str, object] = {"type": diagram.type}
    if diagram.title:
        data["title"] = diagram.title
    if getattr(diagram, "style", None):
        data["style"] = diagram.style
    if getattr(diagram, "icons", None):
        data["icons"] = dict(sorted(diagram.icons.items()))
    if getattr(diagram, "icon_theme", None):
        data["icon_theme"] = (
            list(diagram.icon_theme)
            if isinstance(diagram.icon_theme, (list, tuple))
            else diagram.icon_theme
        )
    if include_layout:
        data["layout"] = diagram.layout or layout_mode(diagram) or "auto"
        if diagram.direction != "TB":
            data["direction"] = diagram.direction
        if getattr(diagram, "arrange", "layers") != "layers":
            data["arrange"] = diagram.arrange
    if diagram.legend:
        data["legend"] = diagram.legend
    if diagram.orientation != "auto":
        data["orientation"] = diagram.orientation
    if getattr(diagram, "relation_labels", "shown") != "shown":
        data["relation_labels"] = diagram.relation_labels
    if getattr(diagram, "key", "bottom") != "bottom":
        data["key"] = diagram.key
    if getattr(diagram, "min_text", None) is not None:
        data["min_text"] = diagram.min_text
    if getattr(diagram, "pills", None) is not None:
        data["pills"] = (
            list(diagram.pills) if isinstance(diagram.pills, list) else diagram.pills
        )
    if getattr(diagram, "port_key", False):
        data["port_key"] = True
    if getattr(diagram, "bundles", "none") != "none":
        data["bundles"] = diagram.bundles
    if getattr(diagram, "merge_reverse", False):
        data["merge_reverse"] = True
    if getattr(diagram, "compare_with", None):
        data["compare_with"] = diagram.compare_with
    for name in ("version", "updated", "author", "contrast", "alt", "arrows"):
        if getattr(diagram, name, None):
            data[name] = getattr(diagram, name)
    if getattr(diagram, "frames", None):
        data["frames"] = diagram.frames
    if getattr(diagram, "spacing", "normal") != "normal":
        data["spacing"] = diagram.spacing
    if getattr(diagram, "fit", None):
        data["fit"] = diagram.fit
    if getattr(diagram, "row_gaps", None):
        data["row_gaps"] = {row: value for row, value in sorted(diagram.row_gaps.items())}
    if getattr(diagram, "column_gaps", None):
        data["column_gaps"] = {
            column: value for column, value in sorted(diagram.column_gaps.items())
        }
    if getattr(diagram, "lines", None):
        data["lines"] = {
            key: line_kind_yaml(kind) for key, kind in diagram.lines.items()
        }
    data["elements"] = [_element_data(element) for element in diagram.elements]
    if diagram.nodes:
        nodes: List[Dict[str, object]] = []
        for node in diagram.nodes:
            item: Dict[str, object] = {
                "id": node.id,
                "label": node.label,
            }
            if node.technology:
                item["technology"] = node.technology
            item["contains"] = list(node.contains)
            if node.icon:
                item["icon"] = node.icon
            if getattr(node, "columns", None):
                item["columns"] = list(node.columns)
            if getattr(node, "rows", None):
                item["rows"] = list(node.rows)
            nodes.append(item)
        data["nodes"] = nodes
    if diagram.relations:
        data["relations"] = [relation_yaml(relation) for relation in diagram.relations]
    return dump_yaml(data)


def deployment_visible_text(diagram: DeploymentDiagram) -> List[str]:
    """Everything a reader sees in a deployment diagram, for the evidence check."""
    texts: List[str] = []
    if diagram.title:
        texts.append(diagram.title)
    for node in diagram.nodes:
        texts.append(node.label)
        if node.technology:
            texts.append(node.technology)
    for element in diagram.elements:
        texts.append(element.label)
        # The generic type word is not a claim; keep it lower-case so evidence
        # only sees the technology as a proper name.
        name = ELEMENT_TYPE_NAMES.get(element.kind, element.kind).lower()
        if element.technology:
            texts.append(f"[{name}: {element.technology}]")
        else:
            texts.append(f"[{name}]")
        if element.description:
            texts.append(element.description)
    lines = getattr(diagram, "lines", None) or {}
    used: List[str] = []
    for relation in diagram.relations:
        key = getattr(relation, "line", None)
        if key and key in lines and key not in used:
            used.append(key)
    for key in used:
        texts.append(lines[key].label)
    for relation in diagram.relations:
        texts.append(relation.label)
        if relation.technology:
            texts.append(f"[{relation.technology}]")
        pill = getattr(relation, "pill", None)
        if isinstance(pill, str):
            texts.append(pill)
    return texts
