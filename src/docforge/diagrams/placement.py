"""Suggested grid placement (diagrams phase 16 R1–R2).

A ``layout: grid`` diagram may leave elements without ``at``. This module
places them with the flow convention: inputs first, the main line in path
order, support elements under the element they hang off, and external systems
in one row under everything. Frames (deployment nodes, C4 boundaries) are laid
out recursively as blocks, so every frame stays a rectangle that holds only
its own members. Elements with ``at`` never move; the others are kept clear of
them.

The work is done left to right; ``direction: TB`` (when the author wrote it)
transposes the result, so the inputs sit on top.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

from docforge.diagrams.model import DiagramError, element_span

ROLES = ("input", "main", "support", "external")
MAX_SWEEPS = 8

Cell = Tuple[int, int]


@dataclass
class _Block:
    """A laid-out member: its elements' cells relative to the block's top left."""

    cells: Dict[str, Cell]
    spans: Dict[str, Tuple[int, int]]
    width: int
    height: int


@dataclass
class _Member:
    id: str
    block: _Block
    role: str = "main"
    elements: Set[str] = field(default_factory=set)


def needs_placement(diagram) -> bool:
    """True for a ``layout: grid`` C4 or deployment diagram with an unplaced element."""
    if getattr(diagram, "layout", None) != "grid":
        return False
    if getattr(diagram, "type", "") not in (
        "deployment",
        "c4-context",
        "c4-container",
        "c4-component",
    ):
        return False
    return any(element.at is None for element in diagram.elements)


def complete_grid(diagram):
    """Return the diagram with an ``at`` on every element (phase 16 R1)."""
    if not needs_placement(diagram):
        return diagram
    positions = suggest_positions(diagram)
    elements = [
        element
        if element.at is not None
        else element.model_copy(update={"at": list(positions[element.id])})
        for element in diagram.elements
    ]
    explicit = getattr(diagram, "_direction_explicit", False)
    placed = diagram.model_copy(update={"elements": elements})
    placed._direction_explicit = explicit
    placed._room = True
    return placed


# Roles


def _relation_pairs(diagram) -> List[Tuple[str, str]]:
    ids = {element.id for element in diagram.elements}
    return [
        (relation.from_, relation.to)
        for relation in diagram.relations
        if relation.from_ != relation.to
        and relation.from_ in ids
        and relation.to in ids
    ]


def element_roles(diagram) -> Dict[str, str]:
    """The role of every element: the author's ``role`` or the inferred one.

    Only the two roles that hold across frames are inferred here: an element
    that only starts relations is an ``input`` and an ``external: true``
    element is ``external`` (unless it only starts relations). ``main`` and
    ``support`` depend on the frame level and are decided while laying out.
    """
    pairs = _relation_pairs(diagram)
    incoming = {element.id: 0 for element in diagram.elements}
    outgoing = {element.id: 0 for element in diagram.elements}
    for source, target in pairs:
        outgoing[source] += 1
        incoming[target] += 1
    roles: Dict[str, str] = {}
    for element in diagram.elements:
        explicit = getattr(element, "role", None)
        if explicit:
            roles[element.id] = explicit
        elif outgoing[element.id] and not incoming[element.id]:
            roles[element.id] = "input"
        elif element.external:
            roles[element.id] = "external"
        else:
            roles[element.id] = "main"
    return roles


# Layout


def _containers(diagram) -> Dict[str, object]:
    entries = getattr(diagram, "nodes", None)
    if entries is None:
        entries = getattr(diagram, "boundaries", ())
    return {entry.id: entry for entry in entries}


def _root_members(diagram, containers) -> List[str]:
    nested: Set[str] = set()
    for container in containers.values():
        nested.update(container.contains)
    members = [element.id for element in diagram.elements if element.id not in nested]
    members.extend(cid for cid in containers if cid not in nested)
    return members


class _Placer:
    def __init__(self, diagram, transpose: bool, sweep: bool = True) -> None:
        self.diagram = diagram
        self.transpose = transpose
        self.sweep = sweep
        self.containers = _containers(diagram)
        self.element_ids = {element.id for element in diagram.elements}
        self.elements = {element.id: element for element in diagram.elements}
        self.roles = element_roles(diagram)
        self.pairs = _relation_pairs(diagram)
        self.contains = {cid: list(c.contains) for cid, c in self.containers.items()}

    # Blocks

    def block(self, member_id: str, stack: Tuple[str, ...] = ()) -> _Member:
        if member_id in self.element_ids:
            rows, columns = element_span(self.elements[member_id])
            if self.transpose:
                rows, columns = columns, rows
            block = _Block({member_id: (0, 0)}, {member_id: (rows, columns)}, columns, rows)
            return _Member(member_id, block, self.roles[member_id], {member_id})
        container = self.containers.get(member_id)
        if container is None:
            raise DiagramError(f"unknown element or frame '{member_id}'")
        if member_id in stack:
            raise DiagramError(f"frame '{member_id}' contains itself through a cycle")
        members = [self.block(child, stack + (member_id,)) for child in self.contains[member_id]]
        block = self.arrange(members, external_row=False)
        elements: Set[str] = set()
        for member in members:
            elements |= member.elements
        roles = {self.roles[element] for element in elements}
        role = roles.pop() if len(roles) == 1 and roles <= {"input", "external"} else "main"
        return _Member(member_id, block, role, elements)

    # One level

    def _links(self, members: Sequence[_Member]) -> List[Tuple[int, int]]:
        owner: Dict[str, int] = {}
        for index, member in enumerate(members):
            for element in member.elements:
                owner[element] = index
        links: List[Tuple[int, int]] = []
        for source, target in self.pairs:
            first, second = owner.get(source), owner.get(target)
            if first is None or second is None or first == second:
                continue
            links.append((first, second))
        return links

    def arrange(self, members: List[_Member], external_row: bool) -> _Block:
        count = len(members)
        links = self._links(members)
        externals = [
            index
            for index, member in enumerate(members)
            if member.role == "external" and external_row
        ]
        external_set = set(externals)
        core = [index for index in range(count) if index not in external_set]

        neighbours: Dict[int, Set[int]] = {index: set() for index in range(count)}
        incoming: Dict[int, Set[int]] = {index: set() for index in range(count)}
        outgoing: Dict[int, Set[int]] = {index: set() for index in range(count)}
        for source, target in links:
            neighbours[source].add(target)
            neighbours[target].add(source)
            outgoing[source].add(target)
            incoming[target].add(source)

        core_set = set(core)
        ranks = self._ranks(core, incoming, outgoing, members)

        # Support members: a leaf (one core neighbour, not a pure source) under
        # that neighbour, when the neighbour has two or more leaves, or when
        # the leaf is off the main line (its rank is not past the neighbour's).
        anchors: Dict[int, int] = {}
        leaves: Dict[int, List[int]] = {}
        for index in core:
            role = members[index].role
            if role in ("input", "main") and getattr(
                self.elements.get(members[index].id), "role", None
            ):
                continue
            core_neighbours = neighbours[index] & core_set
            if role == "input" or len(core_neighbours) != 1:
                continue
            if not incoming[index] and outgoing[index]:
                continue  # a pure source starts the line
            (anchor,) = core_neighbours
            leaves.setdefault(anchor, []).append(index)
        for anchor, children in leaves.items():
            explicit = [c for c in children if members[c].role == "support"]
            if len(children) >= 2 or explicit:
                for child in children:
                    if child == anchor or anchors.get(anchor) == child:
                        continue
                    anchors[child] = anchor
        for index in core:
            if members[index].role == "support" and index not in anchors:
                core_neighbours = sorted(neighbours[index] & core_set)
                if core_neighbours:
                    anchors[index] = core_neighbours[0]
        # A support chain must end at a main member.
        for index in list(anchors):
            seen = {index}
            anchor = anchors[index]
            while anchor in anchors:
                if anchors[anchor] in seen:
                    del anchors[index]
                    break
                seen.add(anchor)
                anchor = anchors[anchor]

        main = [index for index in core if index not in anchors]
        by_rank: Dict[int, List[int]] = {}
        for index in main:
            by_rank.setdefault(ranks[index], []).append(index)
        order = sorted(by_rank)
        columns = [by_rank[rank] for rank in order]
        children: Dict[int, List[int]] = {}
        for index in core:
            if index in anchors:
                children.setdefault(anchors[index], []).append(index)

        if self.sweep:
            positions = self._optimise(columns, members, children)
        else:
            positions = self._layout(columns, members, children, None)

        height = max(
            (positions[index][0] + members[index].block.height for index in positions),
            default=0,
        )
        width = max(
            (positions[index][1] + members[index].block.width for index in positions),
            default=0,
        )
        if externals:
            centres = self._external_targets(
                externals, neighbours, positions, members, height
            )
            if self.sweep:
                externals = sorted(externals, key=lambda index: (centres[index], index))
            column = 0
            for index in externals:
                column = max(column, int(round(centres[index])))
                positions[index] = (height, column)
                column += members[index].block.width
            width = max(
                width,
                max(positions[index][1] + members[index].block.width for index in externals),
            )
            height += max(members[index].block.height for index in externals)

        cells: Dict[str, Cell] = {}
        spans: Dict[str, Tuple[int, int]] = {}
        for index, member in enumerate(members):
            offset_y, offset_x = positions[index]
            for element, (row, column) in member.block.cells.items():
                cells[element] = (offset_y + row, offset_x + column)
            spans.update(member.block.spans)
        return _Block(cells, spans, max(1, width), max(1, height))

    def _stack(self, index, x, y, width, positions, members, children):
        """Place a member, then its support members in the row below it.

        The first support sits straight under the member, the others to its
        right in the same row, so that each one gets its own straight or
        one-bend line from the member above. A support's own supports go
        under it in the same way.
        """
        positions[index] = (y, x)
        width = max(width, members[index].block.width)
        y += members[index].block.height
        kids = children.get(index, ())
        if not kids:
            return y, width
        column = x
        bottom = y
        for child in kids:
            child_bottom, child_width = self._stack(
                child, column, y, 0, positions, members, children
            )
            column += child_width
            bottom = max(bottom, child_bottom)
        return bottom, max(width, column - x)

    def _ranks(self, core, incoming, outgoing, members) -> Dict[int, int]:
        """Longest path from the sources, with back edges ignored (cycle safe)."""
        core_set = set(core)
        forced = {index for index in core if members[index].role == "input"}
        sources = [
            index
            for index in core
            if index in forced or not (incoming[index] & core_set)
        ]
        if not sources and core:
            sources = [core[0]]
        state: Dict[int, int] = {}
        order: List[int] = []
        dag: Dict[int, List[int]] = {index: [] for index in core}

        def visit(start: int) -> None:
            stack = [(start, iter(sorted(outgoing[start] & core_set)))]
            state[start] = 1
            while stack:
                node, successors = stack[-1]
                advanced = False
                for successor in successors:
                    if successor in forced:
                        continue
                    if state.get(successor) == 1:
                        continue  # a back edge closes a cycle
                    dag[node].append(successor)
                    if successor not in state:
                        state[successor] = 1
                        stack.append((successor, iter(sorted(outgoing[successor] & core_set))))
                        advanced = True
                        break
                if not advanced:
                    state[node] = 2
                    order.append(node)
                    stack.pop()

        for source in sources:
            if source not in state:
                visit(source)
        for index in core:
            if index not in state:
                visit(index)
        ranks = {index: 0 for index in core}
        for node in reversed(order):
            for successor in dag[node]:
                ranks[successor] = max(ranks[successor], ranks[node] + 1)
        return ranks

    # Coordinates and ordering (R2)

    def _layout(self, columns, members, children, tops) -> Dict[int, Cell]:
        """Cells for every core member: columns left to right, units stacked.

        ``tops`` gives a wanted top row per unit (a member and its supports);
        a unit never goes above the bottom of the unit before it.
        """
        positions: Dict[int, Cell] = {}
        x = 0
        for column in columns:
            y = 0
            width = 0
            for index in column:
                wanted = tops.get(index, y) if tops else y
                y = max(y, wanted)
                y, width = self._stack(index, x, y, width, positions, members, children)
            x += width
        return positions

    def _element_cells(self, positions, members) -> Dict[str, Cell]:
        cells: Dict[str, Cell] = {}
        for index, (offset_y, offset_x) in positions.items():
            for element, (row, column) in members[index].block.cells.items():
                cells[element] = (offset_y + row, offset_x + column)
        return cells

    def _unit_elements(self, index, members, children) -> Set[str]:
        found = set(members[index].elements)
        for child in children.get(index, ()):
            found |= self._unit_elements(child, members, children)
        return found

    def _coordinates(self, columns, members, children) -> Dict[int, Cell]:
        """Median alignment: each unit moves down to line up with its partners."""
        tops: Dict[int, int] = {}
        positions = self._layout(columns, members, children, None)
        units = {
            index: self._unit_elements(index, members, children)
            for column in columns
            for index in column
        }
        for sweep in range(4):
            cells = self._element_cells(positions, members)
            order = range(len(columns)) if sweep % 2 == 0 else range(len(columns) - 1, -1, -1)
            for position in order:
                for index in columns[position]:
                    top = positions[index][0]
                    wanted: List[int] = []
                    for source, target in self.pairs:
                        if source in units[index] and target not in units[index]:
                            own, other = source, target
                        elif target in units[index] and source not in units[index]:
                            own, other = target, source
                        else:
                            continue
                        if own not in cells or other not in cells:
                            continue
                        if cells[other][1] == cells[own][1]:
                            continue  # a partner in the same column does not pull
                        wanted.append(top + cells[other][0] - cells[own][0])
                    if wanted:
                        wanted.sort()
                        tops[index] = max(0, wanted[(len(wanted) - 1) // 2])
                positions = self._layout(columns, members, children, tops)
        return positions

    def _cost(self, positions, members) -> int:
        cells = self._element_cells(positions, members)
        spans: Dict[str, Tuple[int, int]] = {}
        for member in members:
            spans.update(member.block.spans)
        return layout_cost(self.pairs, cells, spans)

    def _polish(self, cells: Dict[str, Cell], spans) -> Dict[str, Cell]:
        """Swap two elements of the same frame (and the same role) while it helps.

        Frames are laid out one level at a time, so the order inside a frame
        cannot see the lines that leave it; this last pass sees every line.
        Swapping two members of one innermost frame keeps every frame whole.
        """
        parent: Dict[str, Optional[str]] = {element: None for element in cells}
        for container_id, container in self.containers.items():
            for member in container.contains:
                if member in parent:
                    parent[member] = container_id
        groups: Dict[Tuple[Optional[str], str, Tuple[int, int]], List[str]] = {}
        for element in cells:
            role = self.roles[element] if parent[element] is None else "inner"
            groups.setdefault((parent[element], role, spans[element]), []).append(element)
        cells = dict(cells)
        cost = layout_cost(self.pairs, cells, spans)
        for _ in range(MAX_SWEEPS):
            improved = False
            for members in groups.values():
                for first in range(len(members)):
                    for second in range(first + 1, len(members)):
                        a, b = members[first], members[second]
                        cells[a], cells[b] = cells[b], cells[a]
                        trial = layout_cost(self.pairs, cells, spans)
                        if trial < cost:
                            cost = trial
                            improved = True
                        else:
                            cells[a], cells[b] = cells[b], cells[a]
            if not improved or cost == 0:
                break
        return cells

    def _optimise(self, columns, members, children) -> Dict[int, Cell]:
        """Local search from a few starting orders; the cheapest layout wins.

        Each start is improved by swapping neighbours inside a rank column
        while the cost goes down. The document order is the first start, so
        ties keep the author's order.
        """
        starts = [[list(column) for column in columns]]
        starts.append([list(reversed(column)) for column in columns])
        best_positions: Optional[Dict[int, Cell]] = None
        best_cost = None
        for start in starts:
            positions, cost = self._descend(start, members, children)
            if best_cost is None or cost < best_cost:
                best_positions, best_cost = positions, cost
        return best_positions or {}

    def _descend(self, columns, members, children):
        columns = [list(column) for column in columns]
        best_positions = self._coordinates(columns, members, children)
        best_cost = self._cost(best_positions, members)
        for _ in range(MAX_SWEEPS):
            improved = False
            for position, column in enumerate(columns):
                for slot in range(len(column) - 1):
                    trial = [list(item) for item in columns]
                    trial[position][slot], trial[position][slot + 1] = (
                        trial[position][slot + 1],
                        trial[position][slot],
                    )
                    positions = self._coordinates(trial, members, children)
                    cost = self._cost(positions, members)
                    if cost < best_cost:
                        columns, best_positions, best_cost = trial, positions, cost
                        improved = True
            if not improved or best_cost == 0:
                break
        return best_positions, best_cost

    def _external_targets(
        self, externals, neighbours, positions, members, height
    ) -> Dict[int, float]:
        """The column under the cells an external member links to.

        With one linked cell, the nearest column whose cells below it are free
        is taken, so that the line drops straight (or with one bend) instead
        of detouring round a support element.
        """
        cells: Dict[str, Cell] = {}
        occupied: Set[Cell] = set()
        for index, (offset_y, offset_x) in positions.items():
            block = members[index].block
            for element, (row, column) in block.cells.items():
                cell = (offset_y + row, offset_x + column)
                cells[element] = cell
                rows, columns = block.spans[element]
                for dy in range(rows):
                    for dx in range(columns):
                        occupied.add((cell[0] + dy, cell[1] + dx))
        targets: Dict[int, float] = {}
        for position, index in enumerate(externals):
            linked: List[Cell] = []
            for source, target in self.pairs:
                if source in members[index].elements and target in cells:
                    linked.append(cells[target])
                elif target in members[index].elements and source in cells:
                    linked.append(cells[source])
            if not linked:
                targets[index] = float(position)
                continue
            if len(linked) == 1:
                row, column = linked[0]
                rows = self._span_rows(linked[0], cells)
                # Rightwards first: past the last column the drop is always
                # clear, and a line to the left would run back under the
                # frames it came through.
                for candidate in range(column, column + 9):
                    if all((r, candidate) not in occupied for r in range(row + rows, height)):
                        targets[index] = float(candidate)
                        break
                if index in targets:
                    continue
            targets[index] = sum(c for _, c in linked) / len(linked)
        return targets

    def _span_rows(self, cell: Cell, cells: Dict[str, Cell]) -> int:
        for element, found in cells.items():
            if found == cell:
                rows, columns = element_span(self.elements[element])
                return columns if self.transpose else rows
        return 1

    def _straighten(self, cells: Dict[str, Cell], spans) -> Dict[str, Cell]:
        """Line up an element outside every frame with its only partner.

        An input (or an external) linked to one element moves to that
        element's row (column for the external row) when the cell is free and
        outside every frame, so its line is straight.
        """
        framed: Set[str] = set()
        for order in self.contains.values():
            framed.update(order)
        partners: Dict[str, Set[str]] = {}
        for source, target in self.pairs:
            partners.setdefault(source, set()).add(target)
            partners.setdefault(target, set()).add(source)
        cells = dict(cells)

        def frame_boxes() -> List[Tuple[int, int, int, int]]:
            boxes = []
            for container_id in self.containers:
                inside = [cells[e] for e in self._frame_elements(container_id) if e in cells]
                if inside:
                    boxes.append(
                        (
                            min(r for r, _ in inside),
                            min(c for _, c in inside),
                            max(r for r, _ in inside),
                            max(c for _, c in inside),
                        )
                    )
            return boxes

        for element in list(cells):
            if element in framed or spans[element] != (1, 1):
                continue
            linked = partners.get(element, set())
            if len(linked) != 1:
                continue
            (partner,) = linked
            row, column = cells[element]
            if self.roles[element] == "external":
                wanted = (row, cells[partner][1])
            else:
                wanted = (cells[partner][0], column)
            if wanted == (row, column):
                continue
            if any(cell == wanted for other, cell in cells.items() if other != element):
                continue
            if any(
                box[0] <= wanted[0] <= box[2] and box[1] <= wanted[1] <= box[3]
                for box in frame_boxes()
            ):
                continue
            trial = dict(cells)
            trial[element] = wanted
            if layout_cost(self.pairs, trial, spans) <= layout_cost(self.pairs, cells, spans):
                cells = trial
        return cells

    def _frame_elements(self, container_id: str, stack: Tuple[str, ...] = ()) -> Set[str]:
        found: Set[str] = set()
        if container_id in stack:
            return found
        for member in self.contains.get(container_id, ()):
            if member in self.containers:
                found |= self._frame_elements(member, stack + (container_id,))
            else:
                found.add(member)
        return found

    def _place_once(self, roots: List[str]) -> Tuple[Dict[str, Cell], Dict[str, Tuple[int, int]]]:
        members = [self.block(member) for member in roots]
        block = self.arrange(members, external_row=True)
        cells = dict(block.cells)
        if self.sweep:
            cells = self._polish(cells, block.spans)
        return cells, block.spans

    def place(self) -> Dict[str, Cell]:
        roots = _root_members(self.diagram, self.containers)
        original = {cid: list(order) for cid, order in self.contains.items()}
        cells, spans = self._place_once(roots)
        if self.sweep:
            # Frames are laid out from their declared order; a reversed start
            # reaches layouts the swaps alone cannot. The cheapest one wins,
            # and the declared order wins ties.
            best = layout_cost(self.pairs, cells, spans)
            self.contains = {cid: list(reversed(order)) for cid, order in original.items()}
            trial, trial_spans = self._place_once(list(reversed(roots)))
            cost = layout_cost(self.pairs, trial, trial_spans)
            if cost < best:
                cells, spans = trial, trial_spans
            self.contains = original
            cells = self._straighten(cells, spans)
        if self.transpose:
            cells = {element: (column, row) for element, (row, column) in cells.items()}
        return cells


def layout_cost(pairs, cells, spans) -> int:
    """How a grid would route: crossings, plus 2 for each line through a box.

    Each line is modelled as the router draws it on a grid: straight when its
    ends share a row or column, else one of the two one-bend paths, the one
    that passes through fewer boxes.
    """
    boxes = {
        element: (row, column, row + spans[element][0], column + spans[element][1])
        for element, (row, column) in cells.items()
    }

    def centre(element: str) -> Tuple[float, float]:
        top, left, bottom, right = boxes[element]
        return ((left + right) / 2.0, (top + bottom) / 2.0)

    def hits(path, ends) -> int:
        count = 0
        for element, box in boxes.items():
            if element in ends:
                continue
            if any(_segment_hits_box(p, q, box) for p, q in zip(path, path[1:])):
                count += 1
        return count

    routes = []
    total = 0
    for source, target in pairs:
        if source not in boxes or target not in boxes:
            continue
        start, end = centre(source), centre(target)
        if start[0] == end[0] or start[1] == end[1]:
            options = [[start, end]]
        else:
            options = [[start, (end[0], start[1]), end], [start, (start[0], end[1]), end]]
        scored = [(hits(path, (source, target)), index, path) for index, path in enumerate(options)]
        best_hits, _, best = min(scored)
        total += 2 * best_hits
        routes.append((source, target, best))
    for first in range(len(routes)):
        a = routes[first]
        for second in range(first + 1, len(routes)):
            b = routes[second]
            if {a[0], a[1]} & {b[0], b[1]}:
                continue
            for p1, p2 in zip(a[2], a[2][1:]):
                if any(_segments_cross(p1, p2, q1, q2) for q1, q2 in zip(b[2], b[2][1:])):
                    total += 1
                    break
    return total


def _transposes(diagram) -> bool:
    return bool(getattr(diagram, "_direction_explicit", False)) and diagram.direction == "TB"


def suggest_positions(diagram, *, sweep: bool = True) -> Dict[str, Cell]:
    """A cell for every element; elements with ``at`` keep theirs."""
    placer = _Placer(diagram, _transposes(diagram), sweep=sweep)
    suggested = placer.place()
    pinned = {
        element.id: (int(element.at[0]), int(element.at[1]))
        for element in diagram.elements
        if element.at is not None
    }
    if not pinned:
        return suggested
    return _merge_pins(diagram, suggested, pinned)


def _merge_pins(diagram, suggested: Dict[str, Cell], pinned: Dict[str, Cell]) -> Dict[str, Cell]:
    """Keep pinned cells; move a suggested element only when it collides."""
    containers = _containers(diagram)
    groups: Dict[str, Set[str]] = {}

    def members_of(container_id: str, stack: Tuple[str, ...] = ()) -> Set[str]:
        if container_id in groups:
            return groups[container_id]
        found: Set[str] = set()
        container = containers.get(container_id)
        if container is None or container_id in stack:
            return found
        for member in container.contains:
            if member in containers:
                found |= members_of(member, stack + (container_id,))
            else:
                found.add(member)
        groups[container_id] = found
        return found

    for container_id in containers:
        members_of(container_id)
    spans = {element.id: element_span(element) for element in diagram.elements}

    def blocks(element_id: str, cell: Cell) -> Iterable[Cell]:
        rows, columns = spans[element_id]
        for row in range(cell[0], cell[0] + rows):
            for column in range(cell[1], cell[1] + columns):
                yield (row, column)

    placed: Dict[str, Cell] = dict(pinned)
    taken: Dict[Cell, str] = {}
    for element_id, cell in pinned.items():
        for item in blocks(element_id, cell):
            taken[item] = element_id

    def frames_valid() -> bool:
        boxes: Dict[str, Tuple[int, int, int, int]] = {}
        for container_id, members in groups.items():
            cells = [c for m in members if m in placed for c in blocks(m, placed[m])]
            if not cells:
                continue
            rows = [c[0] for c in cells]
            cols = [c[1] for c in cells]
            box = (min(rows), min(cols), max(rows), max(cols))
            boxes[container_id] = box
            for element_id, cell in placed.items():
                if element_id in members:
                    continue
                for row, column in blocks(element_id, cell):
                    if box[0] <= row <= box[2] and box[1] <= column <= box[3]:
                        return False
        return True

    order = [element.id for element in diagram.elements if element.id not in pinned]
    for element_id in order:
        start = suggested[element_id]
        found: Optional[Cell] = None
        for radius in range(0, 40):
            ring = sorted(
                {
                    (start[0] + dr, start[1] + dc)
                    for dr in range(-radius, radius + 1)
                    for dc in (radius - abs(dr), -(radius - abs(dr)))
                    if start[0] + dr >= 0 and start[1] + dc >= 0
                },
                key=lambda cell: (abs(cell[0] - start[0]), cell[0], cell[1]),
            )
            for cell in ring:
                if any(item in taken for item in blocks(element_id, cell)):
                    continue
                placed[element_id] = cell
                if frames_valid():
                    found = cell
                    break
                del placed[element_id]
            if found is not None:
                break
        if found is None:
            raise DiagramError(
                f"element '{element_id}' cannot be placed around the pinned elements; "
                "give it an 'at' or move the pinned ones"
            )
        for item in blocks(element_id, found):
            taken[item] = element_id
    return placed


def _segments_cross(p1, p2, q1, q2) -> bool:
    def orient(a, b, c) -> float:
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    d1, d2 = orient(q1, q2, p1), orient(q1, q2, p2)
    d3, d4 = orient(p1, p2, q1), orient(p1, p2, q2)
    return d1 * d2 < 0 and d3 * d4 < 0


def _segment_hits_box(p1, p2, box) -> bool:
    """True when the segment passes through the inside of a cell box."""
    top, left, bottom, right = box
    inner = (left + 0.2, top + 0.2, right - 0.2, bottom - 0.2)
    for step in range(1, 40):
        t = step / 40.0
        x = p1[0] + (p2[0] - p1[0]) * t
        y = p1[1] + (p2[1] - p1[1]) * t
        if inner[0] < x < inner[2] and inner[1] < y < inner[3]:
            return True
    return False


# --suggest: write the computed cells into the author's text


def suggested_source(source: str) -> Tuple[str, List[str]]:
    """The block text with an ``at`` added to every element the tool placed.

    Only ``at`` entries are inserted: comments, key order and flow or block
    style stay as written. Returns the new text and the ids that got an
    ``at``. A block that needs no placement comes back unchanged.
    """
    import yaml

    from docforge.diagrams.model import parse_diagram

    diagram = parse_diagram(source)
    root = yaml.compose(source)
    if root is None or not isinstance(root, yaml.MappingNode):
        return source, []
    elements_node = None
    for key, value in root.value:
        if getattr(key, "value", None) == "elements" and isinstance(value, yaml.SequenceNode):
            elements_node = value
    if elements_node is None:
        return source, []
    cells = {element.id: element.at for element in diagram.elements}
    edits: List[Tuple[int, str]] = []
    placed: List[str] = []
    for item in elements_node.value:
        if not isinstance(item, yaml.MappingNode):
            continue
        keys = {getattr(key, "value", None): value for key, value in item.value}
        if "at" in keys or "id" not in keys:
            continue
        element_id = keys["id"].value
        cell = cells.get(element_id)
        if cell is None:
            continue
        text = f"at: [{cell[0]}, {cell[1]}]"
        if item.flow_style:
            # ``{id: a, ...}``: insert before the closing brace.
            end = item.end_mark.index - 1
            while end > 0 and source[end] != "}":
                end -= 1
            edits.append((end, f", {text}"))
        else:
            id_key = next(key for key, _ in item.value if key.value == "id")
            id_value = keys["id"]
            line_end = source.find("\n", id_value.end_mark.index)
            if line_end == -1:
                line_end = len(source)
            indent = " " * id_key.start_mark.column
            edits.append((line_end, f"\n{indent}{text}"))
        placed.append(element_id)
    for index, text in sorted(edits, reverse=True):
        source = source[:index] + text + source[index:]
    return source, placed
