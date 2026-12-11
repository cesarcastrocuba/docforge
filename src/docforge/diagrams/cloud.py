"""The cloud style: vendor icons as the elements, nested group frames, steps.

The same diagram model draws either as a C4 diagram (``classic``/``outline``) or
in the vendor architecture look (``cloud``). This module builds the cloud
``Scene`` once, so the SVG, PowerPoint and Word emitters draw the same geometry.

The style is deliberately data driven: the frame colours of a vendor group come
from that pack's ``pack.yaml`` and the artwork from the user's icon cache. No
vendor icon file is shipped here.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Dict, List, Optional, Sequence, Tuple

from docforge.diagrams.host import current_tokens
from docforge.diagrams.deployment import (
    DeploymentDiagram,
    node_depths,
    place_deployment,
)
from docforge.diagrams.icons import (
    ResolvedIcon,
    group_convention_for,
    resolve_diagram_icons,
    resolve_icon,
)
from docforge.diagrams.layout import (
    BORDER_SHADOW_DISTANCE,
    CAPTION_HEIGHT,
    FRAME_HEADER_GAP,
    FRAME_ICON_GAP,
    FRAME_ICON_SIZE,
    FRAME_LABEL_BLOCK_PAD,
    FRAME_LABEL_INSET,
    FRAME_LABEL_SIZE,
    FRAME_SUBLABEL_SIZE,
    LINE_HEIGHT,
    MARGIN,
    MARKER_RADIUS,
    MIN_FRAME_CLEARANCE,
    SIBLING_FRAME_GAP,
    Scene,
    SceneBox,
    SceneFrame,
    SceneIcon,
    SceneLine,
    SceneText,
    align_root_frame_tops,
    boundary_type_text,
    box_text_center,
    clear_frame_headers,
    clear_intervals,
    clip_to_outline,
    compact_frame_label,
    element_span,
    fit_icon_size,
    frame_border_segments,
    frame_header_band,
    frame_icon_rect,
    frame_label_block_height,
    frame_label_lines,
    frame_label_rect,
    frame_label_wraps_cleanly,
    frames_compact,
    has_diagonal_segment,
    header_clearance_targets,
    line_hugs_box_border,
    line_label_center,
    line_label_rect,
    line_points,
    long_diagonal_pairs,
    marker_rect,
    place_line_labels,
    rects_intersect,
    relation_labels_hidden,
    relation_labels_technology,
    relation_line_kind,
    relation_lines,
    scene_content_bounds,
    scene_margin,
    segment_rect_interval,
    separate_parallel_lines_strict,
    spacing_scale,
    text_width,
    uses_new_layout,
    uses_phase_geometry,
    uses_sized_tracks,
    with_pills,
    wrap_text,
)
from docforge.diagrams.legend import with_line_key, with_line_kind_legend
from docforge.diagrams.model import (
    DiagramError,
    diagram_caption,
    element_block,
    layout_mixed_message,
    layout_mode,
)
from docforge.diagrams.routing import (
    ERROR_DEFECT_KINDS,
    line_defects,
    route_cloud_lines,
)

# Cloud geometry: a 40 pt icon plus two text lines, instead of a C4 box.
CLOUD_ICON_SIZE = 40.0
CLOUD_CELL_W = 124.0
CLOUD_CELL_H = 84.0
CLOUD_GAP_X = 40.0
CLOUD_GAP_Y = 26.0
CLOUD_FRAME_PAD = 8.0
CLOUD_FRAME_RADIUS = 4.0
CLOUD_FRAME_STROKE = 1.0
CLOUD_RELATION_STROKE = 1.25
CLOUD_LABEL_SIZE = 9.0
CLOUD_TECHNOLOGY_SIZE = 8.0
CLOUD_HEADER_GAP = 4.0
CLOUD_ICON_GAP = 6.0
MAX_CLOUD_LABEL_LINES = 2
MAX_CLOUD_TECHNOLOGY_LINES = 2
MAX_CLOUD_DESCRIPTION_LINES = 2

CLOUD_STYLE_TYPES = frozenset({"c4-context", "c4-container", "deployment"})
CLOUD_SMALL_CELL_W = 96.0
CLOUD_SMALL_CELL_H = 52.0
CLOUD_SMALL_ICON = 24.0
CLOUD_WIDE_SCALE = 1.5
CLOUD_COMPACT_FRAME_PAD = 3.0


def _cloud_text_height(element, width: float) -> float:
    """The label, technology and description block under a cloud icon, in points."""
    inner = max(width - 4.0, 1.0)
    label_lines = wrap_text(element.label, inner, CLOUD_LABEL_SIZE)[
        :MAX_CLOUD_LABEL_LINES
    ]
    technology_lines = wrap_text(
        element.technology or "", inner, CLOUD_TECHNOLOGY_SIZE
    )[:MAX_CLOUD_TECHNOLOGY_LINES]
    description_lines = wrap_text(
        getattr(element, "description", None) or "", inner, CLOUD_TECHNOLOGY_SIZE
    )[:MAX_CLOUD_DESCRIPTION_LINES]
    return sum(
        [CLOUD_LABEL_SIZE * LINE_HEIGHT] * len(label_lines)
        + [CLOUD_TECHNOLOGY_SIZE * LINE_HEIGHT]
        * (len(technology_lines) + len(description_lines))
    )


def cloud_element_size(element, compact: bool = False) -> Tuple[float, float]:
    """The compact, normal or wide cloud cell of one element.

    ``compact`` is set for a diagram that uses a phase 13 feature; only then may
    a normal cell drop its historical 84 pt height to the text it actually holds.
    A ``size: small`` cell keeps its width but grows tall enough for its icon and
    its wrapped text (phase 14 R3).
    """
    size = getattr(element, "size", "normal")
    if size == "small":
        text = _cloud_text_height(element, CLOUD_SMALL_CELL_W)
        needs = _cloud_icon_size(element) + CLOUD_ICON_GAP + text
        return CLOUD_SMALL_CELL_W, max(CLOUD_SMALL_CELL_H, needs)
    width = CLOUD_CELL_W * CLOUD_WIDE_SCALE if size == "wide" else CLOUD_CELL_W
    if not compact:
        return width, CLOUD_CELL_H
    icon = CLOUD_ICON_SIZE
    height = icon + CLOUD_ICON_GAP + _cloud_text_height(element, width)
    return width, max(52.0, height)


def _cloud_icon_size(element) -> float:
    return CLOUD_SMALL_ICON if getattr(element, "size", "normal") == "small" else CLOUD_ICON_SIZE

# The generic pack icon that stands in for an element kind without a vendor icon.
FALLBACK_ICONS: Dict[str, str] = {
    "person": "generic/user",
    "database": "generic/database",
    "queue": "generic/queue",
    "system": "generic/cloud",
    "container": "generic/server",
    "component": "generic/server",
    "web-browser": "generic/browser",
    "mobile-app": "generic/phone",
    "folder": "generic/server",
    "bucket": "generic/database",
    "terminal": "generic/server",
}

# The generic group icon used when a vendor group icon is not synced.
GROUP_FALLBACKS: Dict[str, str] = {
    "account": "generic/account",
    "subscription": "generic/account",
    "region": "generic/region",
    "network": "generic/network",
    "vpc": "generic/network",
    "subnet": "generic/subnet",
    "zone": "generic/zone",
    "availability-zone": "generic/zone",
    "resource-group": "generic/resource-group",
    "cloud": "generic/cloud",
}


def is_cloud(diagram, default: Optional[str] = None) -> bool:
    """Whether a diagram draws in the cloud style."""
    return (getattr(diagram, "style", None) or default or "classic") == "cloud"


def _cloud_tokens() -> Dict[str, Dict[str, str]]:
    return current_tokens().diagram.get("cloud") or {
        "frame": {"stroke": "#8A8886", "fill": "#FFFFFF"},
        "step": {"fill": "#0078D4", "stroke": "#0078D4", "text": "#FFFFFF"},
        "text": {"text": "#323130"},
        "muted": {"text": "#605E5C"},
    }


def _frame_fill(depth: int) -> str:
    tokens = _cloud_tokens()
    level = min(depth + 1, 3)
    for candidate in (f"frame_level_{level}", "frame_level_1", "frame"):
        value = tokens.get(candidate, {}).get("fill")
        if value and value.lower() != "none":
            return value
    return "#FFFFFF"


def _safe_icon(icon_id: Optional[str]) -> Optional[ResolvedIcon]:
    if not icon_id:
        return None
    try:
        return resolve_icon(icon_id)
    except ValueError:
        return None


def _fallback_icon(key: str) -> Optional[ResolvedIcon]:
    return _safe_icon(FALLBACK_ICONS.get(key, "generic/server"))


def _element_icon(element, resolution) -> Tuple[Optional[ResolvedIcon], bool]:
    """The icon an element draws, and whether it is a generic fallback."""
    icon_id = getattr(element, "icon", None)
    if icon_id == "none":
        return None, False
    icon = resolution.elements.get(element.id)
    if icon is not None:
        return icon, False
    key = element.shape or element.kind
    fallback = _fallback_icon(key)
    return fallback, fallback is not None


def _owner_icon(owner, resolution) -> Tuple[Optional[ResolvedIcon], Optional[str]]:
    """The header icon of a group and its group kind."""
    icon_id = getattr(owner, "icon", None)
    if not icon_id or icon_id == "none":
        return None, None
    found = group_convention_for(icon_id)
    kind = found[0].kind if found is not None else None
    icon = resolution.frames.get(owner.id)
    if icon is not None:
        return icon, kind
    fallback = GROUP_FALLBACKS.get(kind or "")
    return _safe_icon(fallback), kind


@dataclass
class _Group:
    """One deployment node or C4 boundary, in outer-first drawing order."""

    id: str
    label: str
    technology: Optional[str]
    icon: Optional[str]
    contains: Tuple[str, ...]
    depth: int
    order: int
    columns: Optional[Tuple[int, int]] = None
    rows: Optional[Tuple[int, int]] = None


def _track_range(value) -> Optional[Tuple[int, int]]:
    """The ``(first, last)`` tracks a group declares, or None."""
    if not value:
        return None
    return int(value[0]), int(value[1])


def _groups(diagram) -> List[_Group]:
    if isinstance(diagram, DeploymentDiagram):
        depths = node_depths(diagram)
        return [
            _Group(
                node.id,
                node.label,
                node.technology,
                node.icon,
                tuple(node.contains),
                depths[node.id],
                index,
                _track_range(getattr(node, "columns", None)),
                _track_range(getattr(node, "rows", None)),
            )
            for index, node in enumerate(diagram.nodes)
        ]
    depths: Dict[str, int] = {}
    parents: Dict[str, str] = {}
    ids = {boundary.id for boundary in diagram.boundaries}
    for boundary in diagram.boundaries:
        for member in boundary.contains:
            if member in ids:
                parents[member] = boundary.id

    def depth(boundary_id: str) -> int:
        if boundary_id in depths:
            return depths[boundary_id]
        seen = {boundary_id}
        value = 0
        current = parents.get(boundary_id)
        while current is not None and current not in seen:
            seen.add(current)
            value += 1
            current = parents.get(current)
        depths[boundary_id] = value
        return value

    return [
        _Group(
            boundary.id,
            boundary.label,
            (boundary_type_text(boundary, diagram) or "").strip("[]") or None,
            boundary.icon,
            tuple(boundary.contains),
            depth(boundary.id),
            index,
            _track_range(getattr(boundary, "columns", None)),
            _track_range(getattr(boundary, "rows", None)),
        )
        for index, boundary in enumerate(diagram.boundaries)
    ]


def _positions(
    diagram, *, region: Optional[Tuple[float, float]] = None
) -> Dict[str, Tuple[int, int]]:
    if isinstance(diagram, DeploymentDiagram):
        placed = place_deployment(diagram, region=region)
        return {element.id: (element.at[0], element.at[1]) for element in placed.elements}
    from docforge.diagrams.autolayout import place_diagram

    placed = place_diagram(diagram, region=region)
    return {element.id: (element.at[0], element.at[1]) for element in placed.elements}


def _member_spans(
    groups: List[_Group],
    positions: Dict[str, Tuple[int, int]],
    elements=(),
) -> Dict[str, Tuple[int, int, int, int]]:
    """The row/column span of every group, resolving nested group members."""
    by_id = {group.id: group for group in groups}
    spans_by_element = {
        element.id: element_span(element) for element in elements
    }

    def collect(group_id: str, stack: frozenset) -> set:
        group = by_id.get(group_id)
        if group is None or group_id in stack:
            return set()
        found: set = set()
        for member in group.contains:
            if member in positions:
                row, column = positions[member]
                rows, columns = spans_by_element.get(member, (1, 1))
                found.add((row, column))
                found.add((row + rows - 1, column + columns - 1))
            elif member in by_id:
                found |= collect(member, stack | {group_id})
        return found

    spans: Dict[str, Tuple[int, int, int, int]] = {}
    for group in groups:
        members = collect(group.id, frozenset())
        if members:
            spans[group.id] = (
                min(member[0] for member in members),
                max(member[0] for member in members),
                min(member[1] for member in members),
                max(member[1] for member in members),
            )
    return spans


def _cloud_track_extra(diagram, axis: int, count: int) -> List[float]:
    """The room ``row_gaps``/``column_gaps`` ask for before each track (R5)."""
    from docforge.diagrams.layout import track_gap_extra

    extra = track_gap_extra(diagram, axis)
    if not extra:
        return [0.0] * count
    return [extra.get(index, 0.0) for index in range(count)]


def _cloud_stroke_insets(diagram, column_sizes, columns) -> Tuple[Dict[str, float], Dict[str, float]]:
    """How far a cloud element's label block reaches past its own cell.

    A downward relation starts under the source label and stops under the target
    icon, so both ends lose part of the gap. The gap between the rows grows by
    that much, keeping a visible stroke beside every arrowhead (phase 15 review).
    """
    above: Dict[str, float] = {}
    below: Dict[str, float] = {}
    for element in diagram.elements:
        block = element_block(element)
        first_column = columns.get(block[1], 0)
        last_column = columns.get(block[3], first_column)
        width = sum(
            column_sizes[column]
            for column in range(first_column, last_column + 1)
        )
        width = max(width, 1.0)
        _, cell_height = cloud_element_size(element, compact=uses_new_layout(diagram))
        text_height = _cloud_text_height(element, width)
        if getattr(element, "size", "normal") == "small":
            text_height = _cloud_text_height(element, CLOUD_SMALL_CELL_W)
        label_bottom = _cloud_icon_size(element) + CLOUD_ICON_GAP + text_height
        above[element.id] = CLOUD_ICON_GAP
        below[element.id] = CLOUD_ICON_GAP + max(0.0, label_bottom - cell_height)
    return above, below


def _cells(
    diagram,
    *,
    region: Optional[Tuple[float, float]] = None,
    margin: float = MARGIN,
    frame_pad: float = CLOUD_FRAME_PAD,
    compact: bool = False,
    compact_frames: bool = False,
    return_tracks: bool = False,
    stroke_rows: bool = True,
):
    """Compact cells: one icon and two text lines, not a C4 box.

    A column is as wide as the widest element in it and a row as tall as the
    tallest; a spanned element covers its whole block. A row gap also holds the
    header of any group that starts in that row, and a column gap holds the side
    padding of the nested frames that open there. The gaps therefore grow only
    where a group needs them.
    """
    if layout_mode(diagram) is None:
        raise DiagramError(layout_mixed_message(diagram))
    positions = _positions(diagram, region=region)
    blocks = {
        element.id: (
            positions[element.id][0],
            positions[element.id][1],
            positions[element.id][0] + element_span(element)[0] - 1,
            positions[element.id][1] + element_span(element)[1] - 1,
        )
        for element in diagram.elements
    }
    row_values: List[int] = []
    column_values: List[int] = []
    for first_row, first_column, last_row, last_column in blocks.values():
        row_values.extend(range(first_row, last_row + 1))
        column_values.extend(range(first_column, last_column + 1))
    rows = {
        row: index for index, row in enumerate(sorted(set(row_values)))
    }
    columns = {
        column: index
        for index, column in enumerate(sorted(set(column_values)))
    }
    compact_positions = {
        element.id: (rows[blocks[element.id][0]], columns[blocks[element.id][1]])
        for element in diagram.elements
    }
    column_sizes = [0.0] * len(columns)
    row_sizes = [0.0] * len(rows)
    for element in diagram.elements:
        width, height = cloud_element_size(element, compact=compact)
        first_row, first_column, last_row, last_column = blocks[element.id]
        row_count = last_row - first_row + 1
        column_count = last_column - first_column + 1
        for row in range(rows[first_row], rows[last_row] + 1):
            row_sizes[row] = max(row_sizes[row], height / row_count)
        for column in range(columns[first_column], columns[last_column] + 1):
            column_sizes[column] = max(column_sizes[column], width / column_count)

    groups = _groups(diagram)
    spans = _member_spans(groups, compact_positions, diagram.elements)
    hidden = relation_labels_hidden(diagram)
    spacing = spacing_scale(diagram)
    frame_pad = frame_pad * spacing
    base_gap_x = (24.0 if hidden else CLOUD_GAP_X) * spacing
    base_gap_y = (16.0 if hidden else CLOUD_GAP_Y) * spacing
    auto = getattr(diagram, "spacing", None) == "auto"
    if auto:
        # Phase 18 R3: start tight; the room pass widens what the pills need.
        base_gap_x, base_gap_y = 24.0 * spacing, 16.0 * spacing
    if relation_labels_technology(diagram) and not auto:
        from docforge.diagrams.layout import technology_pill_room

        room_x, room_y = technology_pill_room(diagram)
        base_gap_x = max(base_gap_x, room_x)
        base_gap_y = max(base_gap_y, room_y)
    column_extra = _cloud_track_extra(diagram, 1, len(columns))
    row_extra = _cloud_track_extra(diagram, 0, len(rows))

    from docforge.diagrams.layout import stroke_gap_minimums

    clearance_targets = header_clearance_targets(diagram)
    if stroke_rows:
        minimum_rows, _ = stroke_gap_minimums(
            diagram,
            rows,
            columns,
            _cloud_stroke_insets(diagram, column_sizes, columns),
        )
    else:
        # An automatic flow placed the elements; their row blocks are not a
        # column of stacked boxes, so a block-adjacent relation does not mean a
        # short vertical stroke. Growing every such gap shrinks a dense figure
        # for a rule that does not describe it (phase 15 review 1).
        minimum_rows = [0.0] * (len(rows) + 1)
    row_open: Dict[int, float] = {}
    row_open_pads: Dict[int, float] = {}
    row_close_pads: Dict[int, float] = {}
    column_opening: Dict[int, int] = {}
    column_closing: Dict[int, int] = {}
    for group in groups:
        span = spans.get(group.id)
        if span is None:
            continue
        first_column, last_column = span[2], span[3]
        if first_column > 0:
            column_opening[first_column] = max(
                column_opening.get(first_column, 0),
                len(_chain(group, groups, spans, 2)),
            )
        column_closing[last_column + 1] = max(
            column_closing.get(last_column + 1, 0),
            len(_chain(group, groups, spans, 3)),
        )

    # The column positions depend only on the columns, so they are known before
    # the rows. The drawn width of a frame is the extent of its member boxes plus
    # its pad, which can be narrower than the column span a small box sits in;
    # the header band must be measured at that same width (phase 14 review 3).
    column_x = [margin]
    for index in range(1, len(columns)):
        # A gap only grows for the frames that actually meet in it; the free
        # cloud gap already keeps a lone frame border off the next cell. Keeping
        # the historical width here leaves room for a label between the cells.
        need = (
            frame_pad
            * (column_closing.get(index, 0) + column_opening.get(index, 0))
            + SIBLING_FRAME_GAP
        )
        gap = max(base_gap_x, need) + column_extra[index]
        column_x.append(column_x[-1] + column_sizes[index - 1] + gap)

    sized_tracks = uses_sized_tracks(diagram)
    x_spans: Dict[str, Tuple[float, float]] = {}
    for element in diagram.elements:
        first_row, first_column, last_row, last_column = blocks[element.id]
        x = column_x[columns[first_column]]
        width = (
            column_x[columns[last_column]]
            + column_sizes[columns[last_column]]
            - x
        )
        if sized_tracks and first_row == last_row and first_column == last_column:
            own_width, _ = cloud_element_size(element, compact=compact)
            own_width = min(own_width, width)
            x += (width - own_width) / 2
            width = own_width
        x_spans[element.id] = (x, width)

    by_group = {group.id: group for group in groups}
    frame_extents: Dict[str, Tuple[float, float]] = {}

    def drawn_extent(
        group_id: str, stack: frozenset
    ) -> Optional[Tuple[float, float]]:
        """The left and right edge a frame is drawn at, pad included."""
        if group_id in frame_extents:
            return frame_extents[group_id]
        group = by_group.get(group_id)
        if group is None or group_id in stack:
            return None
        edges: List[Tuple[float, float]] = []
        for member in group.contains:
            if member in x_spans:
                x, width = x_spans[member]
                edges.append((x, x + width))
            elif member in by_group:
                child = drawn_extent(member, stack | {group_id})
                if child is not None:
                    edges.append(child)
        if not edges:
            return None
        extent = (
            min(edge[0] for edge in edges) - frame_pad,
            max(edge[1] for edge in edges) + frame_pad,
        )
        frame_extents[group_id] = extent
        return extent

    for group in groups:
        drawn_extent(group.id, frozenset())

    def drawn_width(group_id: str) -> Optional[float]:
        extent = frame_extents.get(group_id)
        return None if extent is None else extent[1] - extent[0]

    for group in groups:
        span = spans.get(group.id)
        if span is None:
            continue
        first_row, last_row = span[0], span[1]
        if first_row > 0:
            chain = _chain(group, groups, spans, 0)
            # Every nested frame that starts on this row stacks its header above
            # it; the row gap has to hold all of them (phase 10f R1). A compact
            # header already contains its pad, so it is not added again.
            if compact_frames:
                widths = [
                    drawn_width(item.id)
                    or (
                        sum(
                            column_sizes[column]
                            for column in range(
                                spans[item.id][2], spans[item.id][3] + 1
                            )
                        )
                        + base_gap_x
                        * max(0, spans[item.id][3] - spans[item.id][2])
                    )
                    for item in chain
                ]
            else:
                # The historical band keeps the column-span measure, so a
                # default cloud diagram renders byte-identically (phase 14
                # review 3).
                widths = [
                    sum(
                        column_sizes[column]
                        for column in range(
                            spans[item.id][2], spans[item.id][3] + 1
                        )
                    )
                    + base_gap_x * max(0, spans[item.id][3] - spans[item.id][2])
                    for item in chain
                ]
            if compact_frames:
                row_open[first_row] = max(
                    row_open.get(first_row, 0.0),
                    sum(
                        _cleared_top_padding(
                            item,
                            width,
                            (frame_extents.get(item.id) or (0.0, 0.0))[1],
                            clearance_targets.get(item.id, ()),
                            lambda element_id: (
                                None
                                if element_id not in x_spans
                                else x_spans[element_id][0] + x_spans[element_id][1] / 2
                            ),
                        )
                        for item, width in zip(chain, widths)
                    ),
                )
            else:
                row_open[first_row] = max(
                    row_open.get(first_row, 0.0),
                    sum(
                        _header_height(
                            item,
                            width,
                            compact=compact_frames,
                        )
                        for item, width in zip(chain, widths)
                    ),
                )
                row_open_pads[first_row] = max(
                    row_open_pads.get(first_row, 0.0), frame_pad * len(chain)
                )
        if last_row + 1 < len(rows):
            closing = _chain(group, groups, spans, 1)
            row_close_pads[last_row + 1] = max(
                row_close_pads.get(last_row + 1, 0.0), frame_pad * len(closing)
            )

    row_y = [margin]
    for index in range(1, len(rows)):
        # The gap keeps the cloud row spacing free *between* the frames: the
        # closing pads below and the opening headers and pads above sit inside
        # the gap, so two sibling frames never overlap (phase 10f R1).
        gap = (
            base_gap_y
            + row_close_pads.get(index, 0.0)
            + row_open.get(index, 0.0)
            + row_open_pads.get(index, 0.0)
        )
        if compact_frames:
            # The bands are the frames' own padding: the gap only has to hold
            # both sides, never the base gap plus both (phase 14 R4). The
            # sibling gap on top keeps two frame borders at least 8 pt apart
            # (phase 14 review 2).
            gap = max(
                base_gap_y,
                row_close_pads.get(index, 0.0)
                + row_open.get(index, 0.0)
                + SIBLING_FRAME_GAP,
            )
        if minimum_rows[index] > gap and not (
            row_close_pads.get(index, 0.0)
            or row_open.get(index, 0.0)
            or row_open_pads.get(index, 0.0)
        ):
            # Keep a visible stroke beside every arrowhead, but only in a plain
            # gap: one that already holds a frame's pad or header band is wide
            # for that reason, and growing it again makes a dense grid print
            # smaller for no second reason (phase 15 review 1).
            gap = minimum_rows[index]
        if row_close_pads.get(index, 0.0) and (
            uses_new_layout(diagram) or uses_phase_geometry(diagram)
        ):
            # Phase 15 R5: the element under a frame's bottom border keeps its
            # own clearance, so an arrowhead never touches the border.
            gap = max(
                gap, row_close_pads.get(index, 0.0) + MIN_FRAME_CLEARANCE
            )
        row_y.append(row_y[-1] + row_sizes[index - 1] + gap + row_extra[index])

    cells: Dict[str, Tuple[float, float, float, float]] = {}
    for element in diagram.elements:
        first_row, first_column, last_row, last_column = blocks[element.id]
        x = column_x[columns[first_column]]
        y = row_y[rows[first_row]]
        width = (
            column_x[columns[last_column]]
            + column_sizes[columns[last_column]]
            - x
        )
        height = row_y[rows[last_row]] + row_sizes[rows[last_row]] - y
        if sized_tracks and first_row == last_row and first_column == last_column:
            # A single-cell cloud element keeps its own icon-and-label size
            # inside a track another element made wider or taller.
            own_width, own_height = cloud_element_size(element, compact=compact)
            own_width = min(own_width, width)
            own_height = min(own_height, height)
            x += (width - own_width) / 2
            y += (height - own_height) / 2
            width, height = own_width, own_height
        cells[element.id] = (x, y, width, height)
    if return_tracks:
        # Phase 15 R6 measures a frame that declares tracks by these edges; they
        # come from the same offsets the cells do, so a wider header band or a
        # reserved gap is included.
        row_edges = {
            coordinate: (row_y[index], row_y[index] + row_sizes[index])
            for coordinate, index in rows.items()
        }
        column_edges = {
            coordinate: (
                column_x[index],
                column_x[index] + column_sizes[index],
            )
            for coordinate, index in columns.items()
        }
        return cells, row_edges, column_edges
    return cells


def _compact_header_parts(group: _Group, width: float) -> Tuple[str, Optional[str]]:
    """The compact header as (label line, technology line).

    Phase 14 R2: one compact line "Label · technology" when it fits; else the
    label and the technology on their own lines, each wrapping inside the frame.
    The technology is never dropped.
    """
    inner = max(width - 2 * FRAME_LABEL_INSET, CLOUD_CELL_W / 2)
    if group.icon and group.icon != "none":
        inner = max(inner - FRAME_ICON_SIZE - FRAME_ICON_GAP, CLOUD_CELL_W / 2)
    label, _ = compact_frame_label(group.label, group.technology)
    if len(wrap_text(label, inner, FRAME_LABEL_SIZE)) <= 1:
        return label, None
    return group.label, group.technology


def _compact_group_label(group: _Group, width: float) -> str:
    """The one-line compact header, or the label alone when it cannot fit."""
    return _compact_header_parts(group, width)[0]


def _header_text_height(group: _Group, width: float, compact: bool) -> float:
    """The text height of a group's header at this frame width."""
    inner = max(width - 2 * FRAME_LABEL_INSET, CLOUD_CELL_W / 2)
    if group.icon and group.icon != "none":
        inner = max(inner - FRAME_ICON_SIZE - FRAME_ICON_GAP, CLOUD_CELL_W / 2)
    if compact:
        label, sublabel = _compact_header_parts(group, width)
        height = FRAME_LABEL_SIZE * LINE_HEIGHT * len(
            wrap_text(label, inner, FRAME_LABEL_SIZE)
        )
        if sublabel:
            height += FRAME_SUBLABEL_SIZE * LINE_HEIGHT * len(
                wrap_text(sublabel, inner, FRAME_SUBLABEL_SIZE)
            )
        return height
    height = FRAME_LABEL_SIZE * LINE_HEIGHT * len(
        wrap_text(group.label, inner, FRAME_LABEL_SIZE)
    )
    if group.technology:
        height += FRAME_SUBLABEL_SIZE * LINE_HEIGHT * len(
            wrap_text(group.technology, inner, FRAME_SUBLABEL_SIZE)
        )
    return height


def _cleared_top_padding(
    group: _Group,
    width: float,
    frame_right: float,
    inside_ids: Tuple[str, ...],
    centre_of,
) -> float:
    """The top padding of a compact frame, taller when its header clears a line.

    Phase 15 R8: the header that moves beside a relation line wraps to what is
    left of the frame, so the band is measured at that width as well. Without a
    line through the header the frame keeps the padding it always had.
    """
    padding = _compact_top_padding(group, width)
    if not inside_ids:
        return padding
    label, sublabel = _compact_header_parts(group, width)
    probe = SceneFrame(
        id=group.id,
        label=label,
        sublabel=sublabel,
        x=frame_right - width,
        y=0.0,
        w=width,
        h=width,
        label_position="top-left",
    )
    for element_id in inside_ids:
        centre = centre_of(element_id)
        if centre is None:
            continue
        # The line runs at the element's centre; the header keeps 14 pt beside
        # it and the frame 2 pt on its right, exactly as clear_frame_headers
        # places it. An icon sits between the line and the text and costs its
        # box plus a gap (phase 15 review 1).
        icon_room = FRAME_ICON_SIZE + FRAME_ICON_GAP if group.icon else 0.0
        available = frame_right - 2.0 - (centre + 14.0) - icon_room
        if available < 24.0:
            continue
        candidate = replace(probe, label_width=available)
        if not frame_label_wraps_cleanly(candidate):
            # The header would break a word beside the line: it stays in place
            # and the line passes behind its background, so no band is reserved.
            continue
        lines = frame_label_lines(candidate)
        if not lines:
            continue
        padding = max(padding, frame_label_block_height(lines) + 7.0)
    return padding


def _compact_top_padding(group: _Group, width: float) -> float:
    """The top padding of a compact frame: its header plus a 4 pt gap.

    Phase 14 R4: the header is drawn inside the frame's own top padding, so a
    nesting level costs this band instead of a separate header plus pad.
    """
    band = (
        _header_text_height(group, width, compact=True)
        + FRAME_HEADER_GAP
        + FRAME_LABEL_BLOCK_PAD
        # The label block starts one point above label_y and its background
        # extends one point below the text, so the band ends one point past
        # label_y + text + pad; the block never leaves the frame.
        - 1.0
    )
    return max(CLOUD_COMPACT_FRAME_PAD, band, _header_icon_height(group))


def _header_icon_height(group: _Group) -> float:
    if group.icon and group.icon != "none":
        return 6.0 + FRAME_ICON_SIZE
    return 0.0


def _header_height(
    group: _Group, width: float = CLOUD_CELL_W, compact: bool = False
) -> float:
    """The header band above a group's members, wrapped to the frame width."""
    inner = max(width - 2 * FRAME_LABEL_INSET, CLOUD_CELL_W / 2)
    if compact:
        label, sublabel = _compact_header_parts(group, width)
        sizes = [FRAME_LABEL_SIZE] * len(
            wrap_text(label, inner, FRAME_LABEL_SIZE)
        )
        if sublabel:
            sizes.extend(
                [FRAME_SUBLABEL_SIZE]
                * len(wrap_text(sublabel, inner, FRAME_SUBLABEL_SIZE))
            )
    else:
        sizes = [FRAME_LABEL_SIZE] * len(
            wrap_text(group.label, inner, FRAME_LABEL_SIZE)
        )
        if group.technology:
            sizes.extend(
                [FRAME_SUBLABEL_SIZE]
                * len(wrap_text(group.technology, inner, FRAME_SUBLABEL_SIZE))
            )
    height = sum(size * LINE_HEIGHT for size in sizes) + (
        1.0 + 2.0 if compact else 2.0 + CLOUD_HEADER_GAP
    )
    if group.icon:
        # The 16 pt header icon starts 6 pt below the frame top.
        height = max(height, 6.0 + FRAME_ICON_SIZE)
    return height


def _chain(
    group: _Group,
    groups: List[_Group],
    spans: Dict[str, Tuple[int, int, int, int]],
    key: int,
) -> List[_Group]:
    """The group and every ancestor frame that shares one span edge.

    ``key`` indexes the span tuple: first row, last row, first column, last
    column. A chain of frames that all start (or end) on the same row stacks
    their headers (or pads) in the same gap (phase 10f R1).
    """
    by_id = {item.id: item for item in groups}
    parents = {}
    for parent in groups:
        for member in parent.contains:
            parents[member] = parent.id
    chain = [group]
    seen = {group.id}
    current = parents.get(group.id)
    while current is not None and current not in seen:
        seen.add(current)
        parent = by_id.get(current)
        if parent is None:
            break
        if current in spans and spans[current][key] == spans[group.id][key]:
            chain.append(parent)
        current = parents.get(current)
    return chain


def _frame_rects(
    groups: List[_Group],
    cells: Dict[str, Tuple[float, float, float, float]],
    frame_pad: float = CLOUD_FRAME_PAD,
    compact_header: bool = False,
    compact_frames: bool = False,
    diagram=None,
    margin: float = MARGIN,
    track_edges=None,
) -> Dict[str, Tuple[float, float, float, float]]:
    """Nested group rectangles around their members, with their own header band.

    A group that declares ``columns:``/``rows:`` covers those whole grid tracks
    instead of only its members (phase 15 R6), so two groups over the same
    tracks share their left and right edges.
    """
    by_id = {group.id: group for group in groups}
    rects: Dict[str, Tuple[float, float, float, float]] = {}
    clearance_targets = (
        header_clearance_targets(diagram) if diagram is not None else {}
    )
    row_edges: Dict[int, Tuple[float, float]] = {}
    column_edges: Dict[int, Tuple[float, float]] = {}
    if track_edges is not None:
        row_edges, column_edges = track_edges
    elif diagram is not None and any(
        group.columns or group.rows for group in groups
    ):
        from docforge.diagrams.layout import track_block_edges

        row_edges, column_edges = track_block_edges(
            diagram, margin=margin, pad=frame_pad
        )

    def track_rect(
        group: _Group, left: float, right: float, top: float, bottom: float
    ) -> Tuple[float, float, float, float, float, float]:
        """The frame's member extent, widened to the tracks it declares.

        The answer is the *member* block, so the header padding and the bottom
        pad are added by the caller exactly as for a frame that hugs its members.
        """
        if group.columns:
            edges = [
                column_edges.get(value)
                for value in range(group.columns[0], group.columns[1] + 1)
            ]
            found = [edge for edge in edges if edge is not None]
            if found:
                left = min(edge[0] for edge in found)
                right = max(edge[1] for edge in found)
        if group.rows:
            edges = [
                row_edges.get(value)
                for value in range(group.rows[0], group.rows[1] + 1)
            ]
            found = [edge for edge in edges if edge is not None]
            if found:
                top = min(edge[0] for edge in found)
                bottom = max(edge[1] for edge in found)
        return left, right, top, bottom

    def rect(group_id: str, stack: frozenset) -> Optional[Tuple[float, float, float, float]]:
        if group_id in rects:
            return rects[group_id]
        group = by_id.get(group_id)
        if group is None or group_id in stack:
            return None
        boxes: List[Tuple[float, float, float, float]] = []
        for member in group.contains:
            if member in cells:
                boxes.append(cells[member])
            elif member in by_id:
                child = rect(member, stack | {group_id})
                if child is not None:
                    boxes.append(child)
        if not boxes:
            return None
        member_left = min(box[0] for box in boxes)
        member_right = max(box[0] + box[2] for box in boxes)
        member_top = min(box[1] for box in boxes)
        member_bottom = max(box[1] + box[3] for box in boxes)
        left, right, top, bottom = track_rect(
            group,
            member_left,
            member_right,
            member_top,
            member_bottom,
        )
        # A declared range widens the block, but it never shrinks it: the frame
        # always holds every member with its pad (review 1). The track edges are
        # measured separately from the cells, so a stale edge must not leave a
        # member outside its own frame.
        left = min(left, member_left)
        right = max(right, member_right)
        top = min(top, member_top)
        bottom = max(bottom, member_bottom)
        left -= frame_pad
        right += frame_pad
        if compact_frames:
            top -= _cleared_top_padding(
                group,
                right - left,
                right,
                clearance_targets.get(group.id, ()),
                lambda element_id: (
                    None
                    if element_id not in cells
                    else cells[element_id][0] + cells[element_id][2] / 2
                ),
            )
        else:
            top -= frame_pad + _header_height(
                group, right - left, compact=compact_header
            )
        bottom += frame_pad
        rects[group_id] = (left, top, right - left, bottom - top)
        return rects[group_id]

    for group in groups:
        rect(group.id, frozenset())
    return rects


def _cloud_frame(
    group: _Group,
    rect: Tuple[float, float, float, float],
    resolution,
    compact_header: bool = False,
    compact_frames: bool = False,
) -> SceneFrame:
    tokens = _cloud_tokens()
    stroke = tokens.get("frame", {}).get("stroke", "#8A8886")
    dash = False
    if group.icon:
        found = group_convention_for(group.icon)
        if found is not None:
            convention, _ = found
            stroke = convention.stroke
            dash = convention.dash
    label, sublabel = (
        _compact_header_parts(group, rect[2])
        if compact_header
        else (group.label, group.technology)
    )
    frame = SceneFrame(
        id=group.id,
        label=label,
        x=rect[0],
        y=rect[1],
        w=rect[2],
        h=rect[3],
        style="dashed" if dash else "solid",
        label_position="top-left",
        fill=_frame_fill(group.depth),
        sublabel=sublabel,
        sublabel_color=tokens.get("muted", {}).get("text"),
        stroke=stroke,
        stroke_width=CLOUD_FRAME_STROKE,
        label_color=tokens.get("text", {}).get("text"),
        radius=CLOUD_FRAME_RADIUS,
        label_y=rect[1] + 4.0 if compact_frames else None,
    )
    icon, _ = _owner_icon(group, resolution)
    if icon is not None:
        x, y, width, height = frame_icon_rect(frame, icon)
        frame = replace(
            frame,
            icon=SceneIcon(
                x,
                y,
                width,
                height,
                icon,
                box_width=FRAME_ICON_SIZE,
                box_height=FRAME_ICON_SIZE,
            ),
        )
    return frame


def _element_box(
    element,
    cell: Tuple[float, float, float, float],
    icon: Optional[ResolvedIcon],
    fallback: bool,
    center_group: bool = False,
    draw_description: bool = False,
) -> SceneBox:
    """One cloud element: an icon with its label and technology under it."""
    tokens = _cloud_tokens()
    x, y, width, height = cell
    text_colour = (
        tokens.get("muted", {}).get("text")
        if element.external
        else tokens.get("text", {}).get("text")
    )
    lines: List[SceneText] = [
        SceneText(line, CLOUD_LABEL_SIZE, bold=True, color=text_colour)
        for line in wrap_text(element.label, max(width - 4.0, 1.0), CLOUD_LABEL_SIZE)[
            :MAX_CLOUD_LABEL_LINES
        ]
    ]
    for line in wrap_text(
        element.technology or "", max(width - 4.0, 1.0), CLOUD_TECHNOLOGY_SIZE
    )[:MAX_CLOUD_TECHNOLOGY_LINES]:
        lines.append(
            SceneText(
                line,
                CLOUD_TECHNOLOGY_SIZE,
                color=tokens.get("muted", {}).get("text"),
            )
        )
    if draw_description:
        for line in wrap_text(
            getattr(element, "description", None) or "",
            max(width - 4.0, 1.0),
            CLOUD_TECHNOLOGY_SIZE,
        )[:MAX_CLOUD_DESCRIPTION_LINES]:
            lines.append(
                SceneText(
                    line,
                    CLOUD_TECHNOLOGY_SIZE,
                    color=tokens.get("muted", {}).get("text"),
                )
            )
    icon_scene = None
    if icon is not None:
        icon_size = _cloud_icon_size(element)
        icon_width, icon_height = fit_icon_size(icon, icon_size)
        if center_group:
            text_height = sum(line.size * LINE_HEIGHT for line in lines)
            group_height = icon_size + CLOUD_ICON_GAP + text_height
            group_top = y + (height - group_height) / 2
        else:
            group_top = y
        icon_scene = SceneIcon(
            x + (width - icon_size) / 2 + (icon_size - icon_width) / 2,
            group_top + (icon_size - icon_height) / 2,
            icon_width,
            icon_height,
            icon,
            box_width=icon_size,
            box_height=icon_size,
            dashed=bool(element.external and fallback),
        )
    return SceneBox(
        id=element.id,
        kind=element.kind,
        x=x,
        y=y,
        w=width,
        h=height,
        fill="none",
        stroke="none",
        text=tuple(lines),
        external=element.external,
        shape="rect",
        text_color=text_colour,
        icon=icon_scene,
        spanned=center_group,
    )


def _icon_boxes(
    boxes: List[SceneBox],
) -> Dict[str, Tuple[float, float, float, float]]:
    """The 40 pt icon frame of each element, where relations aim."""
    return {box.id: _icon_frame(box) for box in boxes}


def _attachment_border_point(
    point: Tuple[float, float],
    rects: Sequence[Tuple[float, float, float, float]],
    limit: float,
) -> Optional[Tuple[float, float]]:
    """The nearest point on an attachment border within ``limit`` points."""
    x, y = point
    best = None
    best_distance = None
    for left, top, width, height in rects:
        right, bottom = left + width, top + height
        inside = left <= x <= right and top <= y <= bottom
        if inside:
            candidates = [
                (x, top),
                (x, bottom),
                (left, y),
                (right, y),
            ]
        else:
            candidates = [(min(max(x, left), right), min(max(y, top), bottom))]
        for candidate in candidates:
            distance = abs(candidate[0] - x) + abs(candidate[1] - y)
            if distance > limit:
                continue
            if best_distance is None or distance < best_distance:
                best, best_distance = candidate, distance
    return best


def _snap_line_ends(line: SceneLine, boxes: List[SceneBox]) -> SceneLine:
    """Keep a routed end on its element's attachment border.

    Phase 15 review 1: a route may leave a corner a few points above the label
    block it starts from. The point still reads as attached, but the geometry
    check asks for the border. The end moves to the nearest border point and the
    first or last run gains one corner, so the line stays orthogonal.
    """
    by_id = {box.id: box for box in boxes}
    points = list(line_points(line))
    if len(points) < 2:
        return line

    def rects_for(element_id: str):
        box = by_id.get(element_id)
        if box is None:
            return ()
        rects = [_padded_icon_frame(box)]
        label = _label_rect(box)
        if label is not None:
            rects.append(
                (
                    label[0] - CLOUD_ICON_GAP,
                    label[1] - CLOUD_ICON_GAP,
                    label[2] + 2 * CLOUD_ICON_GAP,
                    label[3] + 2 * CLOUD_ICON_GAP,
                )
            )
        return rects

    def snap(index: int, element_id: str, neighbour_index: int) -> bool:
        box = by_id.get(element_id)
        if box is None or _attached_to_element(box, points[index]):
            return False
        target = _attachment_border_point(
            points[index], rects_for(element_id), CLOUD_ICON_GAP + 2.0
        )
        if target is None:
            return False
        old = points[index]
        neighbour = points[neighbour_index]
        points[index] = target
        # Moving along one axis keeps the run straight; moving across it needs a
        # corner so no diagonal appears.
        insert_at = 1 if index == 0 else index
        if abs(old[1] - neighbour[1]) < 1e-6 and abs(target[1] - neighbour[1]) > 1e-6:
            points.insert(insert_at, (neighbour[0], target[1]))
        elif abs(old[0] - neighbour[0]) < 1e-6 and abs(target[0] - neighbour[0]) > 1e-6:
            points.insert(insert_at, (target[0], neighbour[1]))
        return True

    changed = snap(0, line.source, 1)
    if snap(len(points) - 1, line.target, len(points) - 2):
        changed = True
    if not changed:
        return line
    cleaned = [points[0]]
    for point in points[1:]:
        if (
            abs(point[0] - cleaned[-1][0]) > 1e-9
            or abs(point[1] - cleaned[-1][1]) > 1e-9
        ):
            cleaned.append(point)
    return replace(
        line,
        x1=cleaned[0][0],
        y1=cleaned[0][1],
        x2=cleaned[-1][0],
        y2=cleaned[-1][1],
        points=tuple(cleaned[1:-1]),
    )


def _clear_hugging_runs(
    line: SceneLine,
    boxes: List[SceneBox],
    frames: List[SceneFrame],
    obstacles: Dict[str, Sequence[Tuple[float, float, float, float]]],
    own_labels: Dict[str, Tuple[float, float, float, float]],
) -> SceneLine:
    """Nudge a run that hugs a box border away from it, cheaply.

    Phase 15 review 1: with the tighter gaps of the readable grid, a long route
    can end up one point inside a box border. Re-routing it through the
    visibility search is slow; moving the offending run aside by a few points
    and fanning the junctions keeps the route attached and clear.
    """
    from docforge.diagrams.layout import offset_run

    by_id = {box.id: box for box in boxes}
    points = line_points(line)
    hugging = [
        element_id
        for element_id in (line.source, line.target)
        if element_id in by_id
        and line_hugs_box_border(
            points,
            (
                by_id[element_id].x,
                by_id[element_id].y,
                by_id[element_id].w,
                by_id[element_id].h,
            ),
            BORDER_SHADOW_DISTANCE,
        )
    ]
    if not hugging:
        return line
    for index, (start, end) in enumerate(zip(points, points[1:])):
        if abs(start[0] - end[0]) < 1e-6:
            orientation = 1
        elif abs(start[1] - end[1]) < 1e-6:
            orientation = 0
        else:
            continue
        for direction in (1.0, -1.0):
            for amount in (2.0, 3.0, 4.0, 6.0):
                candidate = offset_run(
                    line,
                    orientation,
                    direction * amount,
                    index,
                    replace_junctions=True,
                )
                if candidate == line or has_diagonal_segment(candidate):
                    continue
                if not line_defects(
                    candidate,
                    frames,
                    boxes,
                    obstacles=obstacles,
                    own_labels=own_labels,
                    check_hugs=True,
                ):
                    return candidate
    return line


def _relation_lines(diagram, boxes: List[SceneBox]) -> List[SceneLine]:
    """Draw every cloud relation from icon box to icon box.

    The endpoints are adjusted afterwards: a line that leaves an icon downwards
    starts under the label block, and a line that arrives from below stops there,
    so the label under the icon is never struck through.
    """
    icon_boxes = _icon_boxes(boxes)
    found = relation_lines(diagram, boxes=icon_boxes)
    by_pair: Dict[Tuple[str, str], List[SceneLine]] = {}
    for line in found:
        by_pair.setdefault((line.source, line.target), []).append(line)
    ordered: List[SceneLine] = []
    for relation in diagram.relations:
        candidates = by_pair.get((relation.from_, relation.to)) or []
        if candidates:
            ordered.append(candidates.pop(0))
    return ordered


def _icon_frame(box: SceneBox) -> Tuple[float, float, float, float]:
    """The 40 pt icon box, including the padding around a non-square icon."""
    if box.icon is None:
        return (box.x, box.y, box.w, box.h)
    icon = box.icon
    width = icon.box_width or icon.width
    height = icon.box_height or icon.height
    return (
        icon.x - (width - icon.width) / 2,
        icon.y - (height - icon.height) / 2,
        width,
        height,
    )


def _padded_icon_frame(box: SceneBox) -> Tuple[float, float, float, float]:
    """The icon frame expanded by ``CLOUD_ICON_GAP``, where arrowheads end."""
    left, top, width, height = _icon_frame(box)
    return (
        left - CLOUD_ICON_GAP,
        top - CLOUD_ICON_GAP,
        width + 2 * CLOUD_ICON_GAP,
        height + 2 * CLOUD_ICON_GAP,
    )


def _on_rect_border(
    point: Tuple[float, float],
    rect: Tuple[float, float, float, float],
    tolerance: float = 1.0,
) -> bool:
    x, y = point
    left, top, width, height = rect
    right, bottom = left + width, top + height
    if abs(x - left) <= tolerance and top - tolerance <= y <= bottom + tolerance:
        return True
    if abs(x - right) <= tolerance and top - tolerance <= y <= bottom + tolerance:
        return True
    if abs(y - top) <= tolerance and left - tolerance <= x <= right + tolerance:
        return True
    if abs(y - bottom) <= tolerance and left - tolerance <= x <= right + tolerance:
        return True
    return False


def _attached_to_element(box: SceneBox, point: Tuple[float, float]) -> bool:
    """A cloud endpoint is on the padded icon frame or the label block's edge."""
    if _on_rect_border(point, _padded_icon_frame(box)):
        return True
    label = _label_rect(box)
    if label is None:
        return False
    return _on_rect_border(
        point,
        (label[0] - CLOUD_ICON_GAP, label[1] - CLOUD_ICON_GAP,
         label[2] + 2 * CLOUD_ICON_GAP, label[3] + 2 * CLOUD_ICON_GAP),
    )


def _label_rect(box: SceneBox) -> Optional[Tuple[float, float, float, float]]:
    """The drawn label and technology block beneath a cloud element's icon."""
    if not box.text:
        return None
    widest = max(text_width(item.text, item.size) for item in box.text)
    height = sum(item.size * LINE_HEIGHT for item in box.text)
    centre_y = box_text_center(box, height)
    return (
        box.x + (box.w - widest) / 2,
        centre_y - height / 2,
        widest,
        height,
    )


def _group_rect(box: SceneBox) -> Tuple[float, float, float, float]:
    """The icon + label group as one attachment box.

    A spanned element centres this group inside a taller block. Relations must
    attach to the group, so the block's bottom border never draws a line that
    seems to start from nowhere.
    """
    icon = _icon_frame(box)
    label = _label_rect(box)
    if label is None:
        return icon
    left = min(icon[0], label[0])
    right = max(icon[0] + icon[2], label[0] + label[2])
    top = min(icon[1], label[1])
    bottom = max(icon[1] + icon[3], label[1] + label[3])
    return (left, top, right - left, bottom - top)


def _clamp_spanned_starts(
    lines: List[SceneLine],
    boxes: List[SceneBox],
    group_rects: Dict[str, Tuple[float, float, float, float]],
) -> List[SceneLine]:
    """Move a relation that starts on a spanned block's bottom up to its group.

    The router may attach a downward relation to the bottom border of the whole
    spanned block. That border can sit a hundred points below the icon + label,
    on the frame of the surrounding subnet, so the line reads as starting from
    nowhere. The group's bottom edge is the real attachment (phase 10f review 3,
    extended to spanned blocks in review 2 of phase 13b).
    """
    by_id = {box.id: box for box in boxes}
    clamped: List[SceneLine] = []
    for line in lines:
        box = by_id.get(line.source)
        group = group_rects.get(line.source)
        points = line_points(line)
        if box is None or group is None or len(points) < 2:
            clamped.append(line)
            continue
        start = points[0]
        if start[1] < box.y + box.h - 1.0:
            clamped.append(line)
            continue
        if points[1][1] <= start[1] + 0.1:
            # The first segment does not run down from the block's bottom.
            clamped.append(line)
            continue
        group_bottom = group[1] + group[3] + CLOUD_ICON_GAP
        if start[1] <= group_bottom + 1.0:
            clamped.append(line)
            continue
        if abs(start[0] - points[1][0]) < 0.1:
            new_points = [(start[0], group_bottom), *points[1:]]
        else:
            new_points = [(start[0], group_bottom), start, *points[1:]]
        clamped.append(
            replace(
                line,
                x1=new_points[0][0],
                y1=new_points[0][1],
                x2=new_points[-1][0],
                y2=new_points[-1][1],
                points=tuple(new_points[1:-1]),
            )
        )
    return clamped


def cloud_element_obstacles(
    box: SceneBox,
) -> Tuple[Tuple[float, float, float, float], ...]:
    """Each element's icon box plus its label block, bridged as one obstacle."""
    icon_rect = _icon_frame(box)
    label = _label_rect(box)
    if label is None:
        return (icon_rect,)
    neck_top = min(icon_rect[1] + icon_rect[3], label[1])
    bottom = max(icon_rect[1] + icon_rect[3], label[1] + label[3])
    return (icon_rect, (label[0], neck_top, label[2], bottom - neck_top))


def _obstacle_box(box: SceneBox) -> SceneBox:
    """Bounding SceneBox of the element's icon box and label block."""
    rects = cloud_element_obstacles(box)
    left = min(rect[0] for rect in rects)
    top = min(rect[1] for rect in rects)
    right = max(rect[0] + rect[2] for rect in rects)
    bottom = max(rect[1] + rect[3] for rect in rects)
    return replace(box, x=left, y=top, w=right - left, h=bottom - top)


def _at_y(
    first: Tuple[float, float], second: Tuple[float, float], y: float
) -> Tuple[float, float]:
    if abs(second[1] - first[1]) < 1e-9:
        return (first[0], y)
    ratio = (y - first[1]) / (second[1] - first[1])
    ratio = max(0.0, min(1.0, ratio))
    return (first[0] + (second[0] - first[0]) * ratio, y)


def _ray_at_y(
    first: Tuple[float, float], second: Tuple[float, float], y: float
) -> Optional[Tuple[float, float]]:
    if abs(second[1] - first[1]) < 1e-9:
        return None
    ratio = (y - first[1]) / (second[1] - first[1])
    return (first[0] + (second[0] - first[0]) * ratio, y)


def _label_bottom(box: SceneBox) -> float:
    """The y the label block ends at, or the cell bottom when it has no text."""
    label = _label_rect(box)
    return label[1] + label[3] if label is not None else box.y + box.h


def _side_at_icon_height(
    point: Tuple[float, float], icon: Tuple[float, float, float, float]
) -> Tuple[float, float]:
    """Keep a side attachment at icon height, never down at the label lines."""
    left, top, width, height = icon
    if top <= point[1] <= top + height:
        return point
    if point[0] <= left + 0.5 or point[0] >= left + width - 0.5:
        return (point[0], top + height / 2)
    return point


def _clip_cloud_endpoints(
    lines: List[SceneLine], boxes: List[SceneBox]
) -> List[SceneLine]:
    """Clip straight cloud relations to the icon frame, or under the label.

    Horizontal and diagonal relations land on the padded icon frame at icon
    height. A relation leaving downwards starts at the bottom of the source
    label block, and one arriving from below stops at the bottom of the target
    label block; the icon plus its label is one attachment box for bottom
    approaches (phase 10f review 3).
    """
    by_id = {box.id: box for box in boxes}
    clipped: List[SceneLine] = []
    for line in lines:
        source = by_id.get(line.source)
        target = by_id.get(line.target)
        points = line_points(line)
        if source is None or target is None or len(points) < 2 or line.points:
            clipped.append(line)
            continue
        first, last = points[0], points[-1]
        s_icon = _icon_frame(source)
        t_icon = _icon_frame(target)
        s_pad = _padded_icon_frame(source)
        t_pad = _padded_icon_frame(target)

        if abs(last[0] - first[0]) < 1e-6:
            if last[1] >= first[1]:
                start = (first[0], _label_bottom(source) + CLOUD_ICON_GAP)
                end = (last[0], t_icon[1] - CLOUD_ICON_GAP)
            else:
                start = (first[0], s_icon[1] - CLOUD_ICON_GAP)
                end = (last[0], _label_bottom(target) + CLOUD_ICON_GAP)
            clipped.append(replace(line, x1=start[0], y1=start[1], x2=end[0], y2=end[1]))
            continue

        start = _side_at_icon_height(
            clip_to_outline(s_pad, last[0], last[1], first[0], first[1]), s_icon
        )
        end = _side_at_icon_height(
            clip_to_outline(t_pad, first[0], first[1], last[0], last[1]), t_icon
        )
        if last[1] > first[1]:
            # A downward line leaves under the source label block.
            below_y = _label_bottom(source) + CLOUD_ICON_GAP
            below = _ray_at_y(first, last, below_y)
            if below is not None and source.x <= below[0] <= source.x + source.w:
                start = below
                end = clip_to_outline(t_pad, start[0], start[1], last[0], last[1])
        elif last[1] < first[1]:
            # An upward line arrives under the target label block.
            below_y = _label_bottom(target) + CLOUD_ICON_GAP
            below = _ray_at_y(first, last, below_y)
            if below is not None and target.x <= below[0] <= target.x + target.w:
                end = below
                start = clip_to_outline(s_pad, end[0], end[1], first[0], first[1])
        clipped.append(replace(line, x1=start[0], y1=start[1], x2=end[0], y2=end[1]))
    return clipped


def _cloud_line(line: SceneLine, relation, diagram, hidden: bool = False) -> SceneLine:
    tokens = _cloud_tokens()
    kind = relation_line_kind(diagram, relation)
    stroke = tokens.get("muted", {}).get("text") or "#605E5C"
    dashed = False
    dash = ""
    if kind is not None:
        from docforge.diagrams.theme import line_tone_stroke

        stroke = line_tone_stroke(diagram, kind.tone)
        dash = kind.line_dash
        dashed = dash != "solid"
    step = getattr(relation, "step", None)
    if step is not None:
        return replace(
            line,
            label=(),
            marker=step,
            step=True,
            marker_fill=tokens.get("step", {}).get("fill"),
            marker_stroke=tokens.get("step", {}).get("stroke"),
            marker_text_color=tokens.get("step", {}).get("text"),
            stroke=stroke,
            stroke_width=CLOUD_RELATION_STROKE,
            dashed=dashed,
            dash=dash,
            glued=False,
            free=True,
        )
    return replace(
        line,
        label=() if hidden else line.label,
        stroke=stroke,
        stroke_width=CLOUD_RELATION_STROKE,
        dashed=dashed,
        dash=dash,
        glued=False,
        free=True,
    )


def _point_at_fraction(line: SceneLine, fraction: float) -> Tuple[float, float]:
    """A point a given fraction along a line's polyline."""
    points = line_points(line)
    lengths = [
        ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5
        for a, b in zip(points, points[1:])
    ]
    total = sum(lengths) or 1.0
    target = total * fraction
    travelled = 0.0
    for (start, end), length in zip(zip(points, points[1:]), lengths):
        if travelled + length >= target and length > 0:
            ratio = (target - travelled) / length
            return (
                start[0] + (end[0] - start[0]) * ratio,
                start[1] + (end[1] - start[1]) * ratio,
            )
        travelled += length
    return points[-1]


def _frame_header_rects(
    frame: SceneFrame,
) -> List[Tuple[float, float, float, float]]:
    """Every drawn piece of a frame's header: its label block and header icon."""
    rects: List[Tuple[float, float, float, float]] = []
    label = frame_label_rect(frame)
    if label is not None:
        rects.append(label)
    if frame.icon is not None:
        icon = frame.icon
        bw = icon.box_width or icon.width
        bh = icon.box_height or icon.height
        rects.append(
            (
                icon.x - (bw - icon.width) / 2,
                icon.y - (bh - icon.height) / 2,
                bw,
                bh,
            )
        )
    return rects


def _rect_crosses_frame_border(
    rect: Tuple[float, float, float, float], frame: SceneFrame
) -> bool:
    shrunk = (rect[0] + 0.5, rect[1] + 0.5, rect[2] - 1.0, rect[3] - 1.0)
    if shrunk[2] <= 0 or shrunk[3] <= 0:
        return False
    return any(
        segment_rect_interval(edge[:2], edge[2:], shrunk) is not None
        for edge in frame_border_segments(frame)
    )


def _line_hits_rect(
    line: SceneLine, rect: Tuple[float, float, float, float]
) -> bool:
    shrunk = (rect[0] + 0.5, rect[1] + 0.5, rect[2] - 1.0, rect[3] - 1.0)
    if shrunk[2] <= 0 or shrunk[3] <= 0:
        return False
    points = line_points(line)
    return any(
        segment_rect_interval(start, end, shrunk) is not None
        for start, end in zip(points, points[1:])
    )


def _marker_is_clear(
    rect: Tuple[float, float, float, float],
    frames: List[SceneFrame],
    boxes: List[SceneBox],
    obstacles: List[Tuple[float, float, float, float]],
) -> bool:
    for frame in frames:
        if any(rects_intersect(rect, header) for header in _frame_header_rects(frame)):
            return False
        if _rect_crosses_frame_border(rect, frame):
            return False
    for box in boxes:
        for obs in cloud_element_obstacles(box):
            shrunk = (obs[0] + 0.5, obs[1] + 0.5, obs[2] - 1.0, obs[3] - 1.0)
            if shrunk[2] > 0 and shrunk[3] > 0 and rects_intersect(rect, shrunk):
                return False
    return not any(rects_intersect(rect, other) for other in obstacles)


def _line_length(line: SceneLine) -> float:
    points = line_points(line)
    return sum(
        ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5
        for a, b in zip(points, points[1:])
    ) or 1.0


def _point_at_y(line: SceneLine, y: float) -> Optional[Tuple[float, float]]:
    """The point on a polyline at a given y, when a segment crosses it."""
    points = line_points(line)
    for first, second in zip(points, points[1:]):
        low, high = sorted((first[1], second[1]))
        if low - 1e-6 <= y <= high + 1e-6 and abs(second[1] - first[1]) > 1e-9:
            return _at_y(first, second, y)
    return None


def _below_header_band(
    centre: Tuple[float, float], line: SceneLine, frames: List[SceneFrame]
) -> Tuple[float, float]:
    """Move a marker below the header it fell into, only when the line reaches there."""
    rect = (
        centre[0] - MARKER_RADIUS,
        centre[1] - MARKER_RADIUS,
        2 * MARKER_RADIUS,
        2 * MARKER_RADIUS,
    )
    for frame in frames:
        headers = _frame_header_rects(frame)
        if not any(rects_intersect(rect, header) for header in headers):
            continue
        bottom = max(header[1] + header[3] for header in headers)
        y = bottom + MARKER_RADIUS + 2.0
        on_line = _point_at_y(line, y)
        if on_line is not None:
            return on_line
    return centre


# Half the side of the square kept free around a line's arrow tip.
MARKER_ARROW_CLEARANCE = 10.0
MARKER_SLIDE_STEP = 4.0
# Minimum visible line length beyond the marker diameter so the segment is not hidden.
VISIBLE_MARKER_MARGIN = 2.0


def _visible_segment_spans(
    start: Tuple[float, float],
    end: Tuple[float, float],
    element_rects: List[Tuple[float, float, float, float]],
) -> List[Tuple[float, float]]:
    """Uncovered distance intervals along ``start -> end`` long enough for a marker."""
    length = math.hypot(end[0] - start[0], end[1] - start[1])
    min_span = 2 * MARKER_RADIUS + VISIBLE_MARKER_MARGIN
    if length < min_span:
        return []
    spans: List[Tuple[float, float]] = [(0.0, length)]
    for obs in element_rects:
        shrunk = (obs[0] + 0.5, obs[1] + 0.5, obs[2] - 1.0, obs[3] - 1.0)
        if shrunk[2] <= 0 or shrunk[3] <= 0:
            continue
        hit = segment_rect_interval(start, end, shrunk)
        if hit is None:
            continue
        cut_low, cut_high = hit[0] * length, hit[1] * length
        updated: List[Tuple[float, float]] = []
        for low, high in spans:
            if cut_high <= low or cut_low >= high:
                updated.append((low, high))
                continue
            if cut_low > low:
                updated.append((low, cut_low))
            if cut_high < high:
                updated.append((cut_high, high))
        spans = updated
        if not spans:
            return []
    return [(low, high) for low, high in spans if high - low >= min_span]


def _point_on_visible_segment(
    centre: Tuple[float, float],
    line: SceneLine,
    element_rects: List[Tuple[float, float, float, float]],
) -> bool:
    """Does ``centre`` lie on a visible, non-zero segment of ``line``?"""
    points = line_points(line)
    min_span = 2 * MARKER_RADIUS + VISIBLE_MARKER_MARGIN
    for start, end in zip(points, points[1:]):
        length = math.hypot(end[0] - start[0], end[1] - start[1])
        if length < min_span:
            continue
        dx, dy = end[0] - start[0], end[1] - start[1]
        along = ((centre[0] - start[0]) * dx + (centre[1] - start[1]) * dy) / length
        if not (-0.6 <= along <= length + 0.6):
            continue
        px = start[0] + (along / length) * dx
        py = start[1] + (along / length) * dy
        if math.hypot(centre[0] - px, centre[1] - py) > 0.6:
            continue
        for low, high in _visible_segment_spans(start, end, element_rects):
            if low + MARKER_RADIUS - 0.6 <= along <= high - MARKER_RADIUS + 0.6:
                return True
    return False


def _slide_distances(low: float, high: float) -> List[float]:
    avail_low = low + MARKER_RADIUS
    avail_high = high - MARKER_RADIUS
    if avail_high < avail_low - 1e-6:
        return []
    middle = (avail_low + avail_high) / 2
    distances = [middle]
    offset = MARKER_SLIDE_STEP
    while middle - offset >= avail_low - 1e-6 or middle + offset <= avail_high + 1e-6:
        if middle + offset <= avail_high + 1e-6:
            distances.append(min(avail_high, middle + offset))
        if middle - offset >= avail_low - 1e-6:
            distances.append(max(avail_low, middle - offset))
        offset += MARKER_SLIDE_STEP
    return distances


def _fallback_point_on_line(
    line: SceneLine, frames: List[SceneFrame]
) -> Tuple[float, float]:
    intervals = clear_intervals(line, frames)
    if intervals:
        return _below_header_band(intervals[0][2], line, frames)
    points = line_points(line)
    best_seg = (points[0], points[-1])
    best_len = -1.0
    for start, end in zip(points, points[1:]):
        seg_len = math.hypot(end[0] - start[0], end[1] - start[1])
        if seg_len > best_len:
            best_len = seg_len
            best_seg = (start, end)
    return (
        (best_seg[0][0] + best_seg[1][0]) / 2,
        (best_seg[0][1] + best_seg[1][1]) / 2,
    )


def _place_step_markers(
    lines: List[SceneLine], frames: List[SceneFrame], boxes: List[SceneBox]
) -> List[SceneLine]:
    """Place every step or fallback marker on a clear visible stretch of its line.

    A marker avoids other markers, relation labels, element icons and labels,
    frame headers (icon and text), frame borders and arrow tips. Constrained
    lines choose their spot first so a long multi-segment line can slide aside.
    """
    marker_indices = [index for index, line in enumerate(lines) if line.marker]
    if not marker_indices:
        return list(lines)

    label_obstacles = [
        rect
        for line in lines
        if not line.marker
        for rect in (line_label_rect(line),)
        if rect is not None
    ]
    header_bands = [
        band
        for frame in frames
        for band in (frame_header_band(frame),)
        if band is not None
    ]
    element_rects = [
        obs for box in boxes for obs in cloud_element_obstacles(box)
    ]

    preferred: Dict[int, List[Tuple[float, float]]] = {}
    acceptable: Dict[int, List[Tuple[float, float]]] = {}
    head = MARKER_ARROW_CLEARANCE
    for index in marker_indices:
        line = lines[index]
        total = _line_length(line)
        own_obstacles = list(label_obstacles)
        own_obstacles.append((line.x2 - head, line.y2 - head, 2 * head, 2 * head))
        if line.bidirectional:
            own_obstacles.append((line.x1 - head, line.y1 - head, 2 * head, 2 * head))
        other_lines = [other for pos, other in enumerate(lines) if pos != index]
        pref: List[Tuple[float, float]] = []
        acc: List[Tuple[float, float]] = []
        for low, high, _, _, _ in clear_intervals(line, frames):
            for dist in _slide_distances(low, high):
                point = _point_at_fraction(line, dist / total)
                if not _point_on_visible_segment(point, line, element_rects):
                    continue
                rect = (
                    point[0] - MARKER_RADIUS,
                    point[1] - MARKER_RADIUS,
                    2 * MARKER_RADIUS,
                    2 * MARKER_RADIUS,
                )
                if not _marker_is_clear(rect, frames, boxes, own_obstacles):
                    continue
                in_band = any(rects_intersect(rect, band) for band in header_bands)
                on_other_line = any(
                    _line_hits_rect(other, rect) for other in other_lines
                )
                if not in_band and not on_other_line:
                    pref.append(point)
                else:
                    acc.append(point)
        preferred[index] = pref
        acceptable[index] = acc

    order = sorted(
        marker_indices,
        key=lambda idx: (len(preferred[idx]) + len(acceptable[idx]), idx),
    )
    chosen_centres: Dict[int, Tuple[float, float]] = {}
    placed_marker_rects: List[Tuple[float, float, float, float]] = []
    for index in order:
        best: Optional[Tuple[float, float]] = None
        for pool in (preferred[index], acceptable[index]):
            for point in pool:
                rect = (
                    point[0] - MARKER_RADIUS,
                    point[1] - MARKER_RADIUS,
                    2 * MARKER_RADIUS,
                    2 * MARKER_RADIUS,
                )
                if not any(
                    rects_intersect(rect, other) for other in placed_marker_rects
                ):
                    best = point
                    break
            if best is not None:
                break
        if best is None:
            best = _fallback_point_on_line(lines[index], frames)
        chosen_centres[index] = best
        placed_marker_rects.append(
            (
                best[0] - MARKER_RADIUS,
                best[1] - MARKER_RADIUS,
                2 * MARKER_RADIUS,
                2 * MARKER_RADIUS,
            )
        )

    return [
        replace(
            line,
            label_x=chosen_centres[index][0],
            label_y=chosen_centres[index][1],
            label_dx=0.0,
            label_dy=0.0,
        )
        if index in chosen_centres
        else line
        for index, line in enumerate(lines)
    ]


def _renumber_markers(lines: List[SceneLine]) -> List[SceneLine]:
    """Number fallback markers after the author's flow steps.

    The key explains the numbered steps, then any label that had to become a
    marker because it could not fit. Step numbers are never reused.
    """
    next_number = max((line.marker for line in lines if line.step), default=0) + 1
    result: List[SceneLine] = []
    for line in lines:
        if line.marker and not line.step:
            result.append(replace(line, marker=next_number))
            next_number += 1
        else:
            result.append(line)
    return result


def _shift_box(box: SceneBox, dx: float, dy: float) -> SceneBox:
    icon = (
        replace(box.icon, x=box.icon.x + dx, y=box.icon.y + dy)
        if box.icon is not None
        else None
    )
    return replace(box, x=box.x + dx, y=box.y + dy, icon=icon)


def _shift_frame(frame: SceneFrame, dx: float, dy: float) -> SceneFrame:
    from docforge.diagrams.layout import shift_frame

    return shift_frame(frame, dx, dy)


def _shift_line(line: SceneLine, dx: float, dy: float) -> SceneLine:
    return replace(
        line,
        x1=line.x1 + dx,
        y1=line.y1 + dy,
        x2=line.x2 + dx,
        y2=line.y2 + dy,
        points=tuple((x + dx, y + dy) for x, y in line.points),
        label_x=None if line.label_x is None else line.label_x + dx,
        label_y=None if line.label_y is None else line.label_y + dy,
    )


def build_cloud_scene(
    diagram,
    caption: bool = True,
    *,
    region: Optional[Tuple[float, float]] = None,
) -> Scene:
    """Build the cloud-style scene for a deployment, container or context diagram."""
    if getattr(diagram, "type", "") not in CLOUD_STYLE_TYPES:
        raise DiagramError(
            f"style 'cloud' is not available for a {getattr(diagram, 'type', '')} "
            "diagram; use 'classic' or 'outline'"
        )
    # Place once so the routing rules see the same coordinates the cells use;
    # an already placed grid is returned unchanged. The stroke rule only applies
    # to a grid the author drew: an automatic flow's own placement is not a
    # column of stacked boxes (phase 15 review 1).
    from docforge.diagrams.autolayout import place_diagram

    grid_was_drawn = getattr(diagram, "layout", None) != "auto"
    diagram = place_diagram(diagram, region=region)
    compact = uses_new_layout(diagram)
    compact_frames = frames_compact(diagram)
    margin = scene_margin(diagram, caption)
    frame_pad = CLOUD_COMPACT_FRAME_PAD if compact_frames else CLOUD_FRAME_PAD
    cells, row_edges, column_edges = _cells(
        diagram,
        region=region,
        margin=margin,
        frame_pad=frame_pad,
        compact=compact,
        compact_frames=compact_frames,
        return_tracks=True,
        stroke_rows=grid_was_drawn,
    )
    groups = _groups(diagram)
    rects = _frame_rects(
        groups,
        cells,
        frame_pad=frame_pad,
        compact_header=compact_frames,
        compact_frames=compact_frames,
        diagram=diagram,
        margin=margin,
        track_edges=(row_edges, column_edges),
    )
    resolution = resolve_diagram_icons(diagram)
    frames = [
        _cloud_frame(
            group,
            rects[group.id],
            resolution,
            compact_header=compact_frames,
            compact_frames=compact_frames,
        )
        for group in sorted(groups, key=lambda item: (item.depth, item.order))
        if group.id in rects
    ]
    frames = align_root_frame_tops(frames, diagram)

    boxes: List[SceneBox] = []
    for element in diagram.elements:
        icon, fallback = _element_icon(element, resolution)
        rows, columns = element_span(element)
        boxes.append(
            _element_box(
                element,
                cells[element.id],
                icon,
                fallback,
                center_group=rows > 1 or columns > 1,
                draw_description=compact,
            )
        )

    lines = _relation_lines(diagram, boxes)
    lines = _clip_cloud_endpoints(lines, boxes)
    hidden = relation_labels_hidden(diagram)
    if len(lines) == len(diagram.relations):
        lines = [
            _cloud_line(line, relation, diagram, hidden)
            for line, relation in zip(lines, diagram.relations)
        ]
    if compact:
        # A straight relation into a frame clears its header label instead of
        # detouring around it (phase 14 R1).
        frames = clear_frame_headers(lines, frames, boxes)
    padded_icons = {box.id: _padded_icon_frame(box) for box in boxes}
    obstacles = {box.id: cloud_element_obstacles(box) for box in boxes}
    own_labels = {
        box.id: rect
        for box in boxes
        for rect in (_label_rect(box),)
        if rect is not None
    }
    force_orthogonal = (
        long_diagonal_pairs(lines, diagram) if compact else set()
    )
    group_rects = {
        box.id: _group_rect(box)
        for box, element in zip(boxes, diagram.elements)
        if element_span(element) != (1, 1)
    }
    lines = route_cloud_lines(
        lines,
        boxes,
        frames,
        padded_icons,
        obstacles,
        own_labels,
        icon_gap=CLOUD_ICON_GAP,
        strict_frames=compact,
        force_orthogonal=force_orthogonal,
    )
    lines = _clamp_spanned_starts(lines, boxes, group_rects)
    if compact:
        by_id = {box.id: box for box in boxes}

        def _cloud_line_ok(line):
            points = line_points(line)
            for element_id in (line.source, line.target):
                box = by_id[element_id]
                if line_hugs_box_border(
                    points,
                    (box.x, box.y, box.w, box.h),
                    BORDER_SHADOW_DISTANCE,
                ):
                    return False
            return True

        lines = separate_parallel_lines_strict(
            lines,
            boxes,
            frames,
            lambda element_id, point: _attached_to_element(by_id[element_id], point),
            obstacles={box.id: cloud_element_obstacles(box) for box in boxes},
            line_ok=_cloud_line_ok,
        )

        def _cloud_line_errors(line):
            return [
                defect
                for defect in line_defects(
                    line,
                    frames,
                    boxes,
                    obstacles=obstacles,
                    own_labels=own_labels,
                    check_hugs=True,
                )
                if defect.kind in ERROR_DEFECT_KINDS
            ]

        # The final routes must survive the checks the scene reports: a header
        # cleared by clear_frame_headers, a clamp or the separator may have left
        # one on a box border or over a label. A run that only hugs a border is
        # nudged aside first; re-routing it would cost a visibility search
        # (phase 15 review 1). Re-route only what is still wrong, keeping the
        # rest clear of every line (phase 14 review 1).
        lines = [
            _clear_hugging_runs(line, boxes, frames, obstacles, own_labels)
            for line in lines
        ]
        faulty = [
            (index, line)
            for index, line in enumerate(lines)
            if _cloud_line_errors(line)
        ]
        if faulty:
            failing = {index for index, _ in faulty}
            repaired = route_cloud_lines(
                [line for _, line in faulty],
                boxes,
                frames,
                padded_icons,
                obstacles,
                own_labels,
                icon_gap=CLOUD_ICON_GAP,
                strict_frames=True,
                force_orthogonal=force_orthogonal,
                reserved=[line for index, line in enumerate(lines) if index not in failing],
            )
            repaired_any = False
            for (index, _), replacement in zip(faulty, repaired):
                if replacement != lines[index]:
                    repaired_any = True
                lines[index] = replacement
            # A route that still hugs or crosses an element is retried with the
            # boxes and frames alone; a clean line beats a defective one even
            # when another relation shares its corridor (phase 14 review 3).
            still_faulty = [
                (index, line)
                for index, line in enumerate(lines)
                if _cloud_line_errors(line)
            ]
            if still_faulty:
                fallback = route_cloud_lines(
                    [line for _, line in still_faulty],
                    boxes,
                    frames,
                    padded_icons,
                    obstacles,
                    own_labels,
                    icon_gap=CLOUD_ICON_GAP,
                    strict_frames=True,
                    force_orthogonal=force_orthogonal,
                )
                for (index, _), replacement in zip(still_faulty, fallback):
                    if _cloud_line_errors(replacement):
                        continue
                    if replacement != lines[index]:
                        repaired_any = True
                    lines[index] = replacement
            if repaired_any:
                # A repaired route may now share a corridor with a line the
                # first separator left alone, so separate once more; a shift
                # that would cross an element is refused (phase 14 review 3).
                lines = separate_parallel_lines_strict(
                    lines,
                    boxes,
                    frames,
                    lambda element_id, point: _attached_to_element(
                        by_id[element_id], point
                    ),
                    obstacles={
                        box.id: cloud_element_obstacles(box) for box in boxes
                    },
                    line_ok=lambda line: not _cloud_line_errors(line),
                )
    obstacle_boxes = [_obstacle_box(box) for box in boxes]
    lines = place_line_labels(lines, frames, obstacle_boxes)
    lines = _renumber_markers(lines)
    lines = _place_step_markers(lines, frames, boxes)
    if compact:
        # A routed end that left its attachment border by a few points is
        # snapped back before the scene is measured (phase 15 review 1).
        lines = [_snap_line_ends(line, boxes) for line in lines]

    label_rects = [
        rect
        for frame in frames
        for rect in (frame_label_rect(frame),)
        if rect is not None
    ]
    line_points_x = (
        [point[0] for line in lines for point in line_points(line)]
        if compact
        else []
    )
    line_points_y = (
        [point[1] for line in lines for point in line_points(line)]
        if compact
        else []
    )
    min_left = min(
        [frame.x for frame in frames]
        + [box.x for box in boxes]
        + [rect[0] for rect in label_rects]
        + line_points_x
        + [margin]
    )
    min_top = min(
        [frame.y for frame in frames]
        + [box.y for box in boxes]
        + [rect[1] for rect in label_rects]
        + line_points_y
        + [margin]
    )
    dx = margin - min_left if min_left < margin else 0.0
    dy = margin - min_top if min_top < margin else 0.0
    if dx or dy:
        frames = [_shift_frame(frame, dx, dy) for frame in frames]
        boxes = [_shift_box(box, dx, dy) for box in boxes]
        lines = [_shift_line(line, dx, dy) for line in lines]

    _, _, right, bottom = scene_content_bounds(frames, boxes, [], lines)
    caption_text = diagram_caption(diagram) if caption else None
    height = bottom + margin + (CAPTION_HEIGHT if caption_text else 0.0)
    scene = Scene(
        width=right + margin,
        height=height,
        frames=frames,
        lines=lines,
        boxes=boxes,
        caption=caption_text,
    )
    scene.icons = [box.icon for box in boxes if box.icon is not None] + [
        frame.icon for frame in frames if frame.icon is not None
    ]
    scene.warnings = list(resolution.warnings)
    scene = with_pills(
        scene,
        diagram,
        boxes=[
            rect
            for box in boxes
            for rect in cloud_element_obstacles(box)
        ],
        # The cloud key holds the numbered steps and the line kinds, nothing else.
        key_text=bool(getattr(diagram, "lines", None))
        or any(line.marker for line in scene.lines),
    )
    # The cloud legend is only the numbered step key; the labels name the icons.
    from docforge.diagrams.economy import key_notes

    scene = with_line_key(scene, parentheses=True, notes=key_notes(diagram))
    return with_line_kind_legend(scene, diagram)


def cloud_text_problems(diagram) -> List:
    """Element labels that cannot fit the compact cloud cell."""
    from docforge.diagrams.validate import DiagramProblem

    problems = []
    for element in diagram.elements:
        width = cloud_element_size(element)[0] - 4.0
        label_lines = wrap_text(element.label, width, CLOUD_LABEL_SIZE)
        technology_lines = wrap_text(
            element.technology or "", width, CLOUD_TECHNOLOGY_SIZE
        )
        if len(label_lines) > MAX_CLOUD_LABEL_LINES:
            problems.append(
                DiagramProblem(
                    "diagram_text_overflow",
                    f"element '{element.id}' label needs {len(label_lines)} lines, "
                    f"but at most {MAX_CLOUD_LABEL_LINES} fit under the icon",
                    "error",
                    (element.id,),
                )
            )
        if len(technology_lines) > MAX_CLOUD_TECHNOLOGY_LINES:
            problems.append(
                DiagramProblem(
                    "diagram_text_overflow",
                    f"element '{element.id}' technology needs "
                    f"{len(technology_lines)} lines, but at most "
                    f"{MAX_CLOUD_TECHNOLOGY_LINES} fit under the icon",
                    "error",
                    (element.id,),
                )
            )
        description_lines = wrap_text(
            getattr(element, "description", None) or "", width, CLOUD_TECHNOLOGY_SIZE
        )
        if len(description_lines) > MAX_CLOUD_DESCRIPTION_LINES:
            problems.append(
                DiagramProblem(
                    "diagram_text_overflow",
                    f"element '{element.id}' description needs "
                    f"{len(description_lines)} lines, but at most "
                    f"{MAX_CLOUD_DESCRIPTION_LINES} fit under the icon",
                    "error",
                    (element.id,),
                )
            )
    return problems


def cloud_line_crossing_problems(scene: Scene) -> List:
    """Report any cloud relation segment that passes through a foreign element."""
    from docforge.diagrams.validate import DiagramProblem

    problems = []
    obstacles = {box.id: cloud_element_obstacles(box) for box in scene.boxes}
    for line in scene.lines:
        points = line_points(line)
        for box in scene.boxes:
            if box.id in (line.source, line.target):
                label = _label_rect(box)
                if label is not None and any(
                    (
                        (interval := segment_rect_interval(
                            start,
                            end,
                            (
                                label[0] + 0.5,
                                label[1] + 0.5,
                                label[2] - 1.0,
                                label[3] - 1.0,
                            ),
                        ))
                        is not None
                        and interval[1] - interval[0] > 1e-6
                    )
                    for start, end in zip(points, points[1:])
                ):
                    problems.append(
                        DiagramProblem(
                            "diagram_line_crosses_element",
                            f"relation '{line.source}' -> '{line.target}' passes through "
                            f"the label of its own element '{box.id}'; route it around "
                            "the label block (measured in the cloud style)",
                            "error",
                            (line.source, line.target, box.id),
                        )
                    )
                continue
            for rect in obstacles[box.id]:
                shrunk = (
                    rect[0] + 1.0,
                    rect[1] + 1.0,
                    rect[2] - 2.0,
                    rect[3] - 2.0,
                )
                if shrunk[2] <= 0 or shrunk[3] <= 0:
                    continue
                if any(
                    segment_rect_interval(start, end, shrunk) is not None
                    for start, end in zip(points, points[1:])
                ):
                    problems.append(
                        DiagramProblem(
                            "diagram_line_crosses_element",
                            f"relation '{line.source}' -> '{line.target}' passes through "
                            f"element '{box.id}'; move one of them so the line stays clear "
                            "(measured in the cloud style)",
                            "error",
                            (line.source, line.target, box.id),
                        )
                    )
                    break
    return problems


def cloud_marker_collision_problems(scene: Scene) -> List:
    """Warn when a step or fallback marker collides or has no visible segment."""
    from docforge.diagrams.validate import DiagramProblem

    problems = []
    element_rects = [
        obs for box in scene.boxes for obs in cloud_element_obstacles(box)
    ]
    for index, line in enumerate(scene.lines):
        if not line.marker:
            continue
        rect = marker_rect(line)
        if rect is None:
            continue
        centre = line_label_center(line)
        if not _point_on_visible_segment(centre, line, element_rects):
            problems.append(
                DiagramProblem(
                    "diagram_marker_collision",
                    f"relation '{line.source}' -> '{line.target}' marker {line.marker} "
                    "has no clear visible segment on its line",
                    "warning",
                    (line.source, line.target),
                )
            )
            continue

        collided = False
        for frame in scene.frames:
            if any(
                rects_intersect(rect, header) for header in _frame_header_rects(frame)
            ):
                problems.append(
                    DiagramProblem(
                        "diagram_marker_collision",
                        f"relation '{line.source}' -> '{line.target}' marker "
                        f"{line.marker} covers the header of frame '{frame.id}'",
                        "warning",
                        (line.source, line.target, frame.id),
                    )
                )
                collided = True
                break
            if _rect_crosses_frame_border(rect, frame):
                problems.append(
                    DiagramProblem(
                        "diagram_marker_collision",
                        f"relation '{line.source}' -> '{line.target}' marker "
                        f"{line.marker} crosses the border of frame '{frame.id}'",
                        "warning",
                        (line.source, line.target, frame.id),
                    )
                )
                collided = True
                break
        if collided:
            continue

        for box in scene.boxes:
            for obs in cloud_element_obstacles(box):
                shrunk = (obs[0] + 0.5, obs[1] + 0.5, obs[2] - 1.0, obs[3] - 1.0)
                if shrunk[2] > 0 and shrunk[3] > 0 and rects_intersect(rect, shrunk):
                    problems.append(
                        DiagramProblem(
                            "diagram_marker_collision",
                            f"relation '{line.source}' -> '{line.target}' marker "
                            f"{line.marker} covers element '{box.id}'",
                            "warning",
                            (line.source, line.target, box.id),
                        )
                    )
                    collided = True
                    break
            if collided:
                break
        if collided:
            continue

        for other in scene.lines:
            if other.marker:
                continue
            lbl = line_label_rect(other)
            if lbl is not None and rects_intersect(rect, lbl):
                problems.append(
                    DiagramProblem(
                        "diagram_marker_collision",
                        f"relation '{line.source}' -> '{line.target}' marker "
                        f"{line.marker} covers the label of relation "
                        f"'{other.source}' -> '{other.target}'",
                        "warning",
                        (line.source, line.target, other.source, other.target),
                    )
                )
                collided = True
                break
        if collided:
            continue

        for other in scene.lines[:index]:
            if not other.marker:
                continue
            other_rect = marker_rect(other)
            if other_rect is not None and rects_intersect(rect, other_rect):
                problems.append(
                    DiagramProblem(
                        "diagram_marker_collision",
                        f"relation '{line.source}' -> '{line.target}' marker "
                        f"{line.marker} overlaps marker {other.marker} of relation "
                        f"'{other.source}' -> '{other.target}'",
                        "warning",
                        (line.source, line.target, other.source, other.target),
                    )
                )
                break
    return problems


def _scene_problems(
    diagram,
    automatic: bool = False,
    *,
    region: Optional[Tuple[float, float]] = None,
) -> List:
    from docforge.diagrams.validate import (
        MANUAL_HINT,
        MANUAL_RULES,
        DiagramProblem,
        frame_label_box_problems,
        frame_overlap_problems,
        line_crossing_problems,
        line_kind_problems,
        pill_problems,
        scene_label_problems,
        scene_line_border_problems,
        scene_line_crossing_problems,
        scene_line_frame_gap_problems,
    )

    try:
        scene = build_cloud_scene(diagram, caption=False, region=region)
    except DiagramError as error:
        return [DiagramProblem("diagram_syntax", str(error))]
    obstacle_scene = replace(
        scene, boxes=[_obstacle_box(box) for box in scene.boxes]
    )
    label_issues = [
        problem
        for problem in scene_label_problems(
            obstacle_scene,
            header_width_rule=(
                "diagram_frame_header_truncated"
                if frames_compact(diagram)
                else None
            ),
        )
        if not (
            problem.rule == "diagram_label_overlap"
            and "(drawn as a marker)" in problem.message
        )
    ]
    problems = (
        frame_overlap_problems(
            scene,
            "cloud",
            minimum_pad=(
                CLOUD_COMPACT_FRAME_PAD
                if frames_compact(diagram)
                else CLOUD_FRAME_PAD
            ),
            sibling_gap=frames_compact(diagram),
        )
        + scene_line_crossing_problems(scene, "cloud")
        + scene_line_border_problems(scene, "cloud")
        + (
            scene_line_frame_gap_problems(scene, "cloud")
            if frames_compact(diagram)
            else []
        )
        + cloud_marker_collision_problems(scene)
        + label_issues
        + frame_label_box_problems(obstacle_scene)
        + pill_problems(scene)
        + cloud_text_problems(diagram)
        + line_kind_problems(diagram)
        + (line_crossing_problems(scene) if uses_new_layout(diagram) else [])
    )
    if automatic:
        problems = [
            DiagramProblem(
                problem.rule,
                f"{problem.message}; {MANUAL_HINT}",
                problem.severity,
                problem.ids,
            )
            if problem.rule in MANUAL_RULES
            else problem
            for problem in problems
        ]
    return problems


def check_cloud_diagram(
    diagram, *, region: Optional[Tuple[float, float]] = None
) -> List:
    """Validation for a C4 context or container diagram drawn in cloud style."""
    from docforge.diagrams.deployment import DeploymentDiagram
    from docforge.diagrams.validate import (
        DiagramProblem,
        bidirectional_problems,
        diagram_icon_problems,
        duplicate_id_problems,
        kind_problems,
        notation_warnings,
        reference_problems,
        self_relation_problems,
        shape_problems,
        step_problems,
    )

    if isinstance(diagram, DeploymentDiagram):
        return check_cloud_deployment(diagram, region=region)
    mode = layout_mode(diagram)
    if mode is None:
        return [
            DiagramProblem("diagram_layout_mixed", layout_mixed_message(diagram))
        ] + diagram_icon_problems(diagram)
    from docforge.diagrams.autolayout import place_diagram

    automatic = mode == "auto"
    if automatic:
        diagram = place_diagram(diagram, region=region)
    problems = (
        kind_problems(diagram)
        + shape_problems(diagram)
        + duplicate_id_problems(diagram)
        + reference_problems(diagram)
        + self_relation_problems(diagram)
        + bidirectional_problems(diagram)
        + diagram_icon_problems(diagram)
        + step_problems(diagram)
        + notation_warnings(diagram)
    )
    if any(problem.severity == "error" for problem in problems):
        return problems
    return problems + _scene_problems(diagram, automatic=automatic, region=region)


def check_cloud_deployment(
    diagram, *, region: Optional[Tuple[float, float]] = None
) -> List:
    """Validation for a deployment diagram drawn in cloud style."""
    from docforge.diagrams.deployment import icon_problems_for, structural_problems
    from docforge.diagrams.validate import DiagramProblem, notation_warnings, step_problems

    problems = [
        DiagramProblem(problem.rule, problem.message, problem.severity, problem.ids)
        for problem in structural_problems(diagram)
    ] + [
        DiagramProblem(problem.rule, problem.message, problem.severity, problem.ids)
        for problem in icon_problems_for(diagram)
    ] + step_problems(diagram) + notation_warnings(diagram)
    if any(problem.severity == "error" for problem in problems):
        return problems
    return problems + _scene_problems(diagram, region=region)
