"""Parse ```diagram fenced blocks into a validated diagram model.

A diagram is YAML text inside a fenced code block whose info string is
``diagram``. Phase 1 supports the C4 context and container diagrams. The model
forbids unknown fields, with a "did you mean" hint for a near miss.
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass
from typing import Dict, List, Literal, Optional, Tuple, Union

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PrivateAttr,
    ValidationError,
    field_validator,
    model_validator,
)

from docforge.diagrams.icon_ids import ICON_FIELD_PATTERN

DIAGRAM_TYPES = ("c4-context", "c4-container", "c4-component", "deployment", "sequence")
ALLOWED_KINDS = {
    "c4-context": frozenset({"person", "system"}),
    "c4-container": frozenset({"person", "system", "container", "database", "queue"}),
    "c4-component": frozenset(
        {"person", "system", "container", "component", "database", "queue"}
    ),
}
ELEMENT_ID_PATTERN = r"^[a-z][a-z0-9_-]*$"
DIAGRAM_LAYOUTS = ("grid", "auto")
DIAGRAM_DIRECTIONS = ("TB", "LR")
DIAGRAM_ORIENTATIONS = ("auto", "portrait", "landscape")
ELEMENT_SIZES = ("small", "normal", "wide")
RELATION_LABEL_MODES = ("shown", "hidden", "technology")
DIAGRAM_KEYS = ("bottom", "top-left", "right")
# How much air a grid diagram keeps between its tracks (phase 15 R4).
DIAGRAM_SPACINGS = ("compact", "normal", "wide")
SPACING_SCALES = {"compact": 0.7, "normal": 1.0, "wide": 1.6, "auto": 0.7}
# Whether a diagram grows its track gaps to use a slide region (phase 15 R4).
DIAGRAM_FITS = ("region", "none")
LINE_TONES = ("accent", "warning", "positive", "critical", "muted", "ink")
LINE_DASHES = ("solid", "dashed", "dotted")
ELEMENT_TYPE_NAMES = {
    "person": "Person",
    "system": "Software System",
    "container": "Container",
    "component": "Component",
    "database": "Database",
    "queue": "Queue",
}

# C4 notation: containers and components may carry one of these icons.
ELEMENT_SHAPES = ("web-browser", "mobile-app", "folder", "bucket", "terminal")
ELEMENT_SHAPE_NAMES = {
    "web-browser": "Web browser",
    "mobile-app": "Mobile app",
    "folder": "Folder",
    "bucket": "Bucket",
    "terminal": "Terminal",
}
BOUNDARY_KINDS = ("enterprise", "system", "container")
# The boundary type a diagram assumes when the author does not name one.
BOUNDARY_KIND_DEFAULTS = {
    "c4-container": "system",
    "c4-component": "container",
}
BOUNDARY_KIND_NAMES = {
    "enterprise": "[Enterprise]",
    "system": "[Software System]",
    "container": "[Container]",
}
# The C4 type word that opens a caption, such as "Container diagram".
DIAGRAM_TYPE_NAMES = {
    "c4-context": "System Context",
    "c4-container": "Container",
    "c4-component": "Component",
    "deployment": "Deployment",
    "sequence": "Sequence",
    "swimlane": "Swimlane",
    "dataflow": "Data flow",
    "capability-map": "Capability map",
    "units": "Units",
    "context-map": "Context map",
    "layered-view": "Layered view",
    "value-stream": "Value stream",
    "class-diagram": "Class",
    "er-diagram": "Entity-relationship",
    "state-machine": "State machine",
    "module-dependencies": "Module dependencies",
}

_FENCE_ANY = re.compile(r"^(?P<indent>[ \t]*)(?P<fence>`{3,}|~{3,})(?P<info>.*)$")

# A release name as the vendor writes it: V25, 2026-11, legacy-2026-11.
_ICON_RELEASE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_ICON_PACK = re.compile(r"^[a-z0-9-]+$")


def validate_icon_pins(value):
    """Check the diagram-level ``icons`` pins: pack -> release.

    Unknown packs are harmless on their own (a pin only matters when an icon
    uses it), so this checks the shape, not whether the pack exists.
    """
    if value is None:
        return None
    cleaned = {}
    for pack, release in value.items():
        if not isinstance(pack, str) or not _ICON_PACK.fullmatch(pack):
            raise ValueError(f"icon pack '{pack}' must be lower case letters, digits or '-'")
        if not isinstance(release, str) or not _ICON_RELEASE.fullmatch(release):
            raise ValueError(
                f"release for icon pack '{pack}' must be a name such as V25 or 2026-11"
            )
        cleaned[pack] = release
    return cleaned


class DiagramError(ValueError):
    """A diagram cannot be used as written; the message is meant for the end user."""


def validate_track_gaps(value: Dict[int, float]) -> Dict[int, float]:
    """Check a ``row_gaps``/``column_gaps`` map: non-negative points per track."""
    if value is None:
        return {}
    cleaned: Dict[int, float] = {}
    for track, extra in value.items():
        if not isinstance(track, int) or isinstance(track, bool) or track < 0:
            raise ValueError("a gap names a zero-based row or column number")
        amount = float(extra)
        if amount < 0:
            raise ValueError("a gap must be zero or more points")
        cleaned[track] = amount
    return cleaned


def validate_frame_tracks(value: Optional[List[int]]) -> Optional[List[int]]:
    """Check a frame's ``columns``/``rows`` range: two non-negative track numbers."""
    if value is None:
        return None
    if len(value) != 2:
        raise ValueError("must name two numbers: the first and the last track")
    first, last = value
    if first < 0 or last < 0:
        raise ValueError("must name zero-based non-negative track numbers")
    if last < first:
        raise ValueError("the last track must not come before the first")
    return value


def track_span(value: Optional[List[int]]) -> Optional[Tuple[int, int]]:
    """The ``(first, last)`` tracks a frame declares on one axis, or None."""
    if not value:
        return None
    return int(value[0]), int(value[1])


class Element(BaseModel):
    """One person, system, container, database or queue in the diagram."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., pattern=ELEMENT_ID_PATTERN)
    kind: str
    label: str = Field(..., min_length=1)
    technology: Optional[str] = None
    description: Optional[str] = None
    external: bool = False
    shape: Optional[Literal["web-browser", "mobile-app", "folder", "bucket", "terminal"]] = None
    # ``<pack>/<name>``, such as ``azure/kubernetes-services``, or ``none`` to
    # opt out of the diagram's icon theme. The icon is data; whether it is
    # drawn is up to the style (phase 10d).
    icon: Optional[str] = Field(None, pattern=ICON_FIELD_PATTERN)
    at: Optional[List[int]] = Field(None, min_length=2, max_length=2)
    # A compact or wide box; ``normal`` keeps the historical cell.
    size: Literal["small", "normal", "wide"] = "normal"
    # The block of cells the element covers, as [rows, columns].
    span: List[int] = Field(default_factory=lambda: [1, 1], min_length=2, max_length=2)
    # Where the element sits in the flow when the tool places it (phase 16 R1);
    # without it the role is inferred from the relations.
    role: Optional[Literal["input", "main", "support", "external"]] = None

    @field_validator("at")
    @classmethod
    def _non_negative(cls, value: Optional[List[int]]) -> Optional[List[int]]:
        if value is not None and any(coordinate < 0 for coordinate in value):
            raise ValueError("must be zero-based non-negative integers")
        return value

    @field_validator("span")
    @classmethod
    def _positive_span(cls, value: List[int]) -> List[int]:
        if any(count < 1 for count in value):
            raise ValueError("must be at least 1 row and 1 column")
        return value


class LineKind(BaseModel):
    """One entry of a diagram's ``lines`` map: a coloured, named line kind.

    ``dash`` is the drawn pattern; ``dashed: true`` is the phase 13 spelling and
    means ``dash: dashed``. ``tone: ink`` is a near-black line that reads as a
    hand-drawn ink stroke next to the grey default relation line.
    """

    model_config = ConfigDict(extra="forbid")

    label: str = Field(..., min_length=1)
    tone: Literal["accent", "warning", "positive", "critical", "muted", "ink"] = "muted"
    dashed: bool = False
    dash: Optional[Literal["solid", "dashed", "dotted"]] = None

    @model_validator(mode="after")
    def _resolve_dash(self) -> "LineKind":
        if self.dash is None:
            self.dash = "dashed" if self.dashed else "solid"
        elif self.dashed and self.dash != "dashed":
            raise ValueError(
                "use either 'dashed: true' or 'dash: <pattern>', not both"
            )
        return self

    @property
    def line_dash(self) -> str:
        """The drawn pattern: ``solid``, ``dashed`` or ``dotted``."""
        return self.dash or ("dashed" if self.dashed else "solid")


class Boundary(BaseModel):
    """A dashed frame around one or more elements.

    A boundary may also name another boundary in ``contains`` (a nested
    boundary) in ``c4-container`` and ``c4-component`` diagrams. ``kind`` picks
    the type line drawn under the label.
    """

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., pattern=ELEMENT_ID_PATTERN)
    label: str = Field(..., min_length=1)
    contains: List[str] = Field(..., min_length=1)
    kind: Optional[Literal["enterprise", "system", "container"]] = None
    icon: Optional[str] = Field(None, pattern=ICON_FIELD_PATTERN)
    # The whole grid tracks the frame covers, as [first, last] (phase 15 R6).
    # Without them the frame hugs its members.
    columns: Optional[List[int]] = Field(None, min_length=2, max_length=2)
    rows: Optional[List[int]] = Field(None, min_length=2, max_length=2)

    @field_validator("columns", "rows")
    @classmethod
    def _tracks(cls, value: Optional[List[int]]) -> Optional[List[int]]:
        return validate_frame_tracks(value)


class Relation(BaseModel):
    """A directed arrow between two elements.

    ``bidirectional`` draws one line with an arrowhead at each end. The C4
    convention is one arrow per relationship, labelled from the side that
    initiates it; a two-headed arrow is only for a symmetric relationship where
    neither side calls the other (replication, synchronisation, peer exchange).
    """

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    from_: str = Field(..., alias="from", pattern=ELEMENT_ID_PATTERN)
    to: str = Field(..., pattern=ELEMENT_ID_PATTERN)
    label: str = Field(..., min_length=1)
    technology: Optional[str] = None
    bidirectional: bool = False
    # Cloud style: draw this relation's label as a numbered step marker and
    # explain it in the key under the figure. C4 styles ignore it.
    step: Optional[int] = Field(None, ge=1)
    # A key in the diagram's ``lines`` map: the tone and dash to draw with.
    line: Optional[str] = Field(None, pattern=ELEMENT_ID_PATTERN)
    # With ``relation_labels: technology`` the line carries a small pill with its
    # technology. ``false`` draws no pill; a string overrides the pill's text.
    pill: Optional[Union[bool, str]] = None
    # A minimum length for the line's longest straight run (phase 16 R6).
    length: Optional[Literal["short", "medium", "long"]] = None
    # ``false`` keeps this line out of a bundle (phase 18 R1).
    bundle: bool = True

    @field_validator("pill")
    @classmethod
    def _pill_text(cls, value: Optional[Union[bool, str]]) -> Optional[Union[bool, str]]:
        if isinstance(value, str) and not value.strip():
            raise ValueError("must be false or a non-empty text")
        return value


class Diagram(BaseModel):
    """A complete diagram: its C4 type, title, elements, boundaries and relations."""

    model_config = ConfigDict(extra="forbid")

    id: Optional[str] = None
    type: Literal["c4-context", "c4-container", "c4-component"]
    title: Optional[str] = None
    style: Optional[Literal["classic", "outline", "cloud"]] = None
    layout: Optional[Literal["grid", "auto"]] = None
    direction: Literal["TB", "LR"] = "TB"
    # How an automatic layout places the elements. ``layers`` is the layered
    # placement every earlier release produced; ``flow`` follows the reading
    # direction: sources first, the main line beside them, extras underneath.
    arrange: Literal["layers", "flow"] = "layers"
    legend: Optional[Literal["auto", "none"]] = None
    # Pin one release per icon pack, such as ``{azure: V25}``; without a pin the
    # newest synced release is used and the build records which one.
    icons: Optional[Dict[str, str]] = None
    # Map a ``technology:`` string to an icon through one pack, or a list of
    # packs in priority order. An explicit ``icon:`` always wins.
    icon_theme: Optional[Union[str, List[str]]] = None
    # ``auto`` puts a wide diagram on its own landscape page when that prints
    # its smallest text larger; see diagrams/page.py.
    orientation: Literal["auto", "portrait", "landscape"] = "auto"
    # Whether relation labels and technologies are drawn on the figure. With
    # ``hidden`` they stay in the source for alt text, SVG titles and DOCX/PPTX
    # descriptions, and the gaps shrink to the routing minimum. With
    # ``technology`` only each relation's technology is drawn, in a small pill
    # on the line.
    relation_labels: Literal["shown", "hidden", "technology"] = "shown"
    # Where the key sits: under the figure, or as a block at its top left or its
    # right. ``bottom`` keeps the historical geometry.
    key: Literal["bottom", "top-left", "right", "auto"] = "bottom"
    # Phase 16 R3-R5: the smallest text the diagram must print at on a region,
    # how technology pills are shortened, and a key line naming each port.
    min_text: Optional[float] = Field(None, gt=0, le=40)
    pills: Optional[
        Union[Literal["full", "port", "auto"], List[Literal["port", "auto"]]]
    ] = None
    port_key: bool = False
    # Phase 18: bundled lines, two-way pairs as one line, and the block whose
    # labels and arrow directions this one must agree with.
    bundles: Literal["auto", "none"] = "none"
    merge_reverse: bool = False
    compare_with: Optional[str] = None
    # Diagram metadata the Azure Well-Architected guide asks for, printed after
    # the caption: "· v1.2 · updated 2026-12-02 · Platform team".
    version: Optional[str] = Field(None, min_length=1, max_length=20)
    updated: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    author: Optional[str] = Field(None, min_length=1, max_length=60)
    # ``aa`` darkens any text or fill pair under WCAG AA (contrast.py).
    contrast: Optional[Literal["aa"]] = None
    # Alt text that replaces the generated description (SVG <desc>, Word descr).
    alt: Optional[str] = Field(None, min_length=1, max_length=1000)
    # ``open`` draws open arrowheads, as the AWS conventions prefer.
    arrows: Optional[Literal["open", "filled"]] = None

    @field_validator("version", "updated", mode="before")
    @classmethod
    def _metadata_text(cls, value):
        # YAML reads 2026-12-02 as a date and 1.2 as a number.
        if value is None or isinstance(value, str):
            return value
        if hasattr(value, "isoformat"):
            return value.isoformat()
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return str(value)
        return value
    # How much air the grid keeps between its tracks: ``wide`` multiplies the
    # gaps between tracks and the frame pads (phase 15 R4).
    spacing: Literal["compact", "normal", "wide", "auto"] = "normal"
    # Whether the diagram grows its track gaps to use a slide region. ``None``
    # picks ``region`` for a diagram that uses a phase 13 feature.
    fit: Optional[Literal["region", "none"]] = None
    # Extra room before one grid row or column, in points (phase 15 R5).
    row_gaps: Dict[int, float] = Field(default_factory=dict)
    column_gaps: Dict[int, float] = Field(default_factory=dict)
    # How a frame header is drawn: ``compact`` keeps it inside the top padding
    # (the default once a phase 13 feature is used), ``normal`` keeps the
    # historical band. ``None`` picks one from the other fields.
    frames: Optional[Literal["compact", "normal"]] = None
    # Named line kinds, each drawn in a theme tone and explained in the key.
    lines: Dict[str, LineKind] = Field(default_factory=dict)
    elements: List[Element] = Field(..., min_length=1)
    boundaries: List[Boundary] = Field(default_factory=list)
    relations: List[Relation] = Field(default_factory=list)
    # A diagram translated from another type (a data flow diagram) must not
    # pick up the C4 boundary type defaults of the type it is mapped to.
    _plain_boundaries: bool = PrivateAttr(default=False)
    # Key lines a pill rewrite adds ("Unlabelled lines: HTTPS 443"), phase 16.
    _key_notes: Tuple[str, ...] = PrivateAttr(default=())
    # The diagram uses a phase 16 field, so pills may widen their gaps (R6).
    _room: bool = PrivateAttr(default=False)
    # The author wrote ``direction`` instead of taking the default; the candidate
    # search only tries the transposed direction when they did not.
    _direction_explicit: bool = PrivateAttr(default=False)

    @field_validator("icons")
    @classmethod
    def _icon_pins(cls, value):
        return validate_icon_pins(value)

    @field_validator("row_gaps", "column_gaps")
    @classmethod
    def _track_gaps(cls, value):
        return validate_track_gaps(value)

    @field_validator("lines")
    @classmethod
    def _line_keys(cls, value):
        pattern = re.compile(ELEMENT_ID_PATTERN)
        for key in value:
            if not pattern.fullmatch(key):
                raise ValueError(
                    f"line key '{key}' must start with a letter and use lower case "
                    "letters, digits, '-' or '_'"
                )
        return value

    @property
    def allowed_kinds(self) -> frozenset[str]:
        return ALLOWED_KINDS[self.type]

    def element_by_id(self, element_id: str) -> Optional[Element]:
        return next((element for element in self.elements if element.id == element_id), None)

    def boundary_elements(self, boundary: Boundary) -> List[Element]:
        return [element for element in self.elements if element.id in boundary.contains]


def layout_mode(diagram: Diagram) -> Optional[str]:
    """How the elements are placed: ``grid``, ``auto``, or None when they are mixed."""
    placed = [element.at is not None for element in diagram.elements]
    if diagram.layout == "auto":
        return None if any(placed) else "auto"
    if diagram.layout == "grid":
        return "grid" if all(placed) else None
    if all(placed):
        return "grid"
    if any(placed):
        return None
    return "auto"


def layout_mixed_message(diagram: Diagram) -> str:
    """Why a diagram's ``layout`` and ``at`` fields cannot be used together."""
    missing = next((element.id for element in diagram.elements if element.at is None), None)
    extra = next((element.id for element in diagram.elements if element.at is not None), None)
    if diagram.layout == "auto":
        return (
            f"layout is 'auto', so no element may have 'at'; remove 'at' from '{extra}' "
            "or set layout: grid and place every element"
        )
    if diagram.layout == "grid":
        return (
            f"layout is 'grid', so every element needs 'at'; '{missing}' has none "
            "(use layout: auto to place the elements automatically)"
        )
    return (
        "some elements have 'at' and others do not; give every element an 'at' "
        "or set layout: auto to place them automatically"
    )


def element_span(element) -> Tuple[int, int]:
    """The element's ``[rows, columns]`` block, with the default of one cell."""
    span = getattr(element, "span", None) or [1, 1]
    return int(span[0]), int(span[1])


def element_block(element) -> Tuple[int, int, int, int]:
    """The inclusive cell block ``(first_row, first_column, last_row, last_column)``."""
    rows, columns = element_span(element)
    row, column = element.at[0], element.at[1]
    return row, column, row + rows - 1, column + columns - 1


def _blocks_intersect(
    first: Tuple[int, int, int, int], second: Tuple[int, int, int, int]
) -> bool:
    return not (
        first[2] < second[0]
        or second[2] < first[0]
        or first[3] < second[1]
        or second[3] < first[1]
    )


def _cells_text(block: Tuple[int, int, int, int]) -> str:
    first_row, first_column, last_row, last_column = block
    if first_row == last_row and first_column == last_column:
        return f"[{first_row}, {first_column}]"
    return f"[{first_row}, {first_column}] to [{last_row}, {last_column}]"


def diagram_frames(diagram) -> Dict[str, object]:
    """The frames of a diagram: C4 boundaries or deployment nodes, by id."""
    entries = getattr(diagram, "nodes", None)
    if entries is None:
        entries = getattr(diagram, "boundaries", ())
    return {entry.id: entry for entry in entries}


def frame_members(
    container_id: str,
    containers: Dict[str, object],
    element_ids: frozenset,
    stack: frozenset = frozenset(),
) -> Tuple[str, ...]:
    container = containers.get(container_id)
    if container is None or container_id in stack:
        return ()
    found: List[str] = []
    for member in container.contains:
        if member in element_ids:
            found.append(member)
        elif member in containers:
            found.extend(
                frame_members(member, containers, element_ids, stack | {container_id})
            )
    return tuple(dict.fromkeys(found))


def validate_spans(diagram) -> None:
    """Refuse overlapping blocks and a spanning block that crosses a foreign frame.

    Only a diagram that actually uses a span is checked, so every existing
    diagram keeps its own validation and error messages.
    """
    if not hasattr(diagram, "elements"):
        return
    spanning = [
        element for element in diagram.elements if element_span(element) != (1, 1)
    ]
    if not spanning:
        return
    for element in spanning:
        if element.at is None:
            raise DiagramError(
                f"element '{element.id}' has a span but no 'at'; place it on a grid "
                "or remove the span"
            )

    elements = list(diagram.elements)
    # An element without ``at`` is judged by the mixed-layout check, not here:
    # this pass only compares blocks that exist.
    placed = [element for element in elements if element.at is not None]
    for index, first in enumerate(placed):
        first_block = element_block(first)
        for second in placed[index + 1 :]:
            second_block = element_block(second)
            if _blocks_intersect(first_block, second_block):
                raise DiagramError(
                    f"elements '{first.id}' and '{second.id}' overlap: "
                    f"'{first.id}' covers cells {_cells_text(first_block)} and "
                    f"'{second.id}' covers cells {_cells_text(second_block)}"
                )

    containers = diagram_frames(diagram)
    if not containers:
        return
    element_ids = frozenset(element.id for element in elements)
    for container in containers.values():
        members = set(frame_members(container.id, containers, element_ids))
        member_blocks = [
            element_block(element)
            for element in placed
            if element.id in members
        ]
        if not member_blocks:
            continue
        frame_block = (
            min(block[0] for block in member_blocks),
            min(block[1] for block in member_blocks),
            max(block[2] for block in member_blocks),
            max(block[3] for block in member_blocks),
        )
        for element in spanning:
            if element.id in members or element.at is None:
                continue
            block = element_block(element)
            if _blocks_intersect(frame_block, block):
                raise DiagramError(
                    f"element '{element.id}' covers cells {_cells_text(block)}, which "
                    f"crosses frame '{container.id}' covering cells "
                    f"{_cells_text(frame_block)} but not containing it"
                )


def validate_line_kinds(diagram) -> None:
    """Every ``line:`` reference must name a key of the diagram's ``lines``."""
    if not hasattr(diagram, "elements"):
        return
    lines = getattr(diagram, "lines", None) or {}
    for relation in getattr(diagram, "relations", ()):
        key = getattr(relation, "line", None)
        if key and key not in lines:
            raise DiagramError(
                f"relation '{relation.from_}' -> '{relation.to}' uses unknown line "
                f"'{key}'; define it under 'lines'"
            )


def frame_tracks(diagram) -> Dict[str, Tuple[Tuple[int, int], Tuple[int, int]]]:
    """The grid tracks each frame declares, as (rows, columns) ranges.

    Only a frame that says ``columns:`` or ``rows:`` is listed. The axis it does
    not declare is answered by its members.
    """
    found: Dict[str, Tuple[Tuple[int, int], Tuple[int, int]]] = {}
    for frame in diagram_frames(diagram).values():
        columns = track_span(getattr(frame, "columns", None))
        rows = track_span(getattr(frame, "rows", None))
        if columns is not None or rows is not None:
            found[frame.id] = (rows or (0, 0), columns or (0, 0))
    return found


def validate_frame_extents(diagram) -> None:
    """A frame extended with ``columns:``/``rows:`` must still hold its members.

    The declared range widens the frame; an element of the frame outside that
    range would be drawn outside its own frame, so the diagram is refused with a
    message naming both.
    """
    declared = frame_tracks(diagram)
    if not declared or not hasattr(diagram, "elements"):
        return
    containers = diagram_frames(diagram)
    element_ids = frozenset(element.id for element in diagram.elements)
    elements = {element.id: element for element in diagram.elements}
    for frame_id, (row_range, column_range) in declared.items():
        frame = containers.get(frame_id)
        members = frame_members(frame_id, containers, element_ids)
        for member_id in members:
            block = element_block(elements[member_id])
            if getattr(frame, "columns", None) is not None:
                if block[1] < column_range[0] or block[3] > column_range[1]:
                    raise DiagramError(
                        f"frame '{frame_id}' declares columns "
                        f"[{column_range[0]}, {column_range[1]}] but its member "
                        f"'{member_id}' sits in column {block[1]}"
                        + (f" to {block[3]}" if block[3] != block[1] else "")
                        + "; widen the range or move the element"
                    )
            if getattr(frame, "rows", None) is not None:
                if block[0] < row_range[0] or block[2] > row_range[1]:
                    raise DiagramError(
                        f"frame '{frame_id}' declares rows "
                        f"[{row_range[0]}, {row_range[1]}] but its member "
                        f"'{member_id}' sits in row {block[0]}"
                        + (f" to {block[2]}" if block[2] != block[0] else "")
                        + "; widen the range or move the element"
                    )



def _element_yaml(element: Element) -> Dict[str, object]:
    data: Dict[str, object] = {"id": element.id, "kind": element.kind, "label": element.label}
    if element.technology:
        data["technology"] = element.technology
    if element.description:
        data["description"] = element.description
    if element.external:
        data["external"] = True
    if element.shape:
        data["shape"] = element.shape
    if element.icon:
        data["icon"] = element.icon
    if element.at is not None:
        data["at"] = list(element.at)
    if getattr(element, "size", "normal") != "normal":
        data["size"] = element.size
    if list(getattr(element, "span", [1, 1])) != [1, 1]:
        data["span"] = list(element.span)
    if getattr(element, "role", None):
        data["role"] = element.role
    return data


def diagram_caption(diagram) -> str:
    """The caption C4 asks for: the diagram type and its scope.

    The caption is ``<Type> diagram: <title>``. A title that already opens with
    the type words is used as written, so the type is never repeated. Without a
    title, the caption is only the type.
    """
    name = DIAGRAM_TYPE_NAMES.get(getattr(diagram, "type", ""), "Diagram")
    title = (getattr(diagram, "title", None) or "").strip()
    if not title:
        caption = f"{name} diagram"
    elif re.match(rf"^(?:C4\s+)?{re.escape(name)}\b", title, re.IGNORECASE):
        caption = title
    else:
        caption = f"{name} diagram: {title}"
    return caption + diagram_metadata_suffix(diagram)


def diagram_metadata_suffix(diagram) -> str:
    """" · v1.2 · updated 2026-12-02 · Platform team", or "" with no metadata."""
    parts = []
    if getattr(diagram, "version", None):
        parts.append(f"v{diagram.version.lstrip('vV')}")
    if getattr(diagram, "updated", None):
        parts.append(f"updated {diagram.updated}")
    if getattr(diagram, "author", None):
        parts.append(diagram.author)
    return "".join(f" · {part}" for part in parts)


class _DiagramDumper(yaml.SafeDumper):
    """Block mappings, flow lists, indented sequences: the hand-written style."""

    def increase_indent(self, flow: bool = False, indentless: bool = False):
        return super().increase_indent(flow, False)


def _represent_scalar_sequence(dumper: yaml.SafeDumper, data: list):
    flow = all(not isinstance(item, (dict, list)) for item in data)
    return dumper.represent_sequence("tag:yaml.org,2002:seq", data, flow_style=flow)


_DiagramDumper.add_representer(list, _represent_scalar_sequence)


def dump_yaml(data: Dict[str, object]) -> str:
    """Serialise a diagram mapping in the same stable style as ``diagram_to_yaml``."""
    return yaml.dump(
        data,
        Dumper=_DiagramDumper,
        sort_keys=False,
        allow_unicode=True,
        default_flow_style=False,
        width=1000,
    )


def line_kind_yaml(kind: LineKind) -> Dict[str, object]:
    """One named line kind in the documented key order."""
    data: Dict[str, object] = {"label": kind.label, "tone": kind.tone}
    if kind.dash == "dashed":
        # The phase 13 spelling, so an existing draft round-trips unchanged.
        data["dashed"] = True
    elif kind.dash and kind.dash != "solid":
        data["dash"] = kind.dash
    return data


def relation_yaml(relation: Relation) -> Dict[str, object]:
    """One relation in the documented key order, with the optional fields last."""
    data: Dict[str, object] = {
        "from": relation.from_,
        "to": relation.to,
        "label": relation.label,
    }
    if relation.technology:
        data["technology"] = relation.technology
    if relation.bidirectional:
        data["bidirectional"] = True
    if relation.step is not None:
        data["step"] = relation.step
    if getattr(relation, "line", None):
        data["line"] = relation.line
    if getattr(relation, "pill", None) is not None:
        data["pill"] = relation.pill
    if getattr(relation, "length", None):
        data["length"] = relation.length
    if getattr(relation, "bundle", True) is False:
        data["bundle"] = False
    return data


def diagram_to_yaml(diagram: Diagram, include_layout: bool = True) -> str:
    """Serialise a diagram as YAML, in a stable key order.

    Pass ``include_layout=False`` to freeze an automatic layout: the ``layout``
    and ``direction`` fields are dropped and the filled-in ``at`` values remain.
    """
    from docforge.diagrams.deployment import DeploymentDiagram, deployment_to_yaml
    from docforge.diagrams.extended5 import EXTENDED_TYPES, extended_to_yaml
    from docforge.diagrams.sequence import SequenceDiagram, sequence_to_yaml

    if isinstance(diagram, DeploymentDiagram):
        return deployment_to_yaml(diagram, include_layout)
    if isinstance(diagram, SequenceDiagram):
        return sequence_to_yaml(diagram)
    if diagram.type in EXTENDED_TYPES:
        return extended_to_yaml(diagram, include_layout)

    data: Dict[str, object] = {"type": diagram.type}
    if diagram.title:
        data["title"] = diagram.title
    if getattr(diagram, "style", None):
        data["style"] = diagram.style
    if getattr(diagram, "icons", None):
        data["icons"] = dict(sorted(diagram.icons.items()))
    if getattr(diagram, "icon_theme", None):
        data["icon_theme"] = (
            list(diagram.icon_theme)
            if isinstance(diagram.icon_theme, (list, tuple))
            else diagram.icon_theme
        )
    if include_layout:
        data["layout"] = diagram.layout or layout_mode(diagram) or "auto"
        if diagram.direction != "TB":
            data["direction"] = diagram.direction
        if getattr(diagram, "arrange", "layers") != "layers":
            data["arrange"] = diagram.arrange
    if diagram.legend:
        data["legend"] = diagram.legend
    if diagram.orientation != "auto":
        data["orientation"] = diagram.orientation
    if getattr(diagram, "relation_labels", "shown") != "shown":
        data["relation_labels"] = diagram.relation_labels
    if getattr(diagram, "key", "bottom") != "bottom":
        data["key"] = diagram.key
    if getattr(diagram, "min_text", None) is not None:
        data["min_text"] = diagram.min_text
    if getattr(diagram, "pills", None) is not None:
        data["pills"] = (
            list(diagram.pills) if isinstance(diagram.pills, list) else diagram.pills
        )
    if getattr(diagram, "port_key", False):
        data["port_key"] = True
    if getattr(diagram, "bundles", "none") != "none":
        data["bundles"] = diagram.bundles
    if getattr(diagram, "merge_reverse", False):
        data["merge_reverse"] = True
    if getattr(diagram, "compare_with", None):
        data["compare_with"] = diagram.compare_with
    for name in ("version", "updated", "author", "contrast", "alt", "arrows"):
        if getattr(diagram, name, None):
            data[name] = getattr(diagram, name)
    if getattr(diagram, "spacing", "normal") != "normal":
        data["spacing"] = diagram.spacing
    if getattr(diagram, "fit", None):
        data["fit"] = diagram.fit
    if getattr(diagram, "row_gaps", None):
        data["row_gaps"] = {row: value for row, value in sorted(diagram.row_gaps.items())}
    if getattr(diagram, "column_gaps", None):
        data["column_gaps"] = {
            column: value for column, value in sorted(diagram.column_gaps.items())
        }
    if getattr(diagram, "frames", None):
        data["frames"] = diagram.frames
    if getattr(diagram, "lines", None):
        data["lines"] = {
            key: line_kind_yaml(kind) for key, kind in diagram.lines.items()
        }
    data["elements"] = [_element_yaml(element) for element in diagram.elements]
    if diagram.boundaries:
        data["boundaries"] = [
            {
                "id": boundary.id,
                "label": boundary.label,
                "contains": list(boundary.contains),
                **({"kind": boundary.kind} if boundary.kind else {}),
                **({"icon": boundary.icon} if boundary.icon else {}),
                **(
                    {"columns": list(boundary.columns)}
                    if getattr(boundary, "columns", None)
                    else {}
                ),
                **(
                    {"rows": list(boundary.rows)}
                    if getattr(boundary, "rows", None)
                    else {}
                ),
            }
            for boundary in diagram.boundaries
        ]
    if diagram.relations:
        data["relations"] = [relation_yaml(relation) for relation in diagram.relations]
    return dump_yaml(data)


@dataclass(frozen=True)
class DiagramBlock:
    """One fenced diagram block found in a Markdown body."""

    index: int  # zero-based position in the document
    source: str  # the YAML body without the fences
    line: int  # 1-based line number of the opening fence
    start: int  # character offset of the opening fence
    end: int  # character offset just past the closing fence


_MODELS: Dict[str, type[BaseModel]] = {
    "": Diagram,
    "elements": Element,
    "boundaries": Boundary,
    "relations": Relation,
}


# The list that holds the arrows of each type, and why a two-headed arrow cannot
# be one of them. A C4 and a deployment diagram accept the field itself.
_BIDIRECTIONAL_REJECTIONS = {
    "sequence": (
        "messages",
        "a sequence arrow is one message; draw the reply as its own message",
    ),
    "swimlane": (
        "flows",
        "a swimlane flow is one hand-off; draw the return as a second flow",
    ),
    "dataflow": (
        "relations",
        "a data flow is named in the direction it travels; draw the return as a "
        "second flow",
    ),
}


def _reject_unsupported_bidirectional(data: Dict[str, object]) -> None:
    """Refuse a two-headed arrow where the notation has no room for one.

    The field is read before the model so the author gets the reason instead of
    an "unknown field" hint from a model that has no such field.
    """
    diagram_type = data.get("type")
    rejection = _BIDIRECTIONAL_REJECTIONS.get(diagram_type) if isinstance(diagram_type, str) else None
    if rejection is None:
        return
    field_name, hint = rejection
    entries = data.get(field_name) or []
    if not isinstance(entries, list):
        return
    for entry in entries:
        if isinstance(entry, dict) and entry.get("bidirectional"):
            source = entry.get("from", "?")
            target = entry.get("to", "?")
            raise DiagramError(
                f"relation '{source}' -> '{target}': 'bidirectional' is not available "
                f"in a {diagram_type} diagram; {hint}"
            )


def _model_for(
    location: Tuple[object, ...],
    models: Optional[Dict[str, type[BaseModel]]] = None,
) -> type[BaseModel]:
    """The model that holds a field, for the "did you mean" hint.

    ``models`` is a new type's own map (swimlane, dataflow); without it the C4
    lists and the phase 4 deployment and sequence lists are resolved here.
    """
    if models is not None:
        if location and isinstance(location[0], str) and location[0] in models:
            return models[location[0]]
        return models.get("", Diagram)
    if location and isinstance(location[0], str):
        if location[0] in _MODELS:
            return _MODELS[location[0]]
        if location[0] == "nodes":
            from docforge.diagrams.deployment import DeploymentNode

            return DeploymentNode
        if location[0] in ("participants", "messages", "fragments"):
            from docforge.diagrams.sequence import Fragment, Message, Participant

            return {
                "participants": Participant,
                "messages": Message,
                "fragments": Fragment,
            }[location[0]]
    return Diagram


def describe_validation_errors(
    error: ValidationError,
    models: Optional[Dict[str, type[BaseModel]]] = None,
) -> str:
    """Turn pydantic errors into the messages the author reads, with field hints.

    ``models`` maps a top-level field or ``""`` to the model it holds, so a new
    diagram type can reuse the "did you mean" hint for its own lists.
    """
    problems: List[str] = []
    for item in error.errors():
        location = tuple(item["loc"])
        field = ".".join(str(part) for part in location)
        if item["type"] == "extra_forbidden":
            model = _model_for(location, models)
            close = [
                name
                for name in difflib.get_close_matches(str(location[-1]), list(model.model_fields), n=2)
                if name != str(location[-1])
            ][:1]
            hint = f" (did you mean '{close[0]}'?)" if close else ""
            problems.append(f"unknown field '{field}'{hint}")
        else:
            problems.append(f"{field}: {item['msg']}")
    return "; ".join(problems)


CLOUD_STYLE_TYPES = frozenset({"c4-context", "c4-container", "deployment"})


def _reject_cloud_for_unsupported_type(diagram) -> None:
    """``style: cloud`` draws only the types whose elements are icons and frames."""
    if getattr(diagram, "style", None) != "cloud":
        return
    diagram_type = getattr(diagram, "type", "")
    if diagram_type not in CLOUD_STYLE_TYPES:
        supported = ", ".join(sorted(CLOUD_STYLE_TYPES))
        raise DiagramError(
            f"style 'cloud' is not available for a {diagram_type} diagram; "
            f"use 'classic' or 'outline', or draw one of: {supported}"
        )


def _reject_frames_for_unsupported_type(diagram) -> None:
    """``frames:`` shapes a deployment header or a cloud-style frame.

    A C4 diagram drawn in the classic or outline style has no header band to
    compact, so accepting the field would silently do nothing (phase 14
    review 3).
    """
    if not getattr(diagram, "frames", None):
        return
    if getattr(diagram, "type", "") == "deployment":
        return
    if getattr(diagram, "style", None) == "cloud":
        return
    raise DiagramError(
        "`frames:` is only used by deployment diagrams and by the cloud style; "
        "remove it or draw a deployment diagram"
    )


def parse_diagram(source: str) -> Diagram:
    """Parse and validate one diagram's YAML body."""
    try:
        data = yaml.safe_load(source) if source.strip() else None
    except yaml.YAMLError as error:
        raise DiagramError(f"Invalid YAML: {error}") from error

    if data is None:
        raise DiagramError("The diagram is empty; it needs at least one element.")
    if not isinstance(data, dict):
        raise DiagramError("A diagram must be a YAML mapping of fields to values.")

    _reject_unsupported_bidirectional(data)

    infra_notes = ()
    infra_view = None
    if data.get("type") == "infra-model":
        # Phase 17: a model draws nothing; it feeds the views.
        from docforge.diagrams.infra import parse_model, register_model_source

        model = parse_model(data)
        register_model_source(source)
        return model
    if data.get("type") == "deployment" and "model" in data:
        from docforge.diagrams.infra import expand_view

        infra_view = dict(data)
        data, infra_notes = expand_view(data)

    from docforge.diagrams.extended5 import EXTENDED_TYPES, validate_extended

    if isinstance(data.get("type"), str) and data["type"] in EXTENDED_TYPES:
        diagram = validate_extended(data)
        _reject_cloud_for_unsupported_type(diagram)
        return diagram

    try:
        from docforge.diagrams.deployment import DeploymentDiagram
        from docforge.diagrams.sequence import SequenceDiagram

        model: type[BaseModel]
        if data.get("type") == "deployment":
            model = DeploymentDiagram
        elif data.get("type") == "sequence":
            model = SequenceDiagram
        else:
            model = Diagram
        diagram = model.model_validate(data)
        diagram._direction_explicit = "direction" in data
        if infra_notes:
            diagram._infra_notes = tuple(infra_notes)
        if isinstance(diagram, (Diagram, DeploymentDiagram)):
            from docforge.diagrams.placement import complete_grid

            diagram = complete_grid(diagram)
            if infra_view is not None:
                from docforge.diagrams.infra import stable_view

                diagram = stable_view(diagram, infra_view)
        validate_line_kinds(diagram)
        validate_spans(diagram)
        validate_frame_extents(diagram)
        _reject_cloud_for_unsupported_type(diagram)
        _reject_frames_for_unsupported_type(diagram)
        return diagram
    except ValidationError as error:
        raise DiagramError(describe_validation_errors(error)) from error


def _closing_fence(line: str, character: str, minimum: int) -> bool:
    stripped = line.strip()
    return (
        len(stripped) >= minimum
        and stripped
        and set(stripped) == {character}
    )


_FRONTMATTER = re.compile(r"^---[ \t]*\r?\n(?P<body>.*?)\r?\n---[ \t]*(?:\r?\n|$)", re.DOTALL)


def draft_diagram_style(text: str) -> Optional[str]:
    """The ``diagram_style`` front-matter value of a draft, or None.

    Used by ``docforge diagram`` to honour a document-wide default without a
    full draft parse. An unknown value is returned as written, so the caller can
    reject it with the same message the front-matter model uses.
    """
    value = _frontmatter_value(text, "diagram_style")
    return value if isinstance(value, str) else None


def draft_icon_theme(text: str):
    """The ``icon_theme`` front-matter value of a draft, or None.

    Accepts one pack name or a list in priority order. A malformed value is
    returned as written so the caller can reject it.
    """
    return _frontmatter_value(text, "icon_theme")


def _frontmatter_value(text: str, key: str):
    match = _FRONTMATTER.match(text)
    if match is None:
        return None
    try:
        data = yaml.safe_load(match.group("body"))
    except yaml.YAMLError:
        return None
    return data.get(key) if isinstance(data, dict) else None


def find_diagram_blocks(markdown: str) -> List[DiagramBlock]:
    """Return every ```diagram (or ~~~diagram) block, with the opening fence line."""
    lines = markdown.splitlines(keepends=True)
    offsets: List[int] = []
    position = 0
    for line in lines:
        offsets.append(position)
        position += len(line)
    offsets.append(position)

    blocks: List[DiagramBlock] = []
    index = 0
    line_number = 0
    while line_number < len(lines):
        opening = _FENCE_ANY.match(lines[line_number].rstrip("\r\n"))
        if opening is None:
            line_number += 1
            continue

        fence = opening.group("fence")
        character = fence[0]
        info = opening.group("info").strip().lower()
        indent = len(opening.group("indent").expandtabs(4))
        close = line_number + 1
        while close < len(lines) and not _closing_fence(lines[close].rstrip("\r\n"), character, len(fence)):
            close += 1

        if info != "diagram":
            # A fenced example that is not a diagram: never parse a fence inside it.
            line_number = close + 1
            continue

        body_lines = lines[line_number + 1 : close]
        if indent:
            body_lines = [_dedent(line, indent) for line in body_lines]
        blocks.append(
            DiagramBlock(
                index=index,
                source="".join(body_lines),
                line=line_number + 1,
                start=offsets[line_number],
                end=offsets[min(close + 1, len(lines))],
            )
        )
        index += 1
        line_number = close + 1

    if any("infra-model" in block.source for block in blocks):
        from docforge.diagrams.infra import register_model_source

        for block in blocks:
            if "infra-model" in block.source:
                register_model_source(block.source)
    return blocks


def _dedent(line: str, width: int) -> str:
    """Remove up to ``width`` leading spaces, as a fenced block at an indent allows."""
    removed = 0
    while removed < width and line[:1] in (" ", "\t"):
        line = line[1:]
        removed += 1
    return line


def strip_diagram_blocks(markdown: str) -> str:
    """Replace every diagram block with blank lines, for prose-only checks."""
    blocks = find_diagram_blocks(markdown)
    if not blocks:
        return markdown
    parts: List[str] = []
    cursor = 0
    for block in blocks:
        parts.append(markdown[cursor : block.start])
        parts.append("\n" * markdown[block.start : block.end].count("\n"))
        cursor = block.end
    parts.append(markdown[cursor:])
    return "".join(parts)


def _element_type_text(element: Element) -> str:
    # The generic C4 type word is not a claim; keep it lower-case so the evidence
    # check only sees the technology as a proper name.
    name = ELEMENT_TYPE_NAMES.get(element.kind, element.kind).lower()
    if element.technology:
        return f"[{name}: {element.technology}]"
    return f"[{name}]"


def _used_line_kinds(diagram) -> List[str]:
    """The ``lines`` keys the diagram actually draws, in first-use order."""
    lines = getattr(diagram, "lines", None) or {}
    used: List[str] = []
    for relation in getattr(diagram, "relations", ()):
        key = getattr(relation, "line", None)
        if key and key in lines and key not in used:
            used.append(key)
    return used


def diagram_visible_text(source: str) -> List[str]:
    """Everything a reader sees in one diagram, as text for the evidence check.

    A diagram that does not parse contributes nothing; syntax problems are
    reported by their own rule instead.
    """
    try:
        diagram = parse_diagram(source)
    except DiagramError:
        return []

    from docforge.diagrams.deployment import DeploymentDiagram, deployment_visible_text
    from docforge.diagrams.extended5 import EXTENDED_TYPES, extended_visible_text
    from docforge.diagrams.sequence import SequenceDiagram, sequence_visible_text

    if isinstance(diagram, DeploymentDiagram):
        return deployment_visible_text(diagram)
    if isinstance(diagram, SequenceDiagram):
        return sequence_visible_text(diagram)
    if diagram.type in EXTENDED_TYPES:
        return extended_visible_text(diagram)

    texts: List[str] = []
    if diagram.title:
        texts.append(diagram.title)
    for element in diagram.elements:
        texts.append(element.label)
        texts.append(_element_type_text(element))
        if element.description:
            texts.append(element.description)
    for boundary in diagram.boundaries:
        texts.append(boundary.label)
    for key in _used_line_kinds(diagram):
        texts.append(diagram.lines[key].label)
    for relation in diagram.relations:
        texts.append(relation.label)
        if relation.technology:
            texts.append(f"[{relation.technology}]")
        pill = getattr(relation, "pill", None)
        if isinstance(pill, str):
            texts.append(pill)
    return texts

