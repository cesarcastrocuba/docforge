"""Geometry planner for condensed deck sheets (phase 12 R2/R3).

The planner is deliberately free of python-pptx: it receives a ``measure``
callback that both the renderer and the validator provide, so the size chosen
for a sheet is the exact size the overflow check sees.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, List, Optional, Sequence, Tuple

from docforge.deck import CondensedSheet, SlideData, condensed_panel_heading

MIN_BODY_PT = 8.0
MAX_BODY_PT = 12.0
SIZE_STEP = 0.5
_EMU_PER_PT = 12700
PANEL_GAP_EMU = int(0.05 * 914400)
PANEL_PAD_EMU = int(0.08 * 914400)
# A panel may run this far into its own inner padding (about 1.4 pt) before it
# counts as overflowing: measurements round per line, and a sheet that misses by
# a point should not fall to a smaller size or report an error.
FIT_TOLERANCE_EMU = int(0.02 * 914400)


@dataclass(frozen=True)
class PanelMeasure:
    """What the renderer needs to draw one panel at a given width and size."""

    required: int  # full panel height, padding and heading included
    heading_height: int  # zero when the panel has no heading
    content_height: int  # body height under the heading, padding removed
    fits: bool = True  # False when this size cannot show the content without splitting


Measure = Callable[[SlideData, int, float], PanelMeasure]


@dataclass(frozen=True)
class PanelBox:
    """One placed panel inside a sheet."""

    slide: SlideData
    heading: Optional[str]
    left: int
    top: int
    width: int
    height: int
    body_pt: float
    required: int
    overflow: bool
    content_region: Tuple[int, int, int, int]


@dataclass(frozen=True)
class SheetLayout:
    """Placement of every panel of one sheet and the chosen body size."""

    body_pt: float
    panels: Tuple[PanelBox, ...]
    rows: int
    overflow: bool
    required_height: int = 0
    available_height: int = 0
    word_split: bool = False


def _row_columns(members: Sequence[SlideData]) -> List[List[List[SlideData]]]:
    """Stack panels in source order: rows of columns, each column a stack.

    ``beside`` starts a new column in the current row; ``below`` adds the panel
    under the previous one, in the same column.
    """
    rows: List[List[List[SlideData]]] = []
    for member in members:
        if member.condensed_below and rows:
            rows[-1][-1].append(member)
        elif member.condensed_beside and rows:
            rows[-1].append([member])
        else:
            rows.append([[member]])
    return rows


def _widths(row: Sequence[Sequence[SlideData]], total_width: int, gap: int) -> List[int]:
    """Width of each column from the first panel's ``width=NN%``, or equally."""
    count = len(row)
    available = total_width - gap * (count - 1)
    if count == 0 or available <= 0:
        return []
    explicit = [column[0].condensed_beside_width for column in row]
    fixed = [value for value in explicit if value]
    remaining = max(0.0, 1.0 - sum(fixed))
    implicit = sum(1 for value in explicit if not value)
    shares: List[float] = []
    for value in explicit:
        if value:
            shares.append(float(value))
        else:
            shares.append(remaining / implicit if implicit else 0.0)
    total = sum(shares)
    if total <= 0:
        shares = [1.0 / count] * count
    elif total > 1.0:
        shares = [share / total for share in shares]
    widths = [int(available * share) for share in shares]
    widths[-1] = available - sum(widths[:-1])
    return widths


def _candidate_sizes() -> List[float]:
    steps = int(round((MAX_BODY_PT - MIN_BODY_PT) / SIZE_STEP))
    return [round(MAX_BODY_PT - step * SIZE_STEP, 2) for step in range(steps + 1)]


def _place(
    sheet: CondensedSheet,
    body_region: Tuple[int, int, int, int],
    measure: Measure,
    body_pt: float,
    gap: int,
) -> SheetLayout:
    rx, ry, rw, rh = body_region
    rows = _row_columns(sheet.members)
    if not rows:
        return SheetLayout(
            body_pt=body_pt, panels=(), rows=0, overflow=False,
            required_height=0, available_height=rh,
        )

    measured: List[List[Tuple[List[Tuple[SlideData, PanelMeasure, int]], int]]] = []
    row_required: List[int] = []
    all_fit = True
    for row in rows:
        widths = _widths(row, rw, gap)
        columns: List[Tuple[List[Tuple[SlideData, PanelMeasure, int]], int]] = []
        required = 0
        for column, width in zip(row, widths, strict=False):
            entries: List[Tuple[SlideData, PanelMeasure, int]] = []
            column_required = 0
            for member in column:
                result = measure(member, width, body_pt)
                entries.append((member, result, width))
                column_required += result.required
                all_fit = all_fit and result.fits
            column_required += gap * (len(column) - 1)
            columns.append((entries, column_required))
            required = max(required, column_required)
        measured.append(columns)
        row_required.append(required)

    available = rh - gap * (len(rows) - 1)
    total_required = sum(row_required)
    heights: List[int] = []
    for required in row_required:
        heights.append(int(available * required / total_required) if total_required else 0)
    if heights:
        heights[-1] = available - sum(heights[:-1])

    panels: List[PanelBox] = []
    cursor_y = ry
    for columns, row_height in zip(measured, heights, strict=False):
        cursor_x = rx
        for entries, column_required in columns:
            width = entries[0][2] if entries else 0
            stack_available = max(0, row_height - gap * (len(entries) - 1))
            panel_heights: List[int] = []
            for _member, result, _width in entries:
                panel_heights.append(
                    int(stack_available * result.required / column_required)
                    if column_required
                    else stack_available // max(1, len(entries))
                )
            if panel_heights:
                panel_heights[-1] = stack_available - sum(panel_heights[:-1])
            panel_top = cursor_y
            for (member, result, _width), panel_height in zip(entries, panel_heights, strict=False):
                heading = condensed_panel_heading(member)
                content_top = panel_top + PANEL_PAD_EMU + result.heading_height
                content_height = max(
                    int(0.2 * 914400),
                    panel_height - 2 * PANEL_PAD_EMU - result.heading_height,
                )
                panels.append(
                    PanelBox(
                        slide=member,
                        heading=heading,
                        left=cursor_x,
                        top=panel_top,
                        width=width,
                        height=panel_height,
                        body_pt=body_pt,
                        required=result.required,
                        overflow=result.required > panel_height + FIT_TOLERANCE_EMU,
                        content_region=(
                            cursor_x + PANEL_PAD_EMU,
                            content_top,
                            max(int(0.5 * 914400), width - 2 * PANEL_PAD_EMU),
                            content_height,
                        ),
                    )
                )
                panel_top += panel_height + gap
            cursor_x += width + gap
        cursor_y += row_height + gap

    return SheetLayout(
        body_pt=body_pt,
        panels=tuple(panels),
        rows=len(rows),
        overflow=any(panel.overflow for panel in panels) or not all_fit,
        required_height=total_required + gap * (len(rows) - 1),
        available_height=rh,
        word_split=not all_fit,
    )


def plan_sheet(
    sheet: CondensedSheet,
    body_region: Tuple[int, int, int, int],
    measure: Measure,
    *,
    max_body_pt: float = MAX_BODY_PT,
    min_body_pt: float = MIN_BODY_PT,
    gap: int = PANEL_GAP_EMU,
) -> SheetLayout:
    """Pick the largest body size from ``max_body_pt`` down to 8 pt that fits."""
    sizes = [size for size in _candidate_sizes() if min_body_pt <= size <= max_body_pt]
    if min_body_pt not in sizes:
        sizes.append(min_body_pt)
    for body_pt in sizes:
        layout = _place(sheet, body_region, measure, body_pt, gap)
        if not layout.overflow:
            return layout
    return _place(sheet, body_region, measure, min_body_pt, gap)


def panel_fix_hint(panel: PanelBox) -> str:
    """The remedies the ``deck_condensed_overflow`` error suggests."""
    return (
        "Use '<!-- condensed: omit -->' to leave the slide out, "
        "'<!-- condensed: keep -->' to give it its own slide, fewer bullets, "
        "or a different 'beside' arrangement."
    )


def emu_to_pt(value: int) -> float:
    """Convert EMU to points, for error messages."""
    return value / _EMU_PER_PT
