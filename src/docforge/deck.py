"""Presentation parsing, data structures, and deck scaffolding for DocForge."""

from __future__ import annotations

from copy import deepcopy
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from docforge.diagrams import find_diagram_blocks
from docforge.ingest.extractors import compute_file_sha256, extract_to_markdown
from docforge.scaffold import ScaffoldError, validate_slug
from docforge.validate.evidence import normalize_number

ALLOWED_LAYOUTS = {
    "title",
    "section",
    "content",
    "two-column",
    "image",
    "closing",
    "timeline",
    "cards",
    "comparison",
    "appendix",
}

_LAYOUT_RE = re.compile(r"<!--\s*layout:\s*([^\s>][^>]*?)\s*-->", re.IGNORECASE)
_EMPTY_LAYOUT_RE = re.compile(r"<!--\s*layout:\s*-->", re.IGNORECASE)
_CHART_RE = re.compile(r"<!--\s*chart:\s*([a-zA-Z0-9_-]+)\s*-->", re.IGNORECASE)
_COLUMN_RE = re.compile(r"<!--\s*column\s*-->", re.IGNORECASE)
_PRIVATE_RE = re.compile(r"<!--\s*private\s*-->", re.IGNORECASE)
_CONDENSED_RE = re.compile(r"<!--\s*condensed:\s*([^>]*?)-->", re.IGNORECASE)
_CARDS_DIRECTIVE_RE = re.compile(r"<!--\s*cards:\s*([^>]*?)-->", re.IGNORECASE)
_APPENDIX_INDEX_RE = re.compile(r"<!--\s*appendix-index\s*-->", re.IGNORECASE)
_COMMENT_RE = re.compile(r"<!--.*?-->")
_NOTE_RE = re.compile(r"^Notes?:\s*(.*)$", re.IGNORECASE | re.MULTILINE)
_SOURCE_RE = re.compile(r"^\s*(?:Source|Fuente):\s*(.+?)\s*$", re.IGNORECASE)
_KICKER_RE = re.compile(r"^\s*Kicker:\s*(.*?)\s*$", re.IGNORECASE)
_STEPS_RE = re.compile(r"^\s*(?:Steps|Pasos):\s*(.*?)\s*$", re.IGNORECASE)
_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(\s*(\S*?)(?:\s+\"[^\"]*\")?\s*\)")
_BULLET_RE = re.compile(r"^(\s*)[-*+]\s+(.*)$")
_NUMBERED_RE = re.compile(r"^(\s*)\d+[.)]\s+(.*)$")
_TABLE_DIVIDER_RE = re.compile(r"^:?-+:?$")
# Public names for other modules (the underscore names stay private to this module).
NOTE_RE = _NOTE_RE
SOURCE_RE = _SOURCE_RE
KICKER_RE = _KICKER_RE
STEPS_RE = _STEPS_RE
COLUMN_RE = _COLUMN_RE
CHART_RE = _CHART_RE
COMMENT_RE = _COMMENT_RE
IMAGE_RE = _IMAGE_RE
CONDENSED_RE = _CONDENSED_RE
CARDS_DIRECTIVE_RE = _CARDS_DIRECTIVE_RE
STEPS_RE = _STEPS_RE
_URL_SCHEME_RE = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//)", re.IGNORECASE)
_FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
_BRACE_ATTR_RE = re.compile(r"\{([^}]*)\}")
_UNCLOSED_BRACE_RE = re.compile(r"\{[^}]*$")
_SPAN_NUMERIC_RE = re.compile(
    r"^(?P<u1>[WMQTSD])\s*(?P<start>\d+)(?:\s*[-–—]\s*(?P<u2>[WMQTSD])?\s*(?P<end>\d+))?$",
    re.IGNORECASE,
)
_SPAN_BROKEN_NUMERIC_RE = re.compile(
    r"^[WMQTSD]\s*\d*\s*[-–—]\s*[WMQTSD]?\s*\d*$",
    re.IGNORECASE,
)
# An open-ended span: the axis gains one trailing column and the bar runs to it.
# ``W13+`` starts at week 13; ``after W12`` (``después de S12``) starts at the unit
# after the one it names, so both mean the same week.
_SPAN_OPEN_RE = re.compile(
    r"^(?P<u>[WMQTSD])\s*(?P<start>\d+)\s*\+$",
    re.IGNORECASE,
)
_SPAN_AFTER_RE = re.compile(
    r"^(?:after|despu[eé]s\s+de)\s+(?P<u>[WMQTSD])\s*(?P<end>\d+)$",
    re.IGNORECASE,
)
_STEP_RANGE_RE = re.compile(r"^(\d+)\s*(?:[-–—]\s*(\d+))?$")
_SPAN_UNIT_CANON = {
    "W": "W",
    "S": "W",
    "M": "M",
    "Q": "Q",
    "T": "Q",
    "D": "D",
}
_MAX_LEVEL = 2

# **bold**, *italic*, `code` and [text](url), the inline Markdown a slide can show.
INLINE_RE = re.compile(
    r"\*\*(?P<bold>.+?)\*\*|\*(?P<italic>[^*\s](?:[^*]*[^*\s])?)\*|`(?P<code>[^`]+)`"
    r"|\[(?P<link>[^\]]+)\]\((?P<url>[^)\s]+)\)"
)


class DeckSyntaxError(ValueError):
    """Malformed slide syntax with a 1-based line number and slide index."""

    def __init__(
        self,
        message: str,
        *,
        line: int,
        slide_index: int = 1,
        rule: str = "deck_syntax",
    ):
        self.line = line
        self.slide_index = slide_index
        self.rule = rule
        prefix = f"Slide {slide_index} (line {line}): "
        full = message if message.startswith("Slide ") else prefix + message
        super().__init__(full)


def plain_text(text: str) -> str:
    """Drop inline Markdown markers, leaving what a reader sees on the slide."""
    return INLINE_RE.sub(
        lambda m: m.group("bold") or m.group("italic") or m.group("code") or m.group("link"),
        text,
    )


def parse_chart_number(text: str) -> Optional[float]:
    """Parse an English or European formatted number into a float, or None if invalid."""
    clean = text.strip()
    clean = re.sub(r"[\$€£¥%]", "", clean).strip()
    if not clean:
        return None
    try:
        norm = normalize_number(clean)
        return float(norm)
    except (ValueError, TypeError):
        return None


def calculate_column_widths(rows: List[List[str]], cols: int, total_width: float) -> List[float]:
    """Allocate column widths proportionally to content length, bounded by min and max."""
    if cols <= 0:
        return []
    if cols == 1:
        return [total_width]

    lengths: List[int] = []
    for c in range(cols):
        max_l = max((len(plain_text(row[c])) for row in rows if c < len(row)), default=0)
        lengths.append(max(max_l, 3))

    min_fraction = min(0.12, 0.8 / cols)
    min_w = total_width * min_fraction
    max_fraction = max(0.40, 1.0 - min_fraction * (cols - 1))
    max_w = total_width * max_fraction

    total_len = sum(lengths)
    raw_widths = [total_width * (l / total_len) for l in lengths]
    clamped = [max(min_w, min(max_w, w)) for w in raw_widths]

    current_sum = sum(clamped)
    if current_sum > 0:
        scale = total_width / current_sum
        return [w * scale for w in clamped]
    return [total_width / cols] * cols


@dataclass
class BodyItem:
    """One line of slide text."""

    text: str
    kind: str = "paragraph"  # "paragraph", "bullet" or "numbered"
    level: int = 0


@dataclass
class TimelineSubPhase:
    """One sub-phase inside a phase's bar: a labelled segment of the parent."""

    name: str
    span: str
    gate: Optional[str] = None
    details: List[str] = field(default_factory=list)
    line: int = 1
    unit: Optional[str] = None
    start: Optional[int] = None
    end: Optional[int] = None


@dataclass
class TimelinePhase:
    """One phase in a timeline slide."""

    name: str
    span: str
    gate: Optional[str] = None
    details: List[str] = field(default_factory=list)
    line: int = 1
    unit: Optional[str] = None
    display_unit: Optional[str] = None
    start: Optional[int] = None
    end: Optional[int] = None
    # An open-ended span (``W13+``, ``after W12``) has no end: the axis gains a
    # trailing column and the bar runs to the axis end.
    open_ended: bool = False
    # Nested bullets: the parent bar draws one labelled segment per sub-phase.
    subphases: List[TimelineSubPhase] = field(default_factory=list)


@dataclass(frozen=True)
class TimelineAxis:
    """Shared numeric axis for overlapping timeline bars."""

    unit: str
    display_unit: str
    start: int
    end: int
    # One trailing column past ``end``, labelled with the open-ended phase's span.
    open_ended: bool = False
    # The trailing column is wider than one unit so its span label fits at 8 pt.
    open_width: float = 1.8

    @property
    def total_units(self) -> float:
        """The axis length in unit columns, the trailing column included."""
        count = max(1, self.end - self.start + 1)
        return count + (self.open_width if self.open_ended else 0.0)


@dataclass(frozen=True)
class TimelineSegment:
    """One labelled stretch of a phase bar, in axis units.

    ``end`` is None for an open-ended stretch, which runs to the axis end.
    ``left``/``right`` are the visible edges in axis units: neighbouring
    sub-phases that share a boundary week split it at its midpoint, so no
    segment paints over its neighbour.
    """

    start: int
    end: Optional[int]
    label: str
    open_ended: bool = False
    left: Optional[float] = None
    right: Optional[float] = None


def timeline_bar_segments(phase: TimelinePhase) -> List[TimelineSegment]:
    """The segments a phase bar draws: its sub-phases, or the phase itself.

    A sub-phase that starts in the week its predecessor ends shares that week:
    the boundary is cut at the middle of the shared week, so the two segments sit
    side by side and each label is centred in its own visible stretch.
    """
    if not phase.subphases:
        return [
            TimelineSegment(
                phase.start or 1,
                None if phase.open_ended else (phase.end or phase.start or 1),
                phase.span,
                phase.open_ended,
            )
        ]
    segments: List[TimelineSegment] = []
    previous: Optional[TimelineSubPhase] = None
    for sub in phase.subphases:
        start = sub.start or phase.start or 1
        end = sub.end or start
        left = float(start)
        right = float(end + 1)
        if previous is not None and start <= (previous.end or start):
            cut = (start + (previous.end or start) + 1) / 2
            last = segments[-1]
            segments[-1] = TimelineSegment(
                last.start,
                last.end,
                last.label,
                last.open_ended,
                last.left,
                max(float(last.left if last.left is not None else last.start), cut),
            )
            left = cut
        segments.append(
            TimelineSegment(start, end, sub.name, False, left, right)
        )
        previous = sub
    return segments


def timeline_card_lines(phase: TimelinePhase) -> List[str]:
    """The lines of one phase card: its details, or one bold line per sub-phase."""
    if not phase.subphases:
        return list(phase.details)
    lines: List[str] = []
    for sub in phase.subphases:
        text = f"**{sub.name}**"
        details = ", ".join(sub.details)
        if sub.gate and details:
            text += f" ({sub.gate}): {details}"
        elif sub.gate:
            text += f" ({sub.gate})"
        elif details:
            text += f": {details}"
        lines.append(text)
    return lines


def _check_timeline_spans(slide: SlideData, *, slide_index: int, record_error) -> None:
    """Only the last phase may be open-ended, and it needs a numeric axis.

    An open-ended phase draws a trailing column past the shared axis, which only
    exists when every phase has a numeric span in one unit.
    """
    phases = slide.timeline_phases
    units = {phase.unit for phase in phases}
    numeric_axis = all(phase.unit is not None for phase in phases) and len(units) == 1
    for position, phase in enumerate(phases):
        if not phase.open_ended:
            continue
        if position != len(phases) - 1:
            record_error(
                DeckSyntaxError(
                    f"only the last phase may be open-ended, but '{phase.name}' "
                    f"({phase.span}) is followed by '{phases[position + 1].name}'",
                    line=phase.line,
                    slide_index=slide_index,
                )
            )
        elif not numeric_axis:
            record_error(
                DeckSyntaxError(
                    f"the open-ended phase '{phase.name}' ({phase.span}) needs every "
                    "phase to have a numeric span in one unit, such as 'W1–2', so it "
                    "can draw its trailing column",
                    line=phase.line,
                    slide_index=slide_index,
                )
            )


@dataclass
class DeckCard:
    """One card in a cards grid slide."""

    title: str
    bullets: List[str] = field(default_factory=list)
    highlight: bool = False
    badge: Optional[str] = None  # None: localized default; "": no badge; text: custom label
    line: int = 1


@dataclass
class SlideData:
    """Parsed representation of one slide in a presentation draft."""

    index: int  # 1-based index
    layout: str = "content"
    title: str = ""
    subtitle: str = ""
    raw_markdown: str = ""
    body: List[BodyItem] = field(default_factory=list)
    columns: List[List[BodyItem]] = field(default_factory=list)  # set by <!-- column --> markers
    table_rows: List[List[str]] = field(default_factory=list)
    table_alignments: List[str] = field(default_factory=list)
    table_count: int = 0
    chart_type: Optional[str] = None
    images: List[Tuple[str, str]] = field(default_factory=list)  # (alt, path)
    notes: str = ""
    source_citation: Optional[str] = None
    has_diagram: bool = False
    diagram_source: Optional[str] = None  # YAML of the first diagram block, if any
    diagram_line: Optional[int] = None  # 1-based line of its opening fence, within the slide
    diagram_count: int = 0
    start_line: int = 1
    kicker: Optional[str] = None
    kicker_line: Optional[int] = None
    steps_active: Set[int] = field(default_factory=set)  # 1-based steps the part covers
    steps_line: Optional[int] = None
    private: bool = False
    has_appendix_index: bool = False
    appendix_label: Optional[str] = None
    appendix_entries: List[Tuple[str, str]] = field(default_factory=list)
    timeline_phases: List[TimelinePhase] = field(default_factory=list)
    timeline_axis: Optional[TimelineAxis] = None
    cards: List[DeckCard] = field(default_factory=list)
    cards_columns: Optional[int] = None  # <!-- cards: columns=N -->; None keeps the grid
    cards_footer: Optional[str] = None  # a paragraph after the last card, drawn under the grid
    cards_footer_line: Optional[int] = None
    highlighted_rows: List[int] = field(default_factory=list)
    # Phase 12 condensed variants (see docs/specs/decks-phase12.md).
    condensed_omit: bool = False
    condensed_only: bool = False
    condensed_keep: bool = False
    condensed_below: bool = False  # stack under the previous panel, same column
    condensed_beside: bool = False
    condensed_beside_width: Optional[float] = None  # 0..1 share of the row
    condensed_no_heading: bool = False
    condensed_order: Optional[int] = None  # position on the sheet; default = source order
    syntax_errors: List[DeckSyntaxError] = field(default_factory=list)

    @property
    def bullets(self) -> List[str]:
        return [item.text for item in self.body if item.kind != "paragraph"]

    @property
    def paragraphs(self) -> List[str]:
        return [item.text for item in self.body if item.kind == "paragraph"]

    def two_columns(self) -> Tuple[List[BodyItem], List[BodyItem]]:
        """The left and right column: as marked, or the text split in half."""
        if self.columns:
            return self.columns[0], self.columns[1] if len(self.columns) > 1 else []
        middle = (len(self.body) + 1) // 2
        return self.body[:middle], self.body[middle:]

    def visible_texts(self) -> List[str]:
        """Every text a reader sees on the slide, in plain form, except the source."""
        texts: List[str] = []
        if self.kicker:
            texts.append(self.kicker)
        texts.extend([self.title, self.subtitle])
        texts.extend(item.text for item in self.body)
        texts.extend(cell for row in self.table_rows for cell in row)
        texts.extend(alt for alt, _ in self.images)
        for phase in self.timeline_phases:
            texts.extend([phase.name, phase.span])
            if phase.gate:
                texts.append(phase.gate)
            texts.extend(phase.details)
            for sub in phase.subphases:
                texts.extend([sub.name, sub.span])
                if sub.gate:
                    texts.append(sub.gate)
                texts.extend(sub.details)
        for card in self.cards:
            texts.append(card.title)
            texts.extend(card.bullets)
        if self.cards_footer:
            texts.append(self.cards_footer)
        return [plain_text(text) for text in texts if text]


def deck_variants(frontmatter: Any) -> List[str]:
    """Return configured deck variants for a frontmatter object (default: ['full'])."""
    raw = getattr(frontmatter, "variants", None)
    if not raw:
        return ["full"]
    return [str(item) for item in raw]


ALL_DECK_VARIANTS = ("full", "share", "condensed", "condensed-share")
CONDENSED_VARIANTS = ("condensed", "condensed-share")


def variant_artifact_path(output_path: Path, variant: str) -> Path:
    """Companion artifact path for a deck variant (``full`` is the output itself)."""
    suffix = {
        "full": "",
        "share": ".share",
        "condensed": ".condensed",
        "condensed-share": ".condensed.share",
    }.get(variant)
    if suffix is None:
        raise ValueError(
            f"Unknown deck variant '{variant}'; expected one of "
            "'full', 'share', 'condensed' or 'condensed-share'"
        )
    return output_path.with_name(f"{output_path.stem}{suffix}{output_path.suffix}")


def share_artifact_path(output_path: Path) -> Path:
    """Compute the .share.<ext> companion path for a built deck artifact."""
    return variant_artifact_path(output_path, "share")


def parse_timeline_span(
    span: str, *, line: int, slide_index: int
) -> Optional[Tuple[str, str, int, Optional[int]]]:
    """Parse a span into (canonical_unit, display_unit, start, end).

    ``end`` is None for an open-ended span, which has no end on the axis. A span
    with no numbers at all returns None, and the timeline draws chevrons.
    """
    cleaned = span.strip()
    match = _SPAN_NUMERIC_RE.match(cleaned)
    if match is None:
        open_match = _SPAN_OPEN_RE.match(cleaned)
        if open_match is not None:
            unit = open_match.group("u").upper()
            start = int(open_match.group("start"))
            if start < 1:
                raise DeckSyntaxError(
                    f"timeline span '{cleaned}' must start at 1 or higher",
                    line=line,
                    slide_index=slide_index,
                )
            return _SPAN_UNIT_CANON[unit], unit, start, None
        after_match = _SPAN_AFTER_RE.match(cleaned)
        if after_match is not None:
            unit = after_match.group("u").upper()
            start = int(after_match.group("end")) + 1
            return _SPAN_UNIT_CANON[unit], unit, start, None
    if match:
        u1 = match.group("u1").upper()
        u2 = (match.group("u2") or u1).upper()
        canon1 = _SPAN_UNIT_CANON[u1]
        canon2 = _SPAN_UNIT_CANON[u2]
        if canon1 != canon2:
            raise DeckSyntaxError(
                f"timeline span '{cleaned}' mixes different units ('{u1}' and '{u2}')",
                line=line,
                slide_index=slide_index,
            )
        start = int(match.group("start"))
        end = int(match.group("end")) if match.group("end") is not None else start
        if start < 1:
            raise DeckSyntaxError(
                f"timeline span '{cleaned}' must start at 1 or higher",
                line=line,
                slide_index=slide_index,
            )
        if end < start:
            raise DeckSyntaxError(
                f"timeline span '{cleaned}' ends at {end} before it starts at {start}",
                line=line,
                slide_index=slide_index,
            )
        return canon1, u1, start, end

    if _SPAN_BROKEN_NUMERIC_RE.match(cleaned):
        raise DeckSyntaxError(
            f"malformed timeline span '{cleaned}'; expected a range such as 'W1–2' or 'Q1–Q2'",
            line=line,
            slide_index=slide_index,
        )
    return None


def parse_steps_active(value: str, *, line: int, slide_index: int) -> Set[int]:
    """Parse a 'Steps: 1-3, 5' value into the 1-based step numbers it covers."""
    tokens = [token.strip() for token in str(value).split(",")]
    if not str(value).strip() or any(not token for token in tokens):
        raise DeckSyntaxError(
            "empty 'Steps:' value; write 'Steps: 1-3' or 'Steps: 4, 5'",
            line=line,
            slide_index=slide_index,
            rule="deck_steps",
        )
    numbers: Set[int] = set()
    for token in tokens:
        match = _STEP_RANGE_RE.match(token)
        if match is None:
            raise DeckSyntaxError(
                f"cannot read '{token}' in 'Steps: {value}'; "
                "use single numbers or ranges, such as 'Steps: 1-3' or 'Steps: 4, 5'",
                line=line,
                slide_index=slide_index,
                rule="deck_steps",
            )
        start = int(match.group(1))
        end = int(match.group(2)) if match.group(2) else start
        if start < 1 or end < start:
            raise DeckSyntaxError(
                f"'Steps:' range '{token}' must count up from 1 and end after it starts",
                line=line,
                slide_index=slide_index,
                rule="deck_steps",
            )
        numbers.update(range(start, end + 1))
    return numbers


def _parse_timeline_bullet(
    raw_text: str, *, line: int, slide_index: int
) -> TimelinePhase:
    """Parse 'name | span [| gate] [: details]' into a TimelinePhase."""
    parts = [part.strip() for part in raw_text.split("|")]
    if len(parts) < 2:
        raise DeckSyntaxError(
            f"malformed timeline item '{raw_text}'; expected 'Name | Span [| Gate: details]'",
            line=line,
            slide_index=slide_index,
        )
    if len(parts) > 3:
        raise DeckSyntaxError(
            f"timeline item has too many '|' separators in '{raw_text}'; expected 'Name | Span [| Gate: details]'",
            line=line,
            slide_index=slide_index,
        )

    name = parts[0]
    if not name:
        raise DeckSyntaxError(
            f"timeline item is missing a phase name before '|' in '{raw_text}'",
            line=line,
            slide_index=slide_index,
        )

    gate: Optional[str] = None
    details_text = ""
    if len(parts) == 2:
        span_field = parts[1]
        if ":" in span_field:
            span, details_text = [segment.strip() for segment in span_field.split(":", 1)]
            if not details_text:
                raise DeckSyntaxError(
                    f"timeline item '{name}' has ':' with no details after it",
                    line=line,
                    slide_index=slide_index,
                )
        else:
            span = span_field
    else:
        span = parts[1]
        tail = parts[2]
        if not tail:
            raise DeckSyntaxError(
                f"timeline item '{name}' has a trailing '|' with no gate or details",
                line=line,
                slide_index=slide_index,
            )
        if tail.casefold().startswith(("gate", "hito")):
            if ":" in tail:
                gate_part, details_text = [segment.strip() for segment in tail.split(":", 1)]
                gate = gate_part or None
                if not details_text:
                    raise DeckSyntaxError(
                        f"timeline item '{name}' has ':' with no details after it",
                        line=line,
                        slide_index=slide_index,
                    )
            else:
                gate = tail
        else:
            # Without a 'gate' prefix the third field is the phase's own detail.
            details_text = tail

    if not span:
        raise DeckSyntaxError(
            f"timeline item '{name}' is missing a span (for example 'W1–2' or 'after W12')",
            line=line,
            slide_index=slide_index,
        )

    details = [item.strip() for item in details_text.split(",") if item.strip()] if details_text else []
    parsed_span = parse_timeline_span(span, line=line, slide_index=slide_index)
    if parsed_span is not None:
        canon_unit, display_unit, start, end = parsed_span
        return TimelinePhase(
            name=name,
            span=span,
            gate=gate,
            details=details,
            line=line,
            unit=canon_unit,
            display_unit=display_unit,
            start=start,
            end=end,
            open_ended=end is None,
        )
    return TimelinePhase(name=name, span=span, gate=gate, details=details, line=line)


def _parse_timeline_subphase(
    raw_text: str, *, line: int, slide_index: int, parent: TimelinePhase
) -> TimelineSubPhase:
    """Parse one nested bullet into a sub-phase inside ``parent``'s span."""
    phase = _parse_timeline_bullet(raw_text, line=line, slide_index=slide_index)
    if phase.unit is None:
        raise DeckSyntaxError(
            f"sub-phase '{phase.name}' needs a numeric span inside '{parent.name}', "
            "such as 'Dev | W4–6'",
            line=line,
            slide_index=slide_index,
        )
    if parent.unit is None:
        raise DeckSyntaxError(
            f"sub-phase '{phase.name}' needs its parent '{parent.name}' ({parent.span}) "
            "to have a numeric span, such as 'Build | W4–12'",
            line=line,
            slide_index=slide_index,
        )
    if phase.open_ended:
        raise DeckSyntaxError(
            f"sub-phase '{phase.name}' cannot be open-ended; only the last phase may be",
            line=line,
            slide_index=slide_index,
        )
    parent_unit = parent.unit or phase.unit
    if phase.unit != parent_unit:
        raise DeckSyntaxError(
            f"sub-phase '{phase.name}' uses unit '{phase.display_unit}' but its parent "
            f"'{parent.name}' uses '{parent.display_unit}'; use the same unit",
            line=line,
            slide_index=slide_index,
        )
    parent_end = parent.end if parent.end is not None else phase.end
    if (
        (phase.start or 1) < (parent.start or 1)
        or (phase.end or 1) > (parent_end or 1)
    ):
        raise DeckSyntaxError(
            f"sub-phase '{phase.name}' ({phase.span}) falls outside its parent "
            f"'{parent.name}' ({parent.span})",
            line=line,
            slide_index=slide_index,
        )
    if parent.subphases:
        previous = parent.subphases[-1]
        if (phase.start or 1) < (previous.end or 1):
            raise DeckSyntaxError(
                f"sub-phase '{phase.name}' ({phase.span}) overlaps '{previous.name}' "
                f"({previous.span}); sub-phases may share only their boundary week",
                line=line,
                slide_index=slide_index,
            )
    return TimelineSubPhase(
        name=phase.name,
        span=phase.span,
        gate=phase.gate,
        details=list(phase.details),
        line=line,
        unit=phase.unit,
        start=phase.start,
        end=phase.end,
    )


def _extract_highlight_modifier(
    text: str, *, line: int, slide_index: int, context: str, allow_badge: bool = True
) -> Tuple[str, bool, Optional[str]]:
    """Strip '{.highlight}' and optional 'badge="..."' attributes.

    Returns (cleaned text, highlighted, badge). ``badge`` is ``None`` when the
    attribute is absent (localized default label), ``""`` when it is explicitly
    empty (no badge), and the given text otherwise.
    """
    without_inline_code = re.sub(r"`[^`]*`", "", text)
    if _UNCLOSED_BRACE_RE.search(without_inline_code):
        raise DeckSyntaxError(
            f"unclosed '{{' attribute in {context}: '{text}'",
            line=line,
            slide_index=slide_index,
        )
    highlighted = False
    badge: Optional[str] = None
    for match in _BRACE_ATTR_RE.finditer(without_inline_code):
        attr = match.group(1).strip()
        parts = _split_brace_attributes(attr)
        if not parts:
            raise DeckSyntaxError(
                f"unknown attribute '{{{attr}}}' in {context}; "
                "only '{.highlight}' and '{.highlight badge=\"...\"}' are supported",
                line=line,
                slide_index=slide_index,
            )
        for part in parts:
            if part == ".highlight":
                highlighted = True
                continue
            badge_match = re.fullmatch(r"badge\s*=\s*(?:\"([^\"]*)\"|'([^']*)')", part)
            if badge_match is not None:
                if not allow_badge:
                    raise DeckSyntaxError(
                        f"'badge=\"...\"' is only supported on card headings, not in {context}",
                        line=line,
                        slide_index=slide_index,
                    )
                badge = badge_match.group(1) if badge_match.group(1) is not None else badge_match.group(2)
                continue
            raise DeckSyntaxError(
                f"unknown attribute '{{{part}}}' in {context}; "
                "only '{.highlight}' and '{.highlight badge=\"...\"}' are supported",
                line=line,
                slide_index=slide_index,
            )
    if badge is not None and not highlighted:
        raise DeckSyntaxError(
            f"'badge=\"...\"' needs '{{.highlight}}' in {context}: '{text}'",
            line=line,
            slide_index=slide_index,
        )
    if highlighted or badge is not None:
        cleaned = re.sub(
            r"\{\s*\.highlight(?:\s+badge\s*=\s*(?:\"[^\"]*\"|'[^']*'))?\s*\}",
            " ",
            text,
        )
        return re.sub(r"\s{2,}", " ", cleaned).strip(), highlighted, badge
    return text.strip(), False, None


def _split_brace_attributes(attr: str) -> List[str]:
    """Split a brace attribute group, keeping quoted badge values together."""
    parts: List[str] = []
    current: List[str] = []
    quote: Optional[str] = None
    for char in attr:
        if quote is not None:
            current.append(char)
            if char == quote:
                quote = None
            continue
        if char in "\"'":
            quote = char
            current.append(char)
            continue
        if char.isspace():
            if current:
                parts.append("".join(current))
                current = []
            continue
        current.append(char)
    if current:
        parts.append("".join(current))
    return parts


def resolve_deck_image(reference: str, draft_dir: Path, root: Path) -> Tuple[Optional[Path], str, str]:
    """Locate an image: (path, "", "") if usable, otherwise (None, rule, reason)."""
    if _URL_SCHEME_RE.match(reference):
        return None, "deck_remote_image", f"remote image '{reference}': only local images are allowed"
    path = (draft_dir / reference).resolve()
    try:
        path.relative_to(Path(root).resolve())
    except ValueError:
        return None, "deck_external_image", f"image outside the project: '{reference}'"
    if not path.is_file():
        return None, "deck_missing_image", f"missing image file: '{reference}'"
    return path, "", ""


def _split_raw_slides_with_lines(markdown_body: str, line_offset: int = 0) -> List[Tuple[int, str]]:
    """Split markdown into (start_line_1_based, raw_slide_text) chunks outside code fences."""
    all_lines = markdown_body.splitlines(keepends=True)
    if not all_lines:
        return [(line_offset + 1, "")]

    chunks: List[Tuple[int, List[str]]] = []
    current_lines: List[str] = []
    current_start = line_offset + 1
    fence_char: Optional[str] = None

    for idx, raw_line in enumerate(all_lines, start=line_offset + 1):
        stripped = raw_line.strip()
        if fence_char is None:
            fence_m = _FENCE_RE.match(raw_line)
            if fence_m:
                fence_char = fence_m.group(1)[0]
            elif re.fullmatch(r"---", stripped):
                chunks.append((current_start, current_lines))
                current_lines = []
                current_start = idx + 1
                continue
        elif re.match(rf"^\s*{re.escape(fence_char)}{{3,}}\s*$", raw_line):
            fence_char = None
        current_lines.append(raw_line)

    chunks.append((current_start, current_lines))

    result: List[Tuple[int, str]] = []
    for start_line, lines in chunks:
        joined = "".join(lines)
        if not joined.strip():
            continue
        first_non_blank = 0
        for line in lines:
            if line.strip():
                break
            first_non_blank += 1
        trimmed_lines = lines[first_non_blank:]
        while trimmed_lines and not trimmed_lines[-1].strip():
            trimmed_lines.pop()
        text = "".join(trimmed_lines).strip()
        result.append((start_line + first_non_blank, text))

    return result or [(line_offset + 1, "")]


def _blank_diagram_blocks(raw_slide: str, blocks: Sequence[Any]) -> str:
    """Replace diagram blocks with equal newline counts so subsequent line numbers stay exact."""
    if not blocks:
        return raw_slide
    pieces: List[str] = []
    cursor = 0
    for block in blocks:
        pieces.append(raw_slide[cursor : block.start])
        newlines = raw_slide[block.start : block.end].count("\n")
        pieces.append("\n" * newlines)
        cursor = block.end
    pieces.append(raw_slide[cursor:])
    return "".join(pieces)


def _assign_appendix_numbers(slides: Sequence[SlideData]) -> None:
    """Assign A1, A2... labels after an appendix divider and populate appendix-index entries."""
    in_appendix = False
    counter = 0
    entries: List[Tuple[str, str]] = []
    for slide in slides:
        slide.appendix_label = None
        slide.appendix_entries = []
        if slide.layout == "appendix":
            in_appendix = True
            continue
        if in_appendix and not slide.has_appendix_index:
            counter += 1
            slide.appendix_label = f"A{counter}"
            entries.append((slide.appendix_label, plain_text(slide.title) or slide.appendix_label))

    for slide in slides:
        if slide.has_appendix_index:
            slide.appendix_entries = list(entries)


@dataclass
class CondensedSheet:
    """One condensed sheet: a section slide and the members that become its panels."""

    section: SlideData
    members: List[SlideData] = field(default_factory=list)
    standalone: List[SlideData] = field(default_factory=list)
    title: str = ""
    kicker: str = ""
    notes: str = ""

    @property
    def start_line(self) -> int:
        return self.section.start_line

    @property
    def index(self) -> int:
        return self.section.index


def condensed_panel_heading(slide: SlideData) -> Optional[str]:
    """The one-line heading a member shows as a panel."""
    if slide.condensed_no_heading:
        return None
    if slide.kicker:
        return slide.kicker
    return slide.title or None


def _apply_cards_directive(
    slide: SlideData,
    value: str,
    *,
    line: int,
    slide_index: int,
    record_error: Any,
) -> None:
    """Read ``<!-- cards: columns=N -->`` into ``slide.cards_columns``."""
    if slide.layout != "cards":
        record_error(
            DeckSyntaxError(
                "'cards:' directives are only valid on a 'cards' slide",
                line=line,
                slide_index=slide_index,
                rule="deck_cards_columns",
            )
        )
        return
    tokens = value.split()
    if not tokens:
        record_error(
            DeckSyntaxError(
                "empty '<!-- cards: -->' directive; use '<!-- cards: columns=N -->'",
                line=line,
                slide_index=slide_index,
                rule="deck_cards_columns",
            )
        )
        return
    for token in tokens:
        match = re.fullmatch(r"columns=(\d+)", token.strip(), re.IGNORECASE)
        if match is None:
            record_error(
                DeckSyntaxError(
                    f"unknown cards directive '{token}'; expected 'columns=N' from 1 to 6",
                    line=line,
                    slide_index=slide_index,
                    rule="deck_cards_columns",
                )
            )
            continue
        if slide.cards_columns is not None:
            record_error(
                DeckSyntaxError(
                    "duplicate '<!-- cards: columns=N -->' directive on one slide",
                    line=line,
                    slide_index=slide_index,
                    rule="deck_cards_columns",
                )
            )
            continue
        columns = int(match.group(1))
        if not 1 <= columns <= 6:
            record_error(
                DeckSyntaxError(
                    f"'columns={columns}' is out of range; use 1 to 6 columns",
                    line=line,
                    slide_index=slide_index,
                    rule="deck_cards_columns",
                )
            )
            continue
        slide.cards_columns = columns


def _apply_condensed_directives(
    slide: SlideData, cleaned_slide: str, *, start_line: int, slide_index: int,
    record_error: Any,
) -> None:
    """Read ``<!-- condensed: ... -->`` directives into the slide flags."""
    for match in _CONDENSED_RE.finditer(cleaned_slide):
        line_no = start_line + cleaned_slide[: match.start()].count("\n")
        tokens = match.group(1).split()
        if not tokens:
            record_error(
                DeckSyntaxError(
                    "empty '<!-- condensed: -->' directive; use omit, only, keep, "
                    "beside, below, no-heading, order=N or 'beside width=NN%'",
                    line=line_no,
                    slide_index=slide_index,
                )
            )
            continue
        for token in tokens:
            lowered = token.lower()
            if lowered == "omit":
                slide.condensed_omit = True
            elif lowered == "only":
                slide.condensed_only = True
            elif lowered == "keep":
                slide.condensed_keep = True
            elif lowered == "below":
                slide.condensed_below = True
            elif lowered == "beside":
                slide.condensed_beside = True
            elif lowered == "no-heading":
                slide.condensed_no_heading = True
            elif lowered.startswith("order="):
                order_match = re.fullmatch(r"order=(\d+)", lowered)
                if order_match is None:
                    record_error(
                        DeckSyntaxError(
                            f"invalid condensed order '{token}'; use 'order=N' with a whole number",
                            line=line_no,
                            slide_index=slide_index,
                        )
                    )
                else:
                    slide.condensed_order = int(order_match.group(1))
            elif lowered.startswith("width="):
                width_match = re.fullmatch(r"width=(\d+)%", lowered)
                if width_match is None or not 10 <= int(width_match.group(1)) <= 90:
                    record_error(
                        DeckSyntaxError(
                            f"invalid condensed width '{token}'; use 'width=NN%' from 10% to 90%",
                            line=line_no,
                            slide_index=slide_index,
                        )
                    )
                else:
                    slide.condensed_beside_width = int(width_match.group(1)) / 100.0
            else:
                record_error(
                    DeckSyntaxError(
                        f"unknown condensed directive '{token}'; expected omit, only, keep, "
                        "beside, below, no-heading, order=N or 'beside width=NN%'",
                        line=line_no,
                        slide_index=slide_index,
                    )
                )
        if slide.condensed_omit and slide.condensed_only:
            record_error(
                DeckSyntaxError(
                    "'condensed: omit' cannot be combined with 'condensed: only'",
                    line=line_no,
                    slide_index=slide_index,
                )
            )
        if slide.condensed_keep and slide.condensed_beside:
            record_error(
                DeckSyntaxError(
                    "'condensed: keep' cannot be combined with 'condensed: beside'",
                    line=line_no,
                    slide_index=slide_index,
                )
            )
        if slide.condensed_below and slide.condensed_beside:
            record_error(
                DeckSyntaxError(
                    "'condensed: below' cannot be combined with 'condensed: beside'; "
                    "a panel either stacks under the previous one or starts a new column",
                    line=line_no,
                    slide_index=slide_index,
                )
            )
        if slide.condensed_below and slide.condensed_beside_width is not None:
            record_error(
                DeckSyntaxError(
                    "'condensed: below' cannot be combined with 'width=NN%'; "
                    "the width belongs to the column's first panel",
                    line=line_no,
                    slide_index=slide_index,
                )
            )
        if (
            slide.condensed_beside_width is not None
            and not slide.condensed_beside
            and not slide.condensed_below
        ):
            record_error(
                DeckSyntaxError(
                    "'width=NN%' needs 'condensed: beside' in the same comment",
                    line=line_no,
                    slide_index=slide_index,
                )
            )


def _check_condensed_rows(slides: Sequence[SlideData], *, strict: bool) -> None:
    """Validate ``beside`` widths and ``below`` placements on condensed sheets.

    A row is a list of columns and each column a stack of panels. ``below``
    extends the last column, so it needs a panel before it on the same sheet;
    every ``width=`` belongs to the first panel of its column. The explicit
    shares of one row must leave room for every column.
    """
    row: List[List[SlideData]] = []
    flat = False
    in_sheet = False
    sheet_has_lead = False

    def report(slide: SlideData, error: DeckSyntaxError) -> None:
        if strict:
            raise error
        slide.syntax_errors.append(error)

    def flush() -> None:
        if len(row) < 2:
            return
        total = sum(column[0].condensed_beside_width or 0.0 for column in row)
        if total < 1.0:
            return
        last = row[-1][-1]
        report(
            last,
            DeckSyntaxError(
                f"'beside' widths in one row add up to {round(total * 100)}%; the "
                "sum must stay below 100% so every panel keeps a width",
                line=last.start_line,
                slide_index=last.index,
                rule="deck_condensed_width",
            ),
        )

    for slide in slides:
        if slide.layout in ("title", "section", "closing", "appendix"):
            flush()
            row = []
            flat = slide.layout in ("title", "appendix", "closing")
            in_sheet = slide.layout == "section"
            sheet_has_lead = bool(slide.body)
            continue
        if flat or slide.condensed_omit or slide.condensed_keep:
            # Flat slides and slides left out of the sheet make no row.
            continue
        if slide.condensed_below:
            if not row:
                if in_sheet and sheet_has_lead:
                    # The section's own body is the panel above it.
                    row = [[slide]]
                    continue
                report(
                    slide,
                    DeckSyntaxError(
                        "'condensed: below' needs a panel above it on the same sheet; "
                        "the first panel of a sheet cannot stack",
                        line=slide.start_line,
                        slide_index=slide.index,
                        rule="deck_condensed_below",
                    ),
                )
                continue
            row[-1].append(slide)
        elif slide.condensed_beside and row:
            row.append([slide])
        else:
            flush()
            row = [[slide]]
    flush()


def group_condensed_sheets(slides: Sequence[SlideData]) -> List[Any]:
    """Group a condensed slide list into sheets, kept slides and standalone slides."""
    result: List[Any] = []
    appendix = False
    position = 0
    total = len(slides)
    while position < total:
        slide = slides[position]
        if slide.layout == "appendix":
            appendix = True
            result.append(slide)
            position += 1
            continue
        if appendix or slide.layout in ("title", "closing"):
            result.append(slide)
            position += 1
            continue
        if slide.layout == "section":
            members: List[SlideData] = []
            kept: List[SlideData] = []
            cursor = position + 1
            while cursor < total and slides[cursor].layout not in ("section", "closing", "appendix"):
                target = kept if slides[cursor].condensed_keep else members
                target.append(slides[cursor])
                cursor += 1
            if not members and not kept:
                # A part with nothing under it stays an ordinary section slide.
                result.append(slide)
            else:
                result.append(_make_condensed_sheet(slide, members, kept))
                # ``condensed: keep`` slides follow their sheet, in source order.
                result.extend(kept)
            position = cursor
            continue
        result.append(slide)
        position += 1
    return result


def _merge_card_members(members: Sequence[SlideData]) -> List[SlideData]:
    """Merge consecutive card slides that share a kicker into one card grid."""
    merged: List[SlideData] = []
    for member in members:
        previous = merged[-1] if merged else None
        if (
            previous is not None
            and previous.layout == "cards"
            and member.layout == "cards"
            and previous.kicker
            and previous.kicker == member.kicker
            and len(previous.cards) + len(member.cards) <= 6
            and (
                previous.cards_footer is None
                or member.cards_footer is None
                or previous.cards_footer == member.cards_footer
            )
        ):
            combined = deepcopy(previous)
            combined.cards.extend(deepcopy(member.cards))
            if combined.cards_columns is None:
                combined.cards_columns = member.cards_columns
            if combined.cards_footer is None and member.cards_footer is not None:
                combined.cards_footer = member.cards_footer
                combined.cards_footer_line = member.cards_footer_line
            merged[-1] = combined
            continue
        merged.append(member)
    return merged


def _ordered_members(members: Sequence[SlideData]) -> List[SlideData]:
    """Sort panels by ``condensed: order=N``, keeping source order for ties."""
    indexed = list(enumerate(members))
    indexed.sort(
        key=lambda pair: (
            pair[1].condensed_order
            if pair[1].condensed_order is not None
            else pair[0],
            pair[0],
        )
    )
    return [member for _, member in indexed]


def _section_lead(section: SlideData) -> SlideData:
    """The section's own body text, as the first panel of its sheet."""
    lead = deepcopy(section)
    lead.layout = "content"
    lead.title = ""
    lead.subtitle = ""
    lead.kicker = ""
    lead.condensed_keep = False
    lead.condensed_beside = False
    lead.condensed_beside_width = None
    lead.condensed_order = None
    lead.condensed_no_heading = True
    return lead


def _make_condensed_sheet(
    section: SlideData, members: List[SlideData], standalone: List[SlideData]
) -> CondensedSheet:
    """Build one sheet, joining the section and member speaker notes in order."""
    notes: List[str] = []
    if section.notes.strip():
        notes.append(section.notes.strip())
    for member in members:
        if member.notes.strip():
            if member.title.strip():
                notes.append(plain_text(member.title).strip())
            notes.append(member.notes.strip())
    panels = _merge_card_members(_ordered_members(members))
    if section.body:
        panels.insert(0, _section_lead(section))
    return CondensedSheet(
        section=section,
        members=panels,
        standalone=standalone,
        title=section.subtitle.strip() or section.title.strip(),
        kicker=plain_text(section.title).strip(),
        notes="\n".join(notes),
    )


def prepare_variant_slides(slides: Sequence[SlideData], variant: str = "full") -> List[SlideData]:
    """Return a copy of slides prepared for 'full', 'share' or a condensed variant."""
    if variant not in ALL_DECK_VARIANTS:
        raise ValueError(
            f"Unknown deck variant '{variant}'; expected one of "
            "'full', 'share', 'condensed' or 'condensed-share'"
        )
    copied = [deepcopy(slide) for slide in slides]
    if variant in ("share", "condensed-share"):
        copied = [slide for slide in copied if not slide.private]
        for slide in copied:
            slide.notes = ""
    if variant in CONDENSED_VARIANTS:
        copied = [slide for slide in copied if not slide.condensed_omit]
    else:
        copied = [slide for slide in copied if not slide.condensed_only]
    _assign_appendix_numbers(copied)
    return copied


def parse_deck_slides(
    markdown_body: str,
    *,
    line_offset: int = 0,
    strict: bool = True,
) -> List[SlideData]:
    """Parse Markdown content (post-frontmatter) into a list of SlideData objects."""
    raw_slides = _split_raw_slides_with_lines(markdown_body, line_offset=line_offset)
    slides = [
        _parse_slide(index, raw, start_line=start_line, strict=strict)
        for index, (start_line, raw) in enumerate(raw_slides, start=1)
    ]
    _assign_appendix_numbers(slides)
    _check_condensed_rows(slides, strict=strict)
    return slides


def _parse_slide(
    index: int,
    raw_slide: str,
    *,
    start_line: int = 1,
    strict: bool = True,
) -> SlideData:
    all_blocks = find_diagram_blocks(raw_slide)
    cleaned_slide = _blank_diagram_blocks(raw_slide, all_blocks)
    # An infrastructure model is registered for the views and draws no
    # figure of its own, so it never makes a slide a diagram slide (phase 17).
    blocks = [
        block
        for block in all_blocks
        if not re.search(r"^type:\s*infra-model\s*$", block.source, re.MULTILINE)
    ]

    layout_matches = list(_LAYOUT_RE.finditer(cleaned_slide))
    layout_name = layout_matches[0].group(1).lower().strip() if layout_matches else "content"

    slide = SlideData(
        index=index,
        layout=layout_name,
        raw_markdown=cleaned_slide.strip(),
        has_diagram=bool(blocks),
        diagram_source=blocks[0].source if blocks else None,
        diagram_line=(start_line + blocks[0].line - 1) if blocks else None,
        diagram_count=len(blocks),
        start_line=start_line,
        private=bool(_PRIVATE_RE.search(cleaned_slide)),
        has_appendix_index=bool(_APPENDIX_INDEX_RE.search(cleaned_slide)),
    )

    def record_error(err: DeckSyntaxError) -> None:
        if strict:
            raise err
        slide.syntax_errors.append(err)

    _apply_condensed_directives(
        slide,
        cleaned_slide,
        start_line=start_line,
        slide_index=index,
        record_error=record_error,
    )

    empty_layout = _EMPTY_LAYOUT_RE.search(cleaned_slide)
    if empty_layout is not None:
        err_line = start_line + cleaned_slide[: empty_layout.start()].count("\n")
        record_error(
            DeckSyntaxError(
                "empty '<!-- layout: -->' directive; specify a layout name",
                line=err_line,
                slide_index=index,
            )
        )
    elif len(layout_matches) > 1:
        second = layout_matches[1]
        err_line = start_line + cleaned_slide[: second.start()].count("\n")
        record_error(
            DeckSyntaxError(
                "multiple '<!-- layout: ... -->' directives on one slide",
                line=err_line,
                slide_index=index,
            )
        )
    elif " " in layout_name:
        err_line = start_line + cleaned_slide[: layout_matches[0].start()].count("\n")
        record_error(
            DeckSyntaxError(
                f"invalid layout name '{layout_name}' in '<!-- layout: ... -->'",
                line=err_line,
                slide_index=index,
            )
        )

    is_cover = slide.layout in ("title", "section", "closing", "appendix")

    # Speaker notes run from the first "Note:" line to the end of the slide.
    body_part, note_lines = cleaned_slide, []
    note_match = _NOTE_RE.search(cleaned_slide)
    if note_match:
        body_part = cleaned_slide[: note_match.start()]
        note_lines = [note_match.group(1)] + cleaned_slide[note_match.end() :].splitlines()

    sources = [m.group(1) for line in cleaned_slide.splitlines() if (m := _SOURCE_RE.match(line))]
    slide.source_citation = "; ".join(sources) or None
    slide.notes = "\n".join(line for line in note_lines if not _SOURCE_RE.match(line)).strip()

    pending_chart: Optional[str] = None
    table_lines: List[Tuple[int, str]] = []
    current_card: Optional[DeckCard] = None

    def close_table() -> None:
        nonlocal pending_chart
        if table_lines:
            slide.table_count += 1
            if not slide.table_rows:
                try:
                    rows, alignments, hi_rows = _parse_markdown_table_lines(
                        table_lines,
                        is_comparison=(slide.layout == "comparison"),
                        slide_index=index,
                    )
                    slide.table_rows = rows
                    slide.table_alignments = alignments
                    if slide.layout == "comparison":
                        slide.highlighted_rows = hi_rows
                except DeckSyntaxError as err:
                    record_error(err)
                if pending_chart:
                    slide.chart_type = pending_chart
                    pending_chart = None
            table_lines.clear()

    def add_item(item: BodyItem) -> None:
        slide.body.append(item)
        if slide.columns:
            slide.columns[-1].append(item)

    for offset, raw_line in enumerate(body_part.splitlines()):
        line_no = start_line + offset
        line = raw_line.strip()

        if _is_table_candidate(line, is_comparison=(slide.layout == "comparison")):
            table_lines.append((line_no, line))
            continue
        if slide.layout == "comparison" and line.startswith("|") and not line.endswith("|"):
            if table_lines:
                slide.table_count += 1
                table_lines.clear()
            record_error(
                DeckSyntaxError(
                    f"malformed comparison table row (missing closing '|'): '{line}'",
                    line=line_no,
                    slide_index=index,
                )
            )
            continue
        close_table()

        if not line or _SOURCE_RE.match(line):
            continue

        kicker_match = _KICKER_RE.match(raw_line)
        if kicker_match is not None:
            kicker_val = kicker_match.group(1).strip()
            if not kicker_val:
                record_error(
                    DeckSyntaxError(
                        "empty 'Kicker:' line; write 'Kicker: <text>' or remove it",
                        line=line_no,
                        slide_index=index,
                    )
                )
            elif slide.kicker is not None:
                record_error(
                    DeckSyntaxError(
                        "duplicate 'Kicker:' line on the same slide",
                        line=line_no,
                        slide_index=index,
                    )
                )
            else:
                slide.kicker = kicker_val
                slide.kicker_line = line_no
            continue

        steps_match = _STEPS_RE.match(raw_line)
        if steps_match is not None:
            if slide.layout != "section":
                record_error(
                    DeckSyntaxError(
                        "'Steps:' is only valid on a 'section' slide",
                        line=line_no,
                        slide_index=index,
                        rule="deck_steps",
                    )
                )
            elif slide.steps_line is not None:
                record_error(
                    DeckSyntaxError(
                        "duplicate 'Steps:' line on the same slide",
                        line=line_no,
                        slide_index=index,
                        rule="deck_steps",
                    )
                )
            else:
                slide.steps_line = line_no
                try:
                    slide.steps_active = parse_steps_active(
                        steps_match.group(1), line=line_no, slide_index=index
                    )
                except DeckSyntaxError as err:
                    record_error(err)
            continue

        if _COLUMN_RE.fullmatch(line):
            if not slide.columns:
                slide.columns.append(list(slide.body))
            if slide.columns[-1]:
                slide.columns.append([])
            continue

        chart_m = _CHART_RE.search(line)
        if chart_m:
            pending_chart = chart_m.group(1).lower().strip()
            continue

        cards_directive = _CARDS_DIRECTIVE_RE.fullmatch(line)
        if cards_directive is not None:
            _apply_cards_directive(
                slide,
                cards_directive.group(1),
                line=line_no,
                slide_index=index,
                record_error=record_error,
            )
            continue

        if _COMMENT_RE.fullmatch(line):
            continue

        images = _IMAGE_RE.findall(line)
        if images:
            slide.images.extend(images)
            line = _IMAGE_RE.sub("", line).strip()
            if not line:
                continue

        if slide.layout == "cards":
            if slide.cards_footer is not None:
                record_error(
                    DeckSyntaxError(
                        "the 'cards' footer line must be the last text on the slide; "
                        f"move '{line}' before it or remove the footer",
                        line=line_no,
                        slide_index=index,
                    )
                )
                continue
            if line.startswith("##") and not line.startswith("###"):
                raw_heading = line[2:].strip()
                try:
                    card_title, highlighted, badge = _extract_highlight_modifier(
                        raw_heading, line=line_no, slide_index=index, context="card heading"
                    )
                except DeckSyntaxError as err:
                    record_error(err)
                    card_title, highlighted, badge = raw_heading, False, None
                if not card_title:
                    record_error(
                        DeckSyntaxError(
                            "card heading '##' has no title text",
                            line=line_no,
                            slide_index=index,
                        )
                    )
                current_card = DeckCard(
                    title=card_title, highlight=highlighted, badge=badge, line=line_no
                )
                slide.cards.append(current_card)
                continue
            if line.startswith("###"):
                record_error(
                    DeckSyntaxError(
                        f"card headings in 'cards' layout must use '## Title', got '{line}'",
                        line=line_no,
                        slide_index=index,
                    )
                )
                continue
            if line.startswith("#"):
                heading = line.lstrip("#").strip()
                if not slide.title:
                    slide.title = heading
                else:
                    record_error(
                        DeckSyntaxError(
                            f"unexpected second '#' title in 'cards' layout; use '## Title' for cards",
                            line=line_no,
                            slide_index=index,
                        )
                    )
                continue
            marker = _BULLET_RE.match(raw_line) or _NUMBERED_RE.match(raw_line)
            if marker is not None:
                if current_card is None:
                    record_error(
                        DeckSyntaxError(
                            "bullet item appears before any '## Card' heading in 'cards' layout",
                            line=line_no,
                            slide_index=index,
                        )
                    )
                else:
                    current_card.bullets.append(marker.group(2).strip())
                continue
            if current_card is not None and current_card.bullets:
                # A plain paragraph after the last card is the slide's footer line.
                slide.cards_footer = line
                slide.cards_footer_line = line_no
                continue
            record_error(
                DeckSyntaxError(
                    f"unexpected text in 'cards' layout: '{line}' (expected '## Card' headings with '- bullet' items)",
                    line=line_no,
                    slide_index=index,
                )
            )
            continue

        if slide.layout == "timeline":
            if line.startswith("#"):
                heading = line.lstrip("#").strip()
                if not slide.title:
                    slide.title = heading
                else:
                    record_error(
                        DeckSyntaxError(
                            f"unexpected heading '{line}' in 'timeline' layout; list phases as '- Name | Span'",
                            line=line_no,
                            slide_index=index,
                        )
                    )
                continue
            marker = _BULLET_RE.match(raw_line) or _NUMBERED_RE.match(raw_line)
            if marker is not None:
                indent = len(marker.group(1).expandtabs(4))
                item_text = marker.group(2).strip()
                if indent >= 2 and slide.timeline_phases:
                    try:
                        if "|" in item_text:
                            slide.timeline_phases[-1].subphases.append(
                                _parse_timeline_subphase(
                                    item_text,
                                    line=line_no,
                                    slide_index=index,
                                    parent=slide.timeline_phases[-1],
                                )
                            )
                        else:
                            slide.timeline_phases[-1].details.append(item_text)
                    except DeckSyntaxError as err:
                        record_error(err)
                    continue
                try:
                    phase = _parse_timeline_bullet(item_text, line=line_no, slide_index=index)
                    slide.timeline_phases.append(phase)
                except DeckSyntaxError as err:
                    record_error(err)
                continue
            record_error(
                DeckSyntaxError(
                    f"unexpected line in 'timeline' layout: '{line}' (expected '- Name | Span [| Gate: details]')",
                    line=line_no,
                    slide_index=index,
                )
            )
            continue

        if line.startswith("#"):
            heading = line.lstrip("#").strip()
            if not slide.title:
                slide.title = heading
            elif is_cover and not slide.subtitle:
                slide.subtitle = heading
            else:
                add_item(BodyItem(heading))
            continue

        marker = _BULLET_RE.match(raw_line)
        kind = "bullet"
        if marker is None:
            marker = _NUMBERED_RE.match(raw_line)
            kind = "numbered"
        if marker is not None:
            indent = len(marker.group(1).expandtabs(4))
            add_item(BodyItem(marker.group(2).strip(), kind, min(indent // 2, _MAX_LEVEL)))
        elif is_cover and not slide.subtitle and not slide.body:
            slide.subtitle = line
        else:
            add_item(BodyItem(line))

    close_table()
    if pending_chart and not slide.chart_type:
        slide.chart_type = pending_chart
    if slide.columns and not slide.columns[-1]:
        slide.columns.pop()

    if slide.layout == "timeline" and slide.timeline_phases:
        _check_timeline_spans(slide, slide_index=index, record_error=record_error)
        if all(p.unit is not None for p in slide.timeline_phases):
            units = {p.unit for p in slide.timeline_phases if p.unit is not None}
            if len(units) == 1:
                first = slide.timeline_phases[0]
                # An open-ended phase owns the trailing column, not a numbered
                # one: the numbered axis ends with the last closed phase.
                closed = [
                    phase.end
                    for phase in slide.timeline_phases
                    if not phase.open_ended and phase.end is not None
                ]
                last = slide.timeline_phases[-1]
                slide.timeline_axis = TimelineAxis(
                    unit=first.unit or "W",
                    display_unit=first.display_unit or "W",
                    start=min(p.start or 1 for p in slide.timeline_phases),
                    end=max(closed) if closed else (last.start or 1),
                    open_ended=last.open_ended,
                )

    if slide.layout == "comparison" and slide.table_count == 0 and not slide.syntax_errors:
        record_error(
            DeckSyntaxError(
                "'comparison' layout requires a Markdown table",
                line=start_line,
                slide_index=index,
            )
        )

    return slide


def _is_table_candidate(line: str, *, is_comparison: bool) -> bool:
    if not line.startswith("|") or len(line) <= 1:
        return False
    if line.endswith("|"):
        return True
    if is_comparison and "|" in line[1:]:
        trailing = line[line.rfind("|") + 1 :].strip()
        if trailing.startswith("{"):
            return True
    return False


def is_table_candidate(line: str, *, is_comparison: bool = False) -> bool:
    """Public wrapper so other modules do not import a private name."""
    return _is_table_candidate(line, is_comparison=is_comparison)


def _parse_markdown_table_lines(
    numbered_lines: Sequence[Tuple[int, str]],
    *,
    is_comparison: bool = False,
    slide_index: int = 1,
) -> Tuple[List[List[str]], List[str], List[int]]:
    rows: List[List[str]] = []
    raw_alignments: List[Optional[str]] = []
    highlighted_rows: List[int] = []
    divider_seen = False
    first_line_no = numbered_lines[0][0] if numbered_lines else 1

    for line_no, raw_line in numbered_lines:
        line = raw_line.strip()
        row_highlighted = False
        if not line.endswith("|"):
            last_pipe = line.rfind("|")
            trailing = line[last_pipe + 1 :].strip()
            _, trailing_hi, _ = _extract_highlight_modifier(
                trailing, line=line_no, slide_index=slide_index, context="comparison table row",
                allow_badge=False,
            )
            row_highlighted = row_highlighted or trailing_hi
            line = line[: last_pipe + 1]

        cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line[1:-1])]
        if all(_TABLE_DIVIDER_RE.match(c) for c in cells if c) and any(cells):
            divider_seen = True
            raw_alignments = []
            for c in cells:
                sc = c.strip()
                if sc.startswith(":") and sc.endswith(":"):
                    raw_alignments.append("center")
                elif sc.endswith(":"):
                    raw_alignments.append("right")
                elif sc.startswith(":"):
                    raw_alignments.append("left")
                else:
                    raw_alignments.append(None)
            continue

        if is_comparison:
            cleaned_cells: List[str] = []
            for cell in cells:
                cleaned_cell, cell_hi, _ = _extract_highlight_modifier(
                    cell, line=line_no, slide_index=slide_index, context="comparison table cell",
                    allow_badge=False,
                )
                row_highlighted = row_highlighted or cell_hi
                cleaned_cells.append(cleaned_cell)
            cells = cleaned_cells

        row_index = len(rows)
        rows.append(cells)
        if is_comparison and row_index >= 1:
            if row_highlighted or (cells and cells[0].lstrip().startswith("**")):
                highlighted_rows.append(row_index)

    if is_comparison:
        if not divider_seen:
            raise DeckSyntaxError(
                "comparison table is missing a Markdown divider row (for example '| --- | --- |')",
                line=first_line_no,
                slide_index=slide_index,
            )
        cols_check = max((len(r) for r in rows), default=0)
        if len(rows) < 2 or cols_check < 2:
            raise DeckSyntaxError(
                "comparison table requires a header row, at least one data row, and at least two columns",
                line=first_line_no,
                slide_index=slide_index,
            )

    cols = max((len(r) for r in rows), default=0)
    while len(raw_alignments) < cols:
        raw_alignments.append(None)

    final_alignments: List[str] = []
    for col_idx in range(cols):
        explicit = raw_alignments[col_idx]
        if explicit is not None:
            final_alignments.append(explicit)
        else:
            data_cells = [
                row[col_idx].strip()
                for row in rows[1:]
                if col_idx < len(row) and row[col_idx].strip()
            ]
            if data_cells and all(parse_chart_number(c) is not None for c in data_cells):
                final_alignments.append("right")
            else:
                final_alignments.append("left")

    return rows, final_alignments, highlighted_rows


def create_deck_scaffold(
    root: Path,
    slug: str,
    topic: Optional[str] = None,
    from_files: Optional[List[Path]] = None,
    lang: str = "en",
    slides: Optional[int] = None,
    ocr: bool = False,
    ocr_lang: str = "spa+eng",
    structured: bool = False,
) -> List[Path]:
    """Scaffold workspace/presentation/<slug>/ with brief.md, draft.md, and material/."""
    slug = validate_slug(slug)
    from_files = from_files or []

    if not topic and not from_files:
        raise ScaffoldError("Presentation requires --topic, --from or both.")

    dest_dir = root / "workspace" / "presentation" / slug
    if dest_dir.exists() and (
        (dest_dir / "draft.md").exists()
        or (dest_dir / "brief.md").exists()
        or (dest_dir / "material").exists()
    ):
        raise ScaffoldError(f"Refusing to overwrite existing presentation at {dest_dir}")

    # Extract everything first, so that a bad input leaves nothing behind.
    extracted: Dict[str, Tuple[Path, str]] = {}
    for source_file in from_files:
        source_file = source_file.resolve()
        if not source_file.is_file():
            raise ScaffoldError(f"Material file not found: {source_file}")
        md_name = f"{source_file.stem}.md"
        if md_name in extracted:
            raise ScaffoldError(f"Two material files would both become material/{md_name}. Rename one.")
        try:
            markdown = extract_to_markdown(
                source_file,
                ocr=ocr,
                ocr_lang=ocr_lang,
                structured=structured,
            )
        except (OSError, ValueError, RuntimeError) as error:
            raise ScaffoldError(f"Could not read {source_file}: {error}") from error
        if not markdown.strip():
            raise ScaffoldError(
                f"No text found in {source_file}. If it is scanned, re-run with "
                "'docforge deck --ocr' (or convert with 'docforge convert --ocr')."
            )
        extracted[md_name] = (source_file, markdown)

    dest_dir.mkdir(parents=True, exist_ok=True)
    created: List[Path] = []

    materials_manifest: List[Dict[str, Any]] = []
    if extracted:
        material_dir = dest_dir / "material"
        material_dir.mkdir(parents=True, exist_ok=True)
        for md_name, (source_file, markdown) in extracted.items():
            target_md = material_dir / md_name
            target_md.write_text(markdown, encoding="utf-8")
            created.append(target_md)
            materials_manifest.append(
                {
                    "source_name": source_file.name,
                    "sha256": compute_file_sha256(source_file),
                    "extracted_chars": len(markdown),
                    "markdown_file": md_name,
                    "ocr": ocr,
                    "ocr_lang": ocr_lang,
                    "structured": structured,
                }
            )

        manifest_file = material_dir / "manifest.json"
        manifest_file.write_text(json.dumps(materials_manifest, indent=2) + "\n", encoding="utf-8")
        created.append(manifest_file)

    # Brief
    brief_lines = [
        f"# Brief: {topic or slug}",
        "",
        f"- **Topic**: {topic or 'From supplied materials'}",
        f"- **Language**: {lang}",
        f"- **Target Slides**: {slides or 'Recommended 5-8'}",
        "",
        "## Material Sources",
    ]
    if materials_manifest:
        for m in materials_manifest:
            brief_lines.append(f"- `{m['source_name']}`")
    else:
        brief_lines.append("- (No local files supplied; research topic before authoring)")
    brief_lines.append("")

    brief_file = dest_dir / "brief.md"
    brief_file.write_text("\n".join(brief_lines), encoding="utf-8")
    created.append(brief_file)

    # Draft skeleton with [TODO], from the presentation pack's scaffold.
    draft_title = topic or slug.replace("-", " ").title()
    try:
        from docforge.packs import PackError, render_scaffold, scaffold_path

        template = scaffold_path("presentation", root)
        if template is None:
            raise ScaffoldError(
                "The presentation pack provides no scaffolds/presentation.md"
            )
        content = render_scaffold(
            template,
            draft_title=draft_title,
            topic=topic,
            slides=slides,
            language=lang,
        )
    except PackError as error:
        raise ScaffoldError(str(error)) from error

    draft_file = dest_dir / "draft.md"
    draft_file.write_text(content, encoding="utf-8")
    created.append(draft_file)

    return created
