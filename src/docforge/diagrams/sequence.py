"""Sequence diagrams: participants, lifelines, messages and UML fragments.

The layout is pure arithmetic in points, like the grid layout: participants sit
in one row, every message gets a row, and a fragment reserves a header band for
its ``[kind] label`` tag above its first message.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field

from docforge.diagrams.layout import (
    CAPTION_HEIGHT,
    CELL_W,
    CHAR_WIDTH_FACTOR,
    DIAGRAM_STYLES,
    GAP_X,
    LINE_HEIGHT,
    MARGIN,
    TEXT_PAD,
    Scene,
    SceneBox,
    SceneFrame,
    SceneLabel,
    SceneLine,
    SceneText,
    box_text_inset,
    text_width,
    wrap_text,
)
from docforge.diagrams.model import (
    ELEMENT_ID_PATTERN,
    ELEMENT_TYPE_NAMES,
    diagram_caption,
    dump_yaml,
)

PARTICIPANT_KINDS = frozenset({"person", "system", "container", "database", "queue"})
MESSAGE_KINDS = ("sync", "async", "reply")
FRAGMENT_KINDS = ("loop", "alt", "opt", "par", "critical")

PARTICIPANT_H = 60.0
MESSAGE_GAP = 34.0
SELF_LOOP_W = 30.0
SELF_LOOP_H = 22.0
SELF_LABEL_WIDTH = 120.0
MESSAGE_LABEL_MIN_WIDTH = 40.0
MESSAGE_LABEL_GAP = 8.0
REPEAT_PARTICIPANTS_AFTER = 8

FRAGMENT_PAD = 12.0
TAG_H = 20.0
TAG_INSET = 2.0
TAG_PAD = 4.0
TAG_GAP = 2.0
TAG_SIZE = 9.0
GUARD_SIZE = 8.0
FRAGMENT_HEADER = TAG_H + 14.0
FRAGMENT_TAIL = 14.0
FRAGMENT_INSET = 6.0

PARTICIPANT_LABEL_SIZE = 11.0
PARTICIPANT_TYPE_SIZE = 9.0
MESSAGE_LABEL_SIZE = 8.0
MAX_MESSAGE_LINES = 2


class Participant(BaseModel):
    """One lifeline: a person, system, container, database or queue."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., pattern=ELEMENT_ID_PATTERN)
    kind: str
    label: str = Field(..., min_length=1)
    technology: Optional[str] = None
    external: bool = False


class Message(BaseModel):
    """One arrow between two lifelines; ``from == to`` is a self message."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    from_: str = Field(..., alias="from", pattern=ELEMENT_ID_PATTERN)
    to: str = Field(..., pattern=ELEMENT_ID_PATTERN)
    label: str = Field(..., min_length=1)
    technology: Optional[str] = None
    kind: Literal["sync", "async", "reply"] = "sync"


class Fragment(BaseModel):
    """A UML fragment over a closed range of 1-based message indices."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["loop", "alt", "opt", "par", "critical"]
    label: str = Field(..., min_length=1)
    first: int
    last: int


class SequenceDiagram(BaseModel):
    """A sequence diagram: its participants, messages and optional fragments."""

    model_config = ConfigDict(extra="forbid")

    id: Optional[str] = None
    type: Literal["sequence"]
    # The text alternative screen readers announce; generated when omitted.
    alt: Optional[str] = Field(None, min_length=1, max_length=1000)
    title: Optional[str] = None
    style: Optional[Literal["classic", "outline", "cloud"]] = None
    legend: Optional[Literal["auto", "none"]] = None
    orientation: Literal["auto", "portrait", "landscape"] = "auto"
    participants: List[Participant] = Field(..., min_length=2)
    messages: List[Message] = Field(..., min_length=1)
    fragments: List[Fragment] = Field(default_factory=list)


# Geometry


def participant_x(index: int) -> float:
    """Left edge of a participant box."""
    return MARGIN + index * (CELL_W + GAP_X)


def lifeline_x(index: int) -> float:
    """The vertical line of a participant: the centre of its box."""
    return participant_x(index) + CELL_W / 2


def participant_index(diagram: SequenceDiagram) -> Dict[str, int]:
    return {participant.id: index for index, participant in enumerate(diagram.participants)}


def _fragment_contains(outer: Fragment, outer_index: int, inner: Fragment, inner_index: int) -> bool:
    if outer.first > inner.first or outer.last < inner.last:
        return False
    if outer.first == inner.first and outer.last == inner.last:
        return outer_index < inner_index
    return True


def fragment_depths(fragments: List[Fragment]) -> List[int]:
    """How many other fragments contain each fragment."""
    depths: List[int] = []
    for index, fragment in enumerate(fragments):
        depths.append(
            sum(
                1
                for other_index, other in enumerate(fragments)
                if other_index != index and _fragment_contains(other, other_index, fragment, index)
            )
        )
    return depths


def _valid_fragments(diagram: SequenceDiagram) -> List[Tuple[int, Fragment]]:
    count = len(diagram.messages)
    return [
        (index, fragment)
        for index, fragment in enumerate(diagram.fragments)
        if 1 <= fragment.first <= fragment.last <= count
    ]


def message_label_height(message: Message, indexes: Dict[str, int]) -> float:
    """The height of a message's wrapped label block, in points."""
    return sum(line.size * LINE_HEIGHT for line in message_label_lines(message, indexes))


def _next_label_height(diagram: SequenceDiagram, indexes: Dict[str, int], last: int) -> float:
    if last >= len(diagram.messages):
        return 0.0
    return message_label_height(diagram.messages[last], indexes)


def _fragment_header(
    diagram: SequenceDiagram, fragment: Fragment, indexes: Dict[str, int]
) -> float:
    """Space reserved above a fragment's first message: tag plus that message's label."""
    return FRAGMENT_HEADER + message_label_height(
        diagram.messages[fragment.first - 1], indexes
    )


def _fragment_tail(
    diagram: SequenceDiagram, fragment: Fragment, indexes: Dict[str, int]
) -> float:
    """Space reserved below a fragment's last message before the next label block."""
    last_message = diagram.messages[fragment.last - 1]
    self_height = SELF_LOOP_H if last_message.from_ == last_message.to else 0.0
    return (
        FRAGMENT_TAIL
        + self_height
        + _next_label_height(diagram, indexes, fragment.last)
        if fragment.last < len(diagram.messages)
        else 0.0
    )


def message_rows(diagram: SequenceDiagram) -> List[float]:
    """The y of every message arrow, with fragment header and tail bands reserved."""
    indexes = participant_index(diagram)
    valid = _valid_fragments(diagram)
    header_at = [0.0] * len(diagram.messages)
    tail_at = [0.0] * len(diagram.messages)
    for index, fragment in valid:
        header_at[fragment.first - 1] += _fragment_header(diagram, fragment, indexes)
        tail_at[fragment.last - 1] += _fragment_tail(diagram, fragment, indexes)

    base = MARGIN + PARTICIPANT_H + MESSAGE_GAP
    rows: List[float] = []
    header_total = 0.0
    tail_total = 0.0
    for index in range(len(diagram.messages)):
        header_total += header_at[index]
        rows.append(base + index * MESSAGE_GAP + header_total + tail_total)
        tail_total += tail_at[index]
    return rows


def _message_gap(
    source: str, target: str, indexes: Dict[str, int]
) -> Tuple[float, float]:
    """The adjacent lifeline gap a straight message label sits in.

    A message may cross intermediate lifelines; keeping the label in the gap
    next to the sender stops its white background from breaking those lifelines.
    """
    source_index = indexes[source]
    target_index = indexes[target]
    slot = source_index if source_index < target_index else source_index - 1
    return lifeline_x(slot), lifeline_x(slot + 1)


def _message_width(source: str, target: str, indexes: Dict[str, int]) -> float:
    if source == target:
        return SELF_LABEL_WIDTH
    left, right = _message_gap(source, target, indexes)
    return max(MESSAGE_LABEL_MIN_WIDTH, abs(right - left) - 10.0)


def message_label_lines(
    message: Message, indexes: Dict[str, int]
) -> Tuple[SceneText, ...]:
    """The wrapped label of a message, at most as wide as the gap it crosses."""
    width = _message_width(message.from_, message.to, indexes)
    lines = [
        SceneText(line, MESSAGE_LABEL_SIZE)
        for line in wrap_text(message.label, width, MESSAGE_LABEL_SIZE)
    ]
    if message.technology:
        lines.extend(
            SceneText(line, MESSAGE_LABEL_SIZE)
            for line in wrap_text(f"[{message.technology}]", width, MESSAGE_LABEL_SIZE)
        )
    return tuple(lines)


def participant_text(participant: Participant) -> Tuple[SceneText, ...]:
    """The label and the C4 type line shown inside a participant box."""
    width = CELL_W - 2 * TEXT_PAD
    lines = [
        SceneText(line, PARTICIPANT_LABEL_SIZE, bold=True)
        for line in wrap_text(participant.label, width, PARTICIPANT_LABEL_SIZE)
    ]
    name = ELEMENT_TYPE_NAMES.get(participant.kind, participant.kind.title())
    type_text = f"[{name}: {participant.technology}]" if participant.technology else f"[{name}]"
    lines.extend(
        SceneText(line, PARTICIPANT_TYPE_SIZE)
        for line in wrap_text(type_text, width, PARTICIPANT_TYPE_SIZE)
    )
    return tuple(lines)


def _fragment_rects(
    diagram: SequenceDiagram, rows: List[float]
) -> List[Tuple[int, Fragment, float, float, float, float]]:
    fragments = _valid_fragments(diagram)
    if not fragments:
        return []
    indexes = participant_index(diagram)
    depths = fragment_depths([fragment for _, fragment in fragments])
    depth_by_index = {index: depth for (index, _), depth in zip(fragments, depths)}

    starts_at: Dict[int, List[Tuple[int, int]]] = {}
    headers: Dict[int, float] = {}
    for index, fragment in fragments:
        depth = depth_by_index[index]
        starts_at.setdefault(fragment.first, []).append((index, depth))
        headers[index] = _fragment_header(diagram, fragment, indexes)

    rects: List[Tuple[int, Fragment, float, float, float, float]] = []
    for index, fragment in fragments:
        depth = depth_by_index[index]
        first_row = rows[fragment.first - 1]
        top = first_row - sum(
            headers[other_index]
            for other_index, other_depth in starts_at[fragment.first]
            if other_depth >= depth
        )
        last_message = diagram.messages[fragment.last - 1]
        last_row = rows[fragment.last - 1]
        if last_message.from_ == last_message.to:
            last_row += SELF_LOOP_H
        bottom = last_row + FRAGMENT_PAD - depth * FRAGMENT_INSET

        involved = {
            side
            for message in diagram.messages[fragment.first - 1 : fragment.last]
            for side in (message.from_, message.to)
            if side in indexes
        }
        xs = [lifeline_x(indexes[side]) for side in involved] or [MARGIN + CELL_W / 2]
        inset = min(depth * FRAGMENT_INSET, FRAGMENT_PAD - 2.0)
        left = min(xs) - FRAGMENT_PAD + inset
        right = max(xs) + FRAGMENT_PAD
        # A self-message label sits to the right of its loop; widen the frame so
        # the label stays inside every fragment that contains the message.
        for message in diagram.messages[fragment.first - 1 : fragment.last]:
            if message.from_ != message.to:
                continue
            label = message_label_lines(message, indexes)
            widest = max(len(line.text) * line.size * 0.55 for line in label)
            center = lifeline_x(indexes[message.from_]) + SELF_LOOP_W + 8 + widest / 2
            right = max(right, center + widest / 2 + 2 + FRAGMENT_PAD)
        right -= inset
        rects.append((index, fragment, left, top, right - left, bottom - top))
    return rects


# Scene


def _participant_box(diagram: SequenceDiagram, participant: Participant, index: int, y: float) -> SceneBox:
    style = DIAGRAM_STYLES["external"] if participant.external else DIAGRAM_STYLES[participant.kind]
    return SceneBox(
        id=participant.id,
        kind=participant.kind,
        x=participant_x(index),
        y=y,
        w=CELL_W,
        h=PARTICIPANT_H,
        fill=style["fill"],
        stroke=style["fill"],
        text=participant_text(participant),
        external=participant.external,
    )


def build_sequence_scene(diagram: SequenceDiagram, caption: bool = True) -> Scene:
    """Draw a sequence diagram as boxes, dashed lifelines, arrows and fragments."""
    indexes = participant_index(diagram)
    rows = message_rows(diagram)

    frames: List[SceneFrame] = []
    labels: List[SceneLabel] = []
    for index, fragment, x, y, width, height in _fragment_rects(diagram, rows):
        frame_id = f"fragment-{index + 1}"
        frames.append(
            SceneFrame(
                id=frame_id,
                label=f"{fragment.kind} [{fragment.label}]",
                x=x,
                y=y,
                w=width,
                h=max(height, TAG_H + 2 * TAG_INSET),
                style="solid",
                label_position="none",
            )
        )
        tag_width = text_width(fragment.kind, TAG_SIZE) + 2 * TAG_PAD
        guard = f"[{fragment.label}]"
        guard_width = text_width(guard, GUARD_SIZE) + 2 * TAG_PAD
        tag_x = x + TAG_INSET
        tag_y = y + TAG_INSET
        labels.append(
            SceneLabel(
                id=f"{frame_id}-tag",
                x=tag_x,
                y=tag_y,
                w=tag_width,
                h=TAG_H,
                text=(SceneText(fragment.kind, TAG_SIZE),),
                fill="#FFFFFF",
                stroke=DIAGRAM_STYLES["boundary"]["stroke"],
                text_color=DIAGRAM_STYLES["boundary"]["text"],
            )
        )
        labels.append(
            SceneLabel(
                id=f"{frame_id}-guard",
                x=tag_x + tag_width + TAG_GAP,
                y=tag_y,
                w=guard_width,
                h=TAG_H,
                text=(SceneText(guard, GUARD_SIZE),),
                fill="#FFFFFF",
                stroke=None,
                text_color=DIAGRAM_STYLES["boundary"]["text"],
            )
        )

    boxes: List[SceneBox] = [
        _participant_box(diagram, participant, index, MARGIN)
        for index, participant in enumerate(diagram.participants)
    ]

    last_y = rows[-1]
    lifeline_bottom = last_y + MESSAGE_GAP
    repeat = len(diagram.messages) > REPEAT_PARTICIPANTS_AFTER
    if repeat:
        boxes.extend(
            _participant_box(diagram, participant, index, lifeline_bottom)
            for index, participant in enumerate(diagram.participants)
        )
        lifeline_end = lifeline_bottom
    else:
        lifeline_end = lifeline_bottom

    lines: List[SceneLine] = []
    for index in range(len(diagram.participants)):
        x = lifeline_x(index)
        lines.append(
            SceneLine(
                x,
                MARGIN + PARTICIPANT_H,
                x,
                lifeline_end,
                arrow="none",
                dashed=True,
            )
        )

    for row, message in zip(rows, diagram.messages):
        source_x = lifeline_x(indexes[message.from_])
        target_x = lifeline_x(indexes[message.to])
        label = message_label_lines(message, indexes)
        block_height = sum(line.size * LINE_HEIGHT for line in label)
        widest = max(
            (len(line.text) * line.size * CHAR_WIDTH_FACTOR for line in label),
            default=0.0,
        )
        arrow = "filled" if message.kind == "sync" else "open"
        dashed = message.kind == "reply"
        if message.from_ == message.to:
            points = (
                (source_x + SELF_LOOP_W, row),
                (source_x + SELF_LOOP_W, row + SELF_LOOP_H),
            )
            lines.append(
                SceneLine(
                    source_x,
                    row,
                    source_x,
                    row + SELF_LOOP_H,
                    label=label,
                    arrow=arrow,
                    dashed=dashed,
                    source=message.from_,
                    target=message.to,
                    glued=False,
                    points=points,
                    label_x=source_x + SELF_LOOP_W + 8 + widest / 2,
                    label_y=row + SELF_LOOP_H / 2,
                )
            )
        else:
            gap_left, gap_right = _message_gap(message.from_, message.to, indexes)
            lines.append(
                SceneLine(
                    source_x,
                    row,
                    target_x,
                    row,
                    label=label,
                    arrow=arrow,
                    dashed=dashed,
                    source=message.from_,
                    target=message.to,
                    glued=False,
                    label_x=(gap_left + gap_right) / 2,
                    label_y=row - block_height / 2 - MESSAGE_LABEL_GAP,
                )
            )

    width = participant_x(len(diagram.participants) - 1) + CELL_W + MARGIN
    height = (lifeline_bottom + PARTICIPANT_H if repeat else lifeline_bottom) + MARGIN
    caption_text = diagram_caption(diagram) if caption else None
    if caption_text:
        height += CAPTION_HEIGHT

    scene = Scene(
        width=width,
        height=height,
        frames=frames,
        lines=lines,
        boxes=boxes,
        labels=labels,
        caption=caption_text,
    )
    from docforge.diagrams.legend import with_legend

    return with_legend(scene, diagram)


# Validation


@dataclass(frozen=True)
class SequenceProblem:
    """One rule that a sequence diagram breaks."""

    rule: str
    message: str


def check_sequence(diagram: SequenceDiagram) -> List[SequenceProblem]:
    """Check ids, kinds, references, label wrapping and fragment ranges."""
    problems: List[SequenceProblem] = []
    indexes = participant_index(diagram)

    seen: set = set()
    for participant in diagram.participants:
        if participant.id in seen:
            problems.append(
                SequenceProblem(
                    "diagram_duplicate_id",
                    f"duplicate participant id '{participant.id}'",
                )
            )
        seen.add(participant.id)
        if participant.kind not in PARTICIPANT_KINDS:
            allowed = ", ".join(sorted(PARTICIPANT_KINDS))
            problems.append(
                SequenceProblem(
                    "diagram_kind",
                    f"participant '{participant.id}' has kind '{participant.kind}', "
                    f"which is not allowed for sequence; allowed kinds: {allowed}",
                )
            )
        lines = participant_text(participant)
        text_height = sum(line.size * LINE_HEIGHT for line in lines)
        available = (
            PARTICIPANT_H
            - 2 * TEXT_PAD
            - box_text_inset(
                "can" if participant.kind == "database" else "round", PARTICIPANT_H
            )
        )
        if text_height > available:
            problems.append(
                SequenceProblem(
                    "diagram_text_overflow",
                    f"participant '{participant.id}' text needs {text_height:.1f} pt, "
                    f"but only {available:.1f} pt fit in the box",
                )
            )

    for message in diagram.messages:
        for participant_id in (message.from_, message.to):
            if participant_id not in indexes:
                problems.append(
                    SequenceProblem(
                        "diagram_unknown_reference",
                        f"message '{message.from_}' -> '{message.to}' names unknown "
                        f"participant '{participant_id}'",
                    )
                )
        if message.from_ not in indexes or message.to not in indexes:
            continue
        lines = message_label_lines(message, indexes)
        if len(lines) > MAX_MESSAGE_LINES:
            problems.append(
                SequenceProblem(
                    "diagram_text_overflow",
                    f"message '{message.from_}' -> '{message.to}' label needs "
                    f"{len(lines)} lines, but at most {MAX_MESSAGE_LINES} fit above the arrow",
                )
            )

    count = len(diagram.messages)
    valid = _valid_fragments(diagram)
    for index, fragment in enumerate(diagram.fragments):
        if not (1 <= fragment.first <= fragment.last <= count):
            problems.append(
                SequenceProblem(
                    "diagram_fragment",
                    f"fragment '{fragment.kind} {fragment.label}' covers messages "
                    f"{fragment.first} to {fragment.last}, outside 1..{count}",
                )
            )

    for position, (first_index, first) in enumerate(valid):
        for second_index, second in valid[position + 1 :]:
            overlap = first.first <= second.last and second.first <= first.last
            if not overlap:
                continue
            if _fragment_contains(first, first_index, second, second_index):
                continue
            if _fragment_contains(second, second_index, first, first_index):
                continue
            problems.append(
                SequenceProblem(
                    "diagram_fragment",
                    f"fragments '{first.kind} {first.label}' and '{second.kind} {second.label}' "
                    "partially overlap; nest one inside the other or separate them",
                )
            )
    return problems


# YAML and visible text


def sequence_to_yaml(diagram: SequenceDiagram) -> str:
    """Serialise a sequence diagram in the stable key order of the other types."""
    data: Dict[str, object] = {"type": diagram.type}
    if diagram.title:
        data["title"] = diagram.title
    if getattr(diagram, "style", None):
        data["style"] = diagram.style
    if diagram.legend:
        data["legend"] = diagram.legend
    if diagram.orientation != "auto":
        data["orientation"] = diagram.orientation
    participants: List[Dict[str, object]] = []
    for participant in diagram.participants:
        item: Dict[str, object] = {
            "id": participant.id,
            "kind": participant.kind,
            "label": participant.label,
        }
        if participant.technology:
            item["technology"] = participant.technology
        if participant.external:
            item["external"] = True
        participants.append(item)
    data["participants"] = participants
    messages: List[Dict[str, object]] = []
    for message in diagram.messages:
        item = {
            "from": message.from_,
            "to": message.to,
            "label": message.label,
        }
        if message.technology:
            item["technology"] = message.technology
        if message.kind != "sync":
            item["kind"] = message.kind
        messages.append(item)
    data["messages"] = messages
    if diagram.fragments:
        data["fragments"] = [
            {
                "kind": fragment.kind,
                "label": fragment.label,
                "first": fragment.first,
                "last": fragment.last,
            }
            for fragment in diagram.fragments
        ]
    return dump_yaml(data)


def sequence_visible_text(diagram: SequenceDiagram) -> List[str]:
    """Everything a reader sees in a sequence diagram, for the evidence check."""
    texts: List[str] = []
    if diagram.title:
        texts.append(diagram.title)
    for participant in diagram.participants:
        texts.append(participant.label)
        if participant.technology:
            texts.append(f"[{participant.technology}]")
    for message in diagram.messages:
        texts.append(message.label)
        if message.technology:
            texts.append(f"[{message.technology}]")
    for fragment in diagram.fragments:
        texts.append(fragment.label)
    return texts
