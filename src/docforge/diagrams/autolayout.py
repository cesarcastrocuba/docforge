"""Deterministic automatic layout for diagrams.

The result is one ``at`` coordinate per element. The diagram then goes through
the same grid layout and the same validation as a hand-placed one, so an
automatic diagram and its frozen copy render identical SVG.

The placement has three stages. A bounded set of layered candidates is generated
first: longest-path ranks (a person who only initiates relations stays in the
first rank), a few barycenter and median sweeps down and up, boundary blocks kept
contiguous in every rank, with or without external elements on the far side, and
with the ranks centred on the neighbours they talk to. The transposed direction
is a candidate too unless the author wrote ``direction``. Empty cells are
inserted where a relation would pass through an element of an intermediate rank.
Each candidate is scored by ``10 * relation crossings + 20 * lines through a box
+ 1 per grid step of relation length + a small area term`` (times ten, so the
score stays an integer); ties keep the earlier candidate, which is the current
layered placement. The best candidate then goes through the deterministic repair
pass, which moves elements involved in crossings or boundary problems to free
cells while the same score falls. Every loop has a fixed bound: no randomness and
no clock.
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

# The cell metrics are shared with the grid layout; importing them keeps both
# layouts in points on the same arithmetic.
from docforge.diagrams.layout import (
    BOUNDARY_PAD,
    CELL_H,
    CELL_W,
    FRAME_LABEL_SIZE,
    FRAME_SUBLABEL_SIZE,
    GAP_X,
    GAP_Y,
    LINE_HEIGHT,
    MARGIN,
    PARALLEL_RELATION_STEP,
    PERSON_HEAD_DIAMETER,
    BoxOutline,
    boundary_type_text,
    element_shape,
    segment_between,
    text_width,
)
from docforge.diagrams.model import (
    Diagram,
    DiagramError,
    layout_mixed_message,
    layout_mode,
)

BARYCENTER_SWEEPS = 4
CROSSING_ROUNDS = 4
REPAIR_ROUNDS = 8
# The repair pass compares full scores, which is quadratic in the relations, so
# its work is capped. A dense 30-element graph then stays well under the phase 10
# budget while a small diagram still gets all the moves it needs.
REPAIR_EVALUATIONS = 32

# The score the phase 10 spec asks for, multiplied by ten so every weight and the
# result stay integers: 10 per relation crossing, 20 per line through a box, two
# per grid step of relation length, a small area term (a tenth per cell), 3 per
# diagonal relation, 6 when it spans more than one row and one column, 8 per line
# through a frame border it does not serve or through a frame label, and 15 per
# column beyond the four a portrait page keeps readable. A boundary that stops
# being contiguous is not a trade-off, so it dominates.
SCORE_SCALE = 10
CROSSING_WEIGHT = 10 * SCORE_SCALE
BOX_HIT_WEIGHT = 20 * SCORE_SCALE
LENGTH_WEIGHT = 2 * SCORE_SCALE
AREA_WEIGHT = 1
DIAGONAL_WEIGHT = 3 * SCORE_SCALE
LONG_DIAGONAL_WEIGHT = 6 * SCORE_SCALE
FRAME_WEIGHT = 8 * SCORE_SCALE
WIDTH_WEIGHT = 15 * SCORE_SCALE
MAX_SCORED_COLUMNS = 4
# A near tie keeps the direction the author asked for (or the TB default); the
# transposed candidate has to be clearly better to win.
DIRECTION_BIAS = 25
CROSSING_COST = CROSSING_WEIGHT  # kept for callers that measured the old name
BOUNDARY_COST = 100_000

PITCH_X = CELL_W + GAP_X
PITCH_Y = CELL_H + GAP_Y

Group = Tuple[int, ...]
Rect = Tuple[float, float, float, float]


@dataclass(frozen=True)
class _Ordering:
    """One way to order the elements inside their ranks."""

    method: str = "barycenter"  # barycenter, median or none
    sweeps: int = BARYCENTER_SWEEPS
    downward_only: bool = False
    externals_far: bool = True
    # Move every member of a boundary into one rank so the block is one row or
    # one column inside its frame.
    flatten: bool = False
    # Center a free rank on the neighbours it talks to: none, floor, round, ceil.
    align: str = "none"
    # Place a queue or service that at least three elements write to beside the
    # middle of its writers.
    hub: bool = False


def place_diagram(
    diagram: Diagram,
    *,
    region: Optional[Tuple[float, float]] = None,
) -> Diagram:
    """Return a diagram with every element placed.

    A grid diagram is returned unchanged. A mixed one is an error, because the
    author has to choose: every ``at``, or none at all. A diagram type with its
    own layout (deployment, sequence, swimlane, dataflow) is delegated to that
    module.
    """
    from docforge.diagrams.deployment import DeploymentDiagram, place_deployment
    from docforge.diagrams.extended5 import EXTENDED_TYPES, place_extended
    from docforge.diagrams.sequence import SequenceDiagram

    if isinstance(diagram, DeploymentDiagram):
        return place_deployment(diagram, region=region)
    if isinstance(diagram, SequenceDiagram):
        return diagram
    if diagram.type in EXTENDED_TYPES:
        return place_extended(diagram, region=region)

    mode = layout_mode(diagram)
    if mode is None:
        raise DiagramError(layout_mixed_message(diagram))
    if mode == "grid":
        return diagram

    positions = auto_positions(diagram, region=region)
    elements = [
        element.model_copy(update={"at": list(positions[element.id])})
        for element in diagram.elements
    ]
    return diagram.model_copy(update={"elements": elements, "layout": "grid"})


def _wrap_oversized_ranks(
    positions: Dict[int, Tuple[int, int]],
    wrap_cols: int,
) -> Optional[Dict[int, Tuple[int, int]]]:
    """Wrap rows wider than ``wrap_cols`` into stacked sub-rows."""
    if wrap_cols < 1 or not positions:
        return None
    by_row: Dict[int, List[int]] = defaultdict(list)
    for node, (row, _) in positions.items():
        by_row[row].append(node)
    if max(len(nodes) for nodes in by_row.values()) <= wrap_cols:
        return None
    wrapped: Dict[int, Tuple[int, int]] = {}
    out_row = 0
    for row in sorted(by_row):
        ordered = sorted(by_row[row], key=lambda n: (positions[n][1], n))
        for offset, node in enumerate(ordered):
            wrapped[node] = (out_row + offset // wrap_cols, offset % wrap_cols)
        out_row += (len(ordered) + wrap_cols - 1) // wrap_cols
    return wrapped


def auto_positions(
    diagram: Diagram,
    *,
    region: Optional[Tuple[float, float]] = None,
) -> Dict[str, Tuple[int, int]]:
    """Compute ``at`` for every element of a diagram that has no coordinates.

    Every candidate placement is scored, the best one is repaired in place, and
    the result is one coordinate per element. Ties keep the first candidate in
    generation order, so the same input always produces the same bytes.

    ``arrange: flow`` takes the flow placement instead: sources first, the main
    line beside them and what they connect to underneath. The flow placement is
    deterministic and is not repaired, because a repair move would break the
    reading order the arrangement exists to produce.
    """
    if getattr(diagram, "arrange", "layers") == "flow":
        positions = _flow_positions(diagram)
        if diagram.direction == "TB":
            positions = {node: (column, row) for node, (row, column) in positions.items()}
        flow = {
            element.id: positions[node] for node, element in enumerate(diagram.elements)
        }
        layered = _scored_positions(diagram, region=region)
        if _flow_degrades(diagram, flow, layered):
            # The convention could not keep a frame around its own members or
            # sent a line through a box the layered placement clears. R5's
            # "never worse" wins: use the layered placement for this diagram.
            return layered
        return flow
    return _scored_positions(diagram, region=region)


def _scored_positions(
    diagram: Diagram,
    *,
    region: Optional[Tuple[float, float]] = None,
) -> Dict[str, Tuple[int, int]]:
    """The layered placement: every candidate is scored and the best repaired."""
    plan = _Plan.build(diagram, region=region)
    best: Optional[Dict[int, Tuple[int, int]]] = None
    default_by_column = diagram.direction == "LR"
    best_by_column = default_by_column
    best_cost: Optional[int] = None
    seen: set = set()
    for candidate, by_column in _candidate_placements(diagram, region=region):
        positions = _compact(candidate)
        signature = tuple(positions[node] for node in range(len(diagram.elements)))
        if signature in seen:
            continue
        seen.add(signature)
        cost = plan.cost(positions)
        if region is None and by_column != default_by_column:
            cost += DIRECTION_BIAS
        if best_cost is None or cost < best_cost:
            best_cost = cost
            best = positions
            best_by_column = by_column
    if best is None:  # a diagram with no elements cannot reach this point
        best = {}
    plan = _Plan.build(diagram, by_column=best_by_column, region=region)
    positions = _repair(best, plan)
    return {
        element.id: positions[node] for node, element in enumerate(diagram.elements)
    }


def _flow_degrades(
    diagram: Diagram,
    flow: Dict[str, Tuple[int, int]],
    layered: Dict[str, Tuple[int, int]],
) -> bool:
    """Is the flow placement worse than the layered one in a defect R5 forbids?

    A line through a box or a frame over an element it does not hold is never
    acceptable; when the convention produces one and the layered placement does
    not, the diagram takes the layered placement. Ordinary score differences
    (a crossing, a longer run) stay with the flow's reading order.
    """
    plan = _Plan.build(diagram, by_column=diagram.direction == "LR")
    nodes = plan.node_of

    def defects(by_id: Dict[str, Tuple[int, int]]) -> Tuple[int, int]:
        cells = {nodes[element_id]: cell for element_id, cell in by_id.items()}
        compact = _compact(cells)
        hits = len(plan._crossing_hits(compact))
        boundary, _ = plan._boundary_state(compact)
        return hits, boundary

    flow_hits, flow_boundaries = defects(flow)
    layered_hits, layered_boundaries = defects(layered)
    return flow_hits > layered_hits or flow_boundaries > layered_boundaries


def placement_score(
    diagram: Diagram,
    positions: Dict[str, Tuple[int, int]],
    by_column: bool = False,
) -> int:
    """Score one placement of a diagram, keyed by element id.

    The deployment row packer uses it on the block graph, which is a diagram of
    one element per block. Missing elements make the score unusable, so they are
    reported instead of silently skipped.
    """
    plan = _Plan.build(diagram, by_column=by_column)
    missing = [element.id for element in diagram.elements if element.id not in positions]
    if missing:
        return BOUNDARY_COST * (len(missing) + 1)
    nodes = {element.id: node for node, element in enumerate(diagram.elements)}
    return plan.cost({nodes[element_id]: cell for element_id, cell in positions.items()})


def _direction_explicit(diagram: Diagram) -> bool:
    """Did the author write ``direction`` instead of taking the default?"""
    return bool(getattr(diagram, "_direction_explicit", False))


# Flow arrangement
#
# ``arrange: flow`` follows the convention the phase 13 spec describes: the
# inputs sit first, the main line runs beside them and everything that only
# serves one main-line element hangs underneath it. The placement is built
# directly, in LR coordinates, and transposed for ``direction: TB``.


def _flow_graph(diagram: Diagram) -> List[int]:
    """Out-degree of every element, over the drawn relations."""
    count = len(diagram.elements)
    out_degree = [0] * count
    index = {element.id: node for node, element in enumerate(diagram.elements)}
    for relation in diagram.relations:
        source = index.get(relation.from_)
        target = index.get(relation.to)
        if source is None or target is None or source == target:
            continue
        out_degree[source] += 1
    return out_degree


def _flow_sources(diagram: Diagram, out_degree: List[int]) -> List[int]:
    """Elements that send data in: an external system or a person that starts one."""
    return [
        node
        for node, element in enumerate(diagram.elements)
        if out_degree[node] and (element.external or element.kind == "person")
    ]


def _flow_main_line(
    diagram: Diagram, pairs: List[Tuple[int, int]], sources: List[int]
) -> List[int]:
    """The main line: follow the flow out of each input.

    From every source the arrangement walks the first relation out that it has
    not visited yet and stops when it closes the loop. A side service that is
    called and returns does not extend the spine: the walk reaches the response
    topic and stops, so the service hangs underneath instead of adding a column.
    The longest walk wins, and a tie keeps the earlier source, so the first
    input's route is the main line.
    """
    successors: Dict[int, List[int]] = defaultdict(list)
    indegree = [0] * len(diagram.elements)
    for source, target in pairs:
        successors[source].append(target)
        indegree[target] += 1

    def walk(start: int) -> List[int]:
        path = [start]
        seen = {start}
        current = start
        while True:
            nxt = next((node for node in successors[current] if node not in seen), None)
            if nxt is None:
                return path
            path.append(nxt)
            seen.add(nxt)
            current = nxt

    starts = sources or [
        node for node in range(len(diagram.elements)) if indegree[node] == 0
    ]
    if not starts:
        starts = [0]
    best: List[int] = []
    for start in starts:
        candidate = walk(start)
        if len(candidate) > len(best):
            best = candidate
    return best


class _FlowGrid:
    """Free-cell bookkeeping for the flow placement."""

    def __init__(self) -> None:
        self.position: Dict[int, Tuple[int, int]] = {}
        self.blocked: set = set()

    def free(self, row: int, column: int) -> bool:
        return (row, column) not in self.blocked

    def place(self, node: int, row: int, column: int) -> Tuple[int, int]:
        while not self.free(row, column):
            column += 1
        self.position[node] = (row, column)
        self.blocked.add((row, column))
        return row, column

    def place_below(self, node: int, column: int, row: int = 0) -> Tuple[int, int]:
        while not self.free(row, column):
            row += 1
        return self.place(node, row, column)

    def reserve(self, column: int, first_row: int, last_row: int) -> None:
        for row in range(first_row, last_row + 1):
            self.blocked.add((row, column))

    def remove(self, node: int) -> None:
        position = self.position.pop(node, None)
        if position is not None:
            self.blocked.discard(position)


def _flow_positions(diagram: Diagram) -> Dict[int, Tuple[int, int]]:
    """Place a C4 diagram by the flow convention, in LR coordinates."""
    from docforge.diagrams.layout import boundary_element_ids

    count = len(diagram.elements)
    pairs = _edges(diagram)
    out_degree = _flow_graph(diagram)
    index = {element.id: node for node, element in enumerate(diagram.elements)}
    successors: Dict[int, List[int]] = defaultdict(list)
    predecessors: Dict[int, List[int]] = defaultdict(list)
    neighbours: Dict[int, List[int]] = defaultdict(list)
    for source, target in pairs:
        successors[source].append(target)
        predecessors[target].append(source)
        neighbours[source].append(target)
        neighbours[target].append(source)

    main = _flow_main_line(diagram, pairs, _flow_sources(diagram, out_degree))
    main_set = set(main)
    grid = _FlowGrid()
    for column, node in enumerate(main):
        grid.place(node, 0, column)

    # The remaining inputs stack in the first column, in document order.
    row = 1
    for node in _flow_sources(diagram, out_degree):
        if node in main_set:
            continue
        row, _ = grid.place_below(node, 0, row)
        row += 1

    # A boundary is one column: its members stay contiguous inside the frame,
    # main-line members included, so a frame never reaches over an element it
    # does not hold. Members already placed in another column move here, in
    # document order, and the column is reserved below them.
    resolved = boundary_element_ids(diagram)
    for boundary in diagram.boundaries:
        members = [
            index[element_id]
            for element_id in resolved.get(boundary.id, boundary.contains)
            if element_id in index
        ]
        if not members:
            continue
        placed_members = [node for node in members if node in grid.position]
        if placed_members:
            column = grid.position[placed_members[0]][1]
        else:
            anchor = None
            for node in members:
                for other in neighbours[node]:
                    if other in grid.position:
                        candidate = (grid.position[other][1], other)
                        if anchor is None or candidate < anchor:
                            anchor = candidate
            column = anchor[0] if anchor else 0
        for node in members:
            if node in grid.position and grid.position[node][1] != column:
                grid.remove(node)
        first = min(
            (grid.position[node][0] for node in members if node in grid.position),
            default=0,
        )
        row = 0
        for node in members:
            if node in grid.position:
                continue
            row, _ = grid.place_below(node, column, row)
            row += 1
        last = max(
            grid.position[node][0] for node in members if node in grid.position
        )
        grid.reserve(column, first, last)

    # Directed distance from the main line.
    depth: Dict[int, int] = {}
    queue = list(main)
    for node in main:
        depth[node] = 0
    while queue:
        node = queue.pop(0)
        for nxt in successors[node]:
            if nxt not in depth:
                depth[nxt] = depth[node] + 1
                queue.append(nxt)

    # Elements with no directed path from the main line take the nearest placed
    # element as their distance.
    for node in range(count):
        if node in depth:
            continue
        seen = {node}
        frontier = [(node, 0)]
        while frontier:
            current, distance = frontier.pop(0)
            if current in depth:
                depth[node] = distance
                break
            for other in neighbours[current]:
                if other not in seen:
                    seen.add(other)
                    frontier.append((other, distance + 1))

    # Each remaining element hangs under the element it talks to nearest to the
    # main line: a predecessor when there is one, otherwise a successor. A chain
    # (the handler, then its externals) therefore stacks below in order.
    children: Dict[int, List[int]] = defaultdict(list)
    parent_of: Dict[int, int] = {}
    pending = sorted(
        (node for node in range(count) if node not in grid.position),
        key=lambda node: (depth.get(node, 10**6), node),
    )
    for node in pending:
        candidates = [
            other
            for other in predecessors[node]
            if other in grid.position or other in parent_of
        ]
        if not candidates:
            candidates = [
                other
                for other in successors[node]
                if other in grid.position or other in parent_of
            ]
        if not candidates:
            candidates = [
                other
                for other in neighbours[node]
                if other in grid.position or other in parent_of
            ]
        if not candidates:
            continue
        parent = min(candidates, key=lambda other: (depth.get(other, 10**6), other))
        parent_of[node] = parent
        children[parent].append(node)

    done: set = set()

    def layout(
        node: int, row: Optional[int] = None, column: Optional[int] = None
    ) -> Tuple[int, int]:
        """Place a subtree; return its lowest row and its last column.

        A parent's extras use at most two columns: they fill the parent's column
        and the next one, top to bottom, so a long lookup chain stacks under the
        service instead of adding a column per sibling.
        """
        if node in grid.position:
            row, column = grid.position[node]
        else:
            row, column = grid.place_below(node, column or 0, row or 0)
        if node in done:
            return row, column
        done.add(node)
        kids = children.get(node, ())
        columns = (column, column + 1) if len(kids) > 1 else (column,)
        cursors = {each: row + 1 for each in columns}
        bottom = row
        last = column
        for index, child in enumerate(kids):
            wanted = columns[index % len(columns)]
            child_bottom, child_column = layout(child, cursors[wanted], wanted)
            cursors[child_column] = child_bottom + 1
            bottom = max(bottom, child_bottom)
            last = max(last, child_column)
        return bottom, last

    for node in range(count):
        if node in grid.position:
            layout(node)

    # An element with no placed neighbour at all starts a column of its own.
    for node in range(count):
        if node in grid.position:
            continue
        columns = sorted(
            grid.position[other][1]
            for other in neighbours[node]
            if other in grid.position
        )
        column = columns[len(columns) // 2] if columns else 0
        grid.place_below(node, column, 0)

    return dict(grid.position)


def _candidate_placements(
    diagram: Diagram,
    *,
    region: Optional[Tuple[float, float]] = None,
):
    """A small, fixed set of placements to score, in deterministic order.

    The first candidate is exactly the phase 6 layered placement, so a diagram
    that cannot be improved keeps its previous coordinates. The transposed
    direction is only tried when the author did not set ``direction``.
    """
    directions = [diagram.direction]
    if not _direction_explicit(diagram):
        directions.append("LR" if diagram.direction == "TB" else "TB")
    orderings = [
        _Ordering(),
        _Ordering(externals_far=False),
        _Ordering(method="median", externals_far=False),
        _Ordering(method="none", externals_far=False),
        _Ordering(sweeps=2, downward_only=True, externals_far=False),
        _Ordering(method="median", sweeps=2, downward_only=True, externals_far=False),
    ]
    if diagram.boundaries:
        # A boundary block that spans several ranks reads as a column of
        # unrelated boxes; one row or column inside the frame reads better.
        orderings.extend(
            [
                _Ordering(flatten=True, externals_far=False, align="floor"),
                _Ordering(flatten=True, externals_far=False, align="round"),
                _Ordering(flatten=True, externals_far=False, align="ceil"),
                _Ordering(
                    flatten=True, externals_far=False, align="floor", hub=True
                ),
            ]
        )
    wrap_widths: List[int] = []
    if region is not None:
        region_w = max(120.0, float(region[0]))
        region_h = max(80.0, float(region[1]))
        is_cloud = getattr(diagram, "style", None) == "cloud"
        px, py = (164.0, 118.0) if is_cloud else (PITCH_X, PITCH_Y)
        aspect = region_w / region_h
        ideal = max(1, int(round(math.sqrt(len(diagram.elements) * aspect * (py / px)))))
        native = max(1, int((region_w - 2 * MARGIN + (px - (124.0 if is_cloud else CELL_W))) // px))
        wrap_widths = list(dict.fromkeys([ideal, native, max(1, ideal + 1), max(1, ideal - 1)]))

    for ordering in orderings:
        for direction in directions:
            layered = _layered_positions(diagram, ordering, direction=direction)
            yield (layered, direction == "LR")
            if wrap_widths and direction == "TB":
                for wrap_cols in wrap_widths:
                    wrapped = _wrap_oversized_ranks(_compact(layered), wrap_cols)
                    if wrapped is not None:
                        yield (wrapped, False)


def _layered_positions(
    diagram: Diagram,
    ordering: Optional[_Ordering] = None,
    direction: Optional[str] = None,
) -> Dict[int, Tuple[int, int]]:
    """One layered placement, before the repair pass."""
    ordering = ordering or _Ordering()
    direction = direction or diagram.direction
    count = len(diagram.elements)
    pairs = _edges(diagram)
    edges = _acyclic_edges(count, pairs)
    pinned = _pinned_ranks(diagram, pairs)
    ranks = _ranks(count, edges, pinned)
    if ordering.flatten:
        ranks = _flattened_ranks(diagram, edges, pinned)
    order = _ordered_ranks(count, edges, ranks, ordering)
    order_index = {
        node: position
        for position, node in enumerate(
            node for rank in sorted(order) for node in order[rank]
        )
    }

    boundary_by_node, boundary_ranks, boundary_width = _boundary_blocks(diagram, ranks)
    external = {
        node for node, element in enumerate(diagram.elements) if element.external
    }
    groups = _groups(
        order, order_index, boundary_by_node, external, externals_far=ordering.externals_far
    )

    gaps: Dict[Tuple[int, int], int] = {}
    columns = _assign_columns(groups, boundary_by_node, boundary_ranks, boundary_width, gaps)

    for _ in range(CROSSING_ROUNDS):
        crossings = _crossing_gaps(pairs, ranks, groups, columns)
        if not crossings:
            break
        for key in crossings:
            gaps[key] = gaps.get(key, 0) + 1
        columns = _assign_columns(groups, boundary_by_node, boundary_ranks, boundary_width, gaps)

    if ordering.align != "none":
        columns = _align_columns(
            columns, ranks, edges, ordering.align, boundary_by_node
        )
    if ordering.hub:
        columns = _hub_columns(columns, ranks, edges, boundary_by_node)

    transposed = direction == "LR"
    return {
        node: (columns[node], ranks[node]) if transposed else (ranks[node], columns[node])
        for node in range(count)
    }


def _pinned_ranks(diagram: Diagram, edges: List[Tuple[int, int]]) -> Dict[int, int]:
    """Actors that only initiate relations stay in the first rank (C4 convention).

    A person with an incoming relation is a participant like any other element,
    so the longest-path rank decides where it sits.
    """
    targeted = {target for _, target in edges}
    return {
        node: 0
        for node, element in enumerate(diagram.elements)
        if element.kind == "person" and node not in targeted
    }


def _flattened_ranks(
    diagram: Diagram,
    edges: List[Tuple[int, int]],
    pinned: Dict[int, int],
) -> List[int]:
    """Put every boundary member in one rank, the earliest rank it uses.

    A block that spans several ranks reads as a column of unrelated boxes. One
    candidate flattens each boundary to its earliest member rank and recomputes
    the rest of the graph, so the containers sit in one row (or column) inside
    their frame and the elements they talk to move next to them.
    """
    count = len(diagram.elements)
    ranks = _ranks(count, edges, pinned)
    membership, _, _ = _boundary_blocks(diagram, ranks)
    by_boundary: Dict[str, List[int]] = defaultdict(list)
    for node, boundary_id in membership.items():
        if boundary_id is not None:
            by_boundary[boundary_id].append(node)
    flattened = dict(pinned)
    for nodes in by_boundary.values():
        if len(nodes) < 2:
            continue
        if any(diagram.elements[node].kind == "person" for node in nodes):
            continue
        target = min(ranks[node] for node in nodes)
        for node in nodes:
            flattened[node] = target
    if flattened == pinned:
        return ranks
    return _ranks(count, edges, flattened)


# Graph shape


def _edges(diagram: Diagram) -> List[Tuple[int, int]]:
    """Element index pairs for every relation, in YAML order."""
    index = {element.id: position for position, element in enumerate(diagram.elements)}
    edges: List[Tuple[int, int]] = []
    for relation in diagram.relations:
        source = index.get(relation.from_)
        target = index.get(relation.to)
        if source is None or target is None or source == target:
            continue
        edges.append((source, target))
    return edges


def _acyclic_edges(count: int, edges: List[Tuple[int, int]]) -> List[Tuple[int, int]]:
    """Drop the relation that closes a cycle, found by a DFS in YAML order."""
    adjacency: Dict[int, List[Tuple[int, int]]] = defaultdict(list)
    for position, (source, target) in enumerate(edges):
        adjacency[source].append((position, target))

    kept = [True] * len(edges)
    state = [0] * count  # 0 unvisited, 1 on the stack, 2 done

    def visit(node: int) -> None:
        state[node] = 1
        for position, target in adjacency[node]:
            if state[target] == 1:
                kept[position] = False
            elif state[target] == 0:
                visit(target)
        state[node] = 2

    for node in range(count):
        if state[node] == 0:
            visit(node)
    return [edge for position, edge in enumerate(edges) if kept[position]]


def _ranks(
    count: int,
    edges: List[Tuple[int, int]],
    pinned: Optional[Dict[int, int]] = None,
) -> List[int]:
    """Longest path from a source; elements with no relations get rank 0.

    Pinned elements keep their rank (persons stay in the first rank), so the C4
    convention puts actors on the near side of the diagram.
    """
    pinned = pinned or {}
    predecessors: Dict[int, List[int]] = defaultdict(list)
    for source, target in edges:
        predecessors[target].append(source)

    ranks: List[int] = [0] * count
    # Iterative relaxation: with an acyclic graph this settles in at most
    # ``count`` passes, and it keeps deep diagrams away from the recursion limit.
    for _ in range(count):
        changed = False
        for node in range(count):
            if node in pinned:
                continue
            for predecessor in predecessors[node]:
                candidate = ranks[predecessor] + 1
                if candidate > ranks[node]:
                    ranks[node] = candidate
                    changed = True
        if not changed:
            break
    for node, rank in pinned.items():
        ranks[node] = rank
    return ranks


# Order inside each rank


def _barycenter(
    nodes: List[int],
    neighbour_rank: List[int],
    adjacency: Dict[int, List[int]],
) -> List[int]:
    """Order one rank by the average position of its neighbours in another."""
    if not neighbour_rank:
        return list(nodes)
    neighbour_position = {node: position for position, node in enumerate(neighbour_rank)}
    current_position = {node: position for position, node in enumerate(nodes)}

    def key(node: int) -> Tuple[float, int]:
        neighbours = [
            neighbour_position[neighbour]
            for neighbour in adjacency[node]
            if neighbour in neighbour_position
        ]
        if not neighbours:
            return float(current_position[node]), node
        return sum(neighbours) / len(neighbours), node

    return sorted(nodes, key=key)


def _median(
    nodes: List[int],
    neighbour_rank: List[int],
    adjacency: Dict[int, List[int]],
) -> List[int]:
    """Order one rank by the median position of its neighbours in another."""
    if not neighbour_rank:
        return list(nodes)
    neighbour_position = {node: position for position, node in enumerate(neighbour_rank)}
    current_position = {node: position for position, node in enumerate(nodes)}

    def key(node: int) -> Tuple[float, int]:
        neighbours = sorted(
            neighbour_position[neighbour]
            for neighbour in adjacency[node]
            if neighbour in neighbour_position
        )
        if not neighbours:
            return float(current_position[node]), node
        middle = len(neighbours) // 2
        if len(neighbours) % 2:
            value = float(neighbours[middle])
        else:
            value = (neighbours[middle - 1] + neighbours[middle]) / 2
        return value, node

    return sorted(nodes, key=key)


def _ordered_ranks(
    count: int,
    edges: List[Tuple[int, int]],
    ranks: List[int],
    ordering: Optional[_Ordering] = None,
) -> Dict[int, List[int]]:
    """Order every rank with a bounded number of barycenter or median sweeps."""
    ordering = ordering or _Ordering()
    successors: Dict[int, List[int]] = defaultdict(list)
    predecessors: Dict[int, List[int]] = defaultdict(list)
    for source, target in edges:
        successors[source].append(target)
        predecessors[target].append(source)

    order: Dict[int, List[int]] = defaultdict(list)
    for node in range(count):
        order[ranks[node]].append(node)
    if not order:
        return {}
    if ordering.method == "none" or ordering.sweeps <= 0:
        return {rank: order[rank] for rank in sorted(order)}

    neighbour = {"median": _median, "barycenter": _barycenter}.get(
        ordering.method, _barycenter
    )
    first, last = min(order), max(order)
    for _ in range(ordering.sweeps):
        for rank in range(first + 1, last + 1):
            order[rank] = neighbour(order[rank], order.get(rank - 1, []), predecessors)
        if ordering.downward_only:
            continue
        for rank in range(last - 1, first - 1, -1):
            order[rank] = neighbour(order[rank], order.get(rank + 1, []), successors)
    return {rank: order[rank] for rank in sorted(order)}


# Boundary blocks


def _boundary_blocks(
    diagram: Diagram, ranks: List[int]
) -> Tuple[Dict[int, Optional[str]], Dict[str, range], Dict[str, int]]:
    """Boundary membership per node, the rank span of each, and its block width."""
    from docforge.diagrams.layout import boundary_depths, boundary_element_ids

    membership: Dict[int, Optional[str]] = {node: None for node in range(len(diagram.elements))}
    index = {element.id: position for position, element in enumerate(diagram.elements)}
    resolved = boundary_element_ids(diagram)
    depths = boundary_depths(diagram)
    # Innermost boundaries claim their elements first, so a nested block still
    # owns its members inside the outer block.
    ordered = sorted(
        diagram.boundaries,
        key=lambda boundary: (-depths.get(boundary.id, 0), diagram.boundaries.index(boundary)),
    )
    member_ranks: Dict[str, List[int]] = defaultdict(list)
    for boundary in ordered:
        for element_id in resolved.get(boundary.id, boundary.contains):
            node = index.get(element_id)
            if node is None or node in membership and membership[node] is not None:
                continue
            membership[node] = boundary.id
            member_ranks[boundary.id].append(ranks[node])

    spans: Dict[str, range] = {}
    width: Dict[str, int] = {}
    for boundary_id, found in member_ranks.items():
        if not found:
            continue
        spans[boundary_id] = range(min(found), max(found) + 1)
        per_rank: Dict[int, int] = defaultdict(int)
        for node, owner in membership.items():
            if owner == boundary_id:
                per_rank[ranks[node]] += 1
        width[boundary_id] = max(per_rank.values(), default=1)
    return membership, spans, width


def _groups(
    order: Dict[int, List[int]],
    order_index: Dict[int, int],
    boundary_by_node: Dict[int, Optional[str]],
    external: set,
    externals_far: bool = True,
) -> Dict[int, List[Group]]:
    """Group each rank so boundary members stay contiguous.

    With ``externals_far`` the external elements sit last, on the far side of the
    boundary block: right in ``TB`` and bottom in ``LR``. The candidate search
    also tries the plain order, which lets an external element that feeds the
    block stay next to it.
    """
    grouped: Dict[int, List[Group]] = {}
    for rank, nodes in order.items():
        ordered = sorted(nodes, key=lambda node: order_index[node])
        buckets: Dict[object, List[int]] = {}
        for node in ordered:
            key: object = (
                ("boundary", boundary_by_node[node])
                if boundary_by_node[node]
                else ("node", node)
            )
            buckets.setdefault(key, []).append(node)
        groups = [tuple(bucket) for bucket in buckets.values()]

        def key(group: Group) -> Tuple[int, int]:
            first = group[0]
            far_side = (
                1
                if externals_far
                and boundary_by_node[first] is None
                and first in external
                else 0
            )
            return far_side, min(order_index[node] for node in group)

        groups.sort(key=key)
        grouped[rank] = groups
    return grouped


def _assign_columns(
    groups: Dict[int, List[Group]],
    boundary_by_node: Dict[int, Optional[str]],
    boundary_ranks: Dict[str, range],
    boundary_width: Dict[str, int],
    gaps: Dict[Tuple[int, int], int],
) -> Dict[int, int]:
    """Give every group its columns, reserving one aligned block per boundary."""
    reserved: Dict[int, set] = defaultdict(set)
    block_start: Dict[str, int] = {}
    columns: Dict[int, int] = {}

    for rank in sorted(groups):
        cursor = 0
        for group_index, group in enumerate(groups[rank]):
            gap = gaps.get((rank, group_index), 0)
            boundary_id = boundary_by_node[group[0]]
            if boundary_id:
                if boundary_id not in block_start:
                    width = boundary_width[boundary_id]
                    start = cursor + gap
                    while any(
                        column in reserved[other]
                        for other in boundary_ranks[boundary_id]
                        for column in range(start, start + width)
                    ):
                        start += 1
                    block_start[boundary_id] = start
                    for other in boundary_ranks[boundary_id]:
                        reserved[other].update(range(start, start + width))
                    start = block_start[boundary_id]
                else:
                    # The gap belongs to this rank only: the frame keeps its
                    # alignment and this member faces the element it talks to.
                    start = block_start[boundary_id] + gap
                    reserved[rank].update(range(start, start + len(group)))
                for offset, node in enumerate(group):
                    columns[node] = start + offset
                cursor = max(cursor, start + len(group))
            else:
                cursor += gap
                while cursor in reserved[rank]:
                    cursor += 1
                columns[group[0]] = cursor
                cursor += 1
    return columns


def _alignment_groups(
    columns: Dict[int, int],
    nodes: List[int],
    boundary_by_node: Dict[int, Optional[str]],
) -> List[Tuple[Optional[str], List[int]]]:
    """Split one rank into contiguous runs of free nodes or boundary members."""
    groups: List[Tuple[Optional[str], List[int]]] = []
    for node in sorted(nodes, key=lambda item: (columns[item], item)):
        key = boundary_by_node.get(node)
        if (
            groups
            and groups[-1][0] == key
            and columns[groups[-1][1][-1]] + 1 == columns[node]
        ):
            groups[-1][1].append(node)
        else:
            groups.append((key, [node]))
    return groups


def _align_columns(
    columns: Dict[int, int],
    ranks: List[int],
    edges: List[Tuple[int, int]],
    mode: str,
    boundary_by_node: Dict[int, Optional[str]],
) -> Dict[int, int]:
    """Move each free run towards the neighbours it talks to.

    A boundary run keeps its columns: moving one member without the rest would
    grow the frame over an element that does not belong to it. The shift is
    rounded down, nearest or up, which is the only difference between the three
    alignment candidates. A free run never moves into the rectangle a frame
    draws, because that would put it "inside" a boundary it does not belong to.
    """
    if not columns:
        return columns
    neighbours: Dict[int, List[int]] = defaultdict(list)
    targeted: set = set()
    for source, target in edges:
        neighbours[source].append(target)
        neighbours[target].append(source)
        targeted.add(target)

    aligned = dict(columns)
    by_rank: Dict[int, List[int]] = defaultdict(list)
    for node in range(len(ranks)):
        if node in aligned:
            by_rank[ranks[node]].append(node)

    frames: Dict[str, List[int]] = {}
    for node, boundary_id in boundary_by_node.items():
        if boundary_id is None or node not in aligned:
            continue
        box = frames.setdefault(
            boundary_id, [ranks[node], ranks[node], aligned[node], aligned[node]]
        )
        box[0] = min(box[0], ranks[node])
        box[1] = max(box[1], ranks[node])
        box[2] = min(box[2], aligned[node])
        box[3] = max(box[3], aligned[node])

    def inside_a_frame(rank: int, start: int, end: int) -> bool:
        return any(
            box[0] <= rank <= box[1] and not (end < box[2] or start > box[3])
            for box in frames.values()
        )

    def shift_rank(rank: int) -> None:
        groups = _alignment_groups(aligned, by_rank[rank], boundary_by_node)
        spans = [
            (min(aligned[node] for node in members), max(aligned[node] for node in members))
            for _, members in groups
        ]
        for index, (boundary_id, members) in enumerate(groups):
            if boundary_id is not None:
                continue
            if not any(node in targeted for node in members):
                # A source-only run keeps the YAML-side position it has: moving
                # an actor over its children changes a phase 6 contract without
                # making any relation shorter.
                continue
            wanted = []
            for node in members:
                other = [aligned[o] for o in neighbours[node] if ranks[o] != rank]
                if other:
                    wanted.append(sum(other) / len(other) - aligned[node])
            if not wanted:
                continue
            target = sum(wanted) / len(wanted)
            if mode == "floor":
                amount = math.floor(target)
            elif mode == "ceil":
                amount = math.ceil(target)
            else:
                amount = round(target)
            start = max(0, spans[index][0] + amount)
            end = start + len(members) - 1
            if any(
                other != index
                and not (end < spans[other][0] or start > spans[other][1])
                for other in range(len(groups))
            ):
                continue
            if inside_a_frame(rank, start, end):
                continue
            for offset, node in enumerate(
                sorted(members, key=lambda item: aligned[item])
            ):
                aligned[node] = start + offset
            spans[index] = (start, end)

    for rank in sorted(by_rank):
        shift_rank(rank)
    for rank in sorted(by_rank, reverse=True):
        shift_rank(rank)

    lowest = min(aligned.values())
    if lowest:
        aligned = {node: column - lowest for node, column in aligned.items()}
    return aligned


def _hub_columns(
    columns: Dict[int, int],
    ranks: List[int],
    edges: List[Tuple[int, int]],
    boundary_by_node: Dict[int, Optional[str]],
) -> Dict[int, int]:
    """Put a queue that three elements write to beside the middle of its writers.

    A collector with no strong order of its own otherwise stays at the left edge
    of its rank, so every relation into it becomes a long diagonal. One candidate
    moves such a hub to the median column of its writers (the nearest free cell),
    and the score decides whether the shorter relations are worth the move.
    """
    incoming: Dict[int, List[int]] = defaultdict(list)
    for source, target in edges:
        incoming[target].append(source)
    aligned = dict(columns)
    for node in range(len(ranks)):
        if len(incoming[node]) < 3 or boundary_by_node.get(node) is not None:
            continue
        writers = [aligned[source] for source in incoming[node]]
        if not writers:
            continue
        target = sorted(writers)[len(writers) // 2]
        occupied = {
            aligned[other]
            for other in range(len(ranks))
            if other != node and ranks[other] == ranks[node]
        }
        for distance in range(0, len(columns) + 1):
            for candidate in (target + distance, target - distance):
                if candidate >= 0 and candidate not in occupied:
                    aligned[node] = candidate
                    break
            else:
                continue
            break
    lowest = min(aligned.values())
    if lowest:
        aligned = {node: column - lowest for node, column in aligned.items()}
    return aligned


def _slot_centre(slot: float) -> float:
    """Horizontal centre of one cell, in points, for the crossing test."""
    return slot * PITCH_X + MARGIN + CELL_W / 2


def _crossing_gaps(
    pairs: List[Tuple[int, int]],
    ranks: List[int],
    groups: Dict[int, List[Group]],
    columns: Dict[int, int],
) -> List[Tuple[int, int]]:
    """Empty cells to insert where a relation would cross a middle element.

    A straight line between two cells passes through the middle ranks; when its
    horizontal position at one of them falls inside a box, that element (and the
    rest of its group) moves one cell later. A boundary member may move with its
    group: contiguity holds, and the frame simply keeps one more empty cell.
    """
    gaps: List[Tuple[int, int]] = []
    for source, target in pairs:
        low, high = sorted((ranks[source], ranks[target]))
        if high - low < 2:
            continue
        source_center = _slot_centre(columns[source])
        target_center = _slot_centre(columns[target])
        for rank in range(low + 1, high):
            fraction = (rank - ranks[source]) / (ranks[target] - ranks[source])
            position = source_center + (target_center - source_center) * fraction
            for group_position, group in enumerate(groups[rank]):
                for node in group:
                    column = columns[node]
                    left = _slot_centre(column) - CELL_W / 2 + 1
                    right = _slot_centre(column) + CELL_W / 2 - 1
                    if left <= position <= right:
                        key = (rank, group_position)
                        if key not in gaps:
                            gaps.append(key)
    return gaps


# Repair pass


def _compact(positions: Dict[int, Tuple[int, int]]) -> Dict[int, Tuple[int, int]]:
    """Drop empty rows and columns, exactly as the grid layout does."""
    rows = sorted({row for row, _ in positions.values()})
    columns = sorted({column for _, column in positions.values()})
    row_index = {row: index for index, row in enumerate(rows)}
    column_index = {column: index for index, column in enumerate(columns)}
    return {
        node: (row_index[row], column_index[column])
        for node, (row, column) in positions.items()
    }


def _cell(row: int, column: int) -> Rect:
    return (
        column * PITCH_X + MARGIN,
        row * PITCH_Y + MARGIN,
        CELL_W,
        CELL_H,
    )


def _centre(rect: Rect) -> Tuple[float, float]:
    return rect[0] + rect[2] / 2, rect[1] + rect[3] / 2


def _intersects(first: Rect, second: Rect) -> bool:
    return (
        first[0] < second[0] + second[2]
        and second[0] < first[0] + first[2]
        and first[1] < second[1] + second[3]
        and second[1] < first[1] + first[3]
    )


def _segment_intersects_rect(
    x1: float, y1: float, x2: float, y2: float, rect: Rect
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


def _orientation(
    ax: float, ay: float, bx: float, by: float, cx: float, cy: float
) -> float:
    """The signed area of the triangle A,B,C: its sign is the turn direction."""
    return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)


def _segments_cross(
    first: Tuple[float, float, float, float],
    second: Tuple[float, float, float, float],
) -> bool:
    """Do two drawn segments cross properly?

    A shared endpoint or a touch does not count: only a segment that passes from
    one side of the other to the other side crosses it.
    """
    x1, y1, x2, y2 = first
    x3, y3, x4, y4 = second
    first_side = _orientation(x1, y1, x2, y2, x3, y3)
    second_side = _orientation(x1, y1, x2, y2, x4, y4)
    third_side = _orientation(x3, y3, x4, y4, x1, y1)
    fourth_side = _orientation(x3, y3, x4, y4, x2, y2)
    return (
        (first_side > 0) != (second_side > 0)
        and (third_side > 0) != (fourth_side > 0)
        and first_side != 0
        and second_side != 0
        and third_side != 0
        and fourth_side != 0
    )


def _boundary_label_size(boundary, diagram: Diagram) -> Optional[Tuple[float, float]]:
    """Width and height of the label block a boundary draws at its bottom-left."""
    lines = [(boundary.label, FRAME_LABEL_SIZE)]
    sublabel = boundary_type_text(boundary, diagram)
    if sublabel:
        lines.append((sublabel, FRAME_SUBLABEL_SIZE))
    if not lines:
        return None
    width = max(text_width(text, size) for text, size in lines)
    height = sum(size * LINE_HEIGHT for _, size in lines)
    return width, height


@dataclass
class _Plan:
    """Everything the repair pass needs from the diagram, independent of cells."""

    kinds: Tuple[str, ...]
    shapes: Tuple[str, ...]
    relations: Tuple[Tuple[str, str], ...]
    offsets: Tuple[float, ...]
    boundaries: Tuple[Tuple[str, ...], ...]
    boundary_labels: Tuple[Optional[Tuple[float, float]], ...]
    by_column: bool
    node_of: Dict[str, int]
    region: Optional[Tuple[float, float]] = None
    is_cloud: bool = False

    @classmethod
    def build(
        cls,
        diagram: Diagram,
        by_column: Optional[bool] = None,
        region: Optional[Tuple[float, float]] = None,
    ) -> "_Plan":
        node_of = {element.id: node for node, element in enumerate(diagram.elements)}
        kinds = tuple(element.kind for element in diagram.elements)
        # The same outline clipping the final layout uses keeps the crossing
        # estimate honest for a circle, a cylinder or a container icon.
        shapes = tuple(element_shape(element) for element in diagram.elements)

        indexes: Dict[Tuple[str, str], List[int]] = defaultdict(list)
        relations: List[Tuple[str, str]] = []
        for relation in diagram.relations:
            if relation.from_ == relation.to:
                continue
            if relation.from_ not in node_of or relation.to not in node_of:
                continue
            indexes[tuple(sorted((relation.from_, relation.to)))].append(len(relations))
            relations.append((relation.from_, relation.to))

        offsets = [0.0] * len(relations)
        for grouped in indexes.values():
            count = len(grouped)
            for position, index in enumerate(grouped):
                offsets[index] = (position - (count - 1) / 2) * PARALLEL_RELATION_STEP

        boundaries = tuple(
            tuple(element_id for element_id in boundary.contains if element_id in node_of)
            for boundary in diagram.boundaries
        )
        boundary_labels = tuple(
            _boundary_label_size(boundary, diagram) for boundary in diagram.boundaries
        )
        return cls(
            kinds=kinds,
            shapes=shapes,
            relations=tuple(relations),
            offsets=tuple(offsets),
            boundaries=boundaries,
            boundary_labels=boundary_labels,
            by_column=(
                diagram.direction == "LR" if by_column is None else by_column
            ),
            node_of=node_of,
            region=region,
            is_cloud=(getattr(diagram, "style", None) == "cloud"),
        )

    def _cell_of(self, element_id: str, positions: Dict[int, Tuple[int, int]]) -> Rect:
        row, column = positions[self.node_of[element_id]]
        return _cell(row, column)

    def _outline_of(self, element_id: str) -> BoxOutline:
        node = self.node_of[element_id]
        return BoxOutline(shape=self.shapes[node], head=self.kinds[node] == "person")

    def _box_of(self, element_id: str, positions: Dict[int, Tuple[int, int]]) -> Rect:
        rect = self._cell_of(element_id, positions)
        if self.kinds[self.node_of[element_id]] == "person":
            return (
                rect[0],
                rect[1] + PERSON_HEAD_DIAMETER,
                rect[2],
                rect[3] - PERSON_HEAD_DIAMETER,
            )
        return rect

    def _segment(
        self, source: str, target: str, positions: Dict[int, Tuple[int, int]], offset: float
    ) -> Tuple[float, float, float, float]:
        source_box = self._box_of(source, positions)
        target_box = self._box_of(target, positions)
        # The same outline clipping the final layout uses, so the crossing cost
        # measures the line a reader will actually see.
        x1, y1, x2, y2 = segment_between(
            source_box,
            target_box,
            self._outline_of(source),
            self._outline_of(target),
        )
        if offset:
            # Opposite directions between the same pair share one perpendicular.
            first, second = sorted((source, target))
            first_centre = _centre(self._box_of(first, positions))
            second_centre = _centre(self._box_of(second, positions))
            dx = second_centre[0] - first_centre[0]
            dy = second_centre[1] - first_centre[1]
            length = math.hypot(dx, dy) or 1.0
            perpendicular_x = -dy / length
            perpendicular_y = dx / length
            x1 += offset * perpendicular_x
            y1 += offset * perpendicular_y
            x2 += offset * perpendicular_x
            y2 += offset * perpendicular_y
        return x1, y1, x2, y2

    def _length(self, positions: Dict[int, Tuple[int, int]]) -> int:
        total = 0
        for source, target in self.relations:
            source_row, source_column = positions[self.node_of[source]]
            target_row, target_column = positions[self.node_of[target]]
            total += abs(source_row - target_row) + abs(source_column - target_column)
        return total

    def _area(self, positions: Dict[int, Tuple[int, int]]) -> int:
        """The grid area a placement occupies: rows times columns."""
        rows = {row for row, _ in positions.values()}
        columns = {column for _, column in positions.values()}
        return max(1, len(rows)) * max(1, len(columns))

    def _segments(
        self, positions: Dict[int, Tuple[int, int]]
    ) -> List[Tuple[float, float, float, float]]:
        return [
            self._segment(source, target, positions, offset)
            for (source, target), offset in zip(self.relations, self.offsets)
        ]

    def _relation_crossings(
        self, positions: Dict[int, Tuple[int, int]]
    ) -> List[Tuple[int, int]]:
        """Pairs of relations whose drawn lines cross, by relation index."""
        segments = self._segments(positions)
        boxes = [
            (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))
            for x1, y1, x2, y2 in segments
        ]
        crossings: List[Tuple[int, int]] = []
        for first in range(len(segments)):
            first_source, first_target = self.relations[first]
            first_box = boxes[first]
            for second in range(first + 1, len(segments)):
                second_box = boxes[second]
                if (
                    first_box[2] < second_box[0]
                    or second_box[2] < first_box[0]
                    or first_box[3] < second_box[1]
                    or second_box[3] < first_box[1]
                ):
                    continue
                second_source, second_target = self.relations[second]
                if {first_source, first_target} & {second_source, second_target}:
                    # Two relations that share an element meet at that element.
                    continue
                if _segments_cross(segments[first], segments[second]):
                    crossings.append((first, second))
        return crossings

    def _crossing_hits(
        self, positions: Dict[int, Tuple[int, int]]
    ) -> List[Tuple[str, str, str]]:
        boxes = {
            element_id: self._box_of(element_id, positions) for element_id in self.node_of
        }
        cells = {
            element_id: self._cell_of(element_id, positions) for element_id in self.node_of
        }
        hits: List[Tuple[str, str, str]] = []
        for (source, target), offset in zip(self.relations, self.offsets):
            x1, y1, x2, y2 = self._segment(source, target, positions, offset)
            left, right = min(x1, x2), max(x1, x2)
            top, bottom = min(y1, y2), max(y1, y2)
            for element_id in self.node_of:
                if element_id in (source, target):
                    continue
                box = (
                    cells[element_id]
                    if self.kinds[self.node_of[element_id]] == "person"
                    else boxes[element_id]
                )
                # A segment can only enter a box that overlaps its bounding box.
                if (
                    box[0] > right
                    or box[0] + box[2] < left
                    or box[1] > bottom
                    or box[1] + box[3] < top
                ):
                    continue
                # A person's head sits above the box, so its whole cell is checked.
                shrunk = (box[0] + 1, box[1] + 1, box[2] - 2, box[3] - 2)
                if _segment_intersects_rect(x1, y1, x2, y2, shrunk):
                    hits.append((source, target, element_id))
        return hits

    def _frame(self, members: Tuple[str, ...], positions: Dict[int, Tuple[int, int]]) -> Rect:
        cells = [self._cell_of(element_id, positions) for element_id in members]
        left = min(rect[0] for rect in cells) - BOUNDARY_PAD
        top = min(rect[1] for rect in cells) - BOUNDARY_PAD
        right = max(rect[0] + rect[2] for rect in cells) + BOUNDARY_PAD
        bottom = max(rect[1] + rect[3] for rect in cells) + BOUNDARY_PAD
        return left, top, right - left, bottom - top

    def _boundary_state(
        self, positions: Dict[int, Tuple[int, int]]
    ) -> Tuple[int, set]:
        """Boundary problems, plus the elements involved in them."""
        problems = 0
        involved: set = set()
        frames: List[Rect] = []
        member_sets: List[set] = []
        for members in self.boundaries:
            if not members:
                continue
            frame = self._frame(members, positions)
            frames.append(frame)
            member_sets.append(set(members))
            for element_id in self.node_of:
                if element_id in member_sets[-1]:
                    continue
                if _intersects(frame, self._cell_of(element_id, positions)):
                    problems += 1
                    involved.add(self.node_of[element_id])

        for index, frame in enumerate(frames):
            for other in range(index + 1, len(frames)):
                if _intersects(frame, frames[other]):
                    problems += 1
                    for members in (member_sets[index], member_sets[other]):
                        involved.update(self.node_of[element_id] for element_id in members)
        return problems, involved

    def boundaries_ok(self, positions: Dict[int, Tuple[int, int]]) -> bool:
        """Would every boundary still be contiguous and free of foreign elements?"""
        for members in self.boundaries:
            ranks: Dict[int, List[int]] = defaultdict(list)
            for element_id in members:
                row, column = positions[self.node_of[element_id]]
                rank, slot = (column, row) if self.by_column else (row, column)
                ranks[rank].append(slot)
            for slots in ranks.values():
                slots.sort()
                if slots != list(range(slots[0], slots[0] + len(slots))):
                    return False
        problems, _ = self._boundary_state(positions)
        return problems == 0

    def _straightness(self, positions: Dict[int, Tuple[int, int]]) -> int:
        """Penalise relations that are neither horizontal nor vertical.

        A diagonal costs 3; one that spans more than one row *and* more than one
        column costs 6, because a reader loses it among the boxes it passes.
        """
        total = 0
        for source, target in self.relations:
            source_row, source_column = positions[self.node_of[source]]
            target_row, target_column = positions[self.node_of[target]]
            rows = abs(source_row - target_row)
            columns = abs(source_column - target_column)
            if rows and columns:
                total += (
                    LONG_DIAGONAL_WEIGHT
                    if rows > 1 and columns > 1
                    else DIAGONAL_WEIGHT
                )
        return total

    def _width_penalty(self, positions: Dict[int, Tuple[int, int]]) -> int:
        """Penalise columns past the portrait limit, or mismatch against a slide region."""
        columns = len({column for _, column in positions.values()})
        if self.region is None:
            return max(0, columns - MAX_SCORED_COLUMNS) * WIDTH_WEIGHT
        rows = len({row for row, _ in positions.values()})
        region_w = max(120.0, float(self.region[0]))
        region_h = max(80.0, float(self.region[1]))
        cell_w, gap_x, cell_h, gap_y = (
            (124.0, 40.0, 84.0, 34.0) if self.is_cloud else (CELL_W, GAP_X, CELL_H, GAP_Y)
        )
        est_w = max(1, columns) * cell_w + max(0, columns - 1) * gap_x + 2 * MARGIN
        est_h = max(1, rows) * cell_h + max(0, rows - 1) * gap_y + 2 * MARGIN
        scale = min(region_w / est_w, region_h / est_h)
        shrink = int(round(max(0.0, 1.0 / scale - 1.0) * 300.0)) if scale > 0 else 1000
        aspect_gap = abs(math.log((est_w / est_h) / (region_w / region_h)))
        return shrink + int(round(aspect_gap * 40.0))

    def _frame_penalty(self, positions: Dict[int, Tuple[int, int]]) -> int:
        """Relations that enter a frame they do not serve, or strike its label."""
        segments = self._segments(positions)
        total = 0
        for index, (x1, y1, x2, y2) in enumerate(segments):
            source, target = self.relations[index]
            left, right = min(x1, x2), max(x1, x2)
            top, bottom = min(y1, y2), max(y1, y2)
            for boundary_index, members in enumerate(self.boundaries):
                if not members:
                    continue
                frame = self._frame(members, positions)
                if (
                    frame[0] > right
                    or frame[0] + frame[2] < left
                    or frame[1] > bottom
                    or frame[1] + frame[3] < top
                ):
                    continue
                member_set = set(members)
                unneeded_border = (
                    source not in member_set
                    and target not in member_set
                    and _segment_intersects_rect(x1, y1, x2, y2, frame)
                )
                label = self._frame_label(boundary_index, frame)
                struck_label = (
                    label is not None
                    and _segment_intersects_rect(x1, y1, x2, y2, label)
                )
                if unneeded_border or struck_label:
                    total += FRAME_WEIGHT
        return total

    def _frame_label(
        self, boundary_index: int, frame: Rect
    ) -> Optional[Rect]:
        """The small bottom-left rectangle a boundary label is drawn on."""
        size = self.boundary_labels[boundary_index]
        if size is None:
            return None
        width, height = size
        x = frame[0] + 6.0
        y = frame[1] + frame[3] - 6.0 - height
        return (x - 2.0, y - 1.0, width + 4.0, height + 2.0)

    def cost(
        self, positions: Dict[int, Tuple[int, int]], cutoff: Optional[int] = None
    ) -> int:
        """The phase 10 score: visual weight in integer units.

        Crossings and box hits dominate; length, diagonals, width, area and frame
        clashes decide among the readable placements. A boundary problem
        dominates every visual term.
        """
        compact = _compact(positions)
        total = (
            LENGTH_WEIGHT * self._length(compact)
            + AREA_WEIGHT * self._area(compact)
            + self._straightness(compact)
            + self._width_penalty(compact)
        )
        if cutoff is not None and total >= cutoff:
            return cutoff
        total += CROSSING_WEIGHT * len(self._relation_crossings(compact))
        if cutoff is not None and total >= cutoff:
            return cutoff
        total += BOX_HIT_WEIGHT * len(self._crossing_hits(compact))
        if cutoff is not None and total >= cutoff:
            return cutoff
        total += self._frame_penalty(compact)
        if cutoff is not None and total >= cutoff:
            return cutoff
        problems, _ = self._boundary_state(compact)
        return total + BOUNDARY_COST * problems

    def culprits(self, positions: Dict[int, Tuple[int, int]]) -> List[int]:
        """Elements that are an endpoint of a crossing, crossed, or in a boundary problem."""
        compact = _compact(positions)
        nodes: set = set()
        for source, target, crossed in self._crossing_hits(compact):
            nodes.update((self.node_of[source], self.node_of[target], self.node_of[crossed]))
        for first, second in self._relation_crossings(compact):
            for source, target in (self.relations[first], self.relations[second]):
                nodes.update((self.node_of[source], self.node_of[target]))
        _, involved = self._boundary_state(compact)
        nodes.update(involved)
        return sorted(nodes)


def _repair(
    positions: Dict[int, Tuple[int, int]], plan: _Plan
) -> Dict[int, Tuple[int, int]]:
    """Slide crossing and boundary culprits along their own rank while the score falls.

    Moving an element to another rank would break the layering the candidates
    chose, so the repair only tries free cells in the element's rank.
    """
    cost = plan.cost(positions)
    budget = REPAIR_EVALUATIONS
    for _ in range(REPAIR_ROUNDS):
        moved = False
        for node in plan.culprits(positions):
            occupied = set(positions.values())
            rows = [row for row, _ in positions.values()]
            columns = [column for _, column in positions.values()]
            best_cost = cost
            best_positions: Optional[Dict[int, Tuple[int, int]]] = None
            row, column = positions[node]
            if plan.by_column:
                candidates = (
                    (other, column)
                    for other in range(max(min(rows), row - 3), min(max(rows), row + 3) + 1)
                )
            else:
                candidates = (
                    (row, other)
                    for other in range(
                        max(min(columns), column - 3), min(max(columns), column + 3) + 1
                    )
                )
            for cell in candidates:
                if budget <= 0:
                    return best_positions or positions
                if cell in occupied:
                    continue
                budget -= 1
                candidate = dict(positions)
                candidate[node] = cell
                if not plan.boundaries_ok(candidate):
                    continue
                candidate_cost = plan.cost(candidate, cutoff=best_cost)
                if candidate_cost < best_cost:
                    best_cost = candidate_cost
                    best_positions = candidate
            if best_positions is not None:
                positions = best_positions
                cost = best_cost
                moved = True
        if not moved:
            break
    return positions
