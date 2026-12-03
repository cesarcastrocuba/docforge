"""Orthogonal routing for relation lines that would strike a frame header.

A relation between two C4 elements is drawn straight, which reads best when the
line is clean. Inside nested deployment nodes a straight line can run through a
frame's header text, cut a frame corner, or leave and re-enter the same frame.
Those lines are re-routed along axis-aligned tracks, so every frame border is
crossed once and at a right angle, and the header block is never touched.

The router is a small deterministic visibility grid: the candidate tracks come
from the obstacle edges plus a clearance, so the same diagram always produces
the same path. A routed line keeps 8 pt from every box it does not attach to,
never attaches at a corner, and stays out of a frame header's area. A clean line
is never touched.
"""

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, replace
from typing import Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from docforge.diagrams.layout import (
    BORDER_SHADOW_DISTANCE,
    can_radius,
    SceneBox,
    SceneFrame,
    SceneLine,
    frame_border_segments,
    frame_label_rect,
    has_diagonal_segment,
    line_hugs_box_border,
    line_points,
    lines_share_corridor,
    segment_crossing_parameter,
    segment_rect_interval,
)

Rect = Tuple[float, float, float, float]
Point = Tuple[float, float]

# Keep this far from every obstacle, so a routed line never grazes a box or a
# header. The frame borders themselves may be crossed.
CLEARANCE = 8.0
# A routed line must keep this clearance from an element box it does not attach
# to; only the two endpoints may touch a box.
BOX_CLEARANCE = 8.0
# An attachment this close to a box corner reads as a corner attachment.
CORNER_ATTACH_MARGIN = 8.0
# A relation line keeps this margin beside a frame header's text, so it enters
# the frame below the header instead of through the title row next to it.
HEADER_LINE_MARGIN = 12.0
# Tolerance used when testing whether a run lies inside a rectangle: a line on
# an edge is not "through" the shape.
EDGE_TOLERANCE = 0.6
CORNER_ZONE = 12.0
# A line that runs just outside a frame border looks like a second border.
HUG_ZONE = 6.0
HUG_COST = 200.0
# A turn right beside a box is a cramped jog; go around instead.
JOG_COST = 80.0
TURN_COST = 18.0
CROSSING_COST = 30.0
LINE_CROSS_COST = 50.0
CORNER_CROSS_COST = 20.0
ATTACH_COST = 0.8
OTHER_SIDE_COST = 30.0
# An attachment in the outer fifth of a side is close to the corner; keep the
# line in the middle 60 % of the side when the route allows it.
ATTACH_MIDDLE_COST = 60.0
MIDDLE_MIN = 0.2
MIDDLE_MAX = 0.8
# A cylinder cap takes a vertical line anywhere it is still shallow: at 8 % from
# either end the arc is about half the cap radius deep.
CAP_MIN = 0.08
CAP_MAX = 0.92


@dataclass(frozen=True)
class LineDefect:
    """Why a straight relation line has to be re-routed."""

    kind: str
    frame: str = ""


def frame_crossings(frame: SceneFrame, line: SceneLine) -> int:
    """How many times a line crosses a frame's border (a corner counts once)."""
    points = line_points(line)
    crossings: List[Point] = []
    for start, end in zip(points, points[1:]):
        for x1, y1, x2, y2 in frame_border_segments(frame):
            parameter = segment_crossing_parameter(
                start, end, (x1, y1), (x2, y2)
            )
            if parameter is None:
                continue
            point = (
                start[0] + (end[0] - start[0]) * parameter,
                start[1] + (end[1] - start[1]) * parameter,
            )
            if not any(
                abs(point[0] - other[0]) < 0.01 and abs(point[1] - other[1]) < 0.01
                for other in crossings
            ):
                crossings.append(point)
    return len(crossings)


# A crossing is measured away from both segments' ends: two relations that
# share an attachment meet at their box, and a run that stops on another line
# touches it instead of crossing it.
CROSS_EPSILON = 1e-6


def segment_crossing_point(
    first_start: Point, first_end: Point, second_start: Point, second_end: Point
) -> Optional[Point]:
    """Where two segments cut each other in their interiors, or ``None``."""
    first_dx = first_end[0] - first_start[0]
    first_dy = first_end[1] - first_start[1]
    second_dx = second_end[0] - second_start[0]
    second_dy = second_end[1] - second_start[1]
    denominator = first_dx * second_dy - first_dy * second_dx
    if abs(denominator) < 1e-9:
        # Parallel or collinear runs read as one line, never as a crossing.
        return None
    offset_x = second_start[0] - first_start[0]
    offset_y = second_start[1] - first_start[1]
    along_first = (offset_x * second_dy - offset_y * second_dx) / denominator
    along_second = (offset_x * first_dy - offset_y * first_dx) / denominator
    if not (CROSS_EPSILON < along_first < 1 - CROSS_EPSILON):
        return None
    if not (CROSS_EPSILON < along_second < 1 - CROSS_EPSILON):
        return None
    return (
        first_start[0] + along_first * first_dx,
        first_start[1] + along_first * first_dy,
    )


def lines_cross(first: SceneLine, second: SceneLine) -> bool:
    """Do two relation lines cut each other away from their endpoints?"""
    first_points = line_points(first)
    second_points = line_points(second)
    first_left = min(point[0] for point in first_points)
    first_right = max(point[0] for point in first_points)
    first_top = min(point[1] for point in first_points)
    first_bottom = max(point[1] for point in first_points)
    second_left = min(point[0] for point in second_points)
    second_right = max(point[0] for point in second_points)
    second_top = min(point[1] for point in second_points)
    second_bottom = max(point[1] for point in second_points)
    if (
        first_right < second_left
        or second_right < first_left
        or first_bottom < second_top
        or second_bottom < first_top
    ):
        return False
    return any(
        segment_crossing_point(start, end, other_start, other_end) is not None
        for start, end in zip(first_points, first_points[1:])
        for other_start, other_end in zip(second_points, second_points[1:])
    )


def line_crossing_count(line: SceneLine, others: Sequence[SceneLine]) -> int:
    """How many other relations this line crosses."""
    return sum(1 for other in others if other is not line and lines_cross(line, other))


def line_crossing_partners(
    line: SceneLine, others: Sequence[SceneLine]
) -> List[SceneLine]:
    """The other relations this line crosses."""
    return [other for other in others if other is not line and lines_cross(line, other)]


def line_crossing_pairs(
    lines: Sequence[SceneLine],
) -> List[Tuple[SceneLine, SceneLine]]:
    """Every pair of relation lines that cross, in drawing order."""
    pairs: List[Tuple[SceneLine, SceneLine]] = []
    for index, first in enumerate(lines):
        for second in lines[index + 1 :]:
            if lines_cross(first, second):
                pairs.append((first, second))
    return pairs


def _inside(rect: Rect, point: Point, tolerance: float = EDGE_TOLERANCE) -> bool:
    return (
        rect[0] + tolerance < point[0] < rect[0] + rect[2] - tolerance
        and rect[1] + tolerance < point[1] < rect[1] + rect[3] - tolerance
    )


def _required_crossings(
    frame: SceneFrame, line: SceneLine, boxes: Dict[str, SceneBox]
) -> int:
    """How often a line between its two boxes must cross this frame's border."""
    frame_rect = (frame.x, frame.y, frame.w, frame.h)
    source = boxes.get(line.source)
    target = boxes.get(line.target)
    inside = 0
    for box in (source, target):
        if box is not None and _inside(frame_rect, (box.x + box.w / 2, box.y + box.h / 2)):
            inside += 1
    return 1 if inside == 1 else 0


def _segment_hits_rect(
    start: Point, end: Point, rect: Rect, tolerance: float = EDGE_TOLERANCE
) -> bool:
    left = rect[0] + tolerance
    top = rect[1] + tolerance
    right = rect[0] + rect[2] - tolerance
    bottom = rect[1] + rect[3] - tolerance
    if right <= left or bottom <= top:
        return False
    if start[1] == end[1]:
        if not (top <= start[1] <= bottom):
            return False
        low, high = (start[0], end[0]) if start[0] <= end[0] else (end[0], start[0])
        return low <= right and high >= left
    if start[0] == end[0]:
        if not (left <= start[0] <= right):
            return False
        low, high = (start[1], end[1]) if start[1] <= end[1] else (end[1], start[1])
        return low <= bottom and high >= top
    return segment_rect_interval(start, end, (left, top, right - left, bottom - top)) is not None


def header_line_rect(frame: SceneFrame) -> Optional[Rect]:
    """The area beside a frame header a relation line must keep out of."""
    header = frame_label_rect(frame)
    if header is None and frame.icon is None:
        return None
    rects: List[Rect] = []
    if header is not None:
        rects.append(header)
    if frame.icon is not None:
        rects.append(
            (frame.icon.x, frame.icon.y, frame.icon.width, frame.icon.height)
        )
    left = min(item[0] for item in rects)
    top = min(item[1] for item in rects)
    right = max(item[0] + item[2] for item in rects)
    bottom = max(item[1] + item[3] for item in rects)
    return (
        left - HEADER_LINE_MARGIN,
        top - HEADER_LINE_MARGIN,
        (right - left) + 2 * HEADER_LINE_MARGIN,
        (bottom - top) + 2 * HEADER_LINE_MARGIN,
    )


def header_line_rects(frame: SceneFrame) -> List[Rect]:
    """The header blocks a relation line must keep out of.

    A header that moved beside a line (phase 14 R1) keeps its icon on the other
    side of that line, so the icon and the label are two obstacles, not one
    block: the line runs between them (phase 15 R8). Any other header is one
    block, exactly as it always was.
    """
    if frame.label_x is not None:
        rects: List[Rect] = []
        label = frame_label_rect(frame)
        if label is not None:
            rects.append(
                (
                    label[0] - HEADER_LINE_MARGIN,
                    label[1] - HEADER_LINE_MARGIN,
                    label[2] + 2 * HEADER_LINE_MARGIN,
                    label[3] + 2 * HEADER_LINE_MARGIN,
                )
            )
        if frame.icon is not None:
            rects.append(
                (
                    frame.icon.x - HEADER_LINE_MARGIN,
                    frame.icon.y - HEADER_LINE_MARGIN,
                    frame.icon.width + 2 * HEADER_LINE_MARGIN,
                    frame.icon.height + 2 * HEADER_LINE_MARGIN,
                )
            )
        return rects
    header = header_line_rect(frame)
    return [] if header is None else [header]


def _crosses_header(frame: SceneFrame, line: SceneLine) -> bool:
    headers = header_line_rects(frame)
    if not headers:
        return False
    points = line_points(line)
    return any(
        _segment_hits_rect(start, end, header)
        for header in headers
        for start, end in zip(points, points[1:])
    )


def _crosses_frame_corner(frame: SceneFrame, line: SceneLine) -> bool:
    """Does a diagonal segment cross a border right beside a frame corner?"""
    corners = (
        (frame.x, frame.y),
        (frame.x + frame.w, frame.y),
        (frame.x + frame.w, frame.y + frame.h),
        (frame.x, frame.y + frame.h),
    )
    points = line_points(line)
    for start, end in zip(points, points[1:]):
        if abs(start[0] - end[0]) < 0.01 or abs(start[1] - end[1]) < 0.01:
            continue
        for x1, y1, x2, y2 in frame_border_segments(frame):
            parameter = segment_crossing_parameter(
                start, end, (x1, y1), (x2, y2)
            )
            if parameter is None:
                continue
            point = (
                start[0] + (end[0] - start[0]) * parameter,
                start[1] + (end[1] - start[1]) * parameter,
            )
            if any(
                math.hypot(point[0] - corner[0], point[1] - corner[1]) <= CORNER_ZONE
                for corner in corners
            ):
                return True
    return False


def narrow_frame_corridors(
    line: SceneLine, frames: Sequence[SceneFrame]
) -> List[Tuple[str, str]]:
    """Frame-border pairs this line squeezes between, closer than CLEARANCE.

    A run parallel to two frame borders with less than the line clearance
    between them reads as a third border and hides the arrowhead; the route
    must go outside or through the frames it serves instead (phase 14 review 2).
    """
    gaps: List[Tuple[str, str]] = []
    seen: set = set()
    points = line_points(line)
    for start, end in zip(points, points[1:]):
        if abs(start[0] - end[0]) < 0.01 and abs(start[1] - end[1]) > 2:
            low, high = sorted((start[1], end[1]))
            borders: List[Tuple[float, str]] = []
            for frame in frames:
                if frame.y < high - 0.01 and low < frame.y + frame.h - 0.01:
                    borders.append((frame.x, frame.id))
                    borders.append((frame.x + frame.w, frame.id))
            for index, (first, first_id) in enumerate(borders):
                for second, second_id in borders[index + 1 :]:
                    if first_id == second_id:
                        continue
                    left, right = sorted((first, second))
                    pair = (
                        (first_id, second_id)
                        if first < second
                        else (second_id, first_id)
                    )
                    if (
                        left < start[0] - 0.01
                        and start[0] < right - 0.01
                        and right - left < CLEARANCE - 0.01
                        and pair not in seen
                    ):
                        seen.add(pair)
                        gaps.append(pair)
        elif abs(start[1] - end[1]) < 0.01 and abs(start[0] - end[0]) > 2:
            low, high = sorted((start[0], end[0]))
            borders = []
            for frame in frames:
                if frame.x < high - 0.01 and low < frame.x + frame.w - 0.01:
                    borders.append((frame.y, frame.id))
                    borders.append((frame.y + frame.h, frame.id))
            for index, (first, first_id) in enumerate(borders):
                for second, second_id in borders[index + 1 :]:
                    if first_id == second_id:
                        continue
                    top, bottom = sorted((first, second))
                    pair = (first_id, second_id)
                    if (
                        top < start[1] - 0.01
                        and start[1] < bottom - 0.01
                        and bottom - top < CLEARANCE - 0.01
                        and pair not in seen
                    ):
                        seen.add(pair)
                        gaps.append(pair)
    return gaps


def line_defects(
    line: SceneLine,
    frames: Sequence[SceneFrame],
    boxes: Sequence[SceneBox],
    obstacles: Optional[Dict[str, Sequence[Rect]]] = None,
    own_labels: Optional[Dict[str, Rect]] = None,
    check_hugs: bool = False,
) -> List[LineDefect]:
    """Every reason this line must not be drawn as it is.

    ``check_hugs`` adds the border-shadow rule. It is a phase 13 check: the
    historical separator owns the look of a default diagram, and a defect there
    would reroute a figure that must stay byte-identical.
    """
    defects: List[LineDefect] = []
    by_id = {box.id: box for box in boxes}
    for frame in frames:
        if _crosses_header(frame, line):
            defects.append(LineDefect("header", frame.id))
            continue
        if _crosses_frame_corner(frame, line):
            defects.append(LineDefect("corner", frame.id))
            continue
        crossings = frame_crossings(frame, line)
        if crossings > _required_crossings(frame, line, by_id):
            defects.append(LineDefect("crossing", frame.id))
    points = line_points(line)
    if check_hugs:
        for element_id in (line.source, line.target):
            box = by_id.get(element_id)
            if box is not None and line_hugs_box_border(
                points, (box.x, box.y, box.w, box.h), BORDER_SHADOW_DISTANCE
            ):
                defects.append(LineDefect("hug", element_id))
        for first, second in narrow_frame_corridors(line, frames):
            defects.append(LineDefect("corridor", f"{first}/{second}"))
    if obstacles is not None:
        for box in boxes:
            if box.id in (line.source, line.target):
                label = (own_labels or {}).get(box.id)
                if label is not None and any(
                    _segment_hits_rect(start, end, label, tolerance=0.5)
                    for start, end in zip(points, points[1:])
                ):
                    defects.append(LineDefect("label", box.id))
                continue
            for rect in obstacles.get(box.id, ()):
                if any(
                    _segment_hits_rect(start, end, rect, tolerance=1.0)
                    for start, end in zip(points, points[1:])
                ):
                    defects.append(LineDefect("element", box.id))
                    break
    return defects


# The router


def _track_values(
    rects: Sequence[Rect],
    extra: Sequence[float],
    low: float,
    high: float,
    axis: int,
) -> List[float]:
    """Candidate track coordinates along one axis, with corridor midpoints."""
    values = set(extra)
    for rect in rects:
        if axis == 0:
            start, extent = rect[0], rect[2]
        else:
            start, extent = rect[1], rect[3]
        values.update((start - CLEARANCE, start + extent + CLEARANCE))
    ordered = sorted(value for value in values if low - CLEARANCE <= value <= high + CLEARANCE)
    corridors = [
        (first + second) / 2 for first, second in zip(ordered, ordered[1:])
    ]
    return sorted(set(ordered) | set(corridors))


def _on_edge(point: Point, rect: Rect, tolerance: float = 0.5) -> bool:
    left, top, right, bottom = rect[0], rect[1], rect[0] + rect[2], rect[1] + rect[3]
    if abs(point[0] - left) <= tolerance or abs(point[0] - right) <= tolerance:
        return top - tolerance <= point[1] <= bottom + tolerance
    if abs(point[1] - top) <= tolerance or abs(point[1] - bottom) <= tolerance:
        return left - tolerance <= point[0] <= right + tolerance
    return False


def _at_corner(point: Point, rect: Rect, tolerance: float = 1.0) -> bool:
    """A box corner is a poor attachment: the line would run along two edges."""
    left, top, right, bottom = rect[0], rect[1], rect[0] + rect[2], rect[1] + rect[3]
    on_x = abs(point[0] - left) <= tolerance or abs(point[0] - right) <= tolerance
    on_y = abs(point[1] - top) <= tolerance or abs(point[1] - bottom) <= tolerance
    return on_x and on_y


def _side(point: Point, rect: Rect) -> str:
    left, top, right, bottom = rect[0], rect[1], rect[0] + rect[2], rect[1] + rect[3]
    options = (
        ("left", abs(point[0] - left)),
        ("right", abs(point[0] - right)),
        ("top", abs(point[1] - top)),
        ("bottom", abs(point[1] - bottom)),
    )
    return min(options, key=lambda item: item[1])[0]


def _attachment_penalty(
    point: Point, natural: Point, rect: Rect, side: str
) -> float:
    """Prefer the side (and spot) the straight line would have used.

    The middle 60 % of a side is where an attachment reads best; the outer
    fifth is a corner-adjacent stub and pays a penalty.
    """
    point_side = _side(point, rect)
    same_side = point_side == side
    distance = math.hypot(point[0] - natural[0], point[1] - natural[1])
    penalty = ATTACH_COST * distance
    if not same_side:
        penalty += OTHER_SIDE_COST
    if point_side in ("top", "bottom"):
        fraction = (point[0] - rect[0]) / rect[2] if rect[2] else 0.5
    else:
        fraction = (point[1] - rect[1]) / rect[3] if rect[3] else 0.5
    if fraction < MIDDLE_MIN or fraction > MIDDLE_MAX:
        penalty += ATTACH_MIDDLE_COST
    return penalty


def _edge_on_rect_border(
    start: Point, end: Point, rect: Tuple[float, float, float, float]
) -> bool:
    """Is this axis-aligned run drawn on top of the rectangle's border?"""
    left, top, right, bottom = rect
    if abs(start[1] - end[1]) < 0.01 and start[1] in (top, bottom):
        low, high = sorted((start[0], end[0]))
        return low < right and high > left
    if abs(start[0] - end[0]) < 0.01 and start[0] in (left, right):
        low, high = sorted((start[1], end[1]))
        return low < bottom and high > top
    return False


def _edge_parallel_near_border(
    start: Point,
    end: Point,
    left: float,
    top: float,
    right: float,
    bottom: float,
    distance: float,
) -> bool:
    """A run parallel to a border closer than ``distance`` shadows it."""
    if abs(start[1] - end[1]) < 0.01:
        y = start[1]
        low, high = sorted((start[0], end[0]))
        if low < right and high > left:
            return min(abs(y - top), abs(y - bottom)) < distance
    if abs(start[0] - end[0]) < 0.01:
        x = start[0]
        low, high = sorted((start[1], end[1]))
        if low < bottom and high > top:
            return min(abs(x - left), abs(x - right)) < distance
    return False


def _edge_crosses_rect(
    start: Point, end: Point, rect: Tuple[float, float, float, float]
) -> bool:
    """Does this axis-aligned run cross a rectangle's border?

    The grid moves are always axis aligned, so the generic segment test is
    unnecessary: an edge can only cross the two borders perpendicular to it.
    """
    left, top, right, bottom = rect
    if abs(start[1] - end[1]) < 0.01:
        y = start[1]
        if not (top - 1e-9 <= y <= bottom + 1e-9):
            return False
        low, high = sorted((start[0], end[0]))
        return low - 1e-9 <= left <= high + 1e-9 or low - 1e-9 <= right <= high + 1e-9
    if abs(start[0] - end[0]) < 0.01:
        x = start[0]
        if not (left - 1e-9 <= x <= right + 1e-9):
            return False
        low, high = sorted((start[1], end[1]))
        return low - 1e-9 <= top <= high + 1e-9 or low - 1e-9 <= bottom <= high + 1e-9
    return False


def _edge_rect_crossings(
    start: Point, end: Point, left: float, top: float, right: float, bottom: float
) -> int:
    """How many of a rectangle's borders this axis-aligned run crosses."""
    if abs(start[1] - end[1]) < 0.01:
        y = start[1]
        if not (top - 1e-9 <= y <= bottom + 1e-9):
            return 0
        low, high = sorted((start[0], end[0]))
        count = 0
        if low - 1e-9 <= left <= high + 1e-9:
            count += 1
        if low - 1e-9 <= right <= high + 1e-9:
            count += 1
        return count
    if abs(start[0] - end[0]) < 0.01:
        x = start[0]
        if not (left - 1e-9 <= x <= right + 1e-9):
            return 0
        low, high = sorted((start[1], end[1]))
        count = 0
        if low - 1e-9 <= top <= high + 1e-9:
            count += 1
        if low - 1e-9 <= bottom <= high + 1e-9:
            count += 1
        return count
    return 0


def _edge_rect_near_corner(
    start: Point,
    end: Point,
    left: float,
    top: float,
    right: float,
    bottom: float,
    zone: float = CORNER_ZONE,
) -> bool:
    """Does this run cross a border close to one of the rectangle's corners?"""
    if abs(start[1] - end[1]) < 0.01:
        y = start[1]
        if not (top - 1e-9 <= y <= bottom + 1e-9):
            return False
        low, high = sorted((start[0], end[0]))
        for x in (left, right):
            if low - 1e-9 <= x <= high + 1e-9:
                if abs(y - top) <= zone or abs(y - bottom) <= zone:
                    return True
        return False
    if abs(start[0] - end[0]) < 0.01:
        x = start[0]
        if not (left - 1e-9 <= x <= right + 1e-9):
            return False
        low, high = sorted((start[1], end[1]))
        for y in (top, bottom):
            if low - 1e-9 <= y <= high + 1e-9:
                if abs(x - left) <= zone or abs(x - right) <= zone:
                    return True
        return False
    return False


def _edge_crosses_segment(
    start: Point, end: Point, seg_start: Point, seg_end: Point
) -> bool:
    """Do two axis-aligned runs cross? Falls back for a diagonal segment."""
    horizontal = abs(start[1] - end[1]) < 0.01
    other_horizontal = abs(seg_start[1] - seg_end[1]) < 0.01
    if horizontal == other_horizontal:
        return False
    if horizontal:
        y = start[1]
        low, high = sorted((start[0], end[0]))
        if not (seg_start[1] - 1e-9 <= y <= seg_end[1] + 1e-9) and not (
            seg_end[1] - 1e-9 <= y <= seg_start[1] + 1e-9
        ):
            return False
        low2, high2 = sorted((seg_start[0], seg_end[0]))
        return low - 1e-9 <= low2 <= high + 1e-9 or low - 1e-9 <= high2 <= high + 1e-9
    x = start[0]
    low, high = sorted((start[1], end[1]))
    if not (seg_start[0] - 1e-9 <= x <= seg_end[0] + 1e-9) and not (
        seg_end[0] - 1e-9 <= x <= seg_start[0] + 1e-9
    ):
        return False
    low2, high2 = sorted((seg_start[1], seg_end[1]))
    return low - 1e-9 <= low2 <= high + 1e-9 or low - 1e-9 <= high2 <= high + 1e-9


def _edge_hugs_rect(
    start: Point, end: Point, left: float, top: float, right: float, bottom: float
) -> bool:
    """Does a run shadow a rectangle's border just inside or outside it?"""
    if abs(start[1] - end[1]) < 0.01:
        y = start[1]
        if any(0 <= distance <= HUG_ZONE for distance in (top - y, y - top, y - bottom, bottom - y)):
            low, high = sorted((start[0], end[0]))
            return low < right and high > left
    if abs(start[0] - end[0]) < 0.01:
        x = start[0]
        if any(0 <= distance <= HUG_ZONE for distance in (left - x, x - left, x - right, right - x)):
            low, high = sorted((start[1], end[1]))
            return low < bottom and high > top
    return False


class _Grid:
    """The candidate visibility grid, with blocked points and runs.

    ``foreign`` holds every box the line does not attach to and every frame
    header band, already padded by ``BOX_CLEARANCE``; ``own`` holds the source
    and target, whose interior is blocked but whose boundary is the attachment.
    ``strict_frames`` forbids runs that shadow a frame border and crossings of a
    frame that holds neither end (phase 13 compact diagrams).
    """

    def __init__(
        self,
        xs: Sequence[float],
        ys: Sequence[float],
        foreign: Sequence[Rect],
        own: Sequence[Rect],
        frames: Sequence[SceneFrame] = (),
        soft_segments: Sequence[Tuple[Point, Point]] = (),
        strict_frames: bool = False,
        inside_frames: Optional[set] = None,
    ) -> None:
        self.xs = list(xs)
        self.ys = list(ys)
        self.strict_frames = strict_frames
        self.inside_frames = set(inside_frames or ())
        if self.xs and self.ys:
            min_x, max_x = self.xs[0] - 1.0, self.xs[-1] + 1.0
            min_y, max_y = self.ys[0] - 1.0, self.ys[-1] + 1.0
            self.foreign = [
                rect
                for rect in foreign
                if rect[0] < max_x
                and min_x < rect[0] + rect[2]
                and rect[1] < max_y
                and min_y < rect[1] + rect[3]
            ]
        else:
            self.foreign = list(foreign)
        self.own = list(own)
        self.frames = list(frames)
        # Frame geometry is read once: a route asks about the same edge from
        # both ends and for several costs, so the rectangles and each answer
        # are cached (phase 14 R7).
        self._frame_rects = [
            (frame.x, frame.y, frame.x + frame.w, frame.y + frame.h)
            for frame in frames
        ]
        self.soft_segments = list(soft_segments)
        self.count = len(self.xs) * len(self.ys)
        self._blocked = [self._compute_blocked_point(i) for i in range(self.count)]
        self._run_cache: Dict[Tuple[int, int], bool] = {}
        self._edge_cost_cache: Dict[Tuple[int, int], Tuple[int, float]] = {}

    def point(self, index: int) -> Point:
        return self.xs[index % len(self.xs)], self.ys[index // len(self.xs)]

    def _compute_blocked_point(self, index: int) -> bool:
        x = self.xs[index % len(self.xs)]
        y = self.ys[index // len(self.xs)]
        for rect in self.foreign:
            if _inside(rect, (x, y)):
                return True
        for rect in self.own:
            if _inside(rect, (x, y), tolerance=2 * EDGE_TOLERANCE):
                return True
        return False

    def blocked_point(self, index: int) -> bool:
        return self._blocked[index]

    def blocked_run(self, first: int, second: int) -> bool:
        key = (first, second) if first < second else (second, first)
        cached = self._run_cache.get(key)
        if cached is None:
            cached = self._compute_blocked_run(key[0], key[1])
            self._run_cache[key] = cached
        return cached

    def _compute_blocked_run(self, first: int, second: int) -> bool:
        start = self.point(first)
        end = self.point(second)
        for rect in self.own:
            if self._along_edge(start, end, rect):
                return True
            if _segment_hits_rect(start, end, rect):
                return True
        for rect, frame in zip(self._frame_rects, self.frames):
            if _edge_on_rect_border(start, end, rect):
                return True
            if self.strict_frames:
                if _edge_parallel_near_border(
                    start, end, rect[0], rect[1], rect[2], rect[3], 4.0
                ):
                    return True
                if (
                    frame.id not in self.inside_frames
                    and _edge_crosses_rect(start, end, rect)
                ):
                    return True
        for rect in self.foreign:
            if _segment_hits_rect(start, end, rect, tolerance=0.1):
                return True
        for seg_start, seg_end in self.soft_segments:
            if self._parallel_overlap(start, end, seg_start, seg_end):
                return True
        return False

    def edge_costs(self, first: int, second: int) -> Tuple[int, float]:
        """Border crossings and extra cost of one run, computed once per edge.

        The Dijkstra search asks the same edge for crossings, corner proximity
        and border hugging from both ends; one cached pass over the frames
        replaces those three scans (phase 14 R7).
        """
        key = (first, second) if first < second else (second, first)
        cached = self._edge_cost_cache.get(key)
        if cached is None:
            start = self.point(key[0])
            end = self.point(key[1])
            cached = self._compute_edge_costs(start, end)
            self._edge_cost_cache[key] = cached
        return cached

    def _compute_edge_costs(self, start: Point, end: Point) -> Tuple[int, float]:
        crossings = 0
        extra = 0.0
        for left, top, right, bottom in self._frame_rects:
            count = _edge_rect_crossings(start, end, left, top, right, bottom)
            if count:
                crossings += count
                if _edge_rect_near_corner(start, end, left, top, right, bottom):
                    extra += CORNER_CROSS_COST
            if _edge_hugs_rect(start, end, left, top, right, bottom):
                extra += HUG_COST
        return crossings, extra

    @staticmethod
    def _parallel_near_border(
        start: Point, end: Point, frame: SceneFrame, distance: float = 4.0
    ) -> bool:
        """A run parallel to a frame border closer than ``distance`` shadows it."""
        left, top = frame.x, frame.y
        right, bottom = frame.x + frame.w, frame.y + frame.h
        if abs(start[1] - end[1]) < 0.01:
            y = start[1]
            low, high = sorted((start[0], end[0]))
            if low < right and high > left:
                return min(abs(y - top), abs(y - bottom)) < distance
        if abs(start[0] - end[0]) < 0.01:
            x = start[0]
            low, high = sorted((start[1], end[1]))
            if low < bottom and high > top:
                return min(abs(x - left), abs(x - right)) < distance
        return False

    @staticmethod
    def _crosses_frame(start: Point, end: Point, frame: SceneFrame) -> bool:
        return any(
            segment_crossing_parameter(start, end, (x1, y1), (x2, y2)) is not None
            for x1, y1, x2, y2 in frame_border_segments(frame)
        )

    @staticmethod
    def _parallel_overlap(
        start: Point, end: Point, seg_start: Point, seg_end: Point
    ) -> bool:
        """Forbid running parallel on top of (or within 4 pt of) a reserved segment."""
        if abs(start[1] - end[1]) < 0.01 and abs(seg_start[1] - seg_end[1]) < 0.01:
            if abs(start[1] - seg_start[1]) < 4.0:
                a1, a2 = sorted((start[0], end[0]))
                b1, b2 = sorted((seg_start[0], seg_end[0]))
                return min(a2, b2) - max(a1, b1) > 0.5
        if abs(start[0] - end[0]) < 0.01 and abs(seg_start[0] - seg_end[0]) < 0.01:
            if abs(start[0] - seg_start[0]) < 4.0:
                a1, a2 = sorted((start[1], end[1]))
                b1, b2 = sorted((seg_start[1], seg_end[1]))
                return min(a2, b2) - max(a1, b1) > 0.5
        return False

    @staticmethod
    def _on_frame_border(start: Point, end: Point, frame: SceneFrame) -> bool:
        """Is this run drawn on top of a frame border instead of crossing it?"""
        left, top = frame.x, frame.y
        right, bottom = frame.x + frame.w, frame.y + frame.h
        if abs(start[1] - end[1]) < 0.01 and start[1] in (top, bottom):
            low, high = sorted((start[0], end[0]))
            return low < right and high > left
        if abs(start[0] - end[0]) < 0.01 and start[0] in (left, right):
            low, high = sorted((start[1], end[1]))
            return low < bottom and high > top
        return False

    @staticmethod
    def _along_edge(start: Point, end: Point, rect: Rect) -> bool:
        """Is this run drawn on the box edge rather than leaving it?"""
        left, top, right, bottom = rect[0], rect[1], rect[0] + rect[2], rect[1] + rect[3]
        if abs(start[1] - end[1]) < 0.01 and start[1] in (top, bottom):
            return left - 0.5 <= start[0] <= right + 0.5 and left - 0.5 <= end[0] <= right + 0.5
        if abs(start[0] - end[0]) < 0.01 and start[0] in (left, right):
            return top - 0.5 <= start[1] <= bottom + 0.5 and top - 0.5 <= end[1] <= bottom + 0.5
        return False


def _near_box(point: Point, rect: Rect, zone: float) -> bool:
    """Is this point just outside a box, inside the cramped approach band?"""
    left, top, right, bottom = rect[0], rect[1], rect[0] + rect[2], rect[1] + rect[3]
    if not (left - zone <= point[0] <= right + zone and top - zone <= point[1] <= bottom + zone):
        return False
    return not (
        left < point[0] < right and top < point[1] < bottom
    )


def _segments_as_obstacles(lines: Sequence[SceneLine]) -> List[Rect]:
    """Previously routed axis-aligned runs, as thin rectangles to avoid."""
    rects: List[Rect] = []
    for line in lines:
        points = line_points(line)
        for start, end in zip(points, points[1:]):
            if abs(start[0] - end[0]) >= 0.5 and abs(start[1] - end[1]) >= 0.5:
                continue
            left, right = sorted((start[0], end[0]))
            top, bottom = sorted((start[1], end[1]))
            rects.append(
                (left - 2.0, top - 2.0, right - left + 4.0, bottom - top + 4.0)
            )
    return rects


def _edge_crossings(edge_start: Point, edge_end: Point, frame: SceneFrame) -> int:
    count = 0
    for x1, y1, x2, y2 in frame_border_segments(frame):
        if segment_crossing_parameter(edge_start, edge_end, (x1, y1), (x2, y2)) is not None:
            count += 1
    return count


def _edge_near_corner(edge_start: Point, edge_end: Point, frame: SceneFrame) -> bool:
    corners = (
        (frame.x, frame.y),
        (frame.x + frame.w, frame.y),
        (frame.x + frame.w, frame.y + frame.h),
        (frame.x, frame.y + frame.h),
    )
    for x1, y1, x2, y2 in frame_border_segments(frame):
        parameter = segment_crossing_parameter(
            edge_start, edge_end, (x1, y1), (x2, y2)
        )
        if parameter is None:
            continue
        point = (
            edge_start[0] + (edge_end[0] - edge_start[0]) * parameter,
            edge_start[1] + (edge_end[1] - edge_start[1]) * parameter,
        )
        if any(
            math.hypot(point[0] - corner[0], point[1] - corner[1]) <= CORNER_ZONE
            for corner in corners
        ):
            return True
    return False


def _edge_hugs_border(edge_start: Point, edge_end: Point, frame: SceneFrame) -> bool:
    """Does a run shadow a frame border just inside or outside it?"""
    left, top = frame.x, frame.y
    right, bottom = frame.x + frame.w, frame.y + frame.h
    if abs(edge_start[1] - edge_end[1]) < 0.01:
        y = edge_start[1]
        distances = (top - y, y - top, y - bottom, bottom - y)
        if any(0 <= distance <= HUG_ZONE for distance in distances):
            low, high = sorted((edge_start[0], edge_end[0]))
            return low < right and high > left
    if abs(edge_start[0] - edge_end[0]) < 0.01:
        x = edge_start[0]
        distances = (left - x, x - left, x - right, right - x)
        if any(0 <= distance <= HUG_ZONE for distance in distances):
            low, high = sorted((edge_start[1], edge_end[1]))
            return low < bottom and high > top
    return False


def _simplify(points: Sequence[Point]) -> Tuple[Point, ...]:
    """Drop repeated and collinear points from a Manhattan path."""
    cleaned: List[Point] = []
    for point in points:
        if cleaned and abs(point[0] - cleaned[-1][0]) < 0.01 and abs(
            point[1] - cleaned[-1][1]
        ) < 0.01:
            continue
        cleaned.append(point)
    index = 1
    while index < len(cleaned) - 1:
        before, here, after = cleaned[index - 1], cleaned[index], cleaned[index + 1]
        same_x = abs(before[0] - here[0]) < 0.01 and abs(here[0] - after[0]) < 0.01
        same_y = abs(before[1] - here[1]) < 0.01 and abs(here[1] - after[1]) < 0.01
        if same_x or same_y:
            cleaned.pop(index)
            continue
        index += 1
    return tuple(cleaned)


RECTANGULAR_SHAPES = frozenset(
    {
        "",
        "rect",
        "round",
        "node",
        "web-browser",
        "mobile-app",
        "folder",
        "bucket",
        "terminal",
        "queue",
    }
)
# Shapes whose left and right edges are drawn straight, so an orthogonal run can
# attach to a side even though the top and bottom are curved or pointed.
SIDE_ATTACH_SHAPES = frozenset({"can", "ellipse", "circle", "diamond"})


def _attach_allowed(point: Point, rect: Rect, shape: str) -> bool:
    """Can an orthogonal run attach to the box here?

    A corner is never an attachment: the line would leave along two edges.
    """
    if _at_corner(point, rect, CORNER_ATTACH_MARGIN):
        return False
    if shape in RECTANGULAR_SHAPES:
        return _on_edge(point, rect, tolerance=0.01)
    if shape not in SIDE_ATTACH_SHAPES:
        return False
    left, right = rect[0], rect[0] + rect[2]
    on_side = abs(point[0] - left) <= 0.01 or abs(point[0] - right) <= 0.01
    if on_side and rect[1] <= point[1] <= rect[1] + rect[3]:
        return True
    # A cylinder also takes a vertical line through its caps, in the middle of
    # the cap, where the cap is nearly flat: a database straight below its
    # writer reads best entered from the top.
    if shape == "can" and rect[2] > 0:
        on_cap = abs(point[1] - rect[1]) <= 0.01 or abs(point[1] - (rect[1] + rect[3])) <= 0.01
        fraction = (point[0] - rect[0]) / rect[2]
        return on_cap and CAP_MIN <= fraction <= CAP_MAX
    return False


def _onto_cap(
    point: Point, rect: Rect, shape: str, compact: bool = False
) -> Point:
    """Move a cap attachment from the bounding box onto the drawn ellipse."""
    if shape != "can" or rect[2] <= 0:
        return point
    top, bottom = rect[1], rect[1] + rect[3]
    if abs(point[1] - top) > 0.01 and abs(point[1] - bottom) > 0.01:
        return point
    radius_y = can_radius(rect[3], compact)
    radius_x = rect[2] / 2
    offset = (point[0] - (rect[0] + radius_x)) / radius_x
    depth = radius_y * (1 - math.sqrt(max(0.0, 1 - offset * offset)))
    if abs(point[1] - top) <= 0.01:
        return (point[0], top + depth)
    # The bottom arc bulges down to the box edge at the middle.
    return (point[0], bottom - depth)


def _source_attach_allowed(
    point: Point, rect: Rect, shape: str, side_y_max: Optional[float] = None
) -> bool:
    if not _attach_allowed(point, rect, shape):
        return False
    if side_y_max is not None and (
        abs(point[0] - rect[0]) <= 0.01
        or abs(point[0] - (rect[0] + rect[2])) <= 0.01
    ):
        return point[1] <= side_y_max + 0.01
    return True


def _expand_scope_with_obstacles(
    scope: List[Rect], foreign: Sequence[Rect]
) -> List[Rect]:
    left = min(rect[0] for rect in scope)
    top = min(rect[1] for rect in scope)
    right = max(rect[0] + rect[2] for rect in scope)
    bottom = max(rect[1] + rect[3] for rect in scope)
    expanded = list(scope)
    for rect in foreign:
        if (
            rect[0] < right
            and left < rect[0] + rect[2]
            and rect[1] < bottom
            and top < rect[1] + rect[3]
        ):
            expanded.append(rect)
    return expanded


def orthogonal_route(
    line: SceneLine,
    boxes: Sequence[SceneBox],
    frames: Sequence[SceneFrame],
    reserved: Sequence[SceneLine] = (),
    source_rect: Optional[Rect] = None,
    target_rect: Optional[Rect] = None,
    foreign_rects: Optional[Sequence[Rect]] = None,
    source_side_y_max: Optional[float] = None,
    strict_frames: bool = False,
    max_bends: Optional[int] = None,
    simple_only: bool = False,
    straight_first: bool = False,
    alternatives: bool = False,
    crossing_lines: Optional[Sequence[SceneLine]] = None,
    corridor_lines: Optional[Sequence[SceneLine]] = None,
) -> Optional[SceneLine]:
    """Re-route a defective line on axis-aligned tracks, or return ``None``.

    ``alternatives`` tries the other side midpoints of both boxes before the
    natural attachment points, so a caller can look for another side when the
    natural one produces a route the checks reject (phase 14 review 1).
    ``crossing_lines`` makes the simple candidates prefer the route that crosses
    fewest of those lines, so a straight or one-bend run on another side of the
    box wins over a run that cuts another relation (phase 15 R9).
    ``corridor_lines`` keeps those candidates off a run another relation draws,
    even when the reserved lines are not obstacles for the grid.
    """
    by_id = {box.id: box for box in boxes}
    source_box = by_id.get(line.source)
    target_box = by_id.get(line.target)
    if source_box is None or target_box is None:
        return None
    source = source_rect or (source_box.x, source_box.y, source_box.w, source_box.h)
    target = target_rect or (target_box.x, target_box.y, target_box.w, target_box.h)
    if source == target:
        return None

    # Foreign boxes and header bands keep BOX_CLEARANCE; the two boxes the line
    # attaches to only keep the line out of their interior.
    if foreign_rects is not None:
        foreign = list(foreign_rects)
    else:
        foreign = [
            (
                box.x - BOX_CLEARANCE,
                box.y - BOX_CLEARANCE,
                box.w + 2 * BOX_CLEARANCE,
                box.h + 2 * BOX_CLEARANCE,
            )
            for box in boxes
            if box.id not in (line.source, line.target)
        ]
    for frame in frames:
        header = header_line_rect(frame)
        if header is not None:
            foreign.append(header)
    box_and_header_obstacles = foreign + [source, target]
    foreign = list(foreign)
    soft_segments: List[Tuple[Point, Point]] = []
    if foreign_rects is not None:
        for prev_line in reserved:
            pts = line_points(prev_line)
            for seg_a, seg_b in zip(pts, pts[1:]):
                if abs(seg_a[0] - seg_b[0]) < 0.5 or abs(seg_a[1] - seg_b[1]) < 0.5:
                    soft_segments.append((seg_a, seg_b))
    else:
        foreign.extend(_segments_as_obstacles(reserved))
    natural_start = (line.x1, line.y1)
    natural_end = (line.x2, line.y2)

    # The route may need to go around the frames that hold either box, so their
    # full rectangles widen the search, not only the two element boxes.
    scope = [source, target]
    for frame in frames:
        rect = (frame.x, frame.y, frame.w, frame.h)
        if _inside(rect, (source[0] + source[2] / 2, source[1] + source[3] / 2)) or _inside(
            rect, (target[0] + target[2] / 2, target[1] + target[3] / 2)
        ):
            scope.append(rect)
    if foreign_rects is not None:
        scope = _expand_scope_with_obstacles(scope, box_and_header_obstacles)

    scope_left = min(rect[0] for rect in scope)
    scope_right = max(rect[0] + rect[2] for rect in scope)
    scope_top = min(rect[1] for rect in scope)
    scope_bottom = max(rect[1] + rect[3] for rect in scope)
    margin = 2 * CLEARANCE
    # Frame borders give tracks too, so a run outside a frame can keep its
    # clearance instead of hugging the border.
    candidate_rects = box_and_header_obstacles + [
        (frame.x, frame.y, frame.w, frame.h) for frame in frames
    ]
    track_rects = [
        rect
        for rect in candidate_rects
        if rect[0] <= scope_right + margin
        and scope_left - margin <= rect[0] + rect[2]
        and rect[1] <= scope_bottom + margin
        and scope_top - margin <= rect[1] + rect[3]
    ]
    xs = _track_values(
        track_rects,
        [
            source[0],
            source[0] + source[2],
            target[0],
            target[0] + target[2],
            natural_start[0],
            natural_end[0],
        ],
        scope_left,
        scope_right,
        0,
    )
    ys = _track_values(
        track_rects,
        [
            source[1],
            source[1] + source[3],
            target[1],
            target[1] + target[3],
            natural_start[1],
            natural_end[1],
        ],
        scope_top,
        scope_bottom,
        1,
    )
    inside_frames = set()
    for frame in frames:
        rect = (frame.x, frame.y, frame.w, frame.h)
        if _inside(rect, (source[0] + source[2] / 2, source[1] + source[3] / 2)) or _inside(
            rect, (target[0] + target[2] / 2, target[1] + target[3] / 2)
        ):
            inside_frames.add(frame.id)
    grid = _Grid(
        xs,
        ys,
        foreign,
        [source, target],
        frames,
        soft_segments,
        strict_frames=strict_frames,
        inside_frames=inside_frames,
    )

    source_shape = "rect" if source_rect is not None else source_box.shape
    target_shape = "rect" if target_rect is not None else target_box.shape
    source_compact = source_box.compact
    target_compact = target_box.compact
    if strict_frames and max_bends is None:
        # Keep the strict grid in charge; the simple two-bend candidates are
        # still tried first, then the full visibility search.
        max_bends = 99
    if simple_only and max_bends is None:
        max_bends = 2
    if max_bends is not None:
        if straight_first:
            straight = _straight_route(
                line,
                grid,
                source,
                target,
                source_shape,
                target_shape,
                source_side_y_max,
                source_compact,
                target_compact,
            )
            if straight is not None:
                return straight
        simple = _simple_route(
            line,
            grid,
            source,
            target,
            source_shape,
            target_shape,
            source_side_y_max,
            max_bends=max_bends,
            alternatives=alternatives,
            reserved=reserved,
            crossing_lines=crossing_lines,
            corridor_lines=corridor_lines,
        )
        if simple is not None:
            return simple
        if not alternatives:
            simple = _simple_route(
                line,
                grid,
                source,
                target,
                source_shape,
                target_shape,
                source_side_y_max,
                max_bends=max_bends,
                alternatives=True,
                reserved=reserved,
                crossing_lines=crossing_lines,
                corridor_lines=corridor_lines,
            )
            if simple is not None:
                return simple
        if simple_only:
            return None
    else:
        straight = _straight_route(
            line,
            grid,
            source,
            target,
            source_shape,
            target_shape,
            source_side_y_max,
            source_compact,
            target_compact,
        )
        if straight is not None:
            return straight

    source_side = _side(natural_start, source)
    target_side = _side(natural_end, target)
    start_cost: Dict[int, float] = {}
    end_cost: Dict[int, float] = {}
    for index in range(grid.count):
        if grid.blocked_point(index):
            continue
        point = grid.point(index)
        if _source_attach_allowed(point, source, source_shape, source_side_y_max):
            start_cost[index] = _attachment_penalty(
                point, natural_start, source, source_side
            )
        if _attach_allowed(point, target, target_shape):
            end_cost[index] = _attachment_penalty(
                point, natural_end, target, target_side
            )
    if not start_cost or not end_cost:
        return None

    columns = len(xs)
    rows = len(ys)
    # Dijkstra over (node, direction); direction is 0 horizontal, 1 vertical.
    # A strict (phase 13/14) route uses A*: the Manhattan distance to the target
    # box is an admissible, consistent lower bound, so the search settles far
    # fewer nodes and yields the same optimal cost (phase 14 R7). Default
    # diagrams keep the historical Dijkstra order, and so their exact bytes.
    use_astar = strict_frames

    def heuristic(point: Point) -> float:
        dx = max(target[0] - point[0], 0.0, point[0] - (target[0] + target[2]))
        dy = max(target[1] - point[1], 0.0, point[1] - (target[1] + target[3]))
        return dx + dy

    best: Dict[Tuple[int, int], float] = {}
    previous: Dict[Tuple[int, int], Optional[Tuple[int, int]]] = {}
    queue: List[Tuple[float, int, int, int]] = []
    counter = 0
    for index, cost in sorted(start_cost.items()):
        for direction in (0, 1):
            key = (index, direction)
            best[key] = cost
            priority = cost + (heuristic(grid.point(index)) if use_astar else 0.0)
            previous[key] = None
            heapq.heappush(queue, (priority, counter, index, direction))
            counter += 1

    destination: Optional[Tuple[int, int]] = None
    best_total = float("inf")
    settled: set = set()
    while queue:
        priority, _, index, direction = heapq.heappop(queue)
        key = (index, direction)
        if key in settled:
            continue
        settled.add(key)
        cost = best.get(key, float("inf"))
        if cost > best_total + 1e-9:
            continue
        if priority > best_total + 1e-9:
            break
        if index in end_cost:
            total = cost + end_cost[index]
            if total + 1e-9 < best_total:
                best_total = total
                destination = key
        row, column = divmod(index, columns)
        here = grid.point(index)
        for neighbour, move in (
            (index - 1, 0) if column > 0 else (None, 0),
            (index + 1, 0) if column < columns - 1 else (None, 0),
            (index - columns, 1) if row > 0 else (None, 1),
            (index + columns, 1) if row < rows - 1 else (None, 1),
        ):
            if neighbour is None:
                continue
            if grid.blocked_point(neighbour) or grid.blocked_run(index, neighbour):
                continue
            point = grid.point(neighbour)
            step = math.hypot(point[0] - here[0], point[1] - here[1])
            if step <= 0:
                continue
            if direction != move:
                extra = TURN_COST * (4.0 if strict_frames else 1.0)
            else:
                extra = 0.0
            if direction != move and (
                _near_box(here, source, 2 * CLEARANCE)
                or _near_box(here, target, 2 * CLEARANCE)
            ):
                extra += JOG_COST
            crossings, frame_extra = grid.edge_costs(index, neighbour)
            if crossings:
                extra += CROSSING_COST * crossings
            extra += frame_extra
            for seg_a, seg_b in soft_segments:
                if _edge_crosses_segment(here, point, seg_a, seg_b):
                    extra += LINE_CROSS_COST
            candidate = cost + step + extra
            neighbour_key = (neighbour, move)
            if candidate + 1e-9 < best.get(neighbour_key, float("inf")):
                best[neighbour_key] = candidate
                previous[neighbour_key] = key
                priority = candidate + (heuristic(point) if use_astar else 0.0)
                heapq.heappush(queue, (priority, counter, neighbour, move))
                counter += 1

    if destination is None:
        return None

    path: List[int] = []
    key: Optional[Tuple[int, int]] = destination
    while key is not None:
        path.append(key[0])
        key = previous[key]
    path.reverse()
    points = _simplify([grid.point(index) for index in path])
    if len(points) < 2:
        return None
    start = _onto_cap(points[0], source, source_shape, source_compact)
    end = _onto_cap(points[-1], target, target_shape, target_compact)
    return replace(
        line,
        x1=start[0],
        y1=start[1],
        x2=end[0],
        y2=end[1],
        points=points[1:-1],
        label_x=None,
        label_y=None,
    )


def _segment_clear_for_simple(
    start: Point, end: Point, grid: "_Grid"
) -> bool:
    """A straight run for the two-bend route: clear of boxes and frame borders."""
    if abs(start[0] - end[0]) < 0.01 and abs(start[1] - end[1]) < 0.01:
        return False
    for rect in grid.foreign:
        if _segment_hits_rect(start, end, rect, tolerance=0.1):
            return False
    for rect in grid.own:
        shrunk = (rect[0] + 0.5, rect[1] + 0.5, rect[2] - 1.0, rect[3] - 1.0)
        if shrunk[2] > 0 and shrunk[3] > 0 and _segment_hits_rect(
            start, end, shrunk, tolerance=0.0
        ):
            return False
    for frame in grid.frames:
        if grid._parallel_near_border(start, end, frame):
            return False
        if frame.id not in grid.inside_frames and grid._crosses_frame(
            start, end, frame
        ):
            return False
    return True


def _attachment_points(rect: Rect) -> List[Point]:
    """Side midpoints of a box, away from the corners."""
    cx = rect[0] + rect[2] / 2
    cy = rect[1] + rect[3] / 2
    return [
        (rect[0], cy),
        (rect[0] + rect[2], cy),
        (cx, rect[1]),
        (cx, rect[1] + rect[3]),
    ]


# Two relations that attach closer than this on one side read as one line where
# they leave the box; the attachment order spreads them apart (phase 15 R9).
ATTACHMENT_MIN_GAP = 8.0
# The ordering pass pins the two ends of the moved line to these tiny rectangles,
# so the router keeps the ordered attachment instead of choosing another track.
ATTACHMENT_PIN = 0.2
# A crossing repair may lengthen a line by this much and no more: a long detour
# reads worse than the crossing it avoids (phase 15 R9).
CROSSING_DETOUR_ALLOWANCE = 24.0
# Above this many crossing pairs the crossing repair is skipped: a dense figure
# has no alternative route for most of them, and trying one for each line is the
# expensive part of the route (phase 15 R9).
MAX_CROSSING_REPAIRS = 4
# The repairs cost one full route each, so a cloud figure with more lines than
# this keeps the routes its own crossing-aware choice found (phase 15 R9).
MAX_REPAIR_LINES = 12


def _attachment_rect(x: float, y: float) -> Rect:
    """A pin-sized rectangle around one attachment point."""
    return (
        x - ATTACHMENT_PIN / 2,
        y - ATTACHMENT_PIN / 2,
        ATTACHMENT_PIN,
        ATTACHMENT_PIN,
    )


def _polyline_length(points: Sequence[Point]) -> float:
    return sum(
        math.hypot(end[0] - start[0], end[1] - start[1])
        for start, end in zip(points, points[1:])
    )


def reduce_line_crossings(
    lines: Sequence[SceneLine],
    route: Callable[[SceneLine, Sequence[SceneLine], int], Optional[SceneLine]],
    max_lines: int = MAX_CROSSING_REPAIRS,
) -> List[SceneLine]:
    """Give a crossing line a straight or one-bend route from another side.

    Phase 15 R9: ``route(line, others, max_bends)`` must return a path for that
    line clear of the boxes and frames, or ``None``. A candidate replaces the
    line only when it crosses fewer of the other relations, draws no corridor
    another line already draws, and passes the caller's checks (``route``
    rejects the rest). At most ``max_lines`` relations are tried, so a dense
    figure never spends the routing budget on repairs that rarely exist.
    """
    result = list(lines)
    attempted = 0
    for index, line in enumerate(result):
        if attempted >= max_lines:
            break
        others = [item for position, item in enumerate(result) if position != index]
        crossings = line_crossing_count(line, others)
        if not crossings:
            continue
        attempted += 1
        best: Optional[SceneLine] = None
        length = _polyline_length(line_points(line))
        for bends in (1, 2):
            candidate = route(line, others, bends)
            if candidate is None or candidate == line:
                continue
            if line_crossing_count(candidate, others) >= crossings:
                continue
            if any(lines_share_corridor(candidate, other) for other in others):
                continue
            # A detour that adds a long run is worse than the crossing it
            # avoids; take only a route about as long as the one it replaces.
            if _polyline_length(line_points(candidate)) > length + CROSSING_DETOUR_ALLOWANCE:
                continue
            crossings = line_crossing_count(candidate, others)
            best = candidate
        if best is not None:
            result[index] = best
    return result


def _line_endpoint(line: SceneLine, is_start: bool) -> Point:
    return (line.x1, line.y1) if is_start else (line.x2, line.y2)


def _other_end(line: SceneLine, is_start: bool) -> Point:
    return (line.x2, line.y2) if is_start else (line.x1, line.y1)


def _move_attachment(
    line: SceneLine,
    is_start: bool,
    horizontal: bool,
    value: float,
    far_rect: Optional[Rect] = None,
) -> Optional[SceneLine]:
    """Slide one endpoint along its side, carrying the perpendicular stub.

    The stub is the first or last segment; it must be perpendicular to the side,
    so moving it along the side only lengthens or shortens the next run. A
    straight line that would turn diagonal is refused.

    A straight line between two facing sides is its own stub: when ``far_rect``
    (the box at the other end) still holds the moved far end on its side, the
    whole line slides and stays straight. Moving only one end would leave a
    diagonal whose elbow runs down the border the line leaves.
    """
    points = list(line_points(line))
    endpoint_index = 0 if is_start else len(points) - 1
    adjacent_index = 1 if is_start else len(points) - 2
    endpoint = points[endpoint_index]
    adjacent = points[adjacent_index]
    if horizontal:
        if abs(endpoint[0] - adjacent[0]) > 0.01:
            return None
        shifted = (value, endpoint[1])
        junction = (value, adjacent[1])
    else:
        if abs(endpoint[1] - adjacent[1]) > 0.01:
            return None
        shifted = (endpoint[0], value)
        junction = (adjacent[0], value)
    if len(points) == 2:
        if abs(shifted[0] - junction[0]) > 0.01 and abs(shifted[1] - junction[1]) > 0.01:
            return None
        if (
            far_rect is not None
            and abs(endpoint[1 if horizontal else 0] - adjacent[1 if horizontal else 0]) > 0.01
            and _on_edge(junction, far_rect, tolerance=0.5)
            and not _at_corner(junction, far_rect, CORNER_ATTACH_MARGIN)
        ):
            start_point, end_point = (shifted, junction) if is_start else (junction, shifted)
            return replace(
                line,
                x1=start_point[0],
                y1=start_point[1],
                x2=end_point[0],
                y2=end_point[1],
                points=(),
                label_x=None,
                label_y=None,
            )
        return replace(
            line,
            x1=shifted[0] if is_start else line.x1,
            y1=shifted[1] if is_start else line.y1,
            x2=shifted[0] if not is_start else line.x2,
            y2=shifted[1] if not is_start else line.y2,
            points=(),
            label_x=None,
            label_y=None,
        )
    moved = list(points)
    moved[endpoint_index] = shifted
    moved[adjacent_index] = junction
    cleaned = _simplify(moved)
    if len(cleaned) < 2:
        return None
    if any(
        abs(end[0] - start[0]) > 0.01 and abs(end[1] - start[1]) > 0.01
        for start, end in zip(cleaned, cleaned[1:])
    ):
        return None
    return replace(
        line,
        x1=cleaned[0][0],
        y1=cleaned[0][1],
        x2=cleaned[-1][0],
        y2=cleaned[-1][1],
        points=tuple(cleaned[1:-1]),
        label_x=None,
        label_y=None,
    )


def order_side_attachments(
    lines: Sequence[SceneLine],
    surfaces: Mapping[str, Rect],
    valid: Optional[Callable[[SceneLine], bool]] = None,
    reroute: Optional[Callable[[SceneLine, int], Optional[SceneLine]]] = None,
    others: Sequence[SceneLine] = (),
    far_surfaces: Optional[Mapping[str, Rect]] = None,
) -> List[SceneLine]:
    """Order the attach points that share a box side by the other ends.

    ``far_surfaces`` are the sides a straight line may land on at its other
    end (``surfaces`` by default); a straight line whose far end stays on one
    of them slides whole instead of turning into an elbow.

    Phase 15 R9: when several lines leave one side of a box, the attachments are
    sorted like the boxes they reach, so the lines fan out instead of crossing
    each other. ``reroute`` asks the router for a path from the ordered point;
    a group is only reordered when every moved line passes ``valid`` and the
    result draws fewer crossings.
    """
    groups: Dict[Tuple[str, str], List[Tuple[int, bool]]] = {}
    for index, line in enumerate(lines):
        for is_start, element, point in (
            (True, line.source, (line.x1, line.y1)),
            (False, line.target, (line.x2, line.y2)),
        ):
            rect = surfaces.get(element)
            if rect is None or not _on_edge(point, rect, tolerance=0.5):
                continue
            if _at_corner(point, rect, CORNER_ATTACH_MARGIN):
                continue
            groups.setdefault((element, _side(point, rect)), []).append(
                (index, is_start)
            )
    result = list(lines)
    for (element, side), members in sorted(groups.items()):
        if len(members) < 2:
            continue
        rect = surfaces[element]
        horizontal = side in ("top", "bottom")
        axis = 0 if horizontal else 1
        # The coordinate of the other end decides where along the side the line
        # should leave: left-most target on the left of a bottom side, and so on.
        ordered = sorted(
            members,
            key=lambda member: _other_end(result[member[0]], member[1])[axis],
        )
        current = [
            _line_endpoint(result[index], is_start)[axis]
            for index, is_start in ordered
        ]
        if all(
            second - first >= ATTACHMENT_MIN_GAP - 0.01
            for first, second in zip(current, current[1:])
        ):
            continue
        start = rect[0] if horizontal else rect[1]
        extent = rect[2] if horizontal else rect[3]
        low = max(min(current), start + CORNER_ATTACH_MARGIN)
        high = min(max(current), start + extent - CORNER_ATTACH_MARGIN)
        needed = ATTACHMENT_MIN_GAP * (len(ordered) - 1)
        if high - low < needed:
            # The attachments sit on top of each other: spread them around the
            # spot they share, so both routes stay close to their geometry.
            centre = (min(current) + max(current)) / 2
            low = max(start + CORNER_ATTACH_MARGIN, centre - needed / 2)
            high = min(start + extent - CORNER_ATTACH_MARGIN, low + needed)
            low = max(start + CORNER_ATTACH_MARGIN, high - needed)
        if high <= low:
            continue
        # A router that reaches these members draws every one of their lines
        # again. When none of them crosses another relation the only reason to
        # move an attachment is the ordering itself, and the short slide that
        # keeps the ordered point is the line the router would fall back to; a
        # full visibility search per line would cost most of the routing time of
        # a wide phase 15 grid for no crossing it could save.
        crossing_group = any(
            lines_cross(result[index], other)
            for index, _ in ordered
            for other_index, other in enumerate(result)
            if other_index != index
        )
        candidates: List[Tuple[int, SceneLine]] = []
        for position, (index, is_start) in enumerate(ordered):
            value = low + (high - low) * position / (len(ordered) - 1)
            far = result[index].target if is_start else result[index].source
            constrained = _move_attachment(
                result[index],
                is_start,
                horizontal,
                value,
                (far_surfaces if far_surfaces is not None else surfaces).get(far),
            )
            if constrained is None:
                candidates = []
                break
            if (
                reroute is not None
                and not crossing_group
                and (valid is None or valid(constrained))
            ):
                replacement = constrained
            else:
                replacement = reroute(constrained, index) if reroute else constrained
            if replacement is None:
                # The router may find no path from the ordered spot; the moved
                # stub is still a candidate, and ``valid`` judges it.
                replacement = constrained
            candidates.append((index, replacement))
        if not candidates:
            continue
        moved_by_index = {index: moved for index, moved in candidates}
        attached = [
            _line_endpoint(moved_by_index.get(index, result[index]), is_start)[axis]
            for index, is_start in ordered
        ]
        if any(
            first > second + 0.5 for first, second in zip(attached, attached[1:])
        ):
            continue
        if not _attachment_reorder_is_better(
            result,
            candidates,
            valid,
            others,
            may_keep_crossings=min(
                second - first for first, second in zip(current, current[1:])
            )
            < ATTACHMENT_MIN_GAP - 0.01,
        ):
            continue
        for index, moved in candidates:
            result[index] = moved
    return result


def _attachment_reorder_is_better(
    lines: Sequence[SceneLine],
    candidates: Sequence[Tuple[int, SceneLine]],
    valid: Optional[Callable[[SceneLine], bool]],
    others: Sequence[SceneLine] = (),
    may_keep_crossings: bool = False,
) -> bool:
    """Only trade an attachment order for fewer crossings, never for a defect.

    Two lines that left the same spot have to be separated even when that adds
    no crossing; ``may_keep_crossings`` allows that, but never more crossings.
    """
    changed = {index: moved for index, moved in candidates}
    for moved in changed.values():
        if valid is not None and not valid(moved):
            return False
    for index, moved in changed.items():
        for other in list(others) + [
            item for other_index, item in enumerate(lines) if other_index != index
        ]:
            if lines_share_corridor(moved, other):
                return False
    before = 0
    after = 0
    for index, moved in changed.items():
        for other_index, other in enumerate(lines):
            if other_index == index:
                continue
            if other_index in changed and other_index < index:
                # Count each pair of moved lines once.
                continue
            before += 1 if lines_cross(lines[index], other) else 0
            after += 1 if lines_cross(moved, changed.get(other_index, other)) else 0
        for other in others:
            before += 1 if lines_cross(lines[index], other) else 0
            after += 1 if lines_cross(moved, other) else 0
    return after < before or (may_keep_crossings and after == before)


def _simple_candidates(
    start: Point,
    end: Point,
    start_horizontal: bool,
    end_horizontal: bool,
    grid: "_Grid",
    max_bends: int,
) -> List[List[Point]]:
    """Orthogonal paths with 0, 1 or 2 bends between two attachment points."""
    candidates: List[List[Point]] = []
    if start_horizontal == end_horizontal:
        if start_horizontal and abs(start[1] - end[1]) < 0.01:
            candidates.append([start, end])
        elif not start_horizontal and abs(start[0] - end[0]) < 0.01:
            candidates.append([start, end])
        if max_bends >= 1:
            if start_horizontal:
                candidates.append([start, (end[0], start[1]), end])
            else:
                candidates.append([start, (start[0], end[1]), end])
        if max_bends >= 2:
            tracks = grid.xs if start_horizontal else grid.ys
            extra = (
                [(start[0] + end[0]) / 2]
                if start_horizontal
                else [(start[1] + end[1]) / 2]
            )
            for track in list(tracks) + extra:
                if start_horizontal:
                    if min(start[0], end[0]) < track < max(start[0], end[0]):
                        candidates.append(
                            [start, (track, start[1]), (track, end[1]), end]
                        )
                else:
                    if min(start[1], end[1]) < track < max(start[1], end[1]):
                        candidates.append(
                            [start, (start[0], track), (end[0], track), end]
                        )
    else:
        if max_bends >= 1:
            if start_horizontal:
                candidates.append([start, (end[0], start[1]), end])
            else:
                candidates.append([start, (start[0], end[1]), end])
    return candidates


def _simple_route(
    line: SceneLine,
    grid: "_Grid",
    source: Rect,
    target: Rect,
    source_shape: str,
    target_shape: str,
    source_side_y_max: Optional[float],
    max_bends: int = 2,
    alternatives: bool = False,
    reserved: Sequence[SceneLine] = (),
    crossing_lines: Optional[Sequence[SceneLine]] = None,
    corridor_lines: Optional[Sequence[SceneLine]] = None,
) -> Optional[SceneLine]:
    """A direct, L-shaped or two-bend route, when one is clear.

    Compact diagrams prefer at most two bends. Trying these candidates before
    the visibility grid keeps that preference cheap and deterministic; the grid
    still handles anything the simple shapes cannot. ``alternatives`` also tries
    the other side midpoints of each box, which is how a line goes around a
    frame that sits between its natural attachment points. ``crossing_lines``
    ranks the candidates by how many of those lines they cut, so a straight or
    one-bend route from another side of a box is chosen over a crossing one
    (phase 15 R9). ``corridor_lines`` keeps the candidate off a run another
    relation already draws, even when those lines are not obstacles.
    """
    keep_clear = reserved if corridor_lines is None else corridor_lines
    start = (line.x1, line.y1)
    end = (line.x2, line.y2)
    pairs: List[Tuple[Point, Point, str, str]] = []
    if _source_attach_allowed(
        start, source, source_shape, source_side_y_max
    ) and _attach_allowed(end, target, target_shape):
        pairs.append((start, end, _side(start, source), _side(end, target)))
    if alternatives:
        for start_point in _attachment_points(source):
            if not _source_attach_allowed(
                start_point, source, source_shape, source_side_y_max
            ):
                continue
            for end_point in _attachment_points(target):
                if not _attach_allowed(end_point, target, target_shape):
                    continue
                pairs.append(
                    (
                        start_point,
                        end_point,
                        _side(start_point, source),
                        _side(end_point, target),
                    )
                )

    best: Optional[Tuple[int, float, List[Point]]] = None
    best_key = None
    for start_point, end_point, start_side, end_side in pairs:
        start_horizontal = start_side in ("left", "right")
        end_horizontal = end_side in ("left", "right")
        for points in _simple_candidates(
            start_point,
            end_point,
            start_horizontal,
            end_horizontal,
            grid,
            max_bends,
        ):
            cleaned = list(points)
            if len(cleaned) < 2:
                continue
            if any(
                not _segment_clear_for_simple(first, second, grid)
                for first, second in zip(cleaned, cleaned[1:])
            ):
                continue
            if line_hugs_box_border(cleaned, source) or line_hugs_box_border(
                cleaned, target
            ):
                continue
            candidate_line = replace(
                line,
                x1=cleaned[0][0],
                y1=cleaned[0][1],
                x2=cleaned[-1][0],
                y2=cleaned[-1][1],
                points=tuple(cleaned[1:-1]),
            )
            if any(
                lines_share_corridor(candidate_line, previous)
                for previous in keep_clear
                if previous.source != line.source or previous.target != line.target
            ):
                continue
            length = sum(
                math.hypot(second[0] - first[0], second[1] - first[1])
                for first, second in zip(cleaned, cleaned[1:])
            )
            bends = len(cleaned) - 2
            crossings = (
                line_crossing_count(candidate_line, crossing_lines)
                if crossing_lines
                else 0
            )
            candidate_key = (
                crossings,
                bends,
                round(length, 6),
                tuple(
                    (round(x, 3), round(y, 3)) for x, y in cleaned
                ),
            )
            if best_key is None or candidate_key < best_key:
                best_key = candidate_key
                best = (bends, length, cleaned)
    if best is None:
        return None
    cleaned = best[2]
    return replace(
        line,
        x1=cleaned[0][0],
        y1=cleaned[0][1],
        x2=cleaned[-1][0],
        y2=cleaned[-1][1],
        points=tuple(cleaned[1:-1]),
        label_x=None,
        label_y=None,
    )


def _straight_route(
    line: SceneLine,
    grid: "_Grid",
    source: Rect,
    target: Rect,
    source_shape: str,
    target_shape: str,
    source_side_y_max: Optional[float] = None,
    source_compact: bool = False,
    target_compact: bool = False,
) -> Optional[SceneLine]:
    """One straight run between two boxes that share a column or a row.

    A writer straight above its database reads best as a single vertical line;
    the grid search would add a jog to reach the middle of each side. The run
    takes the free track closest to the middle of the overlap.
    """
    candidates: List[Tuple[float, Point, Point]] = []
    low = max(source[0], target[0])
    high = min(source[0] + source[2], target[0] + target[2])
    if high > low:
        above = source[1] + source[3] <= target[1]
        below = target[1] + target[3] <= source[1]
        if above or below:
            start_y = source[1] + source[3] if above else source[1]
            end_y = target[1] if above else target[1] + target[3]
            middle = (low + high) / 2
            for x in grid.xs + [middle]:
                if low < x < high:
                    candidates.append((abs(x - middle), (x, start_y), (x, end_y)))
    low = max(source[1], target[1])
    high = min(source[1] + source[3], target[1] + target[3])
    if high > low:
        left = source[0] + source[2] <= target[0]
        right = target[0] + target[2] <= source[0]
        if left or right:
            start_x = source[0] + source[2] if left else source[0]
            end_x = target[0] if left else target[0] + target[2]
            middle = (low + high) / 2
            for y in grid.ys + [middle]:
                if low < y < high:
                    candidates.append((abs(y - middle), (start_x, y), (end_x, y)))
    for _, start, end in sorted(candidates):
        if not (
            _source_attach_allowed(start, source, source_shape, source_side_y_max)
            and _attach_allowed(end, target, target_shape)
        ):
            continue
        if any(_segment_hits_rect(start, end, rect, tolerance=0.1) for rect in grid.foreign):
            continue
        if any(grid._on_frame_border(start, end, frame) for frame in grid.frames):
            continue
        start = _onto_cap(start, source, source_shape, source_compact)
        end = _onto_cap(end, target, target_shape, target_compact)
        return replace(
            line,
            x1=start[0],
            y1=start[1],
            x2=end[0],
            y2=end[1],
            points=(),
            label_x=None,
            label_y=None,
        )
    return None


def _defect_rank(defects: Sequence[LineDefect]) -> Tuple[int, int]:
    hard = sum(1 for item in defects if item.kind in ("element", "label", "header"))
    return hard, len(defects)


# The defects the scene checks report as errors: a route with one of these must
# not be drawn when another candidate avoids it (phase 14 review 1). A frame
# header crossing, a corner clip or an extra frame crossing stays a warning.
ERROR_DEFECT_KINDS = frozenset({"element", "label", "hug", "corridor"})


def _error_count(defects: Sequence[LineDefect]) -> int:
    return sum(1 for item in defects if item.kind in ERROR_DEFECT_KINDS)


def _foreign_frame_crossings(
    line: SceneLine, frames: Sequence[SceneFrame], boxes: Sequence[SceneBox]
) -> int:
    """How often a line crosses a frame that holds neither of its ends."""
    by_id = {box.id: box for box in boxes}
    source = by_id.get(line.source)
    target = by_id.get(line.target)
    if source is None or target is None:
        return 0
    count = 0
    for frame in frames:
        rect = (frame.x, frame.y, frame.w, frame.h)
        if _inside(rect, (source.x + source.w / 2, source.y + source.h / 2)):
            continue
        if _inside(rect, (target.x + target.w / 2, target.y + target.h / 2)):
            continue
        count += frame_crossings(frame, line)
    return count


def _bend_count(line: SceneLine) -> int:
    """How many corners a drawn line has."""
    return max(0, len(line_points(line)) - 2)


def orthogonal_fallback(
    line: SceneLine,
    boxes: Sequence[SceneBox] = (),
    frames: Sequence[SceneFrame] = (),
) -> SceneLine:
    """The best elbow between a line's own endpoints; never a diagonal.

    Phase 15 review 1: a relation that the router could not place kept the
    straight segment the clipper drew, which on a grid may run diagonally across
    two tracks. Every relation of a phase 13+ figure is drawn orthogonally: when
    no clean route exists, the elbow with the fewest defects is used and the
    checks report what it crosses, instead of drawing a diagonal the checks
    never see.
    """
    if not has_diagonal_segment(line):
        return line
    points = line_points(line)
    if len(points) < 2:
        return line
    best: Optional[SceneLine] = None
    best_key = None
    for horizontal_first in (True, False):
        drawn: List[Point] = [points[0]]
        for start, end in zip(points, points[1:]):
            if abs(start[0] - end[0]) > 1e-6 and abs(start[1] - end[1]) > 1e-6:
                corner = (end[0], start[1]) if horizontal_first else (start[0], end[1])
                drawn.append(corner)
            drawn.append(end)
        cleaned: List[Point] = [drawn[0]]
        for point in drawn[1:]:
            if (
                abs(point[0] - cleaned[-1][0]) > 1e-9
                or abs(point[1] - cleaned[-1][1]) > 1e-9
            ):
                cleaned.append(point)
        if len(cleaned) < 2:
            continue
        candidate = replace(
            line,
            x1=cleaned[0][0],
            y1=cleaned[0][1],
            x2=cleaned[-1][0],
            y2=cleaned[-1][1],
            points=tuple(cleaned[1:-1]),
            label_x=None,
            label_y=None,
        )
        defects = line_defects(candidate, frames, boxes)
        length = sum(
            abs(second[0] - first[0]) + abs(second[1] - first[1])
            for first, second in zip(cleaned, cleaned[1:])
        )
        key = (len(defects), round(length, 6), horizontal_first)
        if best_key is None or key < best_key:
            best_key = key
            best = candidate
    return best if best is not None else line


def route_frame_lines(
    lines: Sequence[SceneLine],
    boxes: Sequence[SceneBox],
    frames: Sequence[SceneFrame],
    strict_frames: bool = False,
    force_orthogonal: Optional[set] = None,
) -> List[SceneLine]:
    """Re-route only the lines a frame header, corner or extra crossing spoils.

    ``force_orthogonal`` names relation pairs a compact diagram draws as an
    orthogonal path even when the straight line has no defect: a long diagonal
    across several tracks is replaced by one with at most two bends.
    """
    forced_pairs = force_orthogonal or set()
    routed: List[SceneLine] = []
    for line in lines:
        forced = (
            (line.source, line.target) in forced_pairs
            and has_diagonal_segment(line)
        )
        # Phase 15 review 1: a phase 13+ figure never draws a relation as a
        # diagonal, even when the clipper left one the router had no reason to
        # touch. Treat it as a defect so the router looks for a proper route.
        diagonal = strict_frames and has_diagonal_segment(line)
        if forced:
            candidate = orthogonal_route(
                line,
                boxes,
                frames,
                reserved=routed,
                strict_frames=True,
                max_bends=2,
                straight_first=True,
            )
            if candidate is None:
                candidate = orthogonal_route(
                    line,
                    boxes,
                    frames,
                    strict_frames=True,
                    max_bends=2,
                    straight_first=True,
                )
            if candidate is None:
                candidate = orthogonal_route(
                    line, boxes, frames, reserved=routed, strict_frames=True
                )
            if candidate is None:
                candidate = orthogonal_route(line, boxes, frames)
            if (
                candidate is not None
                and strict_frames
                and not has_diagonal_segment(candidate)
                and line_crossing_count(candidate, routed)
            ):
                # Phase 15 R9: a forced orthogonal route that cuts another
                # relation gives way to one from another side of the box.
                crossings = line_crossing_count(candidate, routed)
                alternatives = orthogonal_route(
                    line,
                    boxes,
                    frames,
                    reserved=routed,
                    strict_frames=True,
                    max_bends=2,
                    alternatives=True,
                    crossing_lines=routed,
                )
                if alternatives is None:
                    # The reserved lines may close every corridor the ordered
                    # attachment left; try the same shapes among the boxes and
                    # frames alone, still counting what the route would cross.
                    alternatives = orthogonal_route(
                        line,
                        boxes,
                        frames,
                        strict_frames=True,
                        max_bends=2,
                        alternatives=True,
                        crossing_lines=routed,
                        corridor_lines=routed,
                    )
                if (
                    alternatives is not None
                    and not has_diagonal_segment(alternatives)
                    and not [
                        defect
                        for defect in line_defects(
                            alternatives, frames, boxes, check_hugs=True
                        )
                        if defect.kind in ERROR_DEFECT_KINDS
                    ]
                    and line_crossing_count(alternatives, routed) < crossings
                ):
                    candidate = alternatives
            if candidate is not None and not has_diagonal_segment(candidate):
                routed.append(candidate)
                continue
        defects = line_defects(line, frames, boxes, check_hugs=strict_frames)
        if diagonal and not defects and not forced:
            # A phase 13+ figure draws a short diagonal orthogonally. The elbow
            # between the line's own endpoints is the cheapest replacement; if
            # it runs into a box, a two- or four-bend candidate is tried before
            # the elbow is kept and its defects reported (phase 15 review 1).
            elbow = orthogonal_fallback(line, boxes, frames)
            for bends in (2, 4):
                simple = orthogonal_route(
                    line,
                    boxes,
                    frames,
                    strict_frames=strict_frames,
                    max_bends=bends,
                    simple_only=True,
                )
                if (
                    simple is not None
                    and not has_diagonal_segment(simple)
                    and not line_defects(
                        simple, frames, boxes, check_hugs=strict_frames
                    )
                ):
                    routed.append(simple)
                    break
            else:
                routed.append(elbow)
            continue
        if strict_frames:
            before_bends = _bend_count(line)
            before_crossings = _foreign_frame_crossings(line, frames, boxes)
            if before_bends > 2 or before_crossings:
                simple = orthogonal_route(
                    line,
                    boxes,
                    frames,
                    reserved=routed,
                    strict_frames=True,
                    max_bends=2,
                    simple_only=True,
                )
                if simple is not None and (
                    _bend_count(simple) < before_bends
                    or _foreign_frame_crossings(simple, frames, boxes)
                    < before_crossings
                ):
                    line = simple
                    defects = line_defects(
                        line, frames, boxes, check_hugs=strict_frames
                    )
        if not defects and not diagonal:
            if strict_frames and len(routed) <= MAX_REPAIR_LINES:
                partners = line_crossing_partners(line, routed)
                crossings = len(partners)
                if crossings and any(
                    {line.source, line.target}
                    & {partner.source, partner.target}
                    for partner in partners
                ):
                    # A clean route that cuts a relation from the same box gives
                    # way to a straight or one-bend route from another side of
                    # the box (phase 15 R9). A crossing between unrelated
                    # relations is normally unavoidable in a dense figure, so it
                    # is left alone.
                    alternative = orthogonal_route(
                        line,
                        boxes,
                        frames,
                        reserved=routed,
                        strict_frames=True,
                        max_bends=1,
                        alternatives=True,
                        crossing_lines=routed,
                    )
                    if (
                        alternative is not None
                        and not line_defects(
                            alternative, frames, boxes, check_hugs=True
                        )
                        and line_crossing_count(alternative, routed) < crossings
                    ):
                        line = alternative
            routed.append(line)
            continue
        candidate = None
        if strict_frames:
            candidate = orthogonal_route(
                line,
                boxes,
                frames,
                reserved=routed,
                strict_frames=True,
                max_bends=2,
            )
        if candidate is None:
            candidate = orthogonal_route(
                line, boxes, frames, reserved=routed, strict_frames=strict_frames
            )
        if candidate is None and strict_frames:
            candidate = orthogonal_route(line, boxes, frames, reserved=routed)
        if candidate is None:
            routed.append(line)
            continue
        if strict_frames:
            before = _foreign_frame_crossings(line, frames, boxes)
            after = _foreign_frame_crossings(candidate, frames, boxes)
            if after < before:
                routed.append(candidate)
                continue
            if after > before:
                routed.append(line)
                continue
        candidate_defects = line_defects(
            candidate, frames, boxes, check_hugs=strict_frames
        )
        if (diagonal and not candidate_defects) or len(
            candidate_defects
        ) < len(defects):
            routed.append(candidate)
        else:
            routed.append(line)
    if strict_frames and len(routed) <= MAX_REPAIR_LINES:
        surfaces = {
            box.id: (box.x, box.y, box.w, box.h)
            for box in boxes
            if box.shape in RECTANGULAR_SHAPES
        }
        box_obstacles = {
            box.id: [(box.x, box.y, box.w, box.h)] for box in boxes
        }
        # Where a straight line may land when it slides whole: a rectangle's
        # sides, or a cylinder's straight body between its caps.
        far_surfaces = dict(surfaces)
        for box in boxes:
            if box.shape == "can":
                from docforge.diagrams.layout import can_cap_height

                cap = can_cap_height(box.h, getattr(box, "compact", False))
                far_surfaces[box.id] = (box.x, box.y + cap, box.w, box.h - 2 * cap)

        def _attachment_ok(candidate: SceneLine) -> bool:
            return not [
                defect
                for defect in line_defects(
                    candidate,
                    frames,
                    boxes,
                    obstacles=box_obstacles,
                    check_hugs=True,
                )
                if defect.kind in ERROR_DEFECT_KINDS
            ]

        def _reroute_attachment(constrained: SceneLine, index: int):
            reserved = [
                item for position, item in enumerate(routed) if position != index
            ]
            return orthogonal_route(
                constrained,
                boxes,
                frames,
                reserved=reserved,
                source_rect=_attachment_rect(constrained.x1, constrained.y1),
                target_rect=_attachment_rect(constrained.x2, constrained.y2),
                strict_frames=True,
                max_bends=2,
                crossing_lines=reserved,
            )

        def _reduce(line: SceneLine, others: Sequence[SceneLine], bends: int):
            candidate = orthogonal_route(
                line,
                boxes,
                frames,
                reserved=others,
                strict_frames=True,
                max_bends=bends,
                alternatives=True,
                crossing_lines=others,
                corridor_lines=others,
            )
            if candidate is None:
                candidate = orthogonal_route(
                    line,
                    boxes,
                    frames,
                    strict_frames=True,
                    max_bends=bends,
                    alternatives=True,
                    crossing_lines=others,
                    corridor_lines=others,
                )
            if candidate is None or not _attachment_ok(candidate):
                return None
            return candidate

        routed = order_side_attachments(
            routed,
            surfaces,
            valid=_attachment_ok,
            reroute=_reroute_attachment,
            far_surfaces=far_surfaces,
        )
        # The crossing pass may leave a line back on a neighbour's attachment, so
        # the order runs again and each repair keeps the checks in charge.
        for _ in range(2):
            if len(line_crossing_pairs(routed)) > MAX_CROSSING_REPAIRS:
                break
            routed = reduce_line_crossings(routed, _reduce)
            routed = order_side_attachments(
                routed,
                surfaces,
                valid=_attachment_ok,
                reroute=_reroute_attachment,
                far_surfaces=far_surfaces,
            )
    if strict_frames:
        # The final pass runs after the crossing repairs, so a line a repair left
        # diagonal still becomes the elbow with the fewest defects (phase 15
        # review 1); an orthogonal line is returned untouched.
        routed = [
            orthogonal_fallback(line, boxes, frames) for line in routed
        ]
    return routed


def route_cloud_lines(
    lines: Sequence[SceneLine],
    boxes: Sequence[SceneBox],
    frames: Sequence[SceneFrame],
    padded_icons: Dict[str, Rect],
    obstacles: Dict[str, Sequence[Rect]],
    own_labels: Dict[str, Rect],
    icon_gap: float = 6.0,
    strict_frames: bool = False,
    force_orthogonal: Optional[set] = None,
    reserved: Sequence[SceneLine] = (),
) -> List[SceneLine]:
    """Route cloud relations around element icon/label obstacles onto icon frames.

    ``strict_frames`` selects the phase 13/14 rules. In that mode no candidate
    the scene checks reject (a route its own box border, its own label or a
    foreign element) is drawn when another side or corridor avoids it: the
    cross pass retries the other attachment points before giving up.
    ``reserved`` seeds the relations a later repair pass must keep clear of.
    Only the newly routed lines are returned; the reserved seeds stay in the
    scene and never replace a relation they were merely protecting.
    """
    forced_pairs = force_orthogonal or set()
    by_id = {box.id: box for box in boxes}
    routed: List[SceneLine] = list(reserved)
    for line in lines:
        forced = (
            (line.source, line.target) in forced_pairs
            and has_diagonal_segment(line)
        )
        defects = line_defects(
            line,
            frames,
            boxes,
            obstacles=obstacles,
            own_labels=own_labels,
            check_hugs=strict_frames,
        )
        diagonal = strict_frames and has_diagonal_segment(line)
        crossing_siblings: List[SceneLine] = []
        if strict_frames and len(lines) <= MAX_REPAIR_LINES:
            partners = line_crossing_partners(line, routed)
            crossing_siblings = [
                other
                for other in partners
                if {line.source, line.target} & {other.source, other.target}
            ]
        if not defects and not forced and not diagonal and not crossing_siblings:
            # A crossing between unrelated relations is normally unavoidable in
            # a dense figure; only a fan leaving the same box is retried on
            # another side (phase 15 R9).
            routed.append(line)
            continue
        if diagonal and not defects and not forced:
            # The elbow between the line's own endpoints is the cheapest
            # orthogonal replacement; if it hits an element, a two- or four-bend
            # candidate is tried before the elbow is kept and its defects
            # reported (phase 15 review 1).
            elbow = orthogonal_fallback(line, boxes, frames)
            for bends in (2, 4):
                simple = orthogonal_route(
                    line,
                    boxes,
                    frames,
                    strict_frames=strict_frames,
                    max_bends=bends,
                    simple_only=True,
                )
                if (
                    simple is not None
                    and not has_diagonal_segment(simple)
                    and not line_defects(
                        simple,
                        frames,
                        boxes,
                        obstacles=obstacles,
                        own_labels=own_labels,
                        check_hugs=strict_frames,
                    )
                ):
                    routed.append(simple)
                    break
            else:
                routed.append(elbow)
            continue
        source_box = by_id.get(line.source)
        target_box = by_id.get(line.target)
        s_icon = padded_icons.get(line.source)
        t_icon = padded_icons.get(line.target)
        if source_box is None or target_box is None or s_icon is None or t_icon is None:
            routed.append(line)
            continue

        foreign_rects: List[Rect] = []
        for box in boxes:
            if box.id in (line.source, line.target):
                continue
            for rect in obstacles.get(box.id, ()):
                foreign_rects.append(
                    (
                        rect[0] - BOX_CLEARANCE,
                        rect[1] - BOX_CLEARANCE,
                        rect[2] + 2 * BOX_CLEARANCE,
                        rect[3] + 2 * BOX_CLEARANCE,
                    )
                )

        target_rect = t_icon
        if line.target in own_labels:
            tl = own_labels[line.target]
            block_left = min(tl[0] - 4.0, t_icon[0])
            block_right = max(tl[0] + tl[2] + 4.0, t_icon[0] + t_icon[2])
            block_top = t_icon[1] + t_icon[3] - icon_gap
            block_bottom = max(tl[1] + tl[3], target_box.y + target_box.h) + icon_gap
            foreign_rects.append(
                (block_left, block_top, block_right - block_left, block_bottom - block_top)
            )

        if line.bidirectional or line.source not in own_labels:
            source_rect = s_icon
            source_side_y_max: Optional[float] = None
            if line.source in own_labels:
                sl = own_labels[line.source]
                block_left = min(sl[0] - 4.0, s_icon[0])
                block_right = max(sl[0] + sl[2] + 4.0, s_icon[0] + s_icon[2])
                block_top = s_icon[1] + s_icon[3] - icon_gap
                block_bottom = max(sl[1] + sl[3], source_box.y + source_box.h) + icon_gap
                foreign_rects.append(
                    (
                        block_left,
                        block_top,
                        block_right - block_left,
                        block_bottom - block_top,
                    )
                )
        else:
            # A downward cloud line leaves under the source box. The label block
            # may sit inside the box or hang below it; the clipper keeps the
            # label clear and the routed start still lands on the element's
            # attachment edge (phase 15 review 1).
            sl = own_labels[line.source]
            bottom_y = source_box.y + source_box.h + icon_gap
            source_rect = (
                s_icon[0],
                s_icon[1],
                s_icon[2],
                max(bottom_y - s_icon[1], s_icon[3]),
            )
            source_side_y_max = s_icon[1] + s_icon[3] - CORNER_ATTACH_MARGIN
            wing_top = s_icon[1] + s_icon[3] - icon_gap
            wing_bottom = bottom_y - 2.0
            if wing_bottom > wing_top:
                if sl[0] - 4.0 < s_icon[0]:
                    foreign_rects.append(
                        (
                            sl[0] - 4.0,
                            wing_top,
                            s_icon[0] - (sl[0] - 4.0),
                            wing_bottom - wing_top,
                        )
                    )
                if sl[0] + sl[2] + 4.0 > s_icon[0] + s_icon[2]:
                    foreign_rects.append(
                        (
                            s_icon[0] + s_icon[2],
                            wing_top,
                            (sl[0] + sl[2] + 4.0) - (s_icon[0] + s_icon[2]),
                            wing_bottom - wing_top,
                        )
                    )

        scored: Dict[int, Tuple[int, int, int, int]] = {}
        attempts: List[Dict[str, object]] = []
        if strict_frames:
            # The historical order first, so a clean route keeps its exact
            # geometry; the cross pass (other side midpoints) only matters when
            # every plain candidate is one the checks reject.
            attempts.append(
                {
                    "strict_frames": True,
                    "max_bends": 2,
                    "straight_first": forced,
                }
            )
            # The cross pass (other side midpoints) is cheaper than the full
            # visibility search and finds the three- or four-bend detour a dense
            # grid needs (phase 15 review 1).
            attempts.append(
                {
                    "strict_frames": True,
                    "max_bends": 4,
                    "straight_first": forced,
                    "alternatives": True,
                }
            )
        attempts.append({"strict_frames": strict_frames})
        if strict_frames:
            attempts.append({})
            attempts.append(
                {
                    "strict_frames": True,
                    "max_bends": 2,
                    "straight_first": forced,
                    "alternatives": True,
                }
            )
            attempts.append({"strict_frames": True, "alternatives": True})
            if crossing_siblings:
                # A clean route that cuts another relation from the same box
                # gives way to a straight or one-bend route from another side
                # of the icon (phase 15 R9).
                attempts.insert(
                    0,
                    {
                        "strict_frames": True,
                        "max_bends": 1,
                        "alternatives": True,
                        "crossing_lines": list(routed),
                    },
                )

        def _score(candidate: SceneLine) -> Tuple[int, int, int, int]:
            cached = scored.get(id(candidate))
            if cached is not None:
                return cached
            candidate_defects = line_defects(
                candidate,
                frames,
                boxes,
                obstacles=obstacles,
                own_labels=own_labels,
                check_hugs=strict_frames,
            )
            candidate_crossings = (
                line_crossing_count(candidate, routed) if strict_frames else 0
            )
            scored[id(candidate)] = (
                _error_count(candidate_defects),
                candidate_crossings,
            ) + _defect_rank(candidate_defects)
            return scored[id(candidate)]

        options: List[SceneLine] = []
        for settings in attempts:
            candidate = orthogonal_route(
                line,
                boxes,
                frames,
                reserved=routed,
                source_rect=source_rect,
                target_rect=target_rect,
                foreign_rects=foreign_rects,
                source_side_y_max=source_side_y_max,
                **settings,
            )
            if candidate is None:
                continue
            if forced and has_diagonal_segment(candidate):
                continue
            options.append(candidate)
            if not strict_frames:
                break
            if _score(candidate)[0] == 0:
                break
        if not options and routed and strict_frames:
            # Every track the reserved lines leave is closed to this relation.
            # As a last resort the boxes and frames alone decide the route; a
            # clean candidate is better than the defective line it replaces
            # (phase 14 review 3).
            for settings in attempts:
                candidate = orthogonal_route(
                    line,
                    boxes,
                    frames,
                    source_rect=source_rect,
                    target_rect=target_rect,
                    foreign_rects=foreign_rects,
                    source_side_y_max=source_side_y_max,
                    **settings,
                )
                if candidate is None:
                    continue
                if forced and has_diagonal_segment(candidate):
                    continue
                options.append(candidate)
                if _score(candidate)[0] == 0:
                    break
        if not options:
            routed.append(line)
            continue
        if not strict_frames:
            # A default diagram keeps the historical acceptance exactly: the
            # candidate replaces the line only when its defect rank improves.
            candidate = options[0]
            if forced:
                routed.append(
                    candidate
                    if not has_diagonal_segment(candidate)
                    else line
                )
                continue
            candidate_defects = line_defects(
                candidate,
                frames,
                boxes,
                obstacles=obstacles,
                own_labels=own_labels,
                check_hugs=False,
            )
            if _defect_rank(candidate_defects) < _defect_rank(defects):
                routed.append(candidate)
            else:
                routed.append(line)
            continue
        best = min(options, key=_score)
        best_score = _score(best)
        line_score = _score(line)
        accept = best_score[0] < line_score[0]
        if not accept and diagonal and best_score[0] == 0:
            # The diagonal was the only reason to re-route, so a clean
            # orthogonal candidate is the route that replaces it.
            accept = True
        if (
            not accept
            and best_score[0] == line_score[0]
            and best_score[1] < line_score[1]
        ):
            # Phase 15 R9: fewer crossings win even when both routes pass the
            # checks, as long as neither draws an error the other avoids.
            accept = True
        if not accept and forced and best_score[0] == 0:
            # A legal orthogonal route is what the forced pair asked for, even
            # when the diagonal it replaces was clean itself.
            accept = True
        if (
            not accept
            and best_score[0] == line_score[0]
            and best_score[1] == line_score[1]
            and best_score[2:] < line_score[2:]
        ):
            accept = True
        if accept:
            routed.append(best)
        else:
            routed.append(line)
    if strict_frames:
        seeded = routed[: len(reserved)]
        new_lines = routed[len(reserved) :]
        if len(new_lines) > MAX_REPAIR_LINES:
            # A dense cloud figure spends its routing budget on the routes it
            # needs; the crossing-aware choice above already avoided the
            # crossings it could (phase 15 R9).
            return [
                orthogonal_fallback(line, boxes, frames) for line in new_lines
            ]

        def _reroute_attachment(constrained: SceneLine, index: int):
            return orthogonal_route(
                constrained,
                boxes,
                frames,
                reserved=list(seeded)
                + [
                    item
                    for position, item in enumerate(new_lines)
                    if position != index
                ],
                source_rect=padded_icons.get(constrained.source),
                target_rect=padded_icons.get(constrained.target),
                foreign_rects=[
                    (
                        rect[0] - BOX_CLEARANCE,
                        rect[1] - BOX_CLEARANCE,
                        rect[2] + 2 * BOX_CLEARANCE,
                        rect[3] + 2 * BOX_CLEARANCE,
                    )
                    for box in boxes
                    if box.id not in (constrained.source, constrained.target)
                    for rect in obstacles.get(box.id, ())
                ],
                strict_frames=True,
                max_bends=2,
                crossing_lines=list(seeded)
                + [
                    item
                    for position, item in enumerate(new_lines)
                    if position != index
                ],
            )

        ordered = order_side_attachments(
            new_lines,
            padded_icons,
            valid=lambda candidate: not [
                defect
                for defect in line_defects(
                    candidate,
                    frames,
                    boxes,
                    obstacles=obstacles,
                    own_labels=own_labels,
                    check_hugs=True,
                )
                if defect.kind in ERROR_DEFECT_KINDS
            ],
            reroute=_reroute_attachment,
            others=seeded,
        )
    if strict_frames:
        # The final pass runs after the crossing repairs, so a line a repair left
        # diagonal still becomes the elbow with the fewest defects (phase 15
        # review 1); an orthogonal line is returned untouched.
        ordered = [
            orthogonal_fallback(line, boxes, frames) for line in ordered
        ]
        return ordered
    return routed[len(reserved) :]
