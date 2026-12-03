"""Semantic checks for diagrams.

A problem is an error unless it says otherwise: the notation warnings follow the
C4 model recommendations and never fail ``validate``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Literal, Optional, Sequence, Set, Tuple

from docforge.diagrams.autolayout import place_diagram
from docforge.diagrams.infra import MIGRATION_KIND
from docforge.diagrams.layout import (
    LINE_HEIGHT,
    MAX_DESCRIPTION_LINES,
    MAX_LABEL_LINES,
    MAX_RELATION_LINES,
    MAX_TECHNOLOGY_LINES,
    TEXT_PAD,
    Scene,
    SceneFrame,
    boundary_element_ids,
    boundary_pad,
    boundary_rects,
    box_text_lines,
    build_scene,
    box_text_inset,
    element_boxes,
    element_cells,
    element_chrome_height,
    element_shape,
    element_text_width,
    element_text_wraps,
    frame_label_box_overlaps,
    frames_compact,
    label_problems,
    line_points,
    relation_label_lines,
    relation_segments,
    segment_crosses_rect,
    uses_new_layout,
)
from docforge.diagrams.model import (
    ELEMENT_SHAPES,
    Diagram,
    DiagramError,
    layout_mixed_message,
    layout_mode,
    parse_diagram,
)

MANUAL_HINT = "set `at` by hand for these elements"
MANUAL_RULES = frozenset({"diagram_line_crosses_element", "diagram_boundary_overlap"})

# The generic relation labels C4 asks authors to replace with the real action.
VAGUE_RELATION_LABELS = frozenset(
    {
        "uses",
        "use",
        "uses data",
        "calls",
        "call",
        "connects to",
        "connects",
        "talks to",
        "communicates with",
        "interacts with",
        "depends on",
        "depends",
        "references",
    }
)
DESCRIBED_KINDS = frozenset({"person", "system", "container", "component"})
TECHNOLOGY_KINDS = frozenset({"container", "component", "database", "queue"})
NESTING_TYPES = frozenset({"c4-container", "c4-component"})


@dataclass(frozen=True)
class DiagramProblem:
    """One rule that a diagram breaks, as an error, a warning or an observation."""

    rule: str
    message: str
    severity: Literal["error", "warning", "info"] = "error"
    # The element, frame and relation ids the problem is about, for --json.
    ids: Tuple[str, ...] = ()


def _intersects(
    first: Tuple[float, float, float, float], second: Tuple[float, float, float, float]
) -> bool:
    x1, y1, w1, h1 = first
    x2, y2, w2, h2 = second
    return x1 < x2 + w2 and x2 < x1 + w1 and y1 < y2 + h2 and y2 < y1 + h1


def kind_problems(diagram: Diagram) -> List[DiagramProblem]:
    problems = []
    for element in diagram.elements:
        if element.kind not in diagram.allowed_kinds:
            allowed = ", ".join(sorted(diagram.allowed_kinds))
            problems.append(
                DiagramProblem(
                    "diagram_kind",
                    f"element '{element.id}' has kind '{element.kind}', "
                    f"which is not allowed for {diagram.type}; allowed kinds: {allowed}",
                )
            )
    return problems


def shape_problems(diagram: Diagram) -> List[DiagramProblem]:
    """A C4 container shape is only meaningful on a container or a component."""
    problems = []
    for element in diagram.elements:
        if not element.shape:
            continue
        if element.shape not in ELEMENT_SHAPES or element.kind not in ("container", "component"):
            problems.append(
                DiagramProblem(
                    "diagram_syntax",
                    f"element '{element.id}' is a {element.kind} and cannot have "
                    f"shape '{element.shape}'; only container and component elements "
                    "may set a shape",
                )
            )
    return problems


def duplicate_id_problems(diagram: Diagram) -> List[DiagramProblem]:
    problems = []
    seen: Set[str] = set()
    for identifier in [element.id for element in diagram.elements] + [
        boundary.id for boundary in diagram.boundaries
    ]:
        if identifier in seen:
            problems.append(
                DiagramProblem(
                    "diagram_duplicate_id",
                    f"duplicate id '{identifier}' (elements and boundaries share one namespace)",
                )
            )
        seen.add(identifier)
    return problems


def reference_problems(diagram: Diagram) -> List[DiagramProblem]:
    elements = {element.id for element in diagram.elements}
    boundaries = {boundary.id for boundary in diagram.boundaries}
    problems = []
    for boundary in diagram.boundaries:
        for element_id in boundary.contains:
            if element_id == boundary.id:
                problems.append(
                    DiagramProblem(
                        "diagram_node_cycle",
                        f"boundary '{boundary.id}' contains itself",
                    )
                )
            elif element_id in boundaries:
                if diagram.type not in NESTING_TYPES:
                    problems.append(
                        DiagramProblem(
                            "diagram_boundary_nesting",
                            f"boundary '{boundary.id}' contains boundary "
                            f"'{element_id}'; nested boundaries need a c4-container "
                            "or c4-component diagram",
                        )
                    )
            elif element_id not in elements:
                problems.append(
                    DiagramProblem(
                        "diagram_unknown_reference",
                        f"boundary '{boundary.id}' contains unknown element '{element_id}'",
                    )
                )
    for relation in diagram.relations:
        for element_id in (relation.from_, relation.to):
            if element_id not in elements:
                problems.append(
                    DiagramProblem(
                        "diagram_unknown_reference",
                        f"relation '{relation.from_}' -> '{relation.to}' "
                        f"names unknown element '{element_id}'",
                    )
                )
    return problems


def _overlap_problems(diagram: Diagram) -> List[DiagramProblem]:
    from docforge.diagrams.model import element_block, element_span

    if any(element_span(element) != (1, 1) for element in diagram.elements):
        problems: List[DiagramProblem] = []
        elements = list(diagram.elements)
        for index, first in enumerate(elements):
            first_block = element_block(first)
            for second in elements[index + 1 :]:
                second_block = element_block(second)
                if not (
                    first_block[2] < second_block[0]
                    or second_block[2] < first_block[0]
                    or first_block[3] < second_block[1]
                    or second_block[3] < first_block[1]
                ):
                    problems.append(
                        DiagramProblem(
                            "diagram_overlap",
                            f"elements '{first.id}' and '{second.id}' overlap: "
                            f"'{first.id}' covers cells {first_block} and "
                            f"'{second.id}' covers cells {second_block}",
                        )
                    )
        return problems

    problems = []
    occupied: Dict[Tuple[int, int], str] = {}
    for element in diagram.elements:
        cell = (element.at[0], element.at[1])
        if cell in occupied:
            problems.append(
                DiagramProblem(
                    "diagram_overlap",
                    f"elements '{occupied[cell]}' and '{element.id}' share cell "
                    f"[{cell[0]}, {cell[1]}]",
                )
            )
        else:
            occupied[cell] = element.id
    return problems


def _boundary_problems(diagram: Diagram) -> List[DiagramProblem]:
    """A frame must not cover a foreign element, and sibling frames cannot meet.

    A nested boundary is inside its parent, so ancestor/descendant pairs are
    expected to intersect; only unrelated frames are compared.
    """
    problems: List[DiagramProblem] = []
    cells = element_cells(diagram)
    rects = boundary_rects(diagram)
    resolved = boundary_element_ids(diagram)
    boundary_ids = {boundary.id for boundary in diagram.boundaries}

    for boundary in diagram.boundaries:
        rect = rects.get(boundary.id)
        if rect is None:
            continue
        contained = set(resolved.get(boundary.id, ()))
        for element in diagram.elements:
            if element.id in contained:
                continue
            if element.id in cells and _intersects(rect, cells[element.id]):
                problems.append(
                    DiagramProblem(
                        "diagram_boundary_overlap",
                        f"boundary '{boundary.id}' covers element '{element.id}', "
                        "which it does not contain (measured in the classic style)",
                    )
                )

    # Sibling frame intersections are reported by ``frame_overlap_problems`` on
    # the drawn scene, which knows all frame types and the style it measured.
    if any(
        member in boundary_ids
        for boundary in diagram.boundaries
        for member in boundary.contains
    ):
        problems.extend(_boundary_nesting_problems(diagram))
    return problems


def _boundary_nesting_problems(diagram: Diagram) -> List[DiagramProblem]:
    """A member sits in one parent boundary, and containment cannot be cyclic."""
    problems: List[DiagramProblem] = []
    ids = {boundary.id for boundary in diagram.boundaries}
    parent_of: Dict[str, str] = {}
    for boundary in diagram.boundaries:
        for member in boundary.contains:
            if member not in ids or member == boundary.id:
                continue
            if member in parent_of and parent_of[member] != boundary.id:
                problems.append(
                    DiagramProblem(
                        "diagram_node_parent",
                        f"boundary '{member}' is inside both boundary "
                        f"'{parent_of[member]}' and boundary '{boundary.id}'",
                    )
                )
            parent_of[member] = boundary.id

    state: Dict[str, int] = {}
    children: Dict[str, List[str]] = {boundary_id: [] for boundary_id in ids}
    for member, parent in parent_of.items():
        children.setdefault(parent, []).append(member)

    def visit(boundary_id: str) -> None:
        state[boundary_id] = 1
        for child_id in children.get(boundary_id, []):
            if state.get(child_id) == 1:
                problems.append(
                    DiagramProblem(
                        "diagram_node_cycle",
                        f"boundary '{boundary_id}' contains '{child_id}' through a cycle",
                    )
                )
            elif state.get(child_id, 0) == 0:
                visit(child_id)
        state[boundary_id] = 2

    for boundary in diagram.boundaries:
        if state.get(boundary.id, 0) == 0:
            visit(boundary.id)
    return problems


def bidirectional_problems(diagram) -> List[DiagramProblem]:
    """A two-headed arrow that also has an arrow back is drawn twice.

    C4 keeps one arrow per relationship, labelled from the side that starts it;
    ``bidirectional`` is only for a symmetric relationship, so a second relation
    in the opposite direction contradicts it.
    """
    pairs = {(relation.from_, relation.to) for relation in diagram.relations}
    return [
        DiagramProblem(
            "diagram_syntax",
            f"relation '{relation.from_}' -> '{relation.to}' is already bidirectional; "
            f"remove the opposite relation '{relation.to}' -> '{relation.from_}' or its "
            "'bidirectional: true'",
        )
        for relation in diagram.relations
        if relation.bidirectional and (relation.to, relation.from_) in pairs
    ]


def self_relation_problems(diagram: Diagram) -> List[DiagramProblem]:
    return [
        DiagramProblem(
            "diagram_self_relation",
            f"relation '{relation.from_}' -> '{relation.to}' goes from an element to itself",
        )
        for relation in diagram.relations
        if relation.from_ == relation.to
    ]


def _line_crossing_problems(
    diagram: Diagram, style: str = "classic"
) -> List[DiagramProblem]:
    problems = []
    boxes = element_boxes(diagram)
    cells = element_cells(diagram)
    for relation, x1, y1, x2, y2 in relation_segments(diagram):
        for element in diagram.elements:
            if element.id in (relation.from_, relation.to):
                continue
            # A person's head sits above the box, so its whole cell is checked.
            rect = cells[element.id] if element.kind == "person" else boxes[element.id]
            if segment_crosses_rect((x1, y1), (x2, y2), rect):
                problems.append(
                    DiagramProblem(
                        "diagram_line_crosses_element",
                        f"relation '{relation.from_}' -> '{relation.to}' passes through "
                        f"element '{element.id}'; move one of them so the line stays clear "
                        f"(measured in the {style} style)",
                    )
                )
    return problems


def scene_line_crossing_problems(scene: Scene, style: str) -> List[DiagramProblem]:
    """Relation lines that pass through an element drawn in the given style.

    The cloud style uses the icon and label rectangle; a C4 style uses the box
    itself. Both styles run this same rule on their own geometry (phase 10f R5).
    """
    if style == "cloud":
        from docforge.diagrams.cloud import cloud_line_crossing_problems

        return cloud_line_crossing_problems(scene)
    problems: List[DiagramProblem] = []
    for line in scene.lines:
        points = line_points(line)
        for box in scene.boxes:
            if box.id in (line.source, line.target):
                continue
            rect = (box.x, box.y, box.w, box.h)
            if rect[2] <= 0 or rect[3] <= 0:
                continue
            if any(
                segment_crosses_rect(start, end, rect)
                for start, end in zip(points, points[1:])
            ):
                problems.append(
                    DiagramProblem(
                        "diagram_line_crosses_element",
                        f"relation '{line.source}' -> '{line.target}' passes through "
                        f"element '{box.id}'; move one of them so the line stays clear "
                        f"(measured in the {style} style)",
                    )
                )
    return problems


def scene_line_border_problems(
    scene: Scene, style: str = "classic"
) -> List[DiagramProblem]:
    """Report a relation run that lies along the border of its own end box.

    The arrowhead is half hidden against the edge and the run reads as a second
    border. A run parallel to a border it attaches to, within four points of it,
    is the defect; the perpendicular arrow stub into a side is not.
    """
    from docforge.diagrams.layout import (
        BORDER_SHADOW_DISTANCE,
        line_hugs_box_border,
        line_points,
    )

    boxes = {box.id: box for box in scene.boxes}
    problems: List[DiagramProblem] = []
    for line in scene.lines:
        points = line_points(line)
        for element_id in (line.source, line.target):
            box = boxes.get(element_id)
            if box is None:
                continue
            if not line_hugs_box_border(
                points,
                (box.x, box.y, box.w, box.h),
                BORDER_SHADOW_DISTANCE,
            ):
                continue
            problems.append(
                DiagramProblem(
                    "diagram_line_hugs_element",
                    f"relation '{line.source}' -> '{line.target}' runs along the "
                    f"border of element '{element_id}'; keep the line clear of the "
                    f"box edge so the arrowhead stays visible "
                    f"(measured in the {style} style)",
                    "error",
                    (line.source, line.target, element_id),
                )
            )
    return problems


def scene_line_frame_gap_problems(
    scene: Scene, style: str = "classic"
) -> List[DiagramProblem]:
    """Report a relation run that squeezes between two frame borders.

    A run parallel to two frame borders with less than the router's line
    clearance between them reads as a third border; the route must go outside
    the frames or through the ones it serves (phase 14 review 2).
    """
    from docforge.diagrams.routing import narrow_frame_corridors

    problems: List[DiagramProblem] = []
    for line in scene.lines:
        for first, second in narrow_frame_corridors(line, scene.frames):
            problems.append(
                DiagramProblem(
                    "diagram_line_in_frame_gap",
                    f"relation '{line.source}' -> '{line.target}' runs between "
                    f"frames '{first}' and '{second}', closer than the line "
                    f"clearance; route it outside them or through the frames it "
                    f"serves (measured in the {style} style)",
                    "error",
                    (line.source, line.target, first, second),
                )
            )
    return problems


def _rect_contains(
    outer: Tuple[float, float, float, float], inner: Tuple[float, float, float, float]
) -> bool:
    tolerance = 0.01
    return (
        outer[0] <= inner[0] + tolerance
        and outer[1] <= inner[1] + tolerance
        and outer[0] + outer[2] >= inner[0] + inner[2] - tolerance
        and outer[1] + outer[3] >= inner[1] + inner[3] - tolerance
    )


def _frame_gap(
    first: Tuple[float, float, float, float],
    second: Tuple[float, float, float, float],
) -> float:
    """How much clear space sits between two frame rectangles.

    Positive is the widest axis separation (the free channel between them),
    negative is how deep they overlap. Touching frames are exactly 0.
    """
    x1, y1, w1, h1 = first
    x2, y2, w2, h2 = second
    horizontal = max(x2 - (x1 + w1), x1 - (x2 + w2))
    vertical = max(y2 - (y1 + h1), y1 - (y2 + h2))
    return max(horizontal, vertical)


def _frame_pad(
    outer: Tuple[float, float, float, float],
    inner: Tuple[float, float, float, float],
) -> float:
    """The smallest distance between a child frame and its parent border."""
    left = inner[0] - outer[0]
    top = inner[1] - outer[1]
    right = (outer[0] + outer[2]) - (inner[0] + inner[2])
    bottom = (outer[1] + outer[3]) - (inner[1] + inner[3])
    return min(left, top, right, bottom)


def _frame_parents(frames: Sequence[SceneFrame]) -> Dict[str, Optional[str]]:
    """The smallest frame that contains each frame, or ``None`` at the root."""
    parents: Dict[str, Optional[str]] = {}
    rectangles = {
        frame.id: (frame.x, frame.y, frame.w, frame.h) for frame in frames
    }
    for frame in frames:
        rect = rectangles[frame.id]
        best: Optional[str] = None
        best_area = float("inf")
        for other in frames:
            if other.id == frame.id:
                continue
            other_rect = rectangles[other.id]
            if not _rect_contains(other_rect, rect):
                continue
            area = other_rect[2] * other_rect[3]
            if area <= rect[2] * rect[3] + 1e-6:
                continue
            if area < best_area:
                best = other.id
                best_area = area
        parents[frame.id] = best
    return parents


def frame_overlap_problems(
    scene: Scene,
    style: str = "classic",
    minimum_pad: Optional[float] = None,
    sibling_gap: bool = True,
) -> List[DiagramProblem]:
    """Frames that overlap, and a child too close to its parent.

    Nested frames are expected to overlap their parent; sibling frames are not.
    Two frames that share a parent keep at least ``SIBLING_FRAME_GAP`` between
    their borders, and a child keeps ``minimum_pad`` from its parent on every
    side (the style's nesting pad). The check runs on the drawn rectangles, so a
    cloud frame with its taller header and the C4 frame of the same node are
    judged on their own geometry (phase 14 review 2). ``sibling_gap`` is the
    phase 13/14 half: a default diagram keeps the historical rule, which only
    reports two frames that overlap and neither contains the other.
    """
    from docforge.diagrams.layout import SIBLING_FRAME_GAP

    tolerance = 0.05
    problems: List[DiagramProblem] = []
    frames = scene.frames
    rectangles = {
        frame.id: (frame.x, frame.y, frame.w, frame.h) for frame in frames
    }
    # The historical overlap rule runs for every diagram, as before phase 14.
    for index, first in enumerate(frames):
        first_rect = rectangles[first.id]
        for second in frames[index + 1 :]:
            second_rect = rectangles[second.id]
            if not _intersects(first_rect, second_rect):
                continue
            if _rect_contains(first_rect, second_rect) or _rect_contains(
                second_rect, first_rect
            ):
                continue
            problems.append(
                DiagramProblem(
                    "diagram_frame_overlap",
                    f"frames '{first.id}' and '{second.id}' overlap and neither "
                    f"contains the other (measured in the {style} style)",
                    "error",
                    (first.id, second.id),
                )
            )
    if not sibling_gap:
        return problems
    parents = _frame_parents(frames)
    for index, first in enumerate(frames):
        first_rect = rectangles[first.id]
        for second in frames[index + 1 :]:
            if parents[first.id] != parents[second.id]:
                continue
            second_rect = rectangles[second.id]
            if _intersects(first_rect, second_rect) and not (
                _rect_contains(first_rect, second_rect)
                or _rect_contains(second_rect, first_rect)
            ):
                # The historical rule above already reported this overlap.
                continue
            gap = _frame_gap(first_rect, second_rect)
            if gap < SIBLING_FRAME_GAP - tolerance:
                describes = (
                    "overlaps"
                    if gap < -tolerance
                    else ("touches" if gap <= tolerance else "sits too close to")
                )
                problems.append(
                    DiagramProblem(
                        "diagram_frame_overlap",
                        f"frame '{second.id}' {describes} sibling frame "
                        f"'{first.id}' ({gap:g} pt apart); keep at least "
                        f"{SIBLING_FRAME_GAP:g} pt between their borders "
                        f"(measured in the {style} style)",
                        "error",
                        (first.id, second.id),
                    )
                )
    if minimum_pad is None:
        return problems
    for frame in frames:
        parent_id = parents[frame.id]
        if parent_id is None:
            continue
        pad = _frame_pad(rectangles[parent_id], rectangles[frame.id])
        if pad < minimum_pad - tolerance:
            problems.append(
                DiagramProblem(
                    "diagram_frame_overlap",
                    f"frame '{frame.id}' sits {pad:g} pt from its parent "
                    f"'{parent_id}'; a nested frame keeps the {minimum_pad:g} pt "
                    f"nesting pad on every side (measured in the {style} style)",
                    "error",
                    (parent_id, frame.id),
                )
            )
    return problems


def overflow_problems(
    diagram: Diagram, marked: frozenset = frozenset()
) -> List[DiagramProblem]:
    """Dropped element text and over-long relation labels.

    ``marked`` names the relations drawn as numbered markers; their text is in
    the key under the figure, so it is not clipped.
    """
    problems = []
    boxes = element_boxes(diagram)
    for element in diagram.elements:
        box_width = boxes[element.id][2]
        text_width = element_text_width(element, box_width)
        wrapped = element_text_wraps(element, text_width)
        limits = (
            ("label", len(wrapped["label"]), MAX_LABEL_LINES),
            ("type", len(wrapped["type"]), MAX_TECHNOLOGY_LINES),
            ("description", len(wrapped["description"]), MAX_DESCRIPTION_LINES),
        )
        compact = getattr(element, "size", "normal") == "small"
        for field, count, maximum in limits:
            if compact and field in ("label", "type"):
                # A small box grows its height to hold every label and type
                # line, so only its description can still overflow (R3).
                continue
            if count > maximum:
                problems.append(
                    DiagramProblem(
                        "diagram_text_overflow",
                        f"element '{element.id}' {field} needs {count} lines, "
                        f"but at most {maximum} fit in the box",
                        "error",
                        (element.id,),
                    )
                )

        text_height = sum(
            line.size * LINE_HEIGHT
            for line in box_text_lines(element, text_width)
        )
        available = (
            boxes[element.id][3]
            - 2 * TEXT_PAD
            - element_chrome_height(element)
            - box_text_inset(
                element_shape(element),
                boxes[element.id][3],
                getattr(element, "size", "normal") == "small",
            )
        )
        if text_height > available:
            problems.append(
                DiagramProblem(
                    "diagram_text_overflow",
                    f"element '{element.id}' text needs {text_height:.1f} pt of height, "
                    f"but only {available:.1f} pt fit in the box",
                    "error",
                    (element.id,),
                )
            )

    layout_boxes = element_boxes(diagram)
    if getattr(diagram, "relation_labels", "shown") == "hidden":
        return problems
    for relation in diagram.relations:
        if (relation.from_, relation.to) in marked:
            continue
        source = layout_boxes.get(relation.from_)
        target = layout_boxes.get(relation.to)
        if source is None or target is None:
            continue
        dx = (target[0] + target[2] / 2) - (source[0] + source[2] / 2)
        dy = (target[1] + target[3] / 2) - (source[1] + source[3] / 2)
        lines = relation_label_lines(relation, dx, dy)
        if len(lines) > MAX_RELATION_LINES:
            problems.append(
                DiagramProblem(
                    "diagram_text_overflow",
                    f"relation '{relation.from_}' -> '{relation.to}' label needs "
                    f"{len(lines)} lines, but at most {MAX_RELATION_LINES} fit between the boxes",
                    "error",
                    (relation.from_, relation.to),
                )
            )
    return problems


def step_problems(diagram: Diagram) -> List[DiagramProblem]:
    """Cloud flow steps must be numbered 1..n without gaps or repeats.

    ``step`` is ignored by the C4 styles, but the numbering rule is checked for
    every type so an author who switches style later does not lose it.
    """
    numbered = [
        (relation.from_, relation.to, relation.step)
        for relation in getattr(diagram, "relations", ())
        if getattr(relation, "step", None) is not None
    ]
    if not numbered:
        return []
    steps = [step for _, _, step in numbered]
    if sorted(steps) == list(range(1, len(steps) + 1)):
        return []
    ids = tuple(
        identifier
        for source, target, _ in numbered
        for identifier in (source, target)
    )
    return [
        DiagramProblem(
            "diagram_step_numbering",
            f"relation steps are {', '.join(str(step) for step in steps)}; "
            f"number them 1..{len(steps)} without gaps or repeats",
            "warning",
            ids,
        )
    ]


def scene_label_problems(
    scene: Scene, header_width_rule: Optional[str] = None
) -> List[DiagramProblem]:
    """Every relation-label defect a scene still has, with its ids.

    Label overlaps, used markers and lines through a frame header are warnings:
    the placement already tried to avoid them, and the reader can still read the
    figure. Shared by C4 and deployment diagrams so both report the same way.
    """
    from docforge.diagrams.layout import (
        frame_header_overlaps,
        frame_label_too_wide,
        marker_lines,
    )

    problems: List[DiagramProblem] = []
    for frame in scene.frames:
        too_wide = frame_label_too_wide(frame)
        if too_wide is not None:
            problems.append(
                DiagramProblem(
                    header_width_rule or "diagram_label_overlap",
                    f"the header of frame '{frame.id}' is wider than the frame "
                    f"('{too_wide}'); shorten the label or widen the frame",
                    "warning",
                    (frame.id,),
                )
            )
    for kind, line, other in label_problems(scene.frames, scene.boxes, scene.lines):
        if kind == "frame":
            message = (
                f"relation '{line.source}' -> '{line.target}' label covers the "
                f"label of frame '{other}'"
            )
            ids = (line.source, line.target, other)
        elif kind == "border":
            message = (
                f"relation '{line.source}' -> '{line.target}' label crosses the "
                f"border of frame '{other}'"
            )
            ids = (line.source, line.target, other)
        elif kind == "arrow":
            message = (
                f"relation '{line.source}' -> '{line.target}' label covers the "
                "arrowhead of relation '" + "' -> '".join(other.split(" -> ")) + "'"
            )
            ids = (line.source, line.target, *other.split(" -> "))
        elif kind == "box":
            message = (
                f"relation '{line.source}' -> '{line.target}' label covers "
                f"element '{other}'"
            )
            ids = (line.source, line.target, other)
        else:
            message = (
                f"relation '{line.source}' -> '{line.target}' label overlaps the "
                f"label of relation '{other}'"
            )
            ids = (line.source, line.target, *other.split(" -> "))
        marker = " (drawn as a marker)" if line.marker else ""
        problems.append(
            DiagramProblem(
                "diagram_label_overlap",
                f"{message}{marker}; shorten the label or move one of the elements",
                "warning",
                ids,
            )
        )

    for line in marker_lines(scene.lines):
        if line.step:
            # A step marker is the author's choice, not a label that gave way.
            continue
        problems.append(
            DiagramProblem(
                "diagram_marker_used",
                f"relation '{line.source}' -> '{line.target}' label is drawn as "
                f"marker {line.marker}; its text is in the key under the figure",
                "warning",
                (line.source, line.target),
            )
        )

    for frame, line in frame_header_overlaps(scene.frames, scene.lines):
        problems.append(
            DiagramProblem(
                "diagram_line_crosses_header",
                f"relation '{line.source}' -> '{line.target}' passes through the "
                f"header of frame '{frame.id}'; route it below the header",
                "warning",
                (line.source, line.target, frame.id),
            )
        )
    return problems


def guidance_problems(diagram) -> List[DiagramProblem]:
    """The Azure Well-Architected diagram notices (see ``guidance.py``)."""
    from docforge.diagrams.guidance import guidance_problems as found

    return found(diagram)


def notation_warnings(diagram: Diagram) -> List[DiagramProblem]:
    """What the C4 notation recommends but the diagram omits.

    These are warnings: they never fail a build. Only C4 and deployment diagrams
    get them, because a sequence, swimlane or data flow has its own notation.
    """
    problems: List[DiagramProblem] = []
    for element in diagram.elements:
        if element.kind in DESCRIBED_KINDS and not (element.description or "").strip():
            problems.append(
                DiagramProblem(
                    "diagram_missing_description",
                    f"element '{element.id}' has no description; C4 recommends one "
                    "short sentence saying what it does. Add `description:`.",
                    "warning",
                )
            )
        if element.kind in TECHNOLOGY_KINDS and not (element.technology or "").strip():
            problems.append(
                DiagramProblem(
                    "diagram_missing_technology",
                    f"element '{element.id}' is a {element.kind} without a technology; "
                    "C4 asks every container, component, database and queue to state "
                    "one. Add `technology:`.",
                    "warning",
                )
            )

    by_id = {element.id: element for element in diagram.elements}
    for relation in diagram.relations:
        label = " ".join(relation.label.strip().casefold().rstrip(".!").split())
        if label in VAGUE_RELATION_LABELS:
            problems.append(
                DiagramProblem(
                    "diagram_vague_label",
                    f"relation '{relation.from_}' -> '{relation.to}' label "
                    f"'{relation.label}' is too generic; C4 asks for the specific "
                    "action and the data, for example 'Sends order payments to'.",
                    "warning",
                )
            )
        source = by_id.get(relation.from_)
        target = by_id.get(relation.to)
        if (
            source is not None
            and target is not None
            and source.kind == "container"
            and target.kind == "container"
            and not (relation.technology or "").strip()
            # A transition view's "Moves to" line is a migration, not a call.
            and getattr(relation, "line", None) != MIGRATION_KIND
        ):
            problems.append(
                DiagramProblem(
                    "diagram_missing_technology",
                    f"relation '{relation.from_}' -> '{relation.to}' joins two "
                    "containers but names no technology; C4 asks for the "
                    "protocol or mechanism. Add `technology:`.",
                    "warning",
                )
            )
    return problems


def line_kind_problems(diagram) -> List[DiagramProblem]:
    """A used line kind drawn exactly like the default relation line.

    A named kind whose stroke and dash match the relation a diagram already
    draws adds a key entry that explains nothing (phase 14 R6). A default
    diagram (no phase 13/14 feature) keeps its historical check output, so this
    warning only runs once the new layout is in use.
    """
    if not uses_new_layout(diagram):
        return []
    kinds = getattr(diagram, "lines", None) or {}
    if not kinds:
        return []
    from docforge.diagrams.theme import default_line_style, line_tone_stroke

    default_stroke, default_dashed = default_line_style(diagram)
    default_dash = "dashed" if default_dashed else "solid"
    problems: List[DiagramProblem] = []
    seen: List[str] = []
    for relation in getattr(diagram, "relations", ()):
        key = getattr(relation, "line", None)
        if not key or key in seen or key not in kinds:
            continue
        seen.append(key)
        kind = kinds[key]
        stroke = line_tone_stroke(diagram, kind.tone)
        dash = kind.line_dash
        if kind.tone == "ink" and dash == "solid":
            # An ink stroke is the hand-drawn convention's own line, distinct
            # from every style's grey relation line by definition (phase 15 R3).
            continue
        if stroke.lower() == default_stroke.lower() and dash == default_dash:
            drawn = stroke
            if dash != "solid":
                drawn = f"{stroke}, {dash}"
            problems.append(
                DiagramProblem(
                    "diagram_line_kind_indistinct",
                    f"line kind '{key}' is drawn like the default relation line "
                    f"({drawn}); its key entry explains nothing. Use another tone "
                    "or dash",
                    "warning",
                    (key,),
                )
            )
    return problems


def line_crossing_problems(scene: Scene) -> List[DiagramProblem]:
    """How often the drawn relation lines cross, as an observation.

    Phase 15 R9: a crossing is two relations that cut each other away from
    their endpoints; two lines that share a box meet there instead. The count
    is informational (the figure still reads), so it never fails a build.
    """
    from docforge.diagrams.routing import line_crossing_pairs

    pairs = line_crossing_pairs(scene.lines)
    if not pairs:
        return []
    names = ", ".join(
        f"'{first.source}' -> '{first.target}' and '{second.source}' -> '{second.target}'"
        for first, second in pairs[:3]
    )
    if len(pairs) > 3:
        names += f", and {len(pairs) - 3} more"
    ids = tuple(
        dict.fromkeys(
            identifier
            for first, second in pairs
            for identifier in (first.source, first.target, second.source, second.target)
        )
    )
    return [
        DiagramProblem(
            "diagram_line_crossings",
            f"{len(pairs)} relation crossings ({names})",
            "info",
            ids,
        )
    ]


def diagram_icon_problems(diagram: Diagram) -> List[DiagramProblem]:
    """Icon references are validated with the rest of the diagram."""
    from docforge.diagrams.icons import diagram_icon_problems

    return [
        DiagramProblem(problem.code, problem.message, problem.severity)
        for problem in diagram_icon_problems(diagram)
    ]


def frame_label_box_problems(scene: Scene) -> List[DiagramProblem]:
    """A frame label painted over a box or a box edge.

    The label is drawn last on a filled rectangle, so the overlap hides part of
    the shape: a store's bottom edge disappears under a trust boundary label.
    Shared wording for every diagram type that draws frames.
    """
    return [
        DiagramProblem(
            "diagram_label_overlap",
            f"the label of frame '{frame.id}' covers element '{box.id}'; "
            "move the element off the label or shorten the label",
        )
        for frame, box in frame_label_box_overlaps(scene.frames, scene.boxes)
    ]


def pill_problems(scene: Scene) -> List[DiagramProblem]:
    """A technology pill that found no free spot on its line (phase 15 R1).

    The pill is still drawn where it collides least, so the reader sees the
    technology; the warning names the relation whose pill overlaps.
    """
    return [
        DiagramProblem(
            "diagram_label_overlap",
            f"relation '{pill.source}' -> '{pill.target}' technology pill "
            f"'{pill.text.text}' finds no free spot on or beside its line, even "
            "with a wider gap; it is drawn over a box, frame header or border, step "
            "badge, arrowhead, other pill or line. Shorten the technology, move one "
            "of the elements, or set `pills: auto` or `port_key: true` to move "
            "technologies to the key",
            "warning",
            (pill.source, pill.target),
        )
        for pill in scene.pills
        if not pill.placed
    ]


def check_diagram(
    diagram: Diagram,
    icon_theme=None,
    *,
    region: Optional[Tuple[float, float]] = None,
) -> List[DiagramProblem]:
    """Check a parsed diagram; return every problem it has."""
    from docforge.diagrams.infra import InfraModel, model_problems

    if isinstance(diagram, InfraModel):
        return [
            DiagramProblem(rule, message, severity)
            for rule, message, severity in model_problems(diagram)
        ]
    notes = [
        DiagramProblem(rule, message, severity)
        for rule, message, severity in getattr(diagram, "_infra_notes", ()) or ()
    ]
    if notes:
        diagram = diagram.model_copy()
        diagram._infra_notes = ()
        return check_diagram(diagram, icon_theme, region=region) + notes
    if icon_theme and hasattr(diagram, "icon_theme") and not diagram.icon_theme:
        diagram = diagram.model_copy(update={"icon_theme": icon_theme})
    if getattr(diagram, "min_text", None) or getattr(diagram, "key", None) == "auto":
        settled, economy = _economy_problems(diagram, region)
        return check_diagram(settled, icon_theme, region=region) + economy
    from docforge.diagrams.economy import effective_diagram
    from docforge.diagrams.room import grown, room_applies

    from docforge.diagrams.bundles import merged_reverse

    room = room_applies(diagram)
    diagram = merged_reverse(effective_diagram(diagram))
    if room and layout_mode(diagram) == "grid":
        # Check the gaps the render widens for pills and lengths (phase 16 R6).
        from docforge.diagrams.layout import compose_scene, scene_slide_font_size

        diagram, _ = grown(
            diagram,
            region,
            lambda candidate: compose_scene(candidate, True, None, region),
            printed=lambda scene: scene_slide_font_size(scene, region),
        )
    if getattr(diagram, "style", None) == "cloud":
        from docforge.diagrams.cloud import check_cloud_diagram

        # The cloud style has its own checks; the vendor guidance applies to it
        # too, since it is the style that draws vendor icons.
        return check_cloud_diagram(diagram, region=region) + guidance_problems(diagram)
    from docforge.diagrams.deployment import (
        DeploymentDiagram,
        check_deployment,
    )
    from docforge.diagrams.extended5 import EXTENDED_TYPES, check_extended
    from docforge.diagrams.sequence import SequenceDiagram, check_sequence

    if isinstance(diagram, SequenceDiagram):
        return [
            DiagramProblem(problem.rule, problem.message)
            for problem in check_sequence(diagram)
        ]
    if isinstance(diagram, DeploymentDiagram):
        problems = [
            DiagramProblem(
                problem.rule, problem.message, problem.severity, problem.ids
            )
            for problem in check_deployment(diagram, region=region)
        ]
        problems.extend(notation_warnings(diagram))
        problems.extend(guidance_problems(diagram))
        problems.extend(step_problems(diagram))
        problems.extend(line_kind_problems(diagram))
        return problems
    if diagram.type in EXTENDED_TYPES:
        return check_extended(diagram, region=region) + line_kind_problems(diagram)

    mode = layout_mode(diagram)
    icons = diagram_icon_problems(diagram)
    if mode is None:
        return [
            DiagramProblem("diagram_layout_mixed", layout_mixed_message(diagram))
        ] + icons
    automatic = mode == "auto"
    if automatic:
        diagram = place_diagram(diagram, region=region)

    problems: List[DiagramProblem] = []
    problems.extend(kind_problems(diagram))
    problems.extend(shape_problems(diagram))
    problems.extend(duplicate_id_problems(diagram))
    problems.extend(reference_problems(diagram))
    problems.extend(_overlap_problems(diagram))
    problems.extend(_boundary_problems(diagram))
    problems.extend(self_relation_problems(diagram))
    problems.extend(bidirectional_problems(diagram))
    # A frozen grid inside frames draws its relations around the boxes; the
    # scene check measures that same geometry, so the classic and cloud styles
    # judge the model with one rule (phase 10f R5). An automatic placement is a
    # grid by the time it is drawn, so it is measured the same way.
    if diagram.boundaries:
        scene = build_scene(diagram, caption=False, region=region)
        problems.extend(scene_line_crossing_problems(scene, "classic"))
    else:
        problems.extend(_line_crossing_problems(diagram))
    problems.extend(notation_warnings(diagram))
    problems.extend(guidance_problems(diagram))
    problems.extend(icons)
    scene = build_scene(diagram, caption=False, region=region)
    problems.extend(
        frame_overlap_problems(
            scene,
            "classic",
            minimum_pad=boundary_pad(diagram),
            sibling_gap=frames_compact(diagram),
        )
    )
    if frames_compact(diagram):
        # The frame-gap rule is a phase 13/14 diagnostic: a default diagram
        # keeps its historical check output.
        problems.extend(scene_line_frame_gap_problems(scene, "classic"))
    problems.extend(scene_line_border_problems(scene, "classic"))
    if uses_new_layout(diagram):
        # R9: the crossing count is an observation on the new layout only, so a
        # default diagram keeps its historical check output.
        problems.extend(line_crossing_problems(scene))
    problems.extend(
        overflow_problems(
            diagram,
            frozenset((line.source, line.target) for line in scene.lines if line.marker),
        )
    )
    problems.extend(
        scene_label_problems(
            scene,
            header_width_rule=(
                "diagram_frame_header_truncated"
                if frames_compact(diagram)
                else None
            ),
        )
    )
    problems.extend(frame_label_box_problems(scene))
    problems.extend(pill_problems(scene))
    problems.extend(step_problems(diagram))
    problems.extend(line_kind_problems(diagram))
    if automatic:
        problems = [
            DiagramProblem(
                problem.rule,
                f"{problem.message}; {MANUAL_HINT}",
                problem.severity,
            )
            if problem.rule in MANUAL_RULES
            else problem
            for problem in problems
        ]
    return problems


def _below_minimum_advice(diagram) -> str:
    """What the author can still do when ``min_text`` is out of reach."""
    kind = getattr(diagram, "type", "")
    if kind == "capability-map":
        return "split the map or shorten the capability names"
    if kind == "dataflow":
        return "split the figure, shorten the labels or move elements closer"
    return "split the figure, hide more pills or move elements closer"


def _economy_problems(diagram, region):
    """Settle ``key: auto`` and ``min_text`` as the render does, and report it.

    Phase 16 R3: every step taken is an info ``diagram_auto_adjusted``; a
    target still out of reach is a ``diagram_text_below_minimum`` warning.
    """
    from docforge.diagrams.economy import economise, without_region
    from docforge.diagrams.layout import scene_slide_font_size

    if region is None:
        settled = without_region(diagram)
        for name in ("_direction_explicit", "_plain_boundaries", "_room"):
            if hasattr(diagram, name):
                setattr(settled, name, getattr(diagram, name))
        return settled, []
    economy = economise(
        diagram,
        region,
        lambda candidate: scene_slide_font_size(
            build_scene(candidate, region=region), region
        ),
    )
    settled = economy.diagram
    for name in ("_direction_explicit", "_plain_boundaries", "_room"):
        if hasattr(diagram, name):
            setattr(settled, name, getattr(diagram, name))
    problems: List[DiagramProblem] = []
    if economy.steps:
        problems.append(
            DiagramProblem(
                "diagram_auto_adjusted",
                f"to print at {economy.target:g} pt the figure took: "
                + ", ".join(economy.steps)
                + (f" (key at {settled.key})" if hasattr(settled, "key") else "")
                + "; its smallest text is now "
                f"{economy.reached:.1f} pt",
                "info",
            )
        )
    if economy.target and economy.reached is not None and (
        economy.reached < economy.target - 1e-9
    ):
        problems.append(
            DiagramProblem(
                "diagram_text_below_minimum",
                f"the smallest text prints at {economy.reached:.1f} pt, under min_text "
                f"{economy.target:g} pt; "
                + _below_minimum_advice(settled),
                "warning",
            )
        )
    return settled, problems


def check_diagram_source(
    source: str,
    icon_theme=None,
    *,
    region: Optional[Tuple[float, float]] = None,
) -> List[DiagramProblem]:
    """Parse one YAML body and check it, reporting a syntax problem instead of raising."""
    try:
        diagram = parse_diagram(source)
    except DiagramError as error:
        return [DiagramProblem("diagram_syntax", str(error))]
    problems = check_diagram(diagram, icon_theme=icon_theme, region=region)
    from docforge.diagrams.guidance import public_address_problems, small_text_problems

    problems.extend(public_address_problems(diagram))
    if region is not None and not any(p.severity == "error" for p in problems):
        problems.extend(small_text_problems(diagram, region))
    return problems
