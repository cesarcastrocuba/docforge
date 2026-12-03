"""Room for pills and line lengths (diagrams phase 16 R6).

A technology pill that finds no free spot usually sits on a run that is too
short. Before reporting it, the tool widens the gap of the grid track that run
crosses, as an author would with ``row_gaps``/``column_gaps``. A relation's
``length: short | medium | long`` asks for a minimum length of its longest run
in the same way. Diagrams that use a phase 16 field or technology pills get
this pass; it changes a figure only when a pill finds no free spot.
"""

from __future__ import annotations

import math
from typing import Callable, Dict, List, Optional, Tuple

LENGTHS = {"short": 0.0, "medium": 24.0, "long": 56.0}
# Extra room around a pill on its run.
PILL_MARGIN = 4.0
# The most a pill may add to one gap; ``length`` asks are the author's own.
PILL_GAP_CAP = 48.0
MAX_PASSES = 5
# Widenings of one axis before trying the other; four reach the gap cap.
TRIES_PER_AXIS = 4
# The smallest share of its printed size a figure keeps when pills widen it.
PILL_SHRINK_FLOOR = 0.9


def room_applies(diagram) -> bool:
    """True for a C4 or deployment grid that uses a phase 16 field."""
    if not hasattr(diagram, "elements") or not hasattr(diagram, "row_gaps"):
        return False
    if getattr(diagram, "_room", False):
        return True
    if any(
        getattr(diagram, name, None)
        for name in ("min_text", "pills", "port_key")
    ) or getattr(diagram, "key", None) == "auto":
        return True
    if getattr(diagram, "spacing", None) == "auto":
        return True  # phase 18 R3: gaps sized from what crosses them
    if getattr(diagram, "relation_labels", None) == "technology":
        # A pill with no free spot (one that would cover an arrowhead, say)
        # widens its gap; a figure whose pills all fit is drawn unchanged.
        return True
    if any(getattr(element, "role", None) for element in diagram.elements):
        return True
    return any(getattr(r, "length", None) for r in getattr(diagram, "relations", ()))


def _runs(line) -> List[Tuple[Tuple[float, float], Tuple[float, float]]]:
    points = [(line.x1, line.y1), *list(line.points or ()), (line.x2, line.y2)]
    return [(points[i], points[i + 1]) for i in range(len(points) - 1)]


def _longest_run(line):
    best = None
    for start, end in _runs(line):
        length = math.hypot(end[0] - start[0], end[1] - start[1])
        if best is None or length > best[0]:
            best = (length, start, end)
    return best


def _track(axis: str, source_cell, target_cell) -> Optional[int]:
    """The grid track whose gap a run along ``axis`` crosses between two cells."""
    index = 0 if axis == "row" else 1
    first, second = source_cell[index], target_cell[index]
    if first == second:
        return None
    return max(first, second)


def room_requests(
    diagram, scene, tried=None
) -> Tuple[Dict[int, float], Dict[int, float], Dict[int, float], Dict[int, float]]:
    """Points to add before rows and columns: (pill rows, pill columns, length rows, length columns).

    ``tried`` holds the (source, target, axis) a pill already widened without
    finding a spot; the next pass widens its other axis, since the run may be
    blocked by a parallel line rather than too short.
    """
    tried = tried if tried is not None else {}
    cells = {element.id: tuple(element.at) for element in diagram.elements if element.at}
    lines = {}
    for line in scene.lines:
        lines.setdefault((line.source, line.target), line)
    pill_rows: Dict[int, float] = {}
    pill_columns: Dict[int, float] = {}
    length_rows: Dict[int, float] = {}
    length_columns: Dict[int, float] = {}

    def ask(store, track, amount):
        if track is None or amount <= 0:
            return
        store[track] = max(store.get(track, 0.0), amount)

    for pill in scene.pills:
        # A pill beside its line asks for room too: on the line reads better.
        if pill.placed and not getattr(pill, "beside", False):
            continue
        line = lines.get((pill.source, pill.target))
        if line is None or pill.source not in cells or pill.target not in cells:
            continue
        run = _longest_run(line)
        if run is None:
            continue
        length, start, end = run
        vertical = abs(end[0] - start[0]) < abs(end[1] - start[1])
        axis = "row" if vertical else "column"
        if tried.get((pill.source, pill.target, axis), 0) >= TRIES_PER_AXIS or _track(
            axis, cells[pill.source], cells[pill.target]
        ) is None:
            vertical = not vertical
            axis = "row" if vertical else "column"
            if tried.get((pill.source, pill.target, axis), 0) >= TRIES_PER_AXIS:
                continue
        extent = pill.h if vertical else pill.w
        missing = max(PILL_MARGIN * 3, extent + 2 * PILL_MARGIN - length)
        track = _track(axis, cells[pill.source], cells[pill.target])
        if track is None:
            continue
        tried[(pill.source, pill.target, axis)] = tried.get((pill.source, pill.target, axis), 0) + 1
        ask(pill_rows if vertical else pill_columns, track, missing)

    for relation in getattr(diagram, "relations", ()):
        wanted = LENGTHS.get(getattr(relation, "length", None) or "", 0.0)
        if wanted <= 0:
            continue
        line = lines.get((relation.from_, relation.to))
        if line is None or relation.from_ not in cells or relation.to not in cells:
            continue
        run = _longest_run(line)
        if run is None or run[0] >= wanted - 0.5:
            continue
        length, start, end = run
        vertical = abs(end[0] - start[0]) < abs(end[1] - start[1])
        axis = "row" if vertical else "column"
        track = _track(axis, cells[relation.from_], cells[relation.to])
        ask(length_rows if vertical else length_columns, track, wanted - length)
    return pill_rows, pill_columns, length_rows, length_columns


def _with_gaps(diagram, rows: Dict[int, float], columns: Dict[int, float]):
    row_gaps = dict(getattr(diagram, "row_gaps", {}) or {})
    column_gaps = dict(getattr(diagram, "column_gaps", {}) or {})
    for track, amount in rows.items():
        row_gaps[track] = row_gaps.get(track, 0.0) + amount
    for track, amount in columns.items():
        column_gaps[track] = column_gaps.get(track, 0.0) + amount
    copy = diagram.model_copy(update={"row_gaps": row_gaps, "column_gaps": column_gaps})
    for name in ("_direction_explicit", "_plain_boundaries", "_key_notes", "_room"):
        if hasattr(diagram, name):
            setattr(copy, name, getattr(diagram, name))
    return copy


def grow_room(diagram, region, compose: Callable[[object], object], printed=None):
    """Render, widen the gaps the pills and lengths ask for, and render again."""
    return grown(diagram, region, compose, printed)[1]


def grown(diagram, region, compose: Callable[[object], object], printed=None):
    """The diagram with its widened gaps, and its scene."""
    scene = compose(diagram)
    if not getattr(diagram, "elements", None) or any(e.at is None for e in diagram.elements):
        return diagram, scene
    base_size = printed(scene) if (printed and region is not None) else None
    added_rows: Dict[int, float] = {}
    added_columns: Dict[int, float] = {}
    current = diagram
    tried: Dict[Tuple[str, str, str], int] = {}
    for _ in range(MAX_PASSES):
        pill_rows, pill_columns, length_rows, length_columns = room_requests(
            current, scene, tried
        )
        rows = dict(length_rows)
        columns = dict(length_columns)
        for track, amount in pill_rows.items():
            room = PILL_GAP_CAP - added_rows.get(track, 0.0)
            if room > 0:
                rows[track] = max(rows.get(track, 0.0), min(amount, room))
        for track, amount in pill_columns.items():
            room = PILL_GAP_CAP - added_columns.get(track, 0.0)
            if room > 0:
                columns[track] = max(columns.get(track, 0.0), min(amount, room))
        if not rows and not columns:
            break
        trial = _with_gaps(current, rows, columns)
        trial_scene = compose(trial)
        auto = getattr(diagram, "spacing", None) == "auto"
        if base_size is not None and not (length_rows or length_columns) and not auto:
            # Pills take spare room first; they may shrink the printed figure
            # by at most a tenth, enough to clear an arrowhead on a short run.
            if printed(trial_scene) < base_size * PILL_SHRINK_FLOOR - 1e-6:
                break
        for track, amount in rows.items():
            added_rows[track] = added_rows.get(track, 0.0) + amount
        for track, amount in columns.items():
            added_columns[track] = added_columns.get(track, 0.0) + amount
        current, scene = trial, trial_scene
    return current, scene
