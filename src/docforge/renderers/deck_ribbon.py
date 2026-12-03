"""The step ribbon: where each part of a method deck sits in the method."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional, Sequence, Set, Tuple

from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

from docforge.deck import DeckSyntaxError, SlideData, plain_text
from docforge.renderers.pptx_renderer import (
    FontResolver,
    add_runs,
    measured_lines,
    pptx_body_font,
    pptx_display_font,
    section_heading_region,
    strip_shape_effects,
    text_scale,
    token_rgb,
)

# The ribbon never shrinks below 8 pt: below that a label stops being readable.
RIBBON_MIN_PT = 8.0
RIBBON_SIZES_PT: Tuple[float, ...] = (10.0, 9.5, 9.0, 8.5, 8.0)
RIBBON_MAX_LABEL_LINES = 2
RIBBON_GAP = int(Inches(0.06))
RIBBON_COMPACT_GAP = int(Inches(0.04))
RIBBON_PADDING_X = int(Inches(0.07))
RIBBON_PADDING_Y = int(Inches(0.05))
RIBBON_COMPACT_PADDING_Y = int(Inches(0.015))
RIBBON_MIN_HEIGHT = int(Inches(0.36))
_EMU_PER_PT = 12700
_LINE_HEIGHT = 1.25


@dataclass(frozen=True)
class RibbonLayout:
    """Measured geometry of one ribbon band, shared by the renderer and the check."""

    font_pt: float  # size actually drawn, in points
    cell_width: int  # EMU per step
    lines: Tuple[int, ...]  # wrapped line count per label
    height: int  # EMU the band needs
    gap: int = RIBBON_GAP  # EMU between two pills

    @property
    def fits(self) -> bool:
        """Whether every label stays within the two-line limit."""
        return all(count <= RIBBON_MAX_LABEL_LINES for count in self.lines)


def step_labels(steps: Sequence[str]) -> Tuple[str, ...]:
    """The deck's step labels, in order, without inline Markdown."""
    return tuple(plain_text(str(label)).strip() for label in steps)


def ribbon_display_text(number: int, label: str) -> str:
    """What a reader sees inside one step: its number and its label."""
    return f"{number}  {label}".strip()


def ribbon_cell_width(width_emu: int, count: int, gap: int = RIBBON_GAP) -> int:
    """The width of one step, after the gaps between steps."""
    if count <= 0:
        return 0
    return max(1, (int(width_emu) - (count - 1) * gap) // count)


def _text_width_pt(width_emu: int) -> float:
    return max(12.0, (int(width_emu) - 2 * RIBBON_PADDING_X) / _EMU_PER_PT)


def ribbon_layout(
    steps: Sequence[str],
    width_emu: int,
    resolver: Optional[FontResolver] = None,
    *,
    font_scale: Optional[float] = None,
    compact: bool = False,
) -> RibbonLayout:
    """Measure the ribbon: largest size from 10 pt down to 8 pt that wraps in two lines.

    ``compact`` is the condensed-sheet band: it prefers one-line labels and
    keeps the pill close to twice the font size, so the band stays thin. The
    size is the size that is drawn; the renderer divides by the brand scale so
    ``_add_runs`` draws exactly this many points.
    """
    labels = step_labels(steps)
    count = len(labels)
    if count == 0:
        return RibbonLayout(font_pt=RIBBON_MIN_PT, cell_width=0, lines=(), height=0)
    gap = RIBBON_COMPACT_GAP if compact else RIBBON_GAP
    cell = ribbon_cell_width(width_emu, count, gap)
    width_pt = _text_width_pt(cell)
    size = RIBBON_SIZES_PT[-1]
    lines: Tuple[int, ...] = ()
    for candidate in RIBBON_SIZES_PT:
        lines = tuple(
            measured_lines(
                ribbon_display_text(index + 1, label),
                width_pt,
                candidate,
                resolver,
            )
            for index, label in enumerate(labels)
        )
        size = candidate
        if compact and max(lines) <= 1:
            break
        if not compact and max(lines) <= RIBBON_MAX_LABEL_LINES:
            break
    if compact and max(lines) > 1:
        # No size keeps every label on one line: fall back to the largest that
        # still wraps in two lines, otherwise the 8 pt minimum.
        for candidate in RIBBON_SIZES_PT:
            candidate_lines = tuple(
                measured_lines(
                    ribbon_display_text(index + 1, label),
                    width_pt,
                    candidate,
                    resolver,
                )
                for index, label in enumerate(labels)
            )
            if max(candidate_lines) <= RIBBON_MAX_LABEL_LINES:
                size, lines = candidate, candidate_lines
                break
    tallest = max(lines, default=1)
    if compact:
        padding = RIBBON_COMPACT_PADDING_Y
        height = max(
            int(2 * size * _EMU_PER_PT),
            int(tallest * size * 1.12 * _EMU_PER_PT) + 2 * padding,
        )
    else:
        height = int(tallest * size * _LINE_HEIGHT * _EMU_PER_PT) + 2 * RIBBON_PADDING_Y
        height = max(height, RIBBON_MIN_HEIGHT)
    return RibbonLayout(
        font_pt=size,
        cell_width=cell,
        lines=lines,
        height=height,
        gap=gap,
    )


def ribbon_height(
    steps: Sequence[str],
    width_emu: int,
    resolver: Optional[FontResolver] = None,
    *,
    font_scale: Optional[float] = None,
    compact: bool = False,
) -> int:
    """The EMU height a ribbon of these steps needs at this width; 0 without steps."""
    return ribbon_layout(
        steps, width_emu, resolver, font_scale=font_scale, compact=compact
    ).height


def active_steps(steps: Sequence[str], slide: SlideData) -> Set[int]:
    """The 1-based steps a section slide covers, checked against the ribbon length."""
    total = len(steps)
    for number in sorted(slide.steps_active):
        if number < 1 or number > total:
            raise DeckSyntaxError(
                f"'Steps:' names step {number} but the deck defines {total} step(s)",
                line=slide.steps_line or slide.start_line,
                slide_index=slide.index,
                rule="deck_steps",
            )
    return set(slide.steps_active)


def ribbon_overflow(
    steps: Sequence[str],
    width_emu: int,
    resolver: Optional[FontResolver] = None,
    *,
    font_scale: Optional[float] = None,
) -> Optional[str]:
    """Why the ribbon cannot show every label in two lines at the minimum size, or None."""
    layout = ribbon_layout(steps, width_emu, resolver, font_scale=font_scale)
    if layout.fits or not layout.lines:
        return None
    labels = step_labels(steps)
    widest = max(range(len(layout.lines)), key=lambda index: layout.lines[index])
    return (
        f"step '{labels[widest]}' needs {layout.lines[widest]} lines at "
        f"{RIBBON_MIN_PT:g} pt (maximum {RIBBON_MAX_LABEL_LINES}); shorten the label "
        "or use fewer steps"
    )


def draw_step_ribbon(
    pptx_slide: Any,
    region: Tuple[int, int, int, int],
    steps: Sequence[str],
    active: Set[int],
    resolver: Optional[FontResolver] = None,
    *,
    font_scale: Optional[float] = None,
    compact: bool = False,
) -> int:
    """Draw the ribbon at the top of ``region``; return the EMU height it used."""
    labels = step_labels(steps)
    if not labels:
        return 0
    left, top, width, _ = region
    layout = ribbon_layout(
        labels, width, resolver, font_scale=font_scale, compact=compact
    )
    scale = text_scale()
    for index, label in enumerate(labels):
        covered = (index + 1) in active
        shape = pptx_slide.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE,
            Emu(left + index * (layout.cell_width + layout.gap)),
            Emu(top),
            Emu(layout.cell_width),
            Emu(layout.height),
        )
        shape.name = f"Step ribbon {index + 1}"
        shape.adjustments[0] = 0.16
        shape.fill.solid()
        shape.line.fill.background()
        if covered:
            shape.fill.fore_color.rgb = token_rgb("accent")
            ink = token_rgb("on_solid")
        else:
            # Light and outlined, so the part being described is the only heavy band.
            shape.fill.fore_color.rgb = token_rgb("surface")
            shape.line.color.rgb = token_rgb("border")
            shape.line.width = Pt(0.75)
            ink = token_rgb("muted")
        strip_shape_effects(shape)

        frame = shape.text_frame
        frame.word_wrap = True
        frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        frame.margin_left = frame.margin_right = Emu(RIBBON_PADDING_X)
        padding_y = RIBBON_COMPACT_PADDING_Y if compact else RIBBON_PADDING_Y
        frame.margin_top = frame.margin_bottom = Emu(padding_y // 2)
        paragraph = frame.paragraphs[0]
        paragraph.alignment = PP_ALIGN.CENTER
        size = Pt(layout.font_pt / scale)
        add_runs(
            paragraph,
            str(index + 1),
            size,
            ink,
            bold_default=True,
            font_family=pptx_display_font(),
        )
        add_runs(
            paragraph,
            f"  {label}",
            size,
            ink,
            font_family=pptx_body_font(),
        )
    return layout.height


def section_ribbon_width(prs: Any, title_text: str) -> int:
    """The ribbon width on a full-deck section slide, from the same heading geometry."""
    _, width = section_heading_region(prs, title_text)
    return width
