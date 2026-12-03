"""Deterministic grid layout for diagrams, in points (1/72 inch).

The layout is pure arithmetic: the same diagram always produces the same scene,
on every machine. Emitters only draw the scene; they never decide positions.
"""

from __future__ import annotations

import math
import textwrap
from dataclasses import dataclass, field, replace
from typing import Dict, Iterator, List, Optional, Sequence, Tuple, Union

from docforge.diagrams.model import (
    BOUNDARY_KIND_DEFAULTS,
    BOUNDARY_KIND_NAMES,
    ELEMENT_TYPE_NAMES,
    SPACING_SCALES,
    Diagram,
    Element,
    Relation,
    diagram_caption,
    element_block,
    element_span,
    layout_mode,
    track_span,
)

CELL_W = 160.0
CELL_H = 100.0
GAP_X = 70.0
GAP_Y = 50.0
# A compact cell for topics, stores and external systems, and a wide cell for a
# main component. ``normal`` keeps the historical CELL_W x CELL_H.
SMALL_CELL_W = 104.0
SMALL_CELL_H = 56.0
WIDE_SCALE = 1.5
# With relation labels hidden the gaps only have to hold two parallel lines and
# their arrowheads.
HIDDEN_GAP_X = 24.0
HIDDEN_GAP_Y = 16.0
MARGIN = 20.0
# The compact layout used by a diagram that asks for the phase 13 features:
# tighter frame pads and a smaller scene margin when the deck draws the title.
COMPACT_MARGIN = 6.0
COMPACT_BOUNDARY_PAD = 12.0
BOUNDARY_PAD = 18.0
# The floor a compact ``spacing:`` keeps between two tracks: two arrowheads and
# their strokes still have to be drawn apart.
CLEARANCE_FOR_SPACING = 6.0
# The length of the arrowhead the SVG emitter draws, and the stroke a reader must
# see beside it before a line reads as a line rather than a triangle.
ARROW_LENGTH = 8.0
MIN_VISIBLE_STROKE = 12.0
# The clearance a grid keeps between an element and a frame's bottom border.
MIN_FRAME_CLEARANCE = 16.0
# A header moved beside a relation line reads as a header while it keeps two
# lines; a taller column of text needs a wider frame instead (phase 15 review 1).
MAX_CLEARED_HEADER_LINES = 2
PERSON_HEAD_DIAMETER = 28.0
TEXT_PAD = 5.0
CAPTION_HEIGHT = 24.0

# Room left between two grid columns (or rows) so nested frames fit in the gap.
FRAME_GAP_PAD = 4.0
# Two sibling frames always keep this much clear space between their borders, so
# a line never has to squeeze through a sliver (phase 14 review 2).
SIBLING_FRAME_GAP = 8.0

LABEL_SIZE = 11.0
TECHNOLOGY_SIZE = 9.0
DESCRIPTION_SIZE = 9.0
RELATION_SIZE = 8.0
RELATION_TECHNOLOGY_SIZE = 6.4
FRAME_LABEL_SIZE = 9.0
FRAME_SUBLABEL_SIZE = 8.0
# The room a frame label keeps on each side, and the strip under a header that a
# relation label must not enter.
FRAME_LABEL_INSET = 6.0
FRAME_HEADER_BAND_PAD = 2.0
# The gap between a compact frame's header text and its first row of members.
FRAME_HEADER_GAP = 4.0
# The 1 pt padding above and below a frame label block, as frame_label_rect draws it.
FRAME_LABEL_BLOCK_PAD = 2.0
LANE_HEADER_W = 90.0
LABEL_BELOW_WIDTH = 120.0
LINE_HEIGHT = 1.25
CHAR_WIDTH_FACTOR = 0.55

# An element icon is a fixed 24 pt box above its label inside the C4 shape; the
# shape (and every box in the same row) grows by the box plus this gap. A
# boundary or deployment node draws a smaller 16 pt icon before its header
# label. Neither size ever scales with the element.
ICON_BOX_SIZE = 24.0
ICON_BOX_GAP = 4.0
ICON_ROW_EXTRA = ICON_BOX_SIZE + ICON_BOX_GAP
FRAME_ICON_SIZE = 16.0
FRAME_ICON_GAP = 4.0
# A classic-style icon sits on a white rounded tile so a multi-colour vendor
# icon stays visible on the dark C4 fills. The tile is part of the scene.
ICON_TILE_PAD = 3.0
ICON_TILE_RADIUS = 3.0

# The legend (key) under a diagram.
LEGEND_SWATCH_W = 26.0
LEGEND_SWATCH_H = 14.0
LEGEND_SIZE = 8.0
LEGEND_SWATCH_GAP = 5.0
LEGEND_ENTRY_GAP = 16.0
LEGEND_ROW_GAP = 6.0
LEGEND_TOP_GAP = 8.0

MAX_LABEL_LINES = 2
# An element's type line wraps instead of being dropped: "[Container: Same
# images, autoscaled]" needs two lines and used to lose the rest silently.
MAX_TECHNOLOGY_LINES = 2
MAX_DESCRIPTION_LINES = 3
MAX_RELATION_LINES = 3
RELATION_LABEL_WIDTH = 130.0
RELATION_LABEL_GAP_WIDTH = GAP_X - 10.0
PARALLEL_RELATION_STEP = 20.0

# Relation label placement. A label slides along its own line in steps first,
# then tries the other side, then a narrower wrap, and only then becomes a
# numbered marker with its text in the key under the figure.
LABEL_SLIDE_STEP = 8.0
LABEL_SIDE_GAP = 2.0
LABEL_REWRAP_STEP = 10.0
# Phase 10a asks a re-wrapped label to stay at least 60 pt wide. When even that
# cannot fit a clear stretch, one narrower wrap (never below this) is tried
# before the text is replaced by a marker, so a readable label beats a marker.
MIN_RELATION_LABEL_WIDTH = 60.0
MIN_LABEL_WRAP_WIDTH = 36.0
MARKER_RADIUS = 8.0
MARKER_TEXT_SIZE = 7.0
MARKER_FILL = "#FFFFFF"
MARKER_STROKE = "#444444"
MARKER_TEXT_COLOR = "#222222"
# A label background may graze a box edge by at most this much; more would hide
# the edge. The frame edge check uses the same measure.
LABEL_BOX_TOLERANCE = 0.5
# A label sits on a straight run, never across a bend.
LABEL_BEND_MARGIN = 6.0
# The key under a figure for the markers, when labels cannot be placed.
KEY_TOP_GAP = 8.0
KEY_ENTRY_GAP = 3.0
KEY_SIZE = 8.0
MIN_KEY_WIDTH = 120.0

# The chrome each container shape draws on top of its box, in points. The text
# must fit below it (see the overflow check).
BOX_CHROME_HEIGHT: Dict[str, float] = {
    "web-browser": 12.0,
    "mobile-app": 12.0,
    "folder": 8.0,
    "bucket": 12.0,
    "terminal": 10.0,
}

# The radius of the elliptical cap of a cylinder, as the SVG draws it.
CAN_CAP_RY = 12.0
# The cap height of a compact cylinder (a small database): flat enough that the
# label and a wrapped technology line fit inside the 56 pt box.
COMPACT_CAN_CAP_HEIGHT = 8.0
# The widest grid diagram that still prints acceptably on a portrait page: three
# columns, the measure `diagram_too_wide` has used since phase 1.
MAX_SAFE_DIAGRAM_WIDTH = 3 * CELL_W + 2 * GAP_X + 2 * MARGIN

# C4 colours, shared by every emitter so the outputs stay visually identical.
from docforge.design import load_tokens

DIAGRAM_STYLES: Dict[str, Dict[str, str]] = load_tokens().diagram["classic"]

# Every shape an emitter must know. An empty ``SceneBox.shape`` derives from the
# element kind, exactly as the phase 1-3 emitters drew it.
BOX_SHAPES = frozenset(
    {
        "rect",
        "round",
        "can",
        "queue",
        "ellipse",
        "circle",
        "diamond",
        "store",
        "node",
        "web-browser",
        "mobile-app",
        "folder",
        "bucket",
        "terminal",
    }
)
DEFAULT_BOX_SHAPES: Dict[str, str] = {
    "database": "can",
    "queue": "queue",
}
LINE_ARROWS = frozenset({"filled", "open", "none"})
FRAME_STYLES = frozenset({"dashed", "solid", "lane"})
FRAME_LABEL_POSITIONS = frozenset({"bottom-left", "top-left", "left-header", "none"})
DECORATION_KINDS = frozenset({"line", "rect", "ellipse", "text"})


@dataclass(frozen=True)
class SceneText:
    """One line of text, with the size and weight it is drawn at.

    ``color`` overrides the colour of the block the line belongs to. The cloud
    style uses it for the muted technology line under an element label and for
    the grey technology after a group label.
    """

    text: str
    size: float
    bold: bool = False
    color: Optional[str] = None


@dataclass(frozen=True)
class SceneDecoration:
    """One small primitive drawn on top of a box, such as window chrome.

    A decoration is geometry only, so every emitter draws the same circle, bar
    or ``>_`` glyph at the same place: a browser's dots, a phone's speaker bar,
    the two rectangles of a UML component icon.
    """

    kind: str
    x: float
    y: float
    w: float = 0.0
    h: float = 0.0
    fill: Optional[str] = None
    stroke: Optional[str] = None
    stroke_width: float = 1.0
    text: str = ""
    size: float = 7.0
    bold: bool = False
    align: str = "center"

    def __post_init__(self) -> None:
        if self.kind not in DECORATION_KINDS:
            raise ValueError(f"unknown decoration kind '{self.kind}'")


@dataclass(frozen=True)
class SceneIcon:
    """A vendor icon placed in the scene, at its final size and position.

    ``icon`` is a :class:`docforge.diagrams.icons.ResolvedIcon`. ``width`` and
    ``height`` are the picture extent, already fitted to the icon's aspect ratio
    inside the reserved box; ``box_width`` and ``box_height`` are that box.
    Emitters draw the bytes it carries and never decide a position or a size.
    """

    x: float
    y: float
    width: float
    height: float
    icon: object
    # A white rounded tile behind the icon (classic style only).
    tile: bool = False
    box_width: float = 0.0
    box_height: float = 0.0
    # A dashed outline around a generic fallback icon for an external element.
    dashed: bool = False


@dataclass(frozen=True)
class SceneBox:
    """A drawn element box.

    ``shape`` is one of :data:`BOX_SHAPES`; empty means the phase 1 shape for
    the kind (``can`` for a database, ``queue`` for a queue, ``round`` otherwise).
    """

    id: str
    kind: str
    x: float
    y: float
    w: float
    h: float
    fill: str
    stroke: str
    text: Tuple[SceneText, ...] = ()
    external: bool = False
    shape: str = ""
    stroke_width: float = 1.0
    text_color: Optional[str] = None
    # Draw the text just under the shape instead of inside it: a start, end or
    # event circle is smaller than its label.
    label_below: bool = False
    # Chrome, icons and other small primitives drawn over the shape.
    decorations: Tuple[SceneDecoration, ...] = ()
    # The colour of the small marks a shape draws itself (a queue's three
    # strokes). ``None`` keeps the phase 1-8 white; the outline theme uses the
    # shape's outline colour so the marks stay visible on a white fill.
    chrome_color: Optional[str] = None
    # A resolved icon drawn above the label inside the shape.
    icon: Optional[SceneIcon] = None
    # Drawn with ``size: small``: a cylinder uses the flat compact cap instead
    # of the historical 12 pt cap. Never inferred from the height, so a short
    # sequence participant or legend swatch keeps the cap it always had.
    compact: bool = False
    # ``span`` covers more than one cell. A spanned box centres its icon and
    # label group; an ordinary box keeps the historical top icon margin.
    spanned: bool = False

    def __post_init__(self) -> None:
        if not self.shape:
            object.__setattr__(self, "shape", DEFAULT_BOX_SHAPES.get(self.kind, "round"))
        elif self.shape not in BOX_SHAPES:
            raise ValueError(f"unknown box shape '{self.shape}'")


@dataclass(frozen=True)
class BoxOutline:
    """How a box is drawn, for clipping a line against its visible edge.

    ``head`` marks the C4 person shape: a body rectangle with a head circle
    above it, drawn as a separate primitive but part of the same outline.
    """

    shape: str = "rect"
    head: bool = False
    compact: bool = False


@dataclass(frozen=True)
class SceneFrame:
    """A frame around elements.

    ``style="dashed"`` is the phase 1 boundary. ``solid`` suits a deployment
    node, ``lane`` a swimlane band. ``label_position="left-header"`` draws the
    label in a ``LANE_HEADER_W`` header column on the left; ``sublabel`` is a
    second, smaller line under the label (a deployment node's technology).
    ``label_position="none"`` leaves the frame label to a :class:`SceneLabel`.
    """

    id: str
    label: str
    x: float
    y: float
    w: float
    h: float
    style: str = "dashed"
    label_position: str = "bottom-left"
    fill: Optional[str] = None
    sublabel: Optional[str] = None
    # An explicit stroke and label colour. Empty keeps the boundary style, so
    # the phase 1-3 frames are unchanged.
    stroke: Optional[str] = None
    # Frame border width in points. ``1.0`` is the phase 1-8 frame.
    stroke_width: float = 1.0
    # An explicit label colour and the background painted behind it. A filled
    # frame whose title must stay readable on its own fill sets both.
    label_color: Optional[str] = None
    label_fill: Optional[str] = None
    # The colour of the second header line (a group's technology in cloud style).
    sublabel_color: Optional[str] = None
    # Corner radius in points; zero keeps the sharp phase 1-9 frame.
    radius: float = 0.0
    # A resolved icon drawn before the frame's header label.
    icon: Optional[SceneIcon] = None
    # An explicit header position (phase 14 R1): a label moved clear of a
    # relation line that enters or leaves the frame. ``label_x``/``label_y`` are
    # absolute; ``label_width`` narrows the wrap so the moved block still fits.
    label_x: Optional[float] = None
    label_y: Optional[float] = None
    label_width: Optional[float] = None
    def __post_init__(self) -> None:
        if self.style not in FRAME_STYLES:
            raise ValueError(f"unknown frame style '{self.style}'")
        if self.label_position not in FRAME_LABEL_POSITIONS:
            raise ValueError(f"unknown frame label position '{self.label_position}'")


@dataclass(frozen=True)
class SceneLine:
    """A relation segment with its label and an arrow at the target end.

    ``source`` and ``target`` are element ids; ``parallel`` is true when the same
    pair of elements has more than one relation, so the emitters must keep the
    offset segments apart. ``points`` turns the segment into a polyline
    ``(x1, y1) -> points... -> (x2, y2)``. ``arrow`` accepts the phase 1 booleans
    as well: ``True`` is ``"filled"`` and ``False`` is ``"none"``. ``glued``
    lets PowerPoint snap the endpoints to connection sites; a line with
    ``glued=False`` keeps its scene geometry even when it names a source and a
    target. A sequence message (whose lifelines are not shapes) and a line the
    layout already clipped to a non-rectangular shape both need that.

    ``marker`` is zero for a drawn label. A positive value replaces the label
    with a numbered circle on the line; the label text moves to the key under
    the figure, numbered in relation order.
    """

    x1: float
    y1: float
    x2: float
    y2: float
    label: Tuple[SceneText, ...] = ()
    arrow: Union[bool, str] = "filled"
    label_dx: float = 0.0
    label_dy: float = 0.0
    source: str = ""
    target: str = ""
    parallel: bool = False
    dashed: bool = False
    points: Tuple[Tuple[float, float], ...] = ()
    label_x: Optional[float] = None
    label_y: Optional[float] = None
    stroke: Optional[str] = None
    glued: bool = True
    # A single line with an arrowhead at each end: the C4 two-way relation.
    bidirectional: bool = False
    # A numbered circle instead of the label text, with its text in the key.
    marker: int = 0
    # A step marker the author asked for (cloud style), not a label that had to
    # give way; it is never reported as a fallback.
    step: bool = False
    # The marker colours, so the cloud style can fill it with the accent.
    marker_fill: Optional[str] = None
    marker_stroke: Optional[str] = None
    marker_text_color: Optional[str] = None
    # Relation stroke width in points (cloud style draws 1.25 pt).
    stroke_width: float = 1.0
    # Never glue this line to a shape's connection sites, even when its ends
    # touch: the cloud style wants the icon geometry, not a cell site.
    free: bool = False
    # The relation label as written, and its technology, so the placement can
    # re-wrap the words faithfully instead of rejoining broken lines.
    label_text: str = ""
    label_technology: str = ""
    # The key of a named line kind, when the author set ``line:``. A toned line
    # keeps its own stroke and dash through every theme.
    tone: str = ""
    # The drawn dash pattern of a named line kind: ``dashed`` or ``dotted``.
    # Empty means the phase 1 boolean ``dashed`` still decides.
    dash: str = ""

    def __post_init__(self) -> None:
        arrow = self.arrow
        if arrow is True:
            arrow = "filled"
        elif arrow is False:
            arrow = "none"
        if arrow not in LINE_ARROWS:
            raise ValueError(f"unknown line arrow '{arrow}'")
        object.__setattr__(self, "arrow", arrow)
        if self.points:
            object.__setattr__(
                self, "points", tuple((float(x), float(y)) for x, y in self.points)
            )


@dataclass(frozen=True)
class SceneCircle:
    """The head above a person box."""

    cx: float
    cy: float
    r: float
    fill: str
    stroke: str
    stroke_width: float = 1.0


@dataclass(frozen=True)
class SceneLabel:
    """A white label rectangle drawn above every other scene element.

    Sequence fragments use two of these for the UML operator tag and its guard,
    so the text never sits directly on a lifeline or a frame border.
    """

    id: str
    x: float
    y: float
    w: float
    h: float
    text: Tuple[SceneText, ...]
    fill: str = "#FFFFFF"
    stroke: Optional[str] = None
    stroke_width: float = 1.0
    text_color: str = "#444444"
    align: str = "center"


@dataclass(frozen=True)
class SceneLegendItem:
    """One legend entry: a small real swatch and its short label.

    Exactly one of ``swatch``, ``line``, ``frame`` and ``icon`` is set. A person
    swatch keeps its ``head`` circle, as the diagram draws it. Positions are
    already computed here, so no emitter decides where an entry goes.
    """

    label: str
    text: Tuple[SceneText, ...]
    text_x: float
    text_y: float
    text_w: float
    swatch: Optional[SceneBox] = None
    head: Optional["SceneCircle"] = None
    line: Optional[SceneLine] = None
    frame: Optional[SceneFrame] = None
    icon: Optional["SceneIcon"] = None
    # Start a new legend row with this entry (the "Icons" key).
    row_break: bool = False
    # The height this entry needs: a wrapped line-kind label takes more than
    # one swatch height (phase 14 R6).
    height: float = 0.0


@dataclass(frozen=True)
class SceneLegend:
    """The key under a diagram, wrapped into rows inside the diagram width."""

    x: float
    y: float
    w: float
    h: float
    items: Tuple[SceneLegendItem, ...] = ()


@dataclass(frozen=True)
class SceneKey:
    """The numbered key under a figure, when relation labels became markers.

    ``lines`` are already wrapped and numbered ("1  Order changes
    (connectors)"); the emitters draw them left-aligned from ``x, y``, so all
    three draw the same block in the same place.
    """

    x: float
    y: float
    w: float
    h: float
    lines: Tuple[SceneText, ...] = ()


@dataclass(frozen=True)
class ScenePill:
    """A small rounded pill drawn on a relation line, with its technology.

    Phase 15 R1: ``relation_labels: technology`` draws the protocol and port
    ("HTTPS 443") on the line itself, as a hand-drawn view does. The pill is
    opaque, so the line never shows through its text.
    """

    x: float
    y: float
    w: float
    h: float
    text: SceneText
    source: str = ""
    target: str = ""
    fill: str = "#FFFFFF"
    stroke: str = "#8A8886"
    radius: float = 0.0
    # False when no free spot was found: the pill is still drawn at its best
    # position, and ``check_diagram`` reports the overlap.
    placed: bool = True
    # True when the pill sits beside its line rather than on it: the last
    # resort, after the room pass tried to widen the gap.
    beside: bool = False


@dataclass
class Scene:
    """Everything an emitter needs to draw one diagram."""

    width: float
    height: float
    frames: List[SceneFrame] = field(default_factory=list)
    lines: List[SceneLine] = field(default_factory=list)
    boxes: List[SceneBox] = field(default_factory=list)
    circles: List[SceneCircle] = field(default_factory=list)
    labels: List[SceneLabel] = field(default_factory=list)
    # The technology pills of ``relation_labels: technology``, in relation order.
    pills: List[ScenePill] = field(default_factory=list)
    caption: Optional[str] = None
    legend: Optional[SceneLegend] = None
    font_family: Optional[str] = None
    # The key for relation labels drawn as numbered markers, if any were used.
    key: Optional[SceneKey] = None
    # Every icon in first-use order, for the legend and the emitters.
    icons: List[SceneIcon] = field(default_factory=list)
    # Non-fatal rendering notes, such as an icon with no PNG fallback.
    warnings: List[str] = field(default_factory=list)
    # The author's alt text (``alt:``), used instead of the generated description.
    alt: str = ""


def box_text_color(box: SceneBox) -> str:
    """The colour of a box's text: an explicit one, else its kind's style."""
    if box.text_color:
        return box.text_color
    style = DIAGRAM_STYLES["external"] if box.external else DIAGRAM_STYLES[box.kind]
    return style["text"]


def shift_frame(frame: SceneFrame, dx: float, dy: float) -> SceneFrame:
    """Move a frame, its icon and any moved header label by the same offset."""
    icon = frame.icon
    if icon is not None:
        icon = replace(icon, x=icon.x + dx, y=icon.y + dy)
    return replace(
        frame,
        x=frame.x + dx,
        y=frame.y + dy,
        label_x=None if frame.label_x is None else frame.label_x + dx,
        label_y=None if frame.label_y is None else frame.label_y + dy,
        icon=icon,
    )


def shift_scene(scene: "Scene", dx: float, dy: float) -> "Scene":
    """Move every drawn primitive of a scene by one offset.

    The key and legend are the caller's business: a block that is being placed
    has no absolute position yet (phase 15 R2). Decorations move with their box
    instead of being rebuilt, so a themed box keeps exactly the ink it has.
    """
    if not dx and not dy:
        return scene

    def moved(decorations: Tuple[SceneDecoration, ...]) -> Tuple[SceneDecoration, ...]:
        return tuple(
            replace(item, x=item.x + dx, y=item.y + dy) for item in decorations
        )

    frames = [shift_frame(frame, dx, dy) for frame in scene.frames]
    boxes: List[SceneBox] = []
    for box in scene.boxes:
        icon = box.icon
        if icon is not None:
            icon = replace(icon, x=icon.x + dx, y=icon.y + dy)
        boxes.append(
            replace(
                box,
                x=box.x + dx,
                y=box.y + dy,
                icon=icon,
                decorations=moved(box.decorations),
            )
        )
    circles = [
        replace(circle, cx=circle.cx + dx, cy=circle.cy + dy)
        for circle in scene.circles
    ]
    lines = [
        replace(
            line,
            x1=line.x1 + dx,
            y1=line.y1 + dy,
            x2=line.x2 + dx,
            y2=line.y2 + dy,
            points=tuple((x + dx, y + dy) for x, y in line.points),
            label_x=None if line.label_x is None else line.label_x + dx,
            label_y=None if line.label_y is None else line.label_y + dy,
        )
        for line in scene.lines
    ]
    labels = [replace(label, x=label.x + dx, y=label.y + dy) for label in scene.labels]
    pills = [replace(pill, x=pill.x + dx, y=pill.y + dy) for pill in scene.pills]
    icons = [box.icon for box in boxes if box.icon is not None] + [
        frame.icon for frame in frames if frame.icon is not None
    ]
    return replace(
        scene,
        frames=frames,
        boxes=boxes,
        circles=circles,
        lines=lines,
        labels=labels,
        pills=pills,
        icons=icons,
    )


def frame_stroke(frame: SceneFrame) -> str:
    """The stroke colour of a frame: an explicit one, else the boundary style."""
    return frame.stroke or DIAGRAM_STYLES["boundary"]["stroke"]


def frame_label_color(frame: SceneFrame) -> str:
    """The label colour of a frame: its own colour, else its stroke."""
    return frame.label_color or frame.stroke or DIAGRAM_STYLES["boundary"]["text"]


def frame_label_lines(frame: SceneFrame) -> Tuple[SceneText, ...]:
    """The label block of a frame: its label and the optional sublabel.

    Every horizontal label is wrapped to the frame's inner width (12 pt of inset),
    so its background never has to be painted outside the frame. ``left-header``
    wraps to the header column instead.
    """
    if frame.label_position == "none":
        return ()
    if frame.label_position == "left-header":
        width = max(LANE_HEADER_W - 8.0, 1.0)
    elif frame.label_width is not None:
        width = max(frame.label_width, 1.0)
    else:
        width = max(frame.w - 2 * FRAME_LABEL_INSET, 1.0)
    lines = [
        SceneText(line, FRAME_LABEL_SIZE)
        for line in wrap_text(frame.label, width, FRAME_LABEL_SIZE)
    ]
    if frame.sublabel:
        lines.extend(
            SceneText(line, FRAME_SUBLABEL_SIZE, color=frame.sublabel_color)
            for line in wrap_text(frame.sublabel, width, FRAME_SUBLABEL_SIZE)
        )
    return tuple(lines)


def frame_label_wraps_cleanly(frame: SceneFrame) -> bool:
    """Whether a frame's header wraps without breaking a word.

    Phase 15 R8: a header moved beside a relation line has only half the frame,
    and a word that does not fit is broken ("Regiona l archive"). Such a header
    is better left in place, with the line passing behind its background, so the
    mover checks this first.
    """
    if frame.label_position == "none":
        return True
    if frame.label_position == "left-header":
        width = max(LANE_HEADER_W - 8.0, 1.0)
    elif frame.label_width is not None:
        width = max(frame.label_width, 1.0)
    else:
        width = max(frame.w - 2 * FRAME_LABEL_INSET, 1.0)
    for text, size in (
        (frame.label, FRAME_LABEL_SIZE),
        (frame.sublabel, FRAME_SUBLABEL_SIZE),
    ):
        if not text:
            continue
        for word in text.split():
            if text_width(word, size) > width:
                return False
    return True


def frame_label_block_height(lines: Tuple[SceneText, ...]) -> float:
    """The height of a stacked label block, as every emitter draws it."""
    return sum(line.size * LINE_HEIGHT for line in lines)


def fit_icon_size(icon: object, box: float) -> Tuple[float, float]:
    """Fit an icon's intrinsic aspect ratio inside a square ``box``."""
    width = float(getattr(icon, "width", 0) or 0)
    height = float(getattr(icon, "height", 0) or 0)
    if width <= 0 or height <= 0:
        return box, box
    scale = min(box / width, box / height)
    return width * scale, height * scale


def icon_tile_rect(icon: SceneIcon) -> Optional[Tuple[float, float, float, float]]:
    """The white rounded tile behind an icon, when the scene asks for one."""
    if not icon.tile or icon.box_width <= 0 or icon.box_height <= 0:
        return None
    centre_x = icon.x + icon.width / 2
    centre_y = icon.y + icon.height / 2
    width = icon.box_width + 2 * ICON_TILE_PAD
    height = icon.box_height + 2 * ICON_TILE_PAD
    return (centre_x - width / 2, centre_y - height / 2, width, height)


def frame_icon_rect(
    frame: SceneFrame, icon: object
) -> Tuple[float, float, float, float]:
    """Where a frame's 16 pt icon goes, left of its header label.

    A ``left-header`` lane has no room for one. The icon occupies a 16 pt box on
    the label's first line and the label itself is shifted right by the box and
    a small gap.
    """
    lines = frame_label_lines(frame)
    height = frame_label_block_height(lines) if lines else 0.0
    if frame.label_position == "top-left":
        top = frame.label_y if frame.label_y is not None else frame.y + 6.0
    else:
        top = frame.y + frame.h - 6.0 - height
    icon_width, icon_height = fit_icon_size(icon, FRAME_ICON_SIZE)
    if frame.label_x is not None and frame.label_position == "top-left":
        # Phase 15 R8 review: a header moved beside a line keeps its icon
        # against the text, not back at the frame's left edge. Put the icon
        # left of the text; when there is no room there, right of it.
        x = frame.label_x - FRAME_ICON_GAP - FRAME_ICON_SIZE
        if x < frame.x + 2.0:
            width = max(text_width(line.text, line.size) for line in lines) if lines else 0.0
            x = frame.label_x + width + FRAME_ICON_GAP
        x = max(x, frame.x + 2.0)
        x = min(x, frame.x + frame.w - 2.0 - FRAME_ICON_SIZE)
        return (
            x + (FRAME_ICON_SIZE - icon_width) / 2,
            top + (FRAME_ICON_SIZE - icon_height) / 2,
            icon_width,
            icon_height,
        )
    return (
        frame.x + 6.0 + (FRAME_ICON_SIZE - icon_width) / 2,
        top + (FRAME_ICON_SIZE - icon_height) / 2,
        icon_width,
        icon_height,
    )


def _place_header_icon(frame: SceneFrame) -> SceneFrame:
    """Move a cleared header's icon against the label it belongs to.

    Phase 15 review 1: a frame's icon is placed once when the frame is built. A
    header that later moves beside a relation line leaves the icon behind at the
    frame's left edge, so the icon is re-placed after the move, just before the
    label (or just after it when the label sits at the frame's left edge).
    """
    icon = frame.icon
    if icon is None or frame.label_x is None:
        return frame
    lines = frame_label_lines(frame)
    height = frame_label_block_height(lines) if lines else 0.0
    top = frame.label_y if frame.label_y is not None else frame.y + 6.0
    x = frame.label_x - FRAME_ICON_GAP - FRAME_ICON_SIZE
    if x < frame.x + 2.0:
        width = (
            max(text_width(line.text, line.size) for line in lines) if lines else 0.0
        )
        x = frame.label_x + width + FRAME_ICON_GAP
    x = max(x, frame.x + 2.0)
    x = min(x, frame.x + frame.w - 2.0 - FRAME_ICON_SIZE)
    return replace(
        frame,
        icon=replace(
            icon,
            x=x + (FRAME_ICON_SIZE - icon.width) / 2,
            y=top + (FRAME_ICON_SIZE - icon.height) / 2,
        ),
    )


def _frame_label_block(
    frame: SceneFrame,
) -> Optional[Tuple[float, float, float, float]]:
    """Where a frame header's text block sits: ``x, y, width, height``.

    The block is the text itself, without the background padding, so a caller can
    tell what the reader sees (phase 15 review 1: a mover must keep the *text*
    clear of an element, not its background fringe).
    """
    lines = frame_label_lines(frame)
    if not lines:
        return None
    width = max(text_width(line.text, line.size) for line in lines)
    height = frame_label_block_height(lines)
    if frame.label_position == "left-header":
        x = frame.x + 4.0
        y = frame.y + frame.h / 2 - height / 2
    elif frame.label_position == "top-left":
        x = frame.label_x if frame.label_x is not None else frame.x + 6.0
        y = frame.label_y if frame.label_y is not None else frame.y + 6.0
    else:
        x = frame.x + 6.0
        y = frame.y + frame.h - 6.0 - height
    if frame.icon is not None:
        x += FRAME_ICON_SIZE + FRAME_ICON_GAP
        if frame.label_x is not None:
            # ``label_x`` already names the moved text position; the icon keeps
            # its historical place and must not shift it again.
            x = frame.label_x
    return (x, y, width, height)


def frame_label_text_rect(
    frame: SceneFrame,
) -> Optional[Tuple[float, float, float, float]]:
    """The text block of a frame header, as drawn, without its padding."""
    return _frame_label_block(frame)


def frame_label_rect(frame: SceneFrame) -> Optional[Tuple[float, float, float, float]]:
    """The small rectangle a frame label is drawn on, with its padding.

    The emitters draw the text on this box so a relation line that crosses the
    frame never strikes through the label. Returning it here keeps the SVG,
    PowerPoint, Word and validation geometry identical. The rectangle never
    leaves the frame's inner area: a label background outside the frame would
    paint over its border. An icon takes the left of the first line, so the
    label and its type line start after it.
    """
    block = _frame_label_block(frame)
    if block is None:
        return None
    x, y, width, height = block
    if frame.label_x is not None:
        # A cleared header may sit outside the frame's inner area on purpose.
        return (x - 2.0, y - 1.0, width + 4.0, height + 2.0)
    left = max(x - 2.0, frame.x + 2.0)
    right = min(x + width + 2.0, frame.x + frame.w - 2.0)
    return (left, y - 1.0, max(right - left, 1.0), height + 2.0)


def frame_label_too_wide(frame: SceneFrame) -> Optional[str]:
    """The widest header line that cannot fit the frame, if any.

    A single word wider than the inner width cannot be wrapped: the header then
    sticks out of its frame and its background would cover the border.
    """
    if frame.label_position not in ("top-left", "bottom-left", "left-header"):
        return None
    if frame.label_x is not None:
        # A header moved clear of a line is not measured against its frame.
        return None
    inner = frame.label_width if frame.label_width is not None else frame.w - 2 * FRAME_LABEL_INSET
    for line in frame_label_lines(frame):
        if text_width(line.text, line.size) > max(inner, 1.0) + 0.01:
            return line.text
    return None


def frame_header_band(frame: SceneFrame) -> Optional[Tuple[float, float, float, float]]:
    """The full-width strip at the top of a frame where its header sits.

    A deployment node's header owns the strip above its contents. Relation lines
    and labels must stay out of it, so a line enters the node from a side and a
    label never reads as part of the header.
    """
    if frame.label_position != "top-left":
        return None
    rect = frame_label_rect(frame)
    if rect is None:
        return None
    if frame.label_x is not None:
        # A cleared header owns only its own block, not the full strip: the
        # relation line passes beside it (phase 14 R1).
        return (rect[0] - FRAME_HEADER_BAND_PAD, rect[1] - FRAME_HEADER_BAND_PAD,
                rect[2] + 2 * FRAME_HEADER_BAND_PAD,
                rect[3] + 2 * FRAME_HEADER_BAND_PAD)
    bottom = rect[1] + rect[3] + FRAME_HEADER_BAND_PAD
    return (
        frame.x + 1.0,
        frame.y + 1.0,
        frame.w - 2.0,
        max(bottom - frame.y - 1.0, 1.0),
    )


def clear_frame_headers(
    lines: Sequence[SceneLine],
    frames: Sequence[SceneFrame],
    boxes: Sequence[SceneBox],
) -> List[SceneFrame]:
    """Move a frame header clear of a straight line that enters or leaves it.

    Phase 14 R1: a relation from above into the first column of a frame used to
    detour around the header label. When the header is the line's only obstacle,
    the label moves out of its way instead: to the right of the line, or to its
    left, wrapped to the room that side leaves and always inside the frame's top
    band. Every crossed header of the line is cleared, not just the first one. A
    header that fits nowhere stays where it is and is marked open, so the line
    passes behind its background instead of detouring or leaving the frame.
    """
    from docforge.diagrams.routing import line_defects

    placed = list(frames)
    if not placed or not lines:
        return placed
    by_id = {box.id: box for box in boxes}
    all_points = [line_points(line) for line in lines]
    # The router keeps HEADER_LINE_MARGIN (12 pt) of clear room beside a header,
    # so the label must move at least that far from the line.
    gap = 14.0
    minimum_width = 24.0

    def box_rect(box: SceneBox) -> Tuple[float, float, float, float]:
        return (box.x, box.y, box.w, box.h)

    def hits_box(rect: Tuple[float, float, float, float]) -> bool:
        return any(rects_intersect(rect, box_rect(box)) for box in boxes)

    def contains(
        outer: Tuple[float, float, float, float],
        inner: Tuple[float, float, float, float],
    ) -> bool:
        return (
            outer[0] <= inner[0]
            and outer[1] <= inner[1]
            and inner[0] + inner[2] <= outer[0] + outer[2]
            and inner[1] + inner[3] <= outer[1] + outer[3]
        )

    def hits_frame(index: int, rect: Tuple[float, float, float, float]) -> bool:
        own = placed[index]
        own_rect = (own.x, own.y, own.w, own.h)
        for other_index, frame in enumerate(placed):
            if other_index == index:
                continue
            other = (frame.x, frame.y, frame.w, frame.h)
            if not rects_intersect(rect, other):
                continue
            # A parent or a child shares the header band: a nested frame's top
            # border runs through its parent's band. Only an unrelated frame
            # blocks a placement.
            if contains(own_rect, other) or contains(other, own_rect):
                continue
            return True
        return False

    def hits_line(rect: Tuple[float, float, float, float], own: SceneLine) -> bool:
        for line, points in zip(lines, all_points):
            if line is own:
                continue
            if any(
                segment_rect_interval(start, end, rect) is not None
                for start, end in zip(points, points[1:])
            ):
                return True
        return False

    def header_y(frame: SceneFrame) -> float:
        """The top edge of a frame's header text, where it already sits.

        A cloud frame draws its compact header at ``frame.y + 4`` while the
        classic builders use ``frame.y + 6``. A moved header keeps the frame's own
        line: dropping it 2 pt pushes a two-line header into the element below and
        the mover then rejects every candidate (phase 15 review 1).
        """
        return frame.label_y if frame.label_y is not None else frame.y + 6.0

    def widen_frame_for_header(
        index: int, x: float, gap: float, icon_room: float
    ) -> Optional[SceneFrame]:
        """Grow a header's frame until the header fits in two lines beside a line.

        Phase 15 review 1: a narrow frame moved its header right of the line and
        the label wrapped to four or five lines in a thin strip. The region fit
        usually leaves horizontal room, so the frame takes it instead: the label
        keeps the icon against it, wraps to at most two lines, and stays inside
        the widened frame. A nested frame never grows past its parent and a
        widened frame never reaches a sibling.
        """
        frame = placed[index]
        text_x = x + gap + icon_room
        own_rect = (frame.x, frame.y, frame.w, frame.h)
        # A nested frame may grow only up to its parent's inner edge; a root
        # frame has the canvas to grow into (the scene widens with it).
        limit = float("inf")
        for other_index, other in enumerate(placed):
            if other_index == index:
                continue
            other_rect = (other.x, other.y, other.w, other.h)
            if contains(other_rect, own_rect):
                limit = min(limit, other.x + other.w - 2.0)
        for available in range(int(minimum_width), 501, 4):
            candidate = replace(
                frame,
                label_x=text_x,
                label_y=header_y(frame),
                label_width=float(available),
            )
            lines = frame_label_lines(candidate)
            if not lines or len(lines) > MAX_CLEARED_HEADER_LINES:
                continue
            width = max(text_width(item.text, item.size) for item in lines)
            if text_x + width > frame.x + frame.w - 2.0:
                needed_right = text_x + width + 2.0
                # A parent's inner edge is a hard limit; a candidate that needs
                # more right room there is refused without trying wider ones.
                if needed_right > limit:
                    continue
                widened = replace(
                    frame,
                    w=needed_right - frame.x,
                    label_x=text_x,
                    label_y=header_y(frame),
                    label_width=float(available),
                )
                new_rect = (widened.x, widened.y, widened.w, widened.h)
                blocked = any(
                    rects_intersect(new_rect, other_rect)
                    for other_index, other in enumerate(placed)
                    if other_index != index
                    for other_rect in ((other.x, other.y, other.w, other.h),)
                    if not contains(own_rect, other_rect)
                    and not contains(other_rect, own_rect)
                )
                if blocked:
                    continue
                label = frame_label_rect(widened)
                text = frame_label_text_rect(widened)
                if (
                    label is None
                    or text is None
                    or hits_box(text)
                    or hits_frame(index, label)
                ):
                    # A narrow strip wraps the header to a line count that no
                    # longer fits its band; a wider one may fit it on a single
                    # line, so the search continues instead of giving up here
                    # (phase 15 review 1: "Regional archive").
                    continue
                if hits_line(label, line):
                    continue
                return _place_header_icon(widened)
            if not frame_label_wraps_cleanly(candidate):
                continue
            moved = replace(
                frame,
                label_x=text_x,
                label_y=header_y(frame),
                label_width=float(available),
            )
            label = frame_label_rect(moved)
            text = (text_x, header_y(frame), width, frame_label_block_height(lines))
            if label is None or hits_box(text) or hits_frame(index, label):
                continue
            if hits_line(label, line):
                continue
            return _place_header_icon(moved)
        return None

    def crossing_x(
        frame: SceneFrame, points: List[Tuple[float, float]]
    ) -> Optional[float]:
        header = frame_header_band(frame) or frame_label_rect(frame)
        if header is None:
            return None
        for start, end in zip(points, points[1:]):
            if abs(start[0] - end[0]) >= 0.01:
                continue
            if segment_rect_interval(start, end, header) is None:
                continue
            return start[0]
        return None

    # Moving one header can reveal another line's crossing, so the pass repeats
    # until no header moves (a bounded number of times).
    for _ in range(4):
        changed = False
        for line in lines:
            defects = line_defects(line, placed, boxes)
            header_frames = {
                defect.frame for defect in defects if defect.kind == "header"
            }
            if not header_frames or any(
                defect.kind != "header" for defect in defects
            ):
                continue
            box_ids = [line.source, line.target]
            points = line_points(line)
            for index, frame in enumerate(placed):
                if frame.id not in header_frames:
                    continue
                if frame.label_position != "top-left":
                    continue
                if not any(
                    _point_inside_rect(
                        _box_centre(
                            by_id[element_id] if element_id in by_id else None
                        ),
                        frame,
                    )
                    for element_id in box_ids
                ):
                    continue
                x = crossing_x(frame, points)
                if x is None:
                    continue
                base_y = header_y(frame)
                icon_room = FRAME_ICON_SIZE + FRAME_ICON_GAP if frame.icon else 0.0
                def attempt(text_x: float, side: str) -> Optional[SceneFrame]:
                    available = (
                        frame.x + frame.w - 2.0 - text_x
                        if side == "right"
                        else x - gap - text_x
                    )
                    if available < minimum_width:
                        return None
                    candidate_frame = replace(
                        frame,
                        label_x=text_x,
                        label_y=base_y,
                        label_width=available,
                    )
                    label_lines = frame_label_lines(candidate_frame)
                    if not label_lines or len(label_lines) > MAX_CLEARED_HEADER_LINES:
                        return None
                    width = max(
                        text_width(item.text, item.size) for item in label_lines
                    )
                    height = frame_label_block_height(label_lines)
                    if text_x + width > frame.x + frame.w - 2.0:
                        return None
                    candidate = (
                        text_x - 2.0,
                        base_y - 1.0,
                        width + 4.0,
                        height + 2.0,
                    )
                    if candidate[0] < frame.x or candidate[1] < frame.y:
                        return None
                    if (
                        candidate[0] + candidate[2] > frame.x + frame.w
                        or candidate[1] + candidate[3] > frame.y + frame.h
                    ):
                        return None
                    if not frame_label_wraps_cleanly(candidate_frame):
                        return None
                    if hits_box((text_x, base_y, width, height)) or hits_frame(
                        index, candidate
                    ):
                        return None
                    if hits_line(candidate, line):
                        return None
                    return _place_header_icon(candidate_frame)

                cleared = False
                # Keep the header on its historical right side when it fits
                # there in two lines; widen the frame before moving it left.
                candidate_frame = attempt(x + gap + icon_room, "right")
                if candidate_frame is not None:
                    placed[index] = candidate_frame
                    cleared = True
                    changed = True
                if not cleared:
                    # A header that wraps to more than two lines beside the line
                    # reads as a column of text. Widen the frame to the line's
                    # right when there is room for it (the region fit usually
                    # leaves room); the icon and the label stay together.
                    widened = widen_frame_for_header(
                        index, x, gap, icon_room
                    )
                    if widened is not None:
                        placed[index] = widened
                        cleared = True
                        changed = True
                if not cleared:
                    # The frame cannot grow; the wider side may still fit.
                    candidate_frame = attempt(
                        frame.x + 2.0 + icon_room, "left"
                    )
                    if candidate_frame is not None:
                        placed[index] = candidate_frame
                        cleared = True
                        changed = True
                if not cleared:
                    # No side leaves room for the header. It stays where it is,
                    # so the header band remains an obstacle and the router
                    # detours the relation around it; a line through the text is
                    # never silent (phase 15 review 1). Stretching the frame or
                    # hiding the run behind a background both read worse than the
                    # short detour this used to draw before phase 14 R1.
                    pass
        if not changed:
            break
    return placed


def _box_centre(box: Optional[SceneBox]) -> Tuple[float, float]:
    if box is None:
        return (0.0, 0.0)
    return (box.x + box.w / 2, box.y + box.h / 2)


def _point_inside_rect(
    point: Tuple[float, float], frame: SceneFrame
) -> bool:
    return (
        frame.x <= point[0] <= frame.x + frame.w
        and frame.y <= point[1] <= frame.y + frame.h
    )


def line_label_rect(line: SceneLine) -> Optional[Tuple[float, float, float, float]]:
    """The white rectangle behind a relation label, as the emitters draw it.

    A line drawn with a numbered marker has no label rectangle; its text lives in
    the key under the figure.
    """
    if not line.label or line.marker:
        return None
    widest = max(text_width(item.text, item.size) for item in line.label)
    height = frame_label_block_height(line.label)
    centre_x, centre_y = line_label_center(line)
    return (centre_x - widest / 2 - 2.0, centre_y - height / 2 - 1.0, widest + 4.0, height + 2.0)


def marker_rect(line: SceneLine) -> Optional[Tuple[float, float, float, float]]:
    """The square a numbered marker occupies, centred where its label was."""
    if not line.marker:
        return None
    centre_x, centre_y = line_label_center(line)
    return (
        centre_x - MARKER_RADIUS,
        centre_y - MARKER_RADIUS,
        2 * MARKER_RADIUS,
        2 * MARKER_RADIUS,
    )


def line_obstacle_rect(line: SceneLine) -> Optional[Tuple[float, float, float, float]]:
    """What a line paints over the diagram: its label block or its marker."""
    return marker_rect(line) if line.marker else line_label_rect(line)


def line_key_text(line: SceneLine, parentheses: bool = False) -> str:
    """The label text a marker moved to the key under the figure."""
    if line.label_text:
        text = line.label_text
        if line.label_technology:
            technology = (
                f"({line.label_technology})"
                if parentheses
                else f"[{line.label_technology}]"
            )
            return f"{text} {technology}"
        return text
    return " ".join(item.text for item in line.label)


def marker_lines(lines: List[SceneLine]) -> List[SceneLine]:
    """Every line drawn with a numbered marker, in relation order."""
    return [line for line in lines if line.marker]


def rects_intersect(
    first: Tuple[float, float, float, float], second: Tuple[float, float, float, float]
) -> bool:
    """Strict overlap test, shared by the label validation and the layout."""
    return (
        first[0] < second[0] + second[2]
        and second[0] < first[0] + first[2]
        and first[1] < second[1] + second[3]
        and second[1] < first[1] + first[3]
    )


def label_overlaps(
    frames: List[SceneFrame], lines: List[SceneLine]
) -> List[Tuple[SceneFrame, SceneLine]]:
    """Every frame label a relation label (or its marker) covers."""
    overlaps: List[Tuple[SceneFrame, SceneLine]] = []
    for frame in frames:
        frame_rect = frame_label_rect(frame)
        if frame_rect is None:
            continue
        for line in lines:
            line_rect = line_obstacle_rect(line)
            if line_rect is not None and rects_intersect(frame_rect, line_rect):
                overlaps.append((frame, line))
    return overlaps


# A frame label is drawn on a rectangle padded by 2 pt horizontally and 1 pt
# vertically, so it always shaves a sliver off the frame edge it sits on. Only an
# overlap bigger than that padding is a defect.
FRAME_LABEL_TOLERANCE = 1.0


def frame_label_box_overlaps(
    frames: List[SceneFrame], boxes: List[SceneBox]
) -> List[Tuple[SceneFrame, SceneBox]]:
    """Every box (or box edge) a frame label rectangle covers.

    The label is painted last, on a filled rectangle, so an overlap hides part of
    the shape underneath: the white band wins and the shape's edge disappears.
    """
    overlaps: List[Tuple[SceneFrame, SceneBox]] = []
    for frame in frames:
        rect = frame_label_rect(frame)
        if rect is None:
            continue
        text_rect = (
            rect[0] + FRAME_LABEL_TOLERANCE,
            rect[1] + FRAME_LABEL_TOLERANCE,
            rect[2] - 2 * FRAME_LABEL_TOLERANCE,
            rect[3] - 2 * FRAME_LABEL_TOLERANCE,
        )
        if text_rect[2] <= 0 or text_rect[3] <= 0:
            continue
        for box in boxes:
            if rects_intersect(text_rect, (box.x, box.y, box.w, box.h)):
                overlaps.append((frame, box))
    return overlaps


def line_points(line: SceneLine) -> Tuple[Tuple[float, float], ...]:
    """Every point of a line, endpoints included."""
    if not line.points:
        return ((line.x1, line.y1), (line.x2, line.y2))
    return ((line.x1, line.y1), *line.points, (line.x2, line.y2))


# A run closer than this to a box border it is parallel to reads as the border
# itself: the arrowhead is half hidden and the line looks like the box edge.
OWN_BORDER_DISTANCE = 4.0
# A drawn run this close to a border reads as the border itself. It is stricter
# than the router's candidate rejection: a route may keep a four-point clearance
# on purpose, but anything under a point is a shadow of the box edge.
BORDER_SHADOW_DISTANCE = 1.0


def line_hugs_box_border(
    points: Sequence[Tuple[float, float]],
    rect: Tuple[float, float, float, float],
    distance: float = OWN_BORDER_DISTANCE,
) -> bool:
    """Does a run lie along a border of the box it attaches to?

    A route that leaves a side of one box and bends onto the same side of the
    other box runs down that box's border: the one-bend L-shape ``[start,
    (end.x, start.y), end]`` does exactly that when both ends attach on
    horizontal sides. The final arrow stub is perpendicular to the side it
    enters, so it is never parallel to that border and cannot match here.
    """
    left, top, width, height = rect
    right, bottom = left + width, top + height
    for first, second in zip(points, points[1:]):
        if abs(first[0] - second[0]) < 0.01 and abs(first[1] - second[1]) > 2:
            if min(abs(first[0] - left), abs(first[0] - right)) > distance:
                continue
            low, high = sorted((first[1], second[1]))
            if high > top + 0.5 and low < bottom - 0.5:
                return True
        elif abs(first[1] - second[1]) < 0.01 and abs(first[0] - second[0]) > 2:
            if min(abs(first[1] - top), abs(first[1] - bottom)) > distance:
                continue
            low, high = sorted((first[0], second[0]))
            if high > left + 0.5 and low < right - 0.5:
                return True
    return False


def _longest_segment(
    points: Tuple[Tuple[float, float], ...],
) -> Tuple[Tuple[float, float], Tuple[float, float]]:
    best = (points[0], points[1])
    best_length = -1.0
    for start, end in zip(points, points[1:]):
        length = math.hypot(end[0] - start[0], end[1] - start[1])
        if length > best_length:
            best = (start, end)
            best_length = length
    return best


def line_label_center(line: SceneLine) -> Tuple[float, float]:
    """Where a line's label block is centred, with the polyline midpoint rule."""
    (start, end) = _longest_segment(line_points(line))
    x = (start[0] + end[0]) / 2 + line.label_dx
    y = (start[1] + end[1]) / 2 + line.label_dy
    if line.label_x is not None:
        x = line.label_x + line.label_dx
    if line.label_y is not None:
        y = line.label_y + line.label_dy
    return x, y


def frame_border_segments(
    frame: SceneFrame,
) -> Tuple[Tuple[float, float, float, float], ...]:
    """The four edges of a frame, as point pairs."""
    left, top = frame.x, frame.y
    right, bottom = frame.x + frame.w, frame.y + frame.h
    return (
        (left, top, right, top),
        (right, top, right, bottom),
        (right, bottom, left, bottom),
        (left, bottom, left, top),
    )


def _path_cumulative_lengths(
    points: Tuple[Tuple[float, float], ...],
) -> List[float]:
    lengths = [0.0]
    for start, end in zip(points, points[1:]):
        lengths.append(lengths[-1] + math.hypot(end[0] - start[0], end[1] - start[1]))
    return lengths


def _point_at_length(
    points: Tuple[Tuple[float, float], ...],
    cumulative: List[float],
    distance: float,
) -> Tuple[float, float]:
    """The point at a distance along the polyline."""
    total = cumulative[-1]
    if distance <= 0 or total <= 0:
        return points[0]
    if distance >= total:
        return points[-1]
    for index in range(len(points) - 1):
        start = cumulative[index]
        end = cumulative[index + 1]
        if distance <= end:
            length = end - start
            if length <= 0:
                return points[index]
            ratio = (distance - start) / length
            first, second = points[index], points[index + 1]
            return (
                first[0] + (second[0] - first[0]) * ratio,
                first[1] + (second[1] - first[1]) * ratio,
            )
    return points[-1]


def segment_crossing_parameter(
    first: Tuple[float, float],
    second: Tuple[float, float],
    edge_start: Tuple[float, float],
    edge_end: Tuple[float, float],
) -> Optional[float]:
    """Where two segments cross, as a fraction of the first one."""
    dx, dy = second[0] - first[0], second[1] - first[1]
    ex, ey = edge_end[0] - edge_start[0], edge_end[1] - edge_start[1]
    denominator = dx * ey - dy * ex
    if abs(denominator) < 1e-9:
        return None
    qx, qy = edge_start[0] - first[0], edge_start[1] - first[1]
    along = (qx * ey - qy * ex) / denominator
    across = (qx * dy - qy * dx) / denominator
    if -1e-9 <= along <= 1 + 1e-9 and -1e-9 <= across <= 1 + 1e-9:
        return min(1.0, max(0.0, along))
    return None


def segment_rect_interval(
    first: Tuple[float, float],
    second: Tuple[float, float],
    rect: Tuple[float, float, float, float],
) -> Optional[Tuple[float, float]]:
    """The part of a segment inside a rectangle, as two fractions."""
    left, top, width, height = rect
    if width <= 0 or height <= 0:
        return None
    right, bottom = left + width, top + height
    dx, dy = second[0] - first[0], second[1] - first[1]
    low, high = 0.0, 1.0
    for direction, distance in (
        (-dx, first[0] - left),
        (dx, right - first[0]),
        (-dy, first[1] - top),
        (dy, bottom - first[1]),
    ):
        if direction == 0:
            if distance < 0:
                return None
            continue
        ratio = distance / direction
        if direction < 0:
            low = max(low, ratio)
        else:
            high = min(high, ratio)
        if low > high:
            return None
    return low, high


# A line that only grazes a box corner by a point or two is not drawn through
# it; the phase 1-10 crossing check already ignored that sliver. A line that
# runs *along* a box edge is drawn over the edge and must count, so the edge is
# tested separately from the shrunk interior (phase 10f review 1).
BOX_INTERIOR_TOLERANCE = 1.0
BOX_EDGE_OVERLAP = 1.0


def segment_crosses_rect(
    first: Tuple[float, float],
    second: Tuple[float, float],
    rect: Tuple[float, float, float, float],
) -> bool:
    """Does the segment enter a box's interior or run along one of its edges?"""
    left, top, width, height = rect
    if width <= 0 or height <= 0:
        return False
    inner = (
        left + BOX_INTERIOR_TOLERANCE,
        top + BOX_INTERIOR_TOLERANCE,
        width - 2 * BOX_INTERIOR_TOLERANCE,
        height - 2 * BOX_INTERIOR_TOLERANCE,
    )
    interval = segment_rect_interval(first, second, inner)
    if interval is not None and interval[1] - interval[0] > 1e-6:
        return True
    right, bottom = left + width, top + height
    tolerance = 0.5
    if abs(first[1] - second[1]) <= tolerance and (
        abs(first[1] - top) <= tolerance or abs(first[1] - bottom) <= tolerance
    ):
        low, high = sorted((first[0], second[0]))
        return min(high, right) - max(low, left) > BOX_EDGE_OVERLAP
    if abs(first[0] - second[0]) <= tolerance and (
        abs(first[0] - left) <= tolerance or abs(first[0] - right) <= tolerance
    ):
        low, high = sorted((first[1], second[1]))
        return min(high, bottom) - max(low, top) > BOX_EDGE_OVERLAP
    return False


def _label_rect_at(
    lines: Tuple[SceneText, ...], centre_x: float, centre_y: float
) -> Optional[Tuple[float, float, float, float]]:
    """The block a stacked label occupies when centred at a point."""
    if not lines:
        return None
    widest = max(text_width(item.text, item.size) for item in lines)
    height = sum(item.size * LINE_HEIGHT for item in lines)
    return (centre_x - widest / 2 - 2.0, centre_y - height / 2 - 1.0, widest + 4.0, height + 2.0)


def _rect_touches_frame_edge(
    rect: Tuple[float, float, float, float], frame: SceneFrame, tolerance: float = 0.5
) -> bool:
    """Does a label rectangle cross (not merely touch) one of a frame's edges?"""
    left, top, width, height = rect
    shrunk = (left + tolerance, top + tolerance, width - 2 * tolerance, height - 2 * tolerance)
    if shrunk[2] <= 0 or shrunk[3] <= 0:
        return False
    for x1, y1, x2, y2 in frame_border_segments(frame):
        if segment_rect_interval((x1, y1), (x2, y2), shrunk) is not None:
            return True
    return False


def frame_edge_overlaps(
    frames: List[SceneFrame], lines: List[SceneLine]
) -> List[Tuple[SceneFrame, SceneLine]]:
    """Every relation label (or marker) a frame border line crosses."""
    overlaps: List[Tuple[SceneFrame, SceneLine]] = []
    for frame in frames:
        for line in lines:
            rect = line_obstacle_rect(line)
            if rect is not None and _rect_touches_frame_edge(rect, frame):
                overlaps.append((frame, line))
    return overlaps


def frame_header_overlaps(
    frames: List[SceneFrame], lines: List[SceneLine]
) -> List[Tuple[SceneFrame, SceneLine]]:
    """Every relation line that runs through a frame's header block.

    The header is the frame's label and type line, drawn on a small rectangle at
    its top-left (a deployment node). A line through it strikes out the text.
    """
    overlaps: List[Tuple[SceneFrame, SceneLine]] = []
    for frame in frames:
        header = frame_label_rect(frame)
        if header is None:
            continue
        for line in lines:
            points = line_points(line)
            for start, end in zip(points, points[1:]):
                if segment_rect_interval(start, end, header) is not None:
                    overlaps.append((frame, line))
                    break
    return overlaps


def box_label_overlaps(
    boxes: List[SceneBox], lines: List[SceneLine]
) -> List[Tuple[SceneBox, SceneLine]]:
    """Every element box a relation label (or marker) is painted over."""
    overlaps: List[Tuple[SceneBox, SceneLine]] = []
    for box in boxes:
        rect = (
            box.x + LABEL_BOX_TOLERANCE,
            box.y + LABEL_BOX_TOLERANCE,
            box.w - 2 * LABEL_BOX_TOLERANCE,
            box.h - 2 * LABEL_BOX_TOLERANCE,
        )
        if rect[2] <= 0 or rect[3] <= 0:
            continue
        for line in lines:
            label = line_obstacle_rect(line)
            if label is not None and rects_intersect(rect, label):
                overlaps.append((box, line))
    return overlaps


def relation_label_overlaps(
    lines: List[SceneLine],
) -> List[Tuple[SceneLine, SceneLine]]:
    """Every pair of relation labels (or markers) drawn on top of each other."""
    overlaps: List[Tuple[SceneLine, SceneLine]] = []
    for index, first in enumerate(lines):
        first_rect = line_obstacle_rect(first)
        if first_rect is None:
            continue
        for second in lines[index + 1 :]:
            second_rect = line_obstacle_rect(second)
            if second_rect is not None and rects_intersect(first_rect, second_rect):
                overlaps.append((first, second))
    return overlaps


def label_problems(
    frames: List[SceneFrame], boxes: List[SceneBox], lines: List[SceneLine]
) -> List[Tuple[str, SceneLine, str]]:
    """Everything a relation label or marker covers, as (kind, line, id).

    ``kind`` is ``frame``, ``box`` or ``relation``; ``id`` names the frame, box
    or the other relation's target. Shared by every diagram type that draws
    relation labels on a :class:`Scene`, so the check and the layout agree.
    """
    found: List[Tuple[str, SceneLine, str]] = []
    for frame, line in label_overlaps(frames, lines):
        found.append(("frame", line, frame.id))
    for frame, line in frame_edge_overlaps(frames, lines):
        found.append(("border", line, frame.id))
    for box, line in box_label_overlaps(boxes, lines):
        found.append(("box", line, box.id))
    for first, second in relation_label_overlaps(lines):
        found.append(("relation", second, f"{first.source} -> {first.target}"))
    for line, other in arrow_label_overlaps(lines):
        found.append(("arrow", line, f"{other.source} -> {other.target}"))
    return found


def arrow_label_overlaps(lines: List[SceneLine]) -> List[Tuple[SceneLine, SceneLine]]:
    """Labels that cover their own line's arrowhead, as (line, line)."""
    found = []
    for line in lines:
        if line.marker:
            continue
        rect = line_label_rect(line)
        if rect is None:
            continue
        if covers_own_head(rect, line):
            found.append((line, line))
    return found


def clear_intervals(
    line: SceneLine, frames: List[SceneFrame]
) -> List[Tuple[float, float, Tuple[float, float], bool, bool]]:
    """The straight stretches of a line, longest first.

    The stretches end at every bend and at every frame border crossing, so a
    label candidate is always centred on one straight run. The two booleans say
    whether the stretch ends at a bend (a label must keep its margin there) or
    at a frame border (the border check already keeps the block inside).
    """
    points = line_points(line)
    if len(points) < 2:
        return []
    cumulative = _path_cumulative_lengths(points)
    total = cumulative[-1]
    if total <= 0:
        return []

    splits = {0.0, total}
    # A bend ends a straight run: a label must not straddle a corner.
    bends = set(cumulative[1:-1])
    splits.update(bends)
    for frame in frames:
        edges = frame_border_segments(frame)
        for index in range(len(points) - 1):
            start = cumulative[index]
            length = cumulative[index + 1] - start
            if length <= 0:
                continue
            first, second = points[index], points[index + 1]
            for edge_x1, edge_y1, edge_x2, edge_y2 in edges:
                crossing = segment_crossing_parameter(
                    first, second, (edge_x1, edge_y1), (edge_x2, edge_y2)
                )
                if crossing is not None:
                    splits.add(start + crossing * length)

    intervals: List[Tuple[float, float, Tuple[float, float], bool, bool]] = []
    ordered = sorted(splits)
    for low, high in zip(ordered, ordered[1:]):
        if high - low <= 1e-6:
            continue
        centre = _point_at_length(points, cumulative, (low + high) / 2)
        low_is_bend = any(abs(low - bend) < 0.01 for bend in bends)
        high_is_bend = any(abs(high - bend) < 0.01 for bend in bends)
        intervals.append((low, high, centre, low_is_bend, high_is_bend))
    intervals.sort(key=lambda item: item[1] - item[0], reverse=True)
    return intervals


def _label_is_clear(
    rect: Tuple[float, float, float, float],
    frames: List[SceneFrame],
    boxes: Optional[List[SceneBox]] = None,
    others: Optional[List[Tuple[float, float, float, float]]] = None,
    lines: Optional[List[SceneLine]] = None,
    own: Optional[SceneLine] = None,
) -> bool:
    """Is a label block clear of every frame border, header, box and label?

    A label background may touch a box edge by at most ``LABEL_BOX_TOLERANCE``;
    covering more would hide the edge. A frame header also owns the full-width
    strip at the top of the frame, so a label never reads as part of the header.
    ``lines`` names the other relations: a label over another line's path is
    ambiguous, so the label must slide away from it.
    """
    for frame in frames:
        if _rect_touches_frame_edge(rect, frame):
            return False
        label_rect = frame_label_rect(frame)
        if label_rect is not None and rects_intersect(rect, label_rect):
            return False
        band = frame_header_band(frame)
        if band is not None and rects_intersect(rect, band):
            return False
    for box in boxes or []:
        shrunk = (
            box.x + LABEL_BOX_TOLERANCE,
            box.y + LABEL_BOX_TOLERANCE,
            box.w - 2 * LABEL_BOX_TOLERANCE,
            box.h - 2 * LABEL_BOX_TOLERANCE,
        )
        if shrunk[2] > 0 and shrunk[3] > 0 and rects_intersect(rect, shrunk):
            return False
    for other in others or []:
        if rects_intersect(rect, other):
            return False
    for other_line in lines or []:
        if other_line is own:
            continue
        if _line_crosses_rect(other_line, rect):
            return False
    # A label over its own line's arrowhead hides that line's direction (a
    # short run between two rows is where this happens).
    if own is not None and covers_own_head(rect, own):
        return False
    return True


def _line_crosses_rect(
    line: SceneLine, rect: Tuple[float, float, float, float]
) -> bool:
    """Does any segment of the line run through the rectangle?"""
    shrunk = (rect[0] + 0.5, rect[1] + 0.5, rect[2] - 1.0, rect[3] - 1.0)
    if shrunk[2] <= 0 or shrunk[3] <= 0:
        return False
    points = line_points(line)
    return any(
        segment_rect_interval(start, end, shrunk) is not None
        for start, end in zip(points, points[1:])
    )


def _rewrapped(lines: Tuple[SceneText, ...], width: float, line: Optional[SceneLine] = None) -> Tuple[SceneText, ...]:
    """Re-wrap the label's words to a narrower width, preserving each size.

    The words come from the label as written, so a long word broken by the
    original wrap is never rejoined with a space ("authori sations").
    """
    if line is not None and line.label_text:
        output: List[SceneText] = [
            SceneText(text, RELATION_SIZE)
            for text in wrap_text(line.label_text, width, RELATION_SIZE)
        ]
        if line.label_technology:
            output.extend(
                SceneText(text, RELATION_TECHNOLOGY_SIZE)
                for text in wrap_text(
                    f"[{line.label_technology}]", width, RELATION_TECHNOLOGY_SIZE
                )
            )
        return tuple(output)
    groups: List[Tuple[float, List[str]]] = []
    for item in lines:
        if groups and groups[-1][0] == item.size:
            groups[-1][1].append(item.text)
        else:
            groups.append((item.size, [item.text]))
    output = []
    for size, texts in groups:
        for broken in wrap_text(" ".join(texts), width, size):
            output.append(SceneText(broken, size))
    return tuple(output)


def _interval_centres(
    line: SceneLine,
    low: float,
    high: float,
    extent_low: float = 0.0,
    extent_high: float = 0.0,
    step: float = LABEL_SLIDE_STEP,
) -> List[Tuple[float, float]]:
    """Positions along one straight run where the whole block fits, midpoint first.

    ``extent_low``/``extent_high`` are half the block's measure along the run
    (its width on a horizontal run, its height on a vertical one) plus the bend
    margin, applied only where the run ends at a bend. The midpoint comes first,
    so a label that is already clear keeps its exact phase 1-9 position; only a
    label that does not fit slides.
    """
    points = line_points(line)
    cumulative = _path_cumulative_lengths(points)
    available_low = low + extent_low
    available_high = high - extent_high
    if available_high < available_low - 1e-9:
        return []
    middle = (available_low + available_high) / 2
    centres = [_point_at_length(points, cumulative, middle)]
    offset = step
    while middle - offset >= available_low or middle + offset <= available_high:
        if middle + offset <= available_high:
            centres.append(_point_at_length(points, cumulative, middle + offset))
        if middle - offset >= available_low:
            centres.append(_point_at_length(points, cumulative, middle - offset))
        offset += step
    return centres


def _run_extent(
    labels: Tuple[SceneText, ...], horizontal: bool
) -> float:
    """Half the label block along a run, plus the bend margin."""
    width = max((text_width(item.text, item.size) for item in labels), default=0.0)
    height = sum(item.size * LINE_HEIGHT for item in labels)
    half = width / 2 + 2.0 if horizontal else height / 2 + 1.0
    return half + LABEL_BEND_MARGIN


def _interval_horizontal(line: SceneLine, low: float, high: float) -> bool:
    """Is the straight run between two path distances mostly horizontal?"""
    points = line_points(line)
    cumulative = _path_cumulative_lengths(points)
    middle = (low + high) / 2
    first = _point_at_length(points, cumulative, max(low, middle - 0.5))
    second = _point_at_length(points, cumulative, min(high, middle + 0.5))
    return abs(second[0] - first[0]) >= abs(second[1] - first[1])


def _perpendicular(line: SceneLine) -> Tuple[float, float]:
    """The unit perpendicular of the line's longest segment."""
    start, end = _longest_segment(line_points(line))
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = math.hypot(dx, dy)
    if length <= 0:
        return 0.0, 1.0
    return -dy / length, dx / length


def _label_offset(line: SceneLine) -> float:
    """How far a label sits from its line: half its height plus 2 pt."""
    return sum(item.size * LINE_HEIGHT for item in line.label) / 2 + LABEL_SIDE_GAP


def _label_candidates(
    line: SceneLine,
    frames: List[SceneFrame],
    boxes: List[SceneBox],
    others: List[Tuple[float, float, float, float]],
) -> Iterator[Tuple[Tuple[float, float], Tuple[SceneText, ...]]]:
    """Every centre to try, in resolution order, with the label text it uses.

    1. Slide along the line, longest clear stretch first, keeping the label on
       the side it already sits on (a parallel relation keeps its side).
    2. Try the other side of the line, half the label height plus 2 pt away.
    3. Re-wrap narrower: at least ``MIN_RELATION_LABEL_WIDTH`` first, then one
       narrower pass, before the text becomes a marker.
    """
    intervals = clear_intervals(line, frames)
    if not intervals:
        return
    labels = line.label
    perpendicular_x, perpendicular_y = _perpendicular(line)
    current_x, current_y = line.label_dx, line.label_dy
    for low, high, _, low_bend, high_bend in intervals:
        extent = _run_extent(labels, _interval_horizontal(line, low, high))
        for centre in _interval_centres(
            line, low, high, extent if low_bend else 0.0, extent if high_bend else 0.0
        ):
            yield (centre[0] + current_x, centre[1] + current_y), labels

    # The other side of the line. A parallel relation already sits on one side,
    # so its mirror is the opposite offset; a label on the line tries both.
    offsets: List[Tuple[float, float]] = []
    if current_x or current_y:
        offsets.append((-current_x, -current_y))
    else:
        offset = _label_offset(line)
        offsets.extend(
            (
                (perpendicular_x * offset, perpendicular_y * offset),
                (-perpendicular_x * offset, -perpendicular_y * offset),
            )
        )
    for shift_x, shift_y in offsets:
        for low, high, _, low_bend, high_bend in intervals:
            extent = _run_extent(labels, _interval_horizontal(line, low, high))
            for centre in _interval_centres(
                line, low, high, extent if low_bend else 0.0, extent if high_bend else 0.0
            ):
                yield (centre[0] + shift_x, centre[1] + shift_y), labels

    # A narrower wrap, never below the minimum readable width first; only when
    # that cannot fit does one narrower pass run before the marker.
    widest = max(text_width(item.text, item.size) for item in labels)
    widths: List[float] = []
    width = widest - LABEL_REWRAP_STEP
    while width >= MIN_LABEL_WRAP_WIDTH:
        widths.append(width)
        width -= LABEL_REWRAP_STEP
    ordered = [value for value in widths if value >= MIN_RELATION_LABEL_WIDTH] + [
        value for value in widths if value < MIN_RELATION_LABEL_WIDTH
    ]
    for width in ordered:
        narrowed = _rewrapped(labels, width, line)
        if len(narrowed) <= MAX_RELATION_LINES and narrowed != labels:
            narrowed_offset = _label_offset(replace(line, label=narrowed))
            shifts = [(current_x, current_y)]
            if not (current_x or current_y):
                shifts.extend(
                    (
                        (perpendicular_x * narrowed_offset, perpendicular_y * narrowed_offset),
                        (-perpendicular_x * narrowed_offset, -perpendicular_y * narrowed_offset),
                    )
                )
            for shift_x, shift_y in shifts:
                for low, high, _, low_bend, high_bend in intervals:
                    extent = _run_extent(narrowed, _interval_horizontal(line, low, high))
                    for centre in _interval_centres(
                        line,
                        low,
                        high,
                        extent if low_bend else 0.0,
                        extent if high_bend else 0.0,
                    ):
                        yield (centre[0] + shift_x, centre[1] + shift_y), narrowed


def _place_line_label(
    line: SceneLine,
    frames: List[SceneFrame],
    boxes: Optional[List[SceneBox]] = None,
    others: Optional[List[Tuple[float, float, float, float]]] = None,
    relation_lines: Optional[List[SceneLine]] = None,
) -> SceneLine:
    """The first candidate position whose whole block is clear, or the line."""
    boxes = boxes or []
    others = others or []
    for centre, labels in _label_candidates(line, frames, boxes, others):
        rect = _label_rect_at(labels, centre[0], centre[1])
        if rect is not None and _label_is_clear(
            rect, frames, boxes, others, relation_lines, line
        ):
            chosen = replace(line, label=labels)
            return _with_label_center(chosen, centre)
    return line


def _label_rect_index(
    lines: List[SceneLine], skip: int
) -> List[Tuple[float, float, float, float]]:
    rects: List[Tuple[float, float, float, float]] = []
    for index, line in enumerate(lines):
        if index == skip:
            continue
        rect = line_obstacle_rect(line)
        if rect is not None:
            rects.append(rect)
    return rects


def _first_label_conflict(lines: List[SceneLine]) -> Optional[Tuple[int, int]]:
    for first in range(len(lines)):
        first_rect = line_label_rect(lines[first])
        if first_rect is None:
            continue
        for second in range(first + 1, len(lines)):
            second_rect = line_label_rect(lines[second])
            if second_rect is not None and rects_intersect(first_rect, second_rect):
                return first, second
    return None


# How many times two labels may trade places before the later one becomes a
# marker. Two passes settle every fixture; the bound keeps a pathological
# diagram from looping.
MAX_LABEL_PASSES = 4


def place_line_labels(
    lines: List[SceneLine],
    frames: List[SceneFrame],
    boxes: Optional[List[SceneBox]] = None,
) -> List[SceneLine]:
    """Give every relation label a clear position, deterministically.

    Each label first stays where the phase 1-9 rule put it when that spot is
    clear; otherwise it slides along its own line (longest clear stretch first),
    tries the other side, then a narrower wrap. Two labels in the same place are
    settled by moving the earlier one first; a label that still covers
    something becomes a numbered marker whose text moves to the key under the
    figure. Same input, same bytes.
    """
    boxes = list(boxes or [])
    placed: List[SceneLine] = []
    for line in lines:
        if not line.label:
            placed.append(line)
            continue
        others = _label_rect_index(placed, skip=-1)
        placed.append(_place_line_label(line, frames, boxes, others, lines))

    for _ in range(MAX_LABEL_PASSES):
        conflict = _first_label_conflict(placed)
        if conflict is None:
            break
        first, second = conflict
        moved = False
        for index in (first, second):
            others = _label_rect_index(placed, skip=index)
            candidate = _place_line_label(
                placed[index], frames, boxes, others, placed
            )
            if candidate != placed[index]:
                placed[index] = candidate
                moved = True
                break
        if not moved:
            break

    return _replace_clashing_labels_with_markers(placed, frames, boxes)


def _replace_clashing_labels_with_markers(
    placed: List[SceneLine], frames: List[SceneFrame], boxes: List[SceneBox]
) -> List[SceneLine]:
    """Turn a label that still covers something into a numbered marker."""
    chosen: List[bool] = [False] * len(placed)
    # Walk backwards so the later relation of a pair gives way first, then number
    # the markers in relation order for a stable key.
    for index in range(len(placed) - 1, -1, -1):
        line = placed[index]
        rect = line_label_rect(line)
        if rect is None:
            continue
        others = [
            other
            for position, other_line in enumerate(placed)
            if position != index
            for other in [line_obstacle_rect(other_line)]
            if other is not None
        ]
        if _label_is_clear(rect, frames, boxes, others, placed, line):
            continue
        nudged = _label_off_own_head(line, frames, boxes, others, placed)
        if nudged is not None:
            placed[index] = nudged
            continue
        chosen[index] = True

    number = 0
    result: List[SceneLine] = []
    for index, line in enumerate(placed):
        if not chosen[index]:
            result.append(line)
            continue
        number += 1
        result.append(_marker_for(line, number, frames, boxes, result))
    return result


def _label_off_own_head(
    line: SceneLine,
    frames: List[SceneFrame],
    boxes: List[SceneBox],
    others: List[Tuple[float, float, float, float]],
    placed: List[SceneLine],
) -> Optional[SceneLine]:
    """The label slid back along its last run until it clears its own arrowhead.

    A label on a short run between two rows can cover the head at its end and
    hide the line's direction. Sliding it towards the source keeps the text on
    the line; ``None`` when no slide up to the run's length is clear.
    """
    rect = line_label_rect(line)
    if rect is None or not covers_own_head(rect, line):
        return None
    points = line_points(line)
    (px, py), (tx, ty) = points[-2], points[-1]
    length = math.hypot(tx - px, ty - py)
    if length == 0:
        return None
    ux, uy = (px - tx) / length, (py - ty) / length
    step = 2.0
    shift = step
    while shift <= length:
        moved = replace(line, label_dx=line.label_dx + ux * shift, label_dy=line.label_dy + uy * shift)
        moved_rect = line_label_rect(moved)
        if moved_rect is not None and _label_is_clear(moved_rect, frames, boxes, others, placed, line):
            return moved
        shift += step
    return None


def _marker_for(
    line: SceneLine,
    number: int,
    frames: List[SceneFrame],
    boxes: List[SceneBox],
    placed: List[SceneLine],
) -> SceneLine:
    """A numbered circle on the line, where a label could not fit."""
    others = [
        rect for rect in (line_obstacle_rect(other) for other in placed) if rect is not None
    ]
    intervals = clear_intervals(line, frames)
    for low, high, _, low_bend, high_bend in intervals:
        extent = MARKER_RADIUS + LABEL_BEND_MARGIN
        for centre in _interval_centres(
            line, low, high, extent if low_bend else 0.0, extent if high_bend else 0.0
        ):
            rect = (
                centre[0] - MARKER_RADIUS,
                centre[1] - MARKER_RADIUS,
                2 * MARKER_RADIUS,
                2 * MARKER_RADIUS,
            )
            if _label_is_clear(rect, frames, boxes, others, placed, line):
                return replace(
                    line,
                    marker=number,
                    label_x=centre[0],
                    label_y=centre[1],
                    label_dx=0.0,
                    label_dy=0.0,
                )
    return replace(line, marker=number, label_dx=0.0, label_dy=0.0)


def clear_line_label_center(
    line: SceneLine,
    frames: List[SceneFrame],
    boxes: Optional[List[SceneBox]] = None,
) -> Optional[Tuple[float, float]]:
    """Where a line's label can sit clear of frames, headers, boxes and labels.

    ``None`` means the label has to move along the line or become a marker; the
    validator reports what is still covered.
    """
    if not line.label:
        return None
    for _, _, centre, _, _ in clear_intervals(line, frames):
        rect = _label_rect_at(
            line.label, centre[0] + line.label_dx, centre[1] + line.label_dy
        )
        if rect is not None and _label_is_clear(rect, frames, boxes):
            return centre
    return None


def _with_label_center(line: SceneLine, centre: Tuple[float, float]) -> SceneLine:
    old_x, old_y = line_label_center(line)
    if abs(centre[0] - old_x) <= 0.01 and abs(centre[1] - old_y) <= 0.01:
        return line
    return replace(
        line,
        label_x=centre[0],
        label_y=centre[1],
        label_dx=0.0,
        label_dy=0.0,
    )


def line_stroke(line: SceneLine) -> str:
    """The stroke colour of a line: an explicit one, else the relation style."""
    return line.stroke or DIAGRAM_STYLES["relation"]["stroke"]


def line_dash(line: SceneLine) -> str:
    """The drawn dash pattern of a line: ``solid``, ``dashed`` or ``dotted``.

    A named line kind carries its own pattern; every other line keeps the phase 1
    boolean ``dashed``.
    """
    if line.dash:
        return line.dash
    return "dashed" if line.dashed else "solid"


# ---- Technology pills (phase 15 R1) ----

# Room between a pill's text and its rounded border.
PILL_PAD_X = 4.0
PILL_PAD_Y = 1.0
# How far a pill moves along its segment while it looks for a free spot.
PILL_SLIDE_STEP = 4.0
# A pill keeps this much clear space around itself.
PILL_CLEARANCE = 1.0
PILL_FILL = "#FFFFFF"
PILL_STROKE = "#8A8886"
PILL_TEXT_COLOR = "#222222"
PILL_DEFAULT_SIZE = RELATION_SIZE


def relation_pill_text(relation) -> Optional[str]:
    """The text of a relation's technology pill, or None when it draws none."""
    value = getattr(relation, "pill", None)
    if value is False:
        return None
    if value == "port":
        # ``pill: port`` shows only the port (phase 16 R5).
        from docforge.diagrams.economy import port_of

        technology = (getattr(relation, "technology", None) or "").strip()
        return port_of(technology) or technology or None
    if isinstance(value, str):
        return value
    return (getattr(relation, "technology", None) or "").strip() or None


def pill_size(text: str, size: float) -> Tuple[float, float]:
    """The drawn extent of a pill holding one line of text."""
    return text_width(text, size) + 2 * PILL_PAD_X, size * LINE_HEIGHT + 2 * PILL_PAD_Y


def _pill_rect(
    centre: Tuple[float, float], width: float, height: float
) -> Tuple[float, float, float, float]:
    return (
        centre[0] - width / 2,
        centre[1] - height / 2,
        width,
        height,
    )


def _overlap_area(
    first: Tuple[float, float, float, float], second: Tuple[float, float, float, float]
) -> float:
    dx = min(first[0] + first[2], second[0] + second[2]) - max(first[0], second[0])
    dy = min(first[1] + first[3], second[1] + second[3]) - max(first[1], second[1])
    return dx * dy if dx > 0 and dy > 0 else 0.0


# Half the width of an arrowhead, as the SVG and Office emitters draw it.
ARROW_HALF_WIDTH = 4.0
# Clear space between a pill and an arrowhead, so the head stays visible.
ARROW_PILL_GAP = 2.0


def arrow_head_rects(line: SceneLine) -> List[Tuple[float, float, float, float]]:
    """The squares a line's arrowheads cover, with a little clear space.

    A pill must not cover the head of its own line or of any other, or the
    reader loses the direction of the line (a short run between two rows is
    where this happens).
    """
    if line.arrow == "none":
        return []
    points = line_points(line)
    ends = [(points[-1], points[-2])]
    if line.bidirectional:
        ends.append((points[0], points[1]))
    rects = []
    for tip, previous in ends:
        dx, dy = tip[0] - previous[0], tip[1] - previous[1]
        length = math.hypot(dx, dy) or 1.0
        ux, uy = dx / length, dy / length
        base = (tip[0] - ux * ARROW_LENGTH, tip[1] - uy * ARROW_LENGTH)
        xs = (tip[0], base[0] - uy * ARROW_HALF_WIDTH, base[0] + uy * ARROW_HALF_WIDTH)
        ys = (tip[1], base[1] + ux * ARROW_HALF_WIDTH, base[1] - ux * ARROW_HALF_WIDTH)
        gap = ARROW_PILL_GAP
        rects.append(
            (min(xs) - gap, min(ys) - gap, max(xs) - min(xs) + 2 * gap, max(ys) - min(ys) + 2 * gap)
        )
    return rects


def covers_own_head(rect: Tuple[float, float, float, float], line: SceneLine) -> bool:
    """Does a label rectangle cover the arrowhead itself, not just its clear space?

    The pill gap around a head keeps other pills off it; a line's own label may
    touch that gap, as the saved drawings do, but never the head.
    """
    gap = ARROW_PILL_GAP
    return any(
        rects_intersect(rect, (x + gap, y + gap, w - 2 * gap, h - 2 * gap))
        for x, y, w, h in arrow_head_rects(line)
    )


def frame_border_rects(frame) -> List[Tuple[float, float, float, float]]:
    """The four edges of a frame, as thin rectangles a pill may not cover."""
    half = 0.5
    return [
        (frame.x - half, frame.y - half, frame.w + 2 * half, 2 * half),
        (frame.x - half, frame.y + frame.h - half, frame.w + 2 * half, 2 * half),
        (frame.x - half, frame.y - half, 2 * half, frame.h + 2 * half),
        (frame.x + frame.w - half, frame.y - half, 2 * half, frame.h + 2 * half),
    ]


def _pill_probe(rect: Tuple[float, float, float, float]) -> Tuple[float, float, float, float]:
    return (
        rect[0] - PILL_CLEARANCE,
        rect[1] - PILL_CLEARANCE,
        rect[2] + 2 * PILL_CLEARANCE,
        rect[3] + 2 * PILL_CLEARANCE,
    )


def _pill_line_probe(
    rect: Tuple[float, float, float, float]
) -> Tuple[float, float, float, float]:
    """The rectangle a stroke may not enter: the pill plus half a point."""
    return (rect[0] - 0.5, rect[1] - 0.5, rect[2] + 1.0, rect[3] + 1.0)


def _pill_is_clear(
    rect: Tuple[float, float, float, float],
    own: SceneLine,
    obstacles: Sequence[Tuple[float, float, float, float]],
    lines: Sequence[SceneLine],
) -> bool:
    probe = _pill_probe(rect)
    if any(rects_intersect(probe, obstacle) for obstacle in obstacles):
        return False
    line_probe = _pill_line_probe(rect)
    for line in lines:
        if line is own:
            continue
        points = line_points(line)
        if any(
            segment_crosses_rect(start, end, line_probe)
            for start, end in zip(points, points[1:])
        ):
            return False
    return True


def _pill_conflict_score(
    rect: Tuple[float, float, float, float],
    own: SceneLine,
    obstacles: Sequence[Tuple[float, float, float, float]],
    lines: Sequence[SceneLine],
) -> float:
    """How badly a candidate spot collides; zero is free."""
    probe = _pill_probe(rect)
    score = sum(_overlap_area(probe, obstacle) for obstacle in obstacles)
    line_probe = _pill_line_probe(rect)
    for line in lines:
        if line is own:
            continue
        points = line_points(line)
        if any(
            segment_crosses_rect(start, end, line_probe)
            for start, end in zip(points, points[1:])
        ):
            # A stroke through the pill hides its text, so it costs more than a
            # grazed box corner does.
            score += 1000.0
    return score


def _segments_by_length(
    line: SceneLine,
) -> List[Tuple[Tuple[float, float], Tuple[float, float]]]:
    points = line_points(line)
    segments = list(zip(points, points[1:]))
    return sorted(
        segments,
        key=lambda segment: -math.hypot(
            segment[1][0] - segment[0][0], segment[1][1] - segment[0][1]
        ),
    )


def _slide_centres(
    segment: Tuple[Tuple[float, float], Tuple[float, float]],
    width: float,
    height: float,
) -> List[Tuple[float, float]]:
    """Points along a segment, from its centre outwards, where a pill fits."""
    (x1, y1), (x2, y2) = segment
    length = math.hypot(x2 - x1, y2 - y1)
    middle = ((x1 + x2) / 2, (y1 + y2) / 2)
    if length <= 0:
        return [middle]
    ux, uy = (x2 - x1) / length, (y2 - y1) / length
    # How much of the segment the pill itself covers: its width across a
    # horizontal run, its height across a vertical one.
    extent = abs(ux) * width + abs(uy) * height
    reach = max(0.0, length / 2 - extent / 2 - PILL_CLEARANCE)
    centres = [middle]
    step = PILL_SLIDE_STEP
    while step <= reach + 1e-9:
        centres.append((middle[0] - ux * step, middle[1] - uy * step))
        centres.append((middle[0] + ux * step, middle[1] + uy * step))
        step += PILL_SLIDE_STEP
    return centres


def _relation_line_pairs(relations, lines: Sequence[SceneLine]):
    """Pair each relation with its drawn line, in YAML order."""
    if len(relations) == len(lines):
        return list(zip(relations, lines))
    pairs = []
    used: set = set()
    for relation in relations:
        found = None
        for index, line in enumerate(lines):
            if index in used:
                continue
            if line.source == relation.from_ and line.target == relation.to:
                found = (index, line)
                break
        if found is not None:
            used.add(found[0])
        pairs.append((relation, found[1] if found else None))
    return pairs


def place_pills(
    scene: Scene,
    diagram,
    size: Optional[float] = None,
    boxes: Optional[Sequence[Tuple[float, float, float, float]]] = None,
) -> List[ScenePill]:
    """Place each relation's technology pill on its line (phase 15 R1).

    The pill starts at the middle of the line's longest straight segment and
    slides outwards along it, then along the next longest, until it touches no
    box, frame header, step badge, other pill or other line. When nothing is
    free it keeps the clearest spot and is recorded as not placed, so the check
    can report it and the reader still sees the text.

    ``boxes`` overrides the element obstacles: the cloud style passes the icon
    and label rectangles it actually draws, not the whole empty cell.
    """
    if not relation_labels_technology(diagram):
        return []
    relations = list(getattr(diagram, "relations", ()) or ())
    if not relations:
        return []
    text_size = (
        size if size is not None else (scene_min_font_size(scene) or PILL_DEFAULT_SIZE)
    )
    lines = scene.lines  # a joined step badge moves its line's label point
    obstacles: List[Tuple[float, float, float, float]] = (
        list(boxes)
        if boxes is not None
        else [(box.x, box.y, box.w, box.h) for box in scene.boxes]
    )
    obstacles.extend(
        rect
        for frame in scene.frames
        for rect in (frame_label_rect(frame),)
        if rect is not None
    )
    obstacles.extend(
        rect
        for line in lines
        for rect in (marker_rect(line),)
        if rect is not None
    )
    obstacles.extend(rect for line in lines for rect in arrow_head_rects(line))
    # A pill on a frame's border hides where the line enters the frame.
    obstacles.extend(rect for frame in scene.frames for rect in frame_border_rects(frame))
    pills: List[ScenePill] = []
    for relation, line in _relation_line_pairs(relations, lines):
        text = relation_pill_text(relation)
        if text is None or line is None:
            continue
        width, height = pill_size(text, text_size)
        chosen: Optional[Tuple[float, float]] = None
        clearest: Optional[Tuple[float, float]] = None
        clearest_score = float("inf")
        for segment in _segments_by_length(line):
            for centre in _slide_centres(segment, width, height):
                rect = _pill_rect(centre, width, height)
                if _pill_is_clear(rect, line, obstacles, lines):
                    chosen = centre
                    break
                score = _pill_conflict_score(rect, line, obstacles, lines)
                if score < clearest_score:
                    clearest, clearest_score = centre, score
            if chosen is not None:
                break
        beside = False
        if chosen is None and line.marker:
            joined = _joined_with_marker(line, width, height, obstacles, lines)
            if joined is not None:
                chosen, marker_centre = joined
                old = marker_rect(line)
                if old in obstacles:
                    obstacles.remove(old)
                moved = replace(
                    line,
                    label_x=marker_centre[0] - line.label_dx,
                    label_y=marker_centre[1] - line.label_dy,
                )
                index = next(i for i, item in enumerate(lines) if item is line)
                lines[index] = moved
                line = moved
                obstacles.append(marker_rect(line))
        if chosen is None:
            chosen = _beside_line(line, width, height, obstacles, lines)
            beside = chosen is not None
        placed = chosen is not None
        if chosen is None:
            chosen = clearest or (
                (line.x1 + line.x2) / 2,
                (line.y1 + line.y2) / 2,
            )
        rect = _pill_rect(chosen, width, height)
        obstacles.append(rect)
        pills.append(
            ScenePill(
                x=rect[0],
                y=rect[1],
                w=width,
                h=height,
                text=SceneText(text, text_size),
                source=line.source,
                target=line.target,
                fill=PILL_FILL,
                stroke=PILL_STROKE,
                radius=height / 2,
                placed=placed,
                beside=beside,
            )
        )
    return pills


# The gap between a step badge and the pill it is joined to.
JOINED_GAP = 2.0
# How much nearer its own line a pill beside the line must be than any other.
BESIDE_MARGIN = 6.0


def _point_segment_distance(point, start, end) -> float:
    (px, py), (x1, y1), (x2, y2) = point, start, end
    dx, dy = x2 - x1, y2 - y1
    length = dx * dx + dy * dy
    t = 0.0 if length == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / length))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def _joined_with_marker(line, width, height, obstacles, lines):
    """A spot on the line for the step badge and the pill side by side.

    The badge and the pill are one block: the badge first, then the pill, so
    the pair needs less room than two items with clear space between them.
    Returns the pill centre and the badge centre, or None.
    """
    own = marker_rect(line)
    others = [rect for rect in obstacles if rect != own]
    diameter = 2 * MARKER_RADIUS
    for segment in _segments_by_length(line):
        (x1, y1), (x2, y2) = segment
        length = math.hypot(x2 - x1, y2 - y1)
        if length <= 0:
            continue
        ux, uy = (x2 - x1) / length, (y2 - y1) / length
        if ux < -1e-9 or (abs(ux) <= 1e-9 and uy < 0):
            # Reading order: the badge on the left of the pill, or above it.
            ux, uy = -ux, -uy
        extent = abs(ux) * width + abs(uy) * height
        total = diameter + JOINED_GAP + extent
        # Slide the pair as one block of its total length along the segment.
        unit_w = abs(ux) * total + abs(uy) * max(width, diameter)
        unit_h = abs(uy) * total + abs(ux) * max(height, diameter)
        for centre in _slide_centres(segment, unit_w, unit_h):
            badge = (centre[0] - ux * (total / 2 - MARKER_RADIUS), centre[1] - uy * (total / 2 - MARKER_RADIUS))
            pill = (centre[0] + ux * (total / 2 - extent / 2), centre[1] + uy * (total / 2 - extent / 2))
            badge_rect = (badge[0] - MARKER_RADIUS, badge[1] - MARKER_RADIUS, diameter, diameter)
            pill_rect = _pill_rect(pill, width, height)
            if _pill_is_clear(pill_rect, line, others, lines) and _pill_is_clear(
                badge_rect, line, others, lines
            ):
                return pill, badge
    return None


def _beside_line(line, width, height, obstacles, lines):
    """A spot next to the line, for a pill that fits nowhere on it.

    A vertical run takes the pill on its right, then its left; a horizontal run
    above, then below. The spot must be clearly nearer its own line than any
    other, so the reader pairs them without doubt.
    """
    for segment in _segments_by_length(line):
        (x1, y1), (x2, y2) = segment
        length = math.hypot(x2 - x1, y2 - y1)
        if length <= 0:
            continue
        ux, uy = (x2 - x1) / length, (y2 - y1) / length
        vertical = abs(uy) > abs(ux)
        # Far enough out to clear an arrowhead on the run, and no further.
        across = (
            (width if vertical else height) / 2
            + ARROW_HALF_WIDTH
            + ARROW_PILL_GAP
            + 2 * PILL_CLEARANCE
        )
        sides = ((across, 0.0), (-across, 0.0)) if vertical else ((0.0, -across), (0.0, across))
        for centre in _slide_centres(segment, width, height):
            for ox, oy in sides:
                spot = (centre[0] + ox, centre[1] + oy)
                rect = _pill_rect(spot, width, height)
                if not _pill_is_clear(rect, line, obstacles, lines):
                    continue
                own = _point_segment_distance(spot, *segment)
                nearest = min(
                    (
                        _point_segment_distance(spot, start, end)
                        for other in lines
                        if other is not line
                        for start, end in zip(line_points(other), line_points(other)[1:])
                    ),
                    default=float("inf"),
                )
                if nearest >= own + BESIDE_MARGIN:
                    return spot
    return None


def with_pills(
    scene: Scene,
    diagram,
    boxes: Optional[Sequence[Tuple[float, float, float, float]]] = None,
    key_text: Optional[bool] = None,
) -> Scene:
    """Attach the technology pills to a finished scene and grow its canvas.

    The pill uses the diagram's smallest drawn text size, including the key the
    figure is about to gain, so a scaled-down figure never prints it smaller
    than the rest of its text. ``boxes`` overrides the element obstacles for a
    style that draws less than the whole cell (the cloud style); ``key_text``
    says whether a key or legend will actually be drawn.
    """
    from docforge.diagrams.bundles import bundle_lines, shared_pill_diagram

    scene = bundle_lines(scene, diagram)
    diagram = shared_pill_diagram(scene, diagram)
    if not relation_labels_technology(diagram):
        return scene
    size = scene_min_font_size(scene) or PILL_DEFAULT_SIZE
    if key_text is None:
        from docforge.diagrams.legend import legend_mode

        key_text = (
            legend_mode(diagram) == "auto"
            or bool(getattr(diagram, "lines", None))
            or any(line.marker for line in scene.lines)
        )
    if key_text:
        size = min(size, LEGEND_SIZE)
    pills = place_pills(scene, diagram, size, boxes)
    if not pills:
        return scene
    scene.pills = pills
    scene.width = max(scene.width, max(pill.x + pill.w for pill in pills) + MARGIN)
    scene.height = max(scene.height, max(pill.y + pill.h for pill in pills) + MARGIN)
    return scene


def text_width(text: str, size: float) -> float:
    """Fixed width estimate: average character width 0.55 * font size."""
    return len(text) * size * CHAR_WIDTH_FACTOR


def wrap_text(text: Optional[str], width: float, size: float) -> List[str]:
    """Wrap with a fixed character estimate, so every machine breaks the same way."""
    if not text:
        return []
    per_line = max(1, int(width / (size * CHAR_WIDTH_FACTOR)))
    return textwrap.wrap(
        text, width=per_line, break_long_words=True, break_on_hyphens=False
    ) or [text]


def box_text_width() -> float:
    return CELL_W - 2 * TEXT_PAD


def can_radius(height: float, compact: bool = False) -> float:
    """The vertical radius of a cylinder cap, in points.

    Only a box drawn with ``size: small`` uses the flat compact cap (8 pt of
    height): its 56 pt cell would otherwise let the curve swallow the text.
    Every other box keeps the historical cap — 12 pt for a normal cell, a
    quarter of the height below 24 pt — whether it is a sequence participant,
    a legend swatch or an ordinary diagram element.
    """
    if height <= 0:
        return 0.0
    if compact:
        return min(COMPACT_CAN_CAP_HEIGHT / 2, height / 4)
    return CAN_CAP_RY if height > 2 * CAN_CAP_RY else height / 4


def can_cap_height(height: float, compact: bool = False) -> float:
    """The height of a cylinder's top cap, from the box top to its lower arc.

    This is the cap the SVG ellipse draws and the outline clipping assumes, so
    text, arrows and the visible curve agree. A very short box keeps a quarter
    of its height as the radius, as the SVG does.
    """
    return 2 * can_radius(height, compact)


def box_text_inset(shape: str, height: float, compact: bool = False) -> float:
    """The room a shape's cap takes from the top of its text area, in points."""
    return can_cap_height(height, compact) if shape == "can" else 0.0


def _box_unit_centre(box: SceneBox, unit_height: float) -> float:
    """The centre of the icon + label unit inside a shape's text area."""
    if box.shape != "can":
        return box.y + box.h / 2
    cap_bottom = box.y + can_cap_height(box.h, box.compact)
    centre = box.y + box.h / 2
    if centre - unit_height / 2 >= cap_bottom + TEXT_PAD:
        return centre
    area_top = cap_bottom + TEXT_PAD
    area_height = box.h - can_cap_height(box.h, box.compact) - 2 * TEXT_PAD
    return area_top + max(area_height, unit_height) / 2


def box_icon_rect(box: SceneBox, icon: object, tile: bool = False) -> SceneIcon:
    """The 24 pt icon box above the label, centred as one unit with the text."""
    block_height = sum(line.size * LINE_HEIGHT for line in box.text)
    unit_height = ICON_BOX_SIZE + ICON_BOX_GAP + block_height
    box_top = _box_unit_centre(box, unit_height) - unit_height / 2
    box_left = box.x + (box.w - ICON_BOX_SIZE) / 2
    width, height = fit_icon_size(icon, ICON_BOX_SIZE)
    return SceneIcon(
        box_left + (ICON_BOX_SIZE - width) / 2,
        box_top + (ICON_BOX_SIZE - height) / 2,
        width,
        height,
        icon,
        tile=tile,
        box_width=ICON_BOX_SIZE,
        box_height=ICON_BOX_SIZE,
    )


def box_text_center(box: SceneBox, block_height: float) -> float:
    """The vertical centre of a box's text block.

    A cylinder's cap covers the top of the box. A tall box keeps its historical
    centre when the block already clears the cap, so the classic C4 output does
    not move. A short box (a sequence participant) places the block below the
    cap, and never above it even when the text overflows. An icon and the label
    are centred as one unit, with the icon above the label.
    """
    if box.icon is not None:
        icon_box = box.icon.box_height or ICON_BOX_SIZE
        unit_height = icon_box + ICON_BOX_GAP + block_height
        unit_centre = _box_unit_centre(box, unit_height)
        return unit_centre + (icon_box + ICON_BOX_GAP) / 2
    centre = box.y + box.h / 2
    if box.shape != "can":
        return centre
    cap_bottom = box.y + can_cap_height(box.h, box.compact)
    if centre - block_height / 2 >= cap_bottom + TEXT_PAD:
        return centre
    area_top = cap_bottom + TEXT_PAD
    area_height = box.h - can_cap_height(box.h, box.compact) - 2 * TEXT_PAD
    return area_top + max(area_height, block_height) / 2


def _indexed(values: List[int]) -> Dict[int, int]:
    return {value: index for index, value in enumerate(sorted(set(values)))}


def element_is_compact(element: Element) -> bool:
    """Whether the element asks for the compact ``size: small`` box."""
    return getattr(element, "size", "normal") == "small"


def element_size(element: Element) -> Tuple[float, float]:
    """The box an element asks for before its row and column grow to hold it."""
    size = getattr(element, "size", "normal")
    if size == "small":
        return SMALL_CELL_W, SMALL_CELL_H
    if size == "wide":
        return CELL_W * WIDE_SCALE, CELL_H
    return CELL_W, CELL_H


def relation_labels_hidden(diagram) -> bool:
    """Whether the diagram draws no relation label on the figure.

    Phase 15 adds ``technology``: the label is still not drawn, but each
    relation's technology becomes a pill on its line. Every phase 13/14 rule
    gated on hidden labels (compact gaps, compact frame headers, routing) applies
    to that mode as well, so both answer this question.
    """
    return getattr(diagram, "relation_labels", "shown") in ("hidden", "technology")


def relation_labels_technology(diagram) -> bool:
    """Whether the diagram draws each relation's technology as a pill on its line."""
    return getattr(diagram, "relation_labels", "shown") == "technology"


def uses_new_layout(diagram) -> bool:
    """Whether the diagram asks for a phase 13 feature (hidden labels, size, span).

    Default diagrams keep the historical geometry exactly; the compact spacing
    levers apply only when one of the new fields is actually used.
    """
    if relation_labels_hidden(diagram):
        return True
    return uses_sized_tracks(diagram)


def frames_compact(diagram) -> bool:
    """Whether frame headers use the compact band.

    Phase 14 R4: the default is ``compact`` once a phase 13 feature (hidden
    labels, ``size`` or ``span``) is used, and ``normal`` otherwise; an explicit
    ``frames:`` field always wins.
    """
    mode = getattr(diagram, "frames", None)
    if mode == "compact":
        return True
    if mode == "normal":
        return False
    return uses_new_layout(diagram)


def uses_sized_tracks(diagram) -> bool:
    """Whether any element asks for its own box size or a spanned block.

    Only then can a track grow wider or taller than a single element, so only
    then does a single-cell element need to be centred inside its cell. Without
    it every track is uniform and the historical geometry is unchanged.
    """
    for element in getattr(diagram, "elements", ()):
        if getattr(element, "size", "normal") != "normal":
            return True
        if list(getattr(element, "span", [1, 1])) != [1, 1]:
            return True
    return False


def scene_margin(diagram, caption: bool = True) -> float:
    """The canvas margin; a deck that draws its own title can use a tighter one."""
    if not caption and uses_new_layout(diagram):
        return COMPACT_MARGIN
    return MARGIN


def boundary_pad(diagram) -> float:
    """The pad around a frame: tighter once a phase 13 feature is used.

    ``spacing:`` scales it with the track gaps (phase 15 R4), so a wide diagram
    keeps its frames as far apart as its boxes.
    """
    pad = COMPACT_BOUNDARY_PAD if uses_new_layout(diagram) else BOUNDARY_PAD
    return pad * spacing_scale(diagram)


def compact_frame_label(label: str, technology: Optional[str]) -> Tuple[str, None]:
    """One header line for a compact diagram: label and technology together."""
    if technology:
        return f"{label} · {technology}", None
    return label, None


def technology_pill_room(diagram) -> Tuple[float, float]:
    """The widest and tallest technology pill a diagram draws, with clearance.

    A diagram with ``relation_labels: technology`` reserves this room in its
    column and row gaps, so a pill on a line that crosses the gap touches no box.
    The reservation uses the largest text size a pill can take, so a pill drawn
    at the figure's smallest size always fits.
    """
    relations = list(getattr(diagram, "relations", ()) or ())
    texts = [text for text in (relation_pill_text(r) for r in relations) if text]
    if not texts:
        return 0.0, 0.0
    widest = max(pill_size(text, TECHNOLOGY_SIZE)[0] for text in texts)
    tallest = max(pill_size(text, TECHNOLOGY_SIZE)[1] for text in texts)
    if getattr(diagram, "style", None) == "cloud" and any(
        getattr(relation, "step", None) is not None for relation in relations
    ):
        # The gap also holds the numbered step badge: a pill beside it needs the
        # badge's diameter on top of its own width.
        widest += 2 * MARKER_RADIUS
    return widest + 2 * PILL_CLEARANCE, tallest + 2 * PILL_CLEARANCE


def base_gaps(diagram) -> Tuple[float, float]:
    """The horizontal and vertical gap before frames need more room.

    Phase 15 R4: ``spacing: compact``/``wide`` scales the base gap; the frame
    pads that grow a gap are scaled by :func:`boundary_pad` separately.
    """
    if getattr(diagram, "spacing", None) == "auto":
        # Phase 18 R3: start tight; the room pass widens only the gaps a pill,
        # a frame or a ``length`` actually needs.
        return _spacing(diagram, HIDDEN_GAP_X, HIDDEN_GAP_Y)
    if relation_labels_technology(diagram):
        room_x, room_y = technology_pill_room(diagram)
        if room_x or room_y:
            return _spacing(diagram, max(HIDDEN_GAP_X, room_x), max(HIDDEN_GAP_Y, room_y))
    if relation_labels_hidden(diagram):
        return _spacing(diagram, HIDDEN_GAP_X, HIDDEN_GAP_Y)
    return _spacing(diagram, GAP_X, GAP_Y)


def spacing_scale(diagram) -> float:
    """The factor ``spacing:`` applies to the base gaps and frame pads."""
    return SPACING_SCALES.get(getattr(diagram, "spacing", "normal") or "normal", 1.0)


def _spacing(diagram, gap_x: float, gap_y: float) -> Tuple[float, float]:
    scale = spacing_scale(diagram)
    if scale == 1.0:
        return gap_x, gap_y
    # A gap is never squeezed under the room two arrowheads need, however
    # compact the author asks for.
    minimum = 2 * CLEARANCE_FOR_SPACING
    return max(minimum, gap_x * scale), max(minimum, gap_y * scale)


def uses_track_gaps(diagram) -> bool:
    """Whether the diagram asks for extra room before a row or column (R5)."""
    return bool(getattr(diagram, "row_gaps", None) or getattr(diagram, "column_gaps", None))


def track_gap_extra(diagram, axis: int) -> Dict[int, float]:
    """Extra points before each track on one axis, by zero-based track index.

    ``row_gaps``/``column_gaps`` name the grid coordinates the author wrote in
    ``at``, not the compacted track index: an empty row takes no room, but a gap
    asked before a row still lands before the track that row became.
    """
    gaps = (
        getattr(diagram, "row_gaps", None) or {}
        if axis == 0
        else getattr(diagram, "column_gaps", None) or {}
    )
    if not gaps:
        return {}
    values = _covered_values(diagram, axis)
    track_of = _indexed(values)
    extra: Dict[int, float] = {}
    for coordinate, amount in gaps.items():
        index = track_of.get(int(coordinate))
        if index is None:
            continue
        extra[index] = extra.get(index, 0.0) + float(amount)
    return extra


def uses_phase_geometry(diagram) -> bool:
    """Whether the diagram asks for a phase 15 geometry field.

    Those fields opt a diagram into the phase 13+ rendering (a review-time
    guarantee: every drawn relation keeps a visible stroke), while a diagram
    that uses none of them keeps the historical output byte for byte.
    """
    if getattr(diagram, "spacing", "normal") != "normal":
        return True
    if getattr(diagram, "fit", None):
        return True
    if uses_track_gaps(diagram):
        return True
    for frame in getattr(diagram, "boundaries", None) or getattr(diagram, "nodes", ()) or ():
        if getattr(frame, "columns", None) or getattr(frame, "rows", None):
            return True
    return False


def fit_region(diagram) -> bool:
    """Whether the diagram grows its track gaps to fill a slide region.

    Phase 15 R4: the default is ``region`` once the diagram uses a phase 13
    feature (a compact figure leaves room on the slide), and ``none`` otherwise,
    so a historical diagram never grows.
    """
    mode = getattr(diagram, "fit", None)
    if mode == "region":
        return True
    if mode == "none":
        return False
    return uses_new_layout(diagram) or uses_phase_geometry(diagram)


# The most a region fit may grow the gaps between tracks (phase 15 R4).
FIT_GAP_LIMIT = 3.0


def track_gaps(scene: Scene, axis: int) -> List[Tuple[float, float]]:
    """The empty strips between the grid's tracks, from the boxes the scene draws.

    Every element of a grid column shares its x range (phase 15 R7), so the space
    between two neighbouring columns' boxes is the room a region fit may grow.
    ``axis`` is 0 for the strips between rows and 1 for the strips between
    columns. Frame borders and labels inside a strip move with it.
    """
    spans = sorted(
        (box.y, box.y + box.h) if axis == 0 else (box.x, box.x + box.w)
        for box in scene.boxes
        if (box.h if axis == 0 else box.w) > 0
    )
    if len(spans) < 2:
        return []
    merged: List[List[float]] = [[spans[0][0], spans[0][1]]]
    for start, end in spans[1:]:
        if start <= merged[-1][1] + 1e-6:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    found: List[Tuple[float, float]] = []
    for first, second in zip(merged, merged[1:]):
        if second[0] - first[1] > 1e-6:
            found.append((first[1], second[0]))
    return found


def _stretch_map(
    value: float, gaps: Sequence[Tuple[float, float]], growth: float
) -> float:
    """Move one coordinate by the growth of every gap to its left."""
    offset = 0.0
    for start, end in gaps:
        if value <= start:
            break
        if value >= end:
            offset += growth * (end - start)
        else:
            offset += growth * (value - start)
    return value + offset


def _rect_inside(
    rect: Tuple[float, float, float, float],
    outer: Tuple[float, float, float, float],
) -> bool:
    return (
        rect[0] >= outer[0] - 1e-6
        and rect[1] >= outer[1] - 1e-6
        and rect[0] + rect[2] <= outer[0] + outer[2] + 1e-6
        and rect[1] + rect[3] <= outer[1] + outer[3] + 1e-6
    )


def _frame_members(scene: Scene):
    """The direct members of every frame, found from the scene's own geometry.

    A frame holds its element boxes and, when it is not itself inside the other
    frame, the nested frame as one member. The stretch rebuilds frames from these
    sets, so a frame edge that landed inside a widened strip cannot leave a
    member outside its own border.
    """
    frames = {frame.id: frame for frame in scene.frames}
    boxes = scene.boxes
    members = {}
    for frame_id, frame in frames.items():
        outer = (frame.x, frame.y, frame.w, frame.h)
        box_ids = [
            box.id
            for box in boxes
            if _rect_inside((box.x, box.y, box.w, box.h), outer)
        ]
        child_ids = [
            child.id
            for child in frames.values()
            if child.id != frame_id
            and _rect_inside((child.x, child.y, child.w, child.h), outer)
            and not _rect_inside(outer, (child.x, child.y, child.w, child.h))
        ]
        members[frame_id] = (box_ids, child_ids)
    return members


def _stretch_frames(
    scene: Scene, frames: List[SceneFrame], boxes: List[SceneBox]
) -> List[SceneFrame]:
    """Grow the mapped frames until each holds its members with the pad it had.

    A monotone map preserves containment for every frame whose members lie on
    the same side of the frame edge. It does not when a member sits beyond the
    edge that falls inside a widened strip, which is what the review found on a
    region fit. The pad is measured before the stretch and re-applied after it;
    frames are visited innermost first, so a parent is rebuilt from the child
    frame it will actually draw.
    """
    members = _frame_members(scene)
    old_frames = {frame.id: frame for frame in scene.frames}
    old_boxes = {box.id: box for box in scene.boxes}
    pads = {}
    for frame_id, (box_ids, child_ids) in members.items():
        frame = old_frames[frame_id]
        rects = [
            (old_boxes[i].x, old_boxes[i].y, old_boxes[i].w, old_boxes[i].h)
            for i in box_ids
        ]
        rects += [
            (old_frames[i].x, old_frames[i].y, old_frames[i].w, old_frames[i].h)
            for i in child_ids
        ]
        if not rects:
            continue
        left = min(rect[0] for rect in rects)
        top = min(rect[1] for rect in rects)
        right = max(rect[0] + rect[2] for rect in rects)
        bottom = max(rect[1] + rect[3] for rect in rects)
        pads[frame_id] = (
            left - frame.x,
            top - frame.y,
            frame.x + frame.w - right,
            frame.y + frame.h - bottom,
        )
    by_id = {frame.id: frame for frame in frames}
    box_by_id = {box.id: box for box in boxes}
    order = sorted(frames, key=lambda frame: frame.w * frame.h)
    for frame in order:
        pad = pads.get(frame.id)
        if pad is None:
            continue
        box_ids, child_ids = members[frame.id]
        rects = [
            (box_by_id[i].x, box_by_id[i].y, box_by_id[i].w, box_by_id[i].h)
            for i in box_ids
            if i in box_by_id
        ]
        rects += [
            (by_id[i].x, by_id[i].y, by_id[i].w, by_id[i].h)
            for i in child_ids
            if i in by_id
        ]
        if not rects:
            continue
        left = min(min(rect[0] for rect in rects) - pad[0], frame.x)
        top = min(min(rect[1] for rect in rects) - pad[1], frame.y)
        right = max(max(rect[0] + rect[2] for rect in rects) + pad[2], frame.x + frame.w)
        bottom = max(max(rect[1] + rect[3] for rect in rects) + pad[3], frame.y + frame.h)
        grown = replace(frame, x=left, y=top, w=right - left, h=bottom - top)
        by_id[frame.id] = grown
    return [by_id[frame.id] for frame in frames]


def stretch_scene(scene: Scene, axis: int, growth: float) -> Scene:
    """Grow the empty strips between the grid's tracks by ``growth`` (a factor).

    Phase 15 R4: a figure that fills the region's height leaves its width empty.
    Growing the strips between its columns uses that room. Only the chosen axis
    moves, so the extent the slide scale is measured against does not change and
    every piece of text keeps its printed size. The whole scene moves together:
    boxes, frames, icons, lines and their labels. A key block or legend keeps its
    own layout and moves as one when it sits outside the grid.
    """
    if growth <= 0:
        return scene
    gaps = track_gaps(scene, axis)
    if not gaps:
        return scene
    total = sum(end - start for start, end in gaps) * growth
    horizontal = axis == 1

    def px(value: float) -> float:
        return _stretch_map(value, gaps, growth) if horizontal else value

    def py(value: float) -> float:
        return value if horizontal else _stretch_map(value, gaps, growth)

    def point(x: float, y: float) -> Tuple[float, float]:
        return px(x), py(y)

    def move_icon(icon):
        return None if icon is None else replace(icon, x=px(icon.x), y=py(icon.y))

    # A frame or a box that spans a strip has to cover it after the stretch, so
    # its extent follows its mapped far edge; a text block keeps the width its
    # own wrapping decided.
    frames = [
        replace(
            frame,
            x=px(frame.x),
            y=py(frame.y),
            w=px(frame.x + frame.w) - px(frame.x),
            h=py(frame.y + frame.h) - py(frame.y),
            label_x=None if frame.label_x is None else px(frame.label_x),
            label_y=None if frame.label_y is None else py(frame.label_y),
            icon=move_icon(frame.icon),
        )
        for frame in scene.frames
    ]
    boxes = [
        replace(
            box,
            x=px(box.x),
            y=py(box.y),
            w=px(box.x + box.w) - px(box.x),
            h=py(box.y + box.h) - py(box.y),
            icon=move_icon(box.icon),
            decorations=tuple(
                replace(item, x=px(item.x), y=py(item.y)) for item in box.decorations
            ),
        )
        for box in scene.boxes
    ]
    circles = [
        replace(circle, cx=px(circle.cx), cy=py(circle.cy))
        for circle in scene.circles
    ]
    lines = [
        replace(
            line,
            x1=px(line.x1),
            y1=py(line.y1),
            x2=px(line.x2),
            y2=py(line.y2),
            points=tuple(point(x, y) for x, y in line.points),
            label_x=None if line.label_x is None else px(line.label_x),
            label_y=None if line.label_y is None else py(line.label_y),
        )
        for line in scene.lines
    ]
    labels = [replace(label, x=px(label.x), y=py(label.y)) for label in scene.labels]
    pills = [replace(pill, x=px(pill.x), y=py(pill.y)) for pill in scene.pills]
    # The numbered key and the legend sit outside the grid: a block beside the
    # drawing moves with it, one under the drawing only moves down.
    content_right = max((box.x + box.w for box in scene.boxes), default=0.0)
    key = scene.key
    if key is not None:
        dx = total if horizontal and key.x >= content_right - 1e-6 else 0.0
        key = replace(key, x=key.x + dx, y=key.y + (py(key.y) - key.y))
    legend = scene.legend
    if legend is not None:
        dx = total if horizontal and legend.x >= content_right - 1e-6 else 0.0
        dy = py(legend.y) - legend.y
        legend = _move_legend(legend, dx, dy)
    icons = [box.icon for box in boxes if box.icon is not None] + [
        frame.icon for frame in frames if frame.icon is not None
    ]
    frames = _stretch_frames(scene, frames, boxes)
    icons = [box.icon for box in boxes if box.icon is not None] + [
        frame.icon for frame in frames if frame.icon is not None
    ]
    return replace(
        scene,
        width=scene.width + (total if horizontal else 0.0),
        height=scene.height + (0.0 if horizontal else total),
        frames=frames,
        boxes=boxes,
        circles=circles,
        lines=lines,
        labels=labels,
        pills=pills,
        icons=icons,
        key=key,
        legend=legend,
    )


def _move_legend(legend: SceneLegend, dx: float, dy: float) -> SceneLegend:
    """Move a legend block, its entries and their swatches by one offset."""
    if not dx and not dy:
        return legend
    items = []
    for item in legend.items:
        swatch = item.swatch
        head = item.head
        line = item.line
        frame = item.frame
        icon = item.icon
        items.append(
            replace(
                item,
                text_x=item.text_x + dx,
                text_y=item.text_y + dy,
                swatch=None
                if swatch is None
                else replace(swatch, x=swatch.x + dx, y=swatch.y + dy),
                head=None if head is None else replace(head, cx=head.cx + dx, cy=head.cy + dy),
                line=None
                if line is None
                else replace(
                    line,
                    x1=line.x1 + dx,
                    y1=line.y1 + dy,
                    x2=line.x2 + dx,
                    y2=line.y2 + dy,
                    points=tuple((x + dx, y + dy) for x, y in line.points),
                ),
                frame=None if frame is None else shift_frame(frame, dx, dy),
                icon=None if icon is None else replace(icon, x=icon.x + dx, y=icon.y + dy),
            )
        )
    return replace(
        legend, x=legend.x + dx, y=legend.y + dy, items=tuple(items)
    )


def region_fit_growth(scene: Scene, region: Tuple[float, float]) -> Tuple[float, float]:
    """The gap growth that makes a scene match the region's aspect ratio.

    Returns ``(horizontal, vertical)`` factors: at most one of them is above 1.
    The growth stops where the scene matches the region's aspect, and at
    :data:`FIT_GAP_LIMIT` times the strip it grows. Growing the limiting axis
    would print the figure smaller, so only the axis with room grows.
    """
    if scene.width <= 0 or scene.height <= 0:
        return 1.0, 1.0
    region_width, region_height = region
    if region_width <= 0 or region_height <= 0:
        return 1.0, 1.0
    aspect = region_width / region_height
    if scene.width / scene.height < aspect - 1e-9:
        gaps = track_gaps(scene, 1)
        room = sum(end - start for start, end in gaps)
        if room <= 1e-9:
            return 1.0, 1.0
        needed = aspect * scene.height - scene.width
        growth = min(needed / room, FIT_GAP_LIMIT - 1.0)
        if growth <= 1e-6:
            return 1.0, 1.0
        return 1.0 + growth, 1.0
    if scene.width / scene.height > aspect + 1e-9:
        gaps = track_gaps(scene, 0)
        room = sum(end - start for start, end in gaps)
        if room <= 1e-9:
            return 1.0, 1.0
        needed = scene.width / aspect - scene.height
        growth = min(needed / room, FIT_GAP_LIMIT - 1.0)
        if growth <= 1e-6:
            return 1.0, 1.0
        return 1.0, 1.0 + growth
    return 1.0, 1.0


def fit_scene_to_region(
    scene: Scene, diagram, region: Tuple[float, float]
) -> Scene:
    """Grow a grid scene's track gaps to use the room of a slide region.

    Phase 15 R4: ``fit: region`` is the default for a diagram that uses a phase
    13 feature. A frozen grid has gaps of its own to grow; an automatic layout
    already wraps to the region, and a diagram without element cells (a
    sequence, a swimlane) has no tracks, so both stay as they are.
    """
    if not fit_region(diagram):
        return scene
    if not getattr(diagram, "elements", None):
        return scene
    if layout_mode(diagram) != "grid":
        return scene
    horizontal, vertical = region_fit_growth(scene, region)
    if horizontal > 1.0:
        scene = stretch_scene(scene, 1, horizontal - 1.0)
    if vertical > 1.0:
        scene = stretch_scene(scene, 0, vertical - 1.0)
    return scene


def header_clearance_targets(diagram) -> Dict[str, Tuple[str, ...]]:
    """The frames a straight relation enters from above, and through which element.

    Phase 15 R8: a line that drops into a frame at a column inside its band has
    to pass through the header. The header then moves beside the line, and the
    frame reserves the taller band the moved label wraps to, so the label never
    covers a box.
    """
    if not (uses_new_layout(diagram) or uses_phase_geometry(diagram)):
        return {}
    elements = {element.id: element for element in getattr(diagram, "elements", ())}
    frames = _frame_list(diagram)
    if not frames:
        return set()
    by_id = {frame.id: frame for frame in frames}
    resolved = (
        boundary_element_ids(diagram)
        if getattr(diagram, "boundaries", None) is not None
        else {}
    )
    if not resolved:
        # A deployment diagram: resolve node members the same way.
        from docforge.diagrams.deployment import node_element_ids

        resolved = node_element_ids(diagram)
    targets: Dict[str, List[str]] = {}
    for frame in frames:
        members = set(resolved.get(frame.id, ()))
        blocks = [
            element_block(elements[member])
            for member in members
            if member in elements and elements[member].at is not None
        ]
        if not blocks:
            continue
        first_row = min(block[0] for block in blocks)
        first_column = min(block[1] for block in blocks)
        last_column = max(block[3] for block in blocks)
        for relation in getattr(diagram, "relations", ()):
            for inside, outside in (
                (relation.to, relation.from_),
                (relation.from_, relation.to),
            ):
                if inside not in members or outside in members:
                    continue
                source = elements.get(outside)
                if source is None or source.at is None:
                    continue
                first, column = source.at[0], source.at[1]
                if first < first_row and first_column <= column <= last_column:
                    found = targets.setdefault(frame.id, [])
                    if inside not in found:
                        found.append(inside)
    return {frame: tuple(found) for frame, found in targets.items()}


def frames_needing_header_clearance(diagram) -> set:
    """The frames whose header a straight relation enters from above."""
    return set(header_clearance_targets(diagram))


def cleared_header_room(
    frame, label_width: float
) -> Tuple[SceneText, ...]:
    """The header lines a frame draws when it moves beside a relation line."""
    return frame_label_lines(replace(frame, label_width=max(label_width, 8.0)))


def _covered_values(diagram: Diagram, axis: int) -> List[int]:
    """Every cell coordinate an element covers on one axis (0 rows, 1 columns)."""
    values: List[int] = []
    for element in diagram.elements:
        block = element_block(element)
        start, end = block[axis], block[axis + 2]
        values.extend(range(start, end + 1))
    return values


def _grid(diagram: Diagram) -> Tuple[Dict[int, int], Dict[int, int]]:
    return (
        _indexed(_covered_values(diagram, 0)),
        _indexed(_covered_values(diagram, 1)),
    )


def _element_index_block(
    element: Element, rows: Dict[int, int], columns: Dict[int, int]
) -> Tuple[int, int, int, int]:
    """The element's block as zero-based track indexes."""
    first_row, first_column, last_row, last_column = element_block(element)
    return (
        rows[first_row],
        columns[first_column],
        rows[last_row],
        columns[last_column],
    )


# Room a horizontal gap keeps on each side of a relation label that runs across
# it, so the label sits between the frames instead of becoming a marker.
LABEL_GAP_CLEARANCE = 8.0


def gap_size(
    base: float,
    closing_depth: int,
    opening_depth: int,
    opening_headers: float = 0.0,
    closing_extra: float = 0.0,
    label_room: float = 0.0,
    pad: float = BOUNDARY_PAD,
    minimum_clearance: float = 0.0,
) -> float:
    """Room between two columns (or rows) for the frames that end and start there.

    A gap keeps today's size until two nested frames need it: every nesting level
    that closes on one side and every level that opens on the other adds one
    ``BOUNDARY_PAD``. A frame with a top-left label (a deployment node) reserves
    its header height on top of that pad; nested frames that open at the same gap
    stack their headers. ``closing_extra`` adds the room a frame's type line needs
    below the pad. The gap then has to hold a relation label in the middle without
    touching the header below it: twice the opening clearance plus one label line.

    Depths are nesting levels, not a count of frames: two frames one inside the
    other need two pads, while two frames side by side need one.
    """
    pads = pad * (max(0, closing_depth) + max(0, opening_depth))
    room = 2 * FRAME_GAP_PAD + pads + opening_headers + closing_extra
    if closing_depth > 0 and minimum_clearance > 0:
        # Phase 15 R5: an element directly below a frame's bottom border keeps
        # its own clearance. The border sits ``pad + closing_extra`` below the
        # member above, so the gap has to hold that much plus the clearance.
        room = max(
            room,
            pad * closing_depth + closing_extra + minimum_clearance,
        )
    opening_clearance = pad * max(0, opening_depth) + opening_headers
    if opening_headers > 0:
        # A top-left frame header sits in the gap; the label stays above it.
        room = max(
            room,
            2 * opening_clearance + 2 * RELATION_SIZE * LINE_HEIGHT,
        )
    if label_room > 0:
        # Two frames meet in the gap and their pads eat most of it; the label
        # must still fit between the frames.
        room = max(room, pads + max(2 * FRAME_GAP_PAD, label_room))
    return max(base, room)


def _axis_offsets(
    count: int,
    cell: float,
    base: float,
    ending: List[int],
    starting: List[int],
    opening_headers: Optional[List[float]] = None,
    ending_extra: Optional[List[float]] = None,
    sizes: Optional[List[float]] = None,
    label_rooms: Optional[List[float]] = None,
    pad: float = BOUNDARY_PAD,
    track_extra: Optional[List[float]] = None,
    minimum_clearance: float = 0.0,
    minimum_gaps: Optional[List[float]] = None,
) -> List[float]:
    """Start of each cell on one axis, with a variable gap before cells 1..n-1.

    ``sizes`` gives each cell its own extent (an icon row is taller); without
    it every cell uses ``cell``, exactly as before. ``track_extra`` adds the
    room ``row_gaps``/``column_gaps`` ask for before one track (phase 15 R5).
    """
    offsets = [0.0]
    for index in range(1, count):
        headers = opening_headers[index] if opening_headers is not None else 0.0
        extra = ending_extra[index] if ending_extra is not None else 0.0
        extent = sizes[index - 1] if sizes is not None else cell
        label_room = label_rooms[index] if label_rooms is not None else 0.0
        requested = track_extra[index] if track_extra else 0.0
        gap = gap_size(
            base,
            ending[index],
            starting[index],
            headers,
            extra,
            label_room,
            pad,
            minimum_clearance,
        )
        if minimum_gaps:
            # A gap that already holds a frame's pad or header band has its own
            # reason to be wide; the stroke rule only grows a plain gap, so a
            # dense framed grid does not pay the same room twice (phase 15
            # review 1). The listed minimum is absolute, so a wider gap is not
            # touched: only the missing stroke is ever added.
            framed = (
                (ending[index] if ending else 0)
                or (starting[index] if starting else 0)
                or headers
                or extra
            )
            if not framed:
                gap = max(gap, minimum_gaps[index])
        offsets.append(offsets[-1] + extent + gap + requested)
    return offsets


def boundary_element_ids(diagram: Diagram) -> Dict[str, Tuple[str, ...]]:
    """The element ids a boundary covers, resolving boundaries nested by id.

    Phase 1-3 boundaries only name elements, so this returns their ``contains``
    list. A boundary that names another boundary id (a nested C4 boundary, or a
    phase 4 deployment node) also covers that boundary's elements.
    """
    boundaries = {boundary.id: boundary for boundary in diagram.boundaries}
    element_ids = {element.id for element in diagram.elements}
    resolved: Dict[str, Tuple[str, ...]] = {}

    def resolve(boundary_id: str, stack: frozenset) -> Tuple[str, ...]:
        if boundary_id in resolved:
            return resolved[boundary_id]
        boundary = boundaries.get(boundary_id)
        if boundary is None or boundary_id in stack:
            return ()
        members: List[str] = []
        for member in boundary.contains:
            if member in element_ids:
                members.append(member)
            elif member in boundaries:
                members.extend(resolve(member, stack | {boundary_id}))
        resolved[boundary_id] = tuple(dict.fromkeys(members))
        return resolved[boundary_id]

    for boundary in diagram.boundaries:
        resolve(boundary.id, frozenset())
    return resolved


def boundary_parents(diagram: Diagram) -> Dict[str, Optional[str]]:
    """The parent boundary of every boundary, or None when it is not nested."""
    ids = {boundary.id for boundary in diagram.boundaries}
    parents: Dict[str, Optional[str]] = {boundary_id: None for boundary_id in ids}
    for boundary in diagram.boundaries:
        for member in boundary.contains:
            if member in ids and member != boundary.id:
                parents[member] = boundary.id
    return parents


def boundary_depths(diagram: Diagram) -> Dict[str, int]:
    """How many boundaries contain each boundary; outermost frames have depth 0."""
    parents = boundary_parents(diagram)
    depths: Dict[str, int] = {}
    for boundary in diagram.boundaries:
        depth = 0
        seen = {boundary.id}
        current = parents.get(boundary.id)
        while current is not None and current not in seen:
            seen.add(current)
            depth += 1
            current = parents.get(current)
        depths[boundary.id] = depth
    return depths


def boundary_kind(diagram: Diagram, boundary) -> Optional[str]:
    """The boundary's type: its own ``kind`` or the type's default."""
    return getattr(boundary, "kind", None) or BOUNDARY_KIND_DEFAULTS.get(
        getattr(diagram, "type", "")
    )


def boundary_type_text(boundary, diagram: Optional[Diagram] = None) -> Optional[str]:
    """The C4 type line under a boundary label, such as ``[Software System]``.

    A boundary that contains another boundary is the outer scope of a nested
    pair, so it defaults to ``[Software System]`` in both C4 types; a boundary
    with no nested boundary keeps the type's own default. An explicit ``kind``
    always wins.
    """
    kind = getattr(boundary, "kind", None)
    if not kind and diagram is not None:
        if not getattr(diagram, "_plain_boundaries", False):
            diagram_type = getattr(diagram, "type", "")
            boundary_ids = {item.id for item in getattr(diagram, "boundaries", ())}
            nested = any(member in boundary_ids for member in boundary.contains)
            if nested and diagram_type in ("c4-container", "c4-component"):
                kind = "system"
            else:
                kind = BOUNDARY_KIND_DEFAULTS.get(diagram_type)
    return BOUNDARY_KIND_NAMES.get(kind) if kind else None


def boundary_bottom_pad(
    boundary,
    diagram: Optional[Diagram] = None,
    width: Optional[float] = None,
    pad: float = BOUNDARY_PAD,
) -> float:
    """The pad under a boundary: its wrapped label and type line must fit.

    A classic boundary draws its label at the bottom-left. With a narrow frame
    the label wraps to two or more lines, so the bottom pad grows by every extra
    line instead of letting the label block cover an element inside the frame
    (phase 10f review 3).
    """
    if width is not None:
        inner = max(width - 2 * FRAME_LABEL_INSET, CELL_W / 2)
        lines = wrap_text(boundary.label, inner, FRAME_LABEL_SIZE)
        label_height = len(lines) * FRAME_LABEL_SIZE * LINE_HEIGHT
        pad = max(pad, label_height + FRAME_LABEL_INSET)
    if boundary_type_text(boundary, diagram):
        pad += FRAME_SUBLABEL_SIZE * LINE_HEIGHT + 2.0
    return pad


def _frame_width(
    span: Tuple[int, int, int, int],
    column_sizes: Optional[List[float]],
    gap_x: float,
    pad: float,
) -> float:
    """The drawn width of a frame around a block, for wrapping its label.

    The block runs from ``span[0]`` to ``span[1]``; with the real track widths
    and the real gaps a narrow compact frame wraps its label sooner than the
    fixed ``CELL_W`` estimate did.
    """
    first_column, last_column = span[0], span[1]
    if column_sizes is None or not column_sizes:
        width = (last_column - first_column + 1) * CELL_W
    else:
        width = sum(column_sizes[first_column : last_column + 1])
        width += (last_column - first_column) * gap_x
    return width + 2 * pad


def _frame_depths(
    diagram: Diagram,
    frame_headers: Optional[Dict[str, float]] = None,
    reserve_relation_labels: bool = False,
    pad: float = BOUNDARY_PAD,
    column_sizes: Optional[List[float]] = None,
) -> Tuple[
    List[int], List[int], List[int], List[int], List[float], List[float], List[float]
]:
    """Frames opening and closing at each gap, per axis (index = gap number).

    ``frame_headers`` maps a boundary id to the height of its top-left header.
    A frame opening at a row gap makes the gap reserve that header, so a
    relation label at the midpoint stays above the header. A frame closing at a
    row gap also reserves the extra height its type line adds to its bottom pad.
    The depth at a gap is the number of *nested* frames that open or close there:
    two frames side by side need one pad, one inside the other need two.
    """
    rows, columns = _grid(diagram)
    column_count = len(columns) or 1
    row_count = len(rows) or 1
    starting_x = [0] * (column_count + 1)
    ending_x = [0] * (column_count + 1)
    starting_y = [0] * (row_count + 1)
    ending_y = [0] * (row_count + 1)
    starting_y_headers = [0.0] * (row_count + 1)
    ending_y_extra = [0.0] * (row_count + 1)

    elements = {element.id: element for element in diagram.elements}
    resolved = boundary_element_ids(diagram)
    boundaries = {boundary.id: boundary for boundary in diagram.boundaries}
    parent: Dict[str, str] = {}
    for boundary in diagram.boundaries:
        for member in boundary.contains:
            if member in boundaries:
                parent[member] = boundary.id

    spans: Dict[str, Tuple[int, int, int, int]] = {}
    for boundary in diagram.boundaries:
        members = [elements[element_id] for element_id in resolved.get(boundary.id, ())]
        if not members:
            continue
        member_blocks = [
            _element_index_block(element, rows, columns) for element in members
        ]
        spans[boundary.id] = (
            min(block[1] for block in member_blocks),
            max(block[3] for block in member_blocks),
            min(block[0] for block in member_blocks),
            max(block[2] for block in member_blocks),
        )

    def ancestors(boundary_id: str) -> List[str]:
        found: List[str] = []
        seen = {boundary_id}
        current = parent.get(boundary_id)
        while current is not None and current not in seen:
            seen.add(current)
            found.append(current)
            current = parent.get(current)
        return found

    def chain_at_start(boundary_id: str, axis: int, start: int) -> List[str]:
        """The frame and the ancestors that open at the same gap."""
        members = [boundary_id]
        members.extend(
            ancestor
            for ancestor in ancestors(boundary_id)
            if ancestor in spans and spans[ancestor][axis] == start
        )
        return members

    def chain_at_end(boundary_id: str, axis: int, end: int) -> List[str]:
        """The frame and the ancestors that close at the same gap."""
        members = [boundary_id]
        members.extend(
            ancestor
            for ancestor in ancestors(boundary_id)
            if ancestor in spans and spans[ancestor][axis + 1] == end
        )
        return members

    for boundary in diagram.boundaries:
        if boundary.id not in spans:
            continue
        start_column, end_column, start_row, end_row = spans[boundary.id]
        opening_x = chain_at_start(boundary.id, 0, start_column)
        closing_x = chain_at_end(boundary.id, 0, end_column)
        starting_x[start_column] = max(starting_x[start_column], len(opening_x))
        ending_x[end_column + 1] = max(ending_x[end_column + 1], len(closing_x))

        opening_y = chain_at_start(boundary.id, 2, start_row)
        closing_y = chain_at_end(boundary.id, 2, end_row)
        starting_y[start_row] = max(starting_y[start_row], len(opening_y))
        ending_y[end_row + 1] = max(ending_y[end_row + 1], len(closing_y))
        if frame_headers:
            height = sum(frame_headers.get(member, 0.0) for member in opening_y)
            starting_y_headers[start_row] = max(starting_y_headers[start_row], height)
        extra = sum(
            boundary_bottom_pad(
                boundaries[member],
                diagram,
                width=_frame_width(
                    spans[member], column_sizes, base_gaps(diagram)[0], pad
                )
                if member in spans
                else None,
                pad=pad,
            )
            - pad
            for member in closing_y
        )
        ending_y_extra[end_row + 1] = max(ending_y_extra[end_row + 1], extra)

    x_labels = [0.0] * (column_count + 1)
    # A horizontal relation between two neighbouring columns draws its label on
    # the gap between them. The gap keeps room for the label and the arrowhead
    # at each end that draws one, so the label never covers the head and never
    # gives way to a marker for want of a few points (phase 21 review). A gap
    # that already holds them is not touched.
    if not relation_labels_hidden(diagram):
        x_labels = _head_label_rooms(diagram, rows, columns, column_count)
    if reserve_relation_labels:
        positions = {
            element.id: _element_index_block(element, rows, columns)
            for element in diagram.elements
        }
        for relation in diagram.relations:
            source = positions.get(relation.from_)
            target = positions.get(relation.to)
            if source is None or target is None:
                continue
            first_column, first_row = source[1], source[0]
            second_column, second_row = target[1], target[0]
            if first_column == second_column:
                continue
            dx = (second_column - first_column) * (CELL_W + GAP_X)
            dy = (second_row - first_row) * (CELL_H + GAP_Y)
            if abs(dy) > abs(dx):
                # A vertical relation's label sits on the vertical run; the row
                # gap owns its height.
                continue
            lines = relation_label_lines(relation, dx, dy)
            if not lines:
                continue
            width = max(text_width(line.text, line.size) for line in lines) + 4.0
            room = width + 2 * LABEL_GAP_CLEARANCE
            for gap in range(min(first_column, second_column) + 1, max(first_column, second_column) + 1):
                x_labels[gap] = max(x_labels[gap], room)
    return (
        starting_x,
        ending_x,
        starting_y,
        ending_y,
        starting_y_headers,
        ending_y_extra,
        x_labels,
    )


def _head_label_rooms(diagram, rows, columns, column_count: int) -> List[float]:
    """Per column gap, the room a neighbouring horizontal relation's label needs
    beside its arrowheads; 0 where no such relation crosses the gap."""
    from docforge.diagrams.model import _container_members, _containers

    rooms = [0.0] * (column_count + 1)
    if not str(getattr(diagram, "type", "")).startswith("c4-") or getattr(
        diagram, "_plain_boundaries", False
    ):
        # Dataflow, swimlane and deployment layouts already leave their labels
        # room beside the heads; only the tight C4 grid gap needs it.
        return rooms
    positions = {
        element.id: _element_index_block(element, rows, columns) for element in diagram.elements
    }
    containers = _containers(diagram)
    element_ids = frozenset(positions)
    frames_of: Dict[str, frozenset] = {element_id: frozenset() for element_id in positions}
    for container_id in containers:
        for member in _container_members(container_id, containers, element_ids):
            frames_of[member] = frames_of[member] | {container_id}
    for relation in diagram.relations:
        source = positions.get(relation.from_)
        target = positions.get(relation.to)
        if source is None or target is None:
            continue
        if source[0] != target[0] or abs(source[1] - target[1]) != 1:
            continue
        if not relation.label:
            continue
        # Placement wraps a label down to MIN_RELATION_LABEL_WIDTH before it
        # gives up, so the gap only has to hold the label at that width.
        lines = [SceneText(line, RELATION_SIZE) for line in wrap_text(relation.label, MIN_RELATION_LABEL_WIDTH, RELATION_SIZE)]
        if relation.technology:
            lines.extend(
                SceneText(line, RELATION_TECHNOLOGY_SIZE)
                for line in wrap_text(f"[{relation.technology}]", MIN_RELATION_LABEL_WIDTH, RELATION_TECHNOLOGY_SIZE)
            )
        width = max(text_width(line.text, line.size) for line in lines) + 4.0
        heads = 2 if getattr(relation, "bidirectional", False) else 1
        # The label slides back along the run, so it needs its width and each
        # head: it may touch a box edge and a head's clear space, not the head. A frame border crossing the gap also
        # keeps the label's clearance from the border.
        room = width + heads * ARROW_LENGTH
        if frames_of.get(relation.from_) != frames_of.get(relation.to):
            room += 2 * LABEL_GAP_CLEARANCE
        gap = max(source[1], target[1])
        rooms[gap] = max(rooms[gap], room)
    return rooms


def visible_stroke_gap(diagram) -> float:
    """The free room a straight relation needs between two tracks.

    Phase 15 review: a line was drawn as nothing but its arrowhead when two
    elements sat in adjacent rows of one column. The stroke beside the arrow has
    to stay visible, so the gap between their rows is at least the arrow length
    plus :data:`MIN_VISIBLE_STROKE`.
    """
    return ARROW_LENGTH + MIN_VISIBLE_STROKE


def _element_insets(diagram: Diagram) -> Tuple[Dict[str, float], Dict[str, float]]:
    """How far an element's attach points sit outside (or inside) its cell.

    A relation leaving a cell bottom starts ``below`` points past it, and one
    arriving at the next cell top stops ``above`` points before it. A positive
    number costs stroke and the gap grows by it; a negative one (a person's body
    top sits below the cell top) already gives the line room.
    """
    above: Dict[str, float] = {}
    below: Dict[str, float] = {}
    for element in getattr(diagram, "elements", ()):
        head = PERSON_HEAD_DIAMETER if element.kind == "person" else 0.0
        above[element.id] = -head
        below[element.id] = 0.0
    return above, below


def stroke_gap_minimums(
    diagram: Diagram,
    rows: Dict[int, int],
    columns: Dict[int, int],
    insets: Tuple[Dict[str, float], Dict[str, float]],
) -> Tuple[List[float], List[float]]:
    """The minimum gap before each track, so no relation is only an arrowhead.

    The extra stroke a person's head circle or a cloud element's hanging label
    leaves counts: a line from the body top already has that much more room.
    Only a diagram that uses a phase 13+ feature grows its gaps; a historical
    diagram keeps its output byte for byte.
    """
    minimum_rows = [0.0] * (len(rows) + 1)
    minimum_columns = [0.0] * (len(columns) + 1)
    if not (uses_new_layout(diagram) or uses_phase_geometry(diagram)):
        return minimum_rows, minimum_columns
    if not diagram.relations:
        return minimum_rows, minimum_columns
    above, below = insets
    blocks = {
        element.id: (
            rows[element_block(element)[0]],
            columns[element_block(element)[1]],
            rows[element_block(element)[2]],
            columns[element_block(element)[3]],
        )
        for element in diagram.elements
        if element.at is not None
    }
    for relation in diagram.relations:
        first = blocks.get(relation.from_)
        second = blocks.get(relation.to)
        if first is None or second is None:
            continue
        needed = visible_stroke_gap(diagram) + (
            ARROW_LENGTH if relation.bidirectional else 0.0
        )
        if not (first[1] > second[3] or second[1] > first[3]):
            # The two blocks share a column: a vertical run joins them.
            if second[0] == first[2] + 1:
                gap = second[0]
                room = (
                    needed
                    + below.get(relation.from_, 0.0)
                    + above.get(relation.to, 0.0)
                )
                minimum_rows[gap] = max(minimum_rows[gap], room)
            elif first[0] == second[2] + 1:
                gap = first[0]
                room = (
                    needed
                    + below.get(relation.to, 0.0)
                    + above.get(relation.from_, 0.0)
                )
                minimum_rows[gap] = max(minimum_rows[gap], room)
        if not (first[0] > second[2] or second[0] > first[2]):
            # The two blocks share a row: a horizontal run joins them.
            if second[1] == first[3] + 1:
                minimum_columns[second[1]] = max(minimum_columns[second[1]], needed)
            elif first[1] == second[3] + 1:
                minimum_columns[first[1]] = max(minimum_columns[first[1]], needed)
    return minimum_rows, minimum_columns


def _element_text_height(element: Element, width: float) -> float:
    """The height the drawn text of one element needs inside its box."""
    lines = box_text_lines(element, width)
    return sum(line.size * LINE_HEIGHT for line in lines)


def _small_box_height(element: Element) -> float:
    """A ``size: small`` box grows so its icon, label and technology fit.

    Phase 14 R3: the width class stays ``small``, but a two-line label plus a
    two-line technology must not draw past the box and its frame. A person's
    head circle lives inside the same cell, so the growth includes it.
    """
    width, height = element_size(element)
    text_height = _element_text_height(element, element_text_width(element, width))
    inset = box_text_inset(element_shape(element), height, True)
    head = PERSON_HEAD_DIAMETER if element.kind == "person" else 0.0
    return max(
        height,
        text_height
        + 2 * TEXT_PAD
        + element_chrome_height(element)
        + inset
        + head,
    )


def _track_sizes(
    diagram: Diagram,
    rows: Dict[int, int],
    columns: Dict[int, int],
    icons: Dict[str, object],
) -> Tuple[List[float], List[float]]:
    """The width of every column and the height of every row.

    A single-cell element sets its track; a spanned element shares its requested
    size across the tracks it covers, so the block is never smaller than the box
    it asks for. An icon row keeps the historical extra height.
    """
    column_sizes = [0.0] * len(columns)
    row_sizes = [0.0] * len(rows)
    icon_rows: List[int] = []
    for element in diagram.elements:
        width, height = element_size(element)
        if getattr(element, "size", "normal") == "small":
            height = _small_box_height(element)
        first_row, first_column, last_row, last_column = _element_index_block(
            element, rows, columns
        )
        column_count = last_column - first_column + 1
        row_count = last_row - first_row + 1
        for column in range(first_column, last_column + 1):
            column_sizes[column] = max(column_sizes[column], width / column_count)
        for row in range(first_row, last_row + 1):
            row_sizes[row] = max(row_sizes[row], height / row_count)
        if element.id in icons:
            icon_rows.append(first_row)
    for row in set(icon_rows):
        row_sizes[row] += ICON_ROW_EXTRA
    return column_sizes, row_sizes


def element_cells(
    diagram: Diagram,
    frame_headers: Optional[Dict[str, float]] = None,
    reserve_relation_labels: bool = False,
    margin: float = MARGIN,
    pad: float = BOUNDARY_PAD,
) -> Dict[str, Tuple[float, float, float, float]]:
    """The full block of each element, after empty rows and columns are removed.

    Without nested boundaries every gap keeps ``GAP_X``/``GAP_Y``, so the cells
    are exactly the phase 1-3 arithmetic. A column is as wide as the widest
    element in it and a row as tall as the tallest; a spanned element covers the
    whole block. Nested frames widen the gap they need. ``frame_headers`` adds a
    top-left header's height to the row gap where the frame starts.
    ``reserve_relation_labels`` widens a column gap so a relation label that runs
    across it fits between the frames.
    """
    rows, columns = _grid(diagram)
    if relation_labels_hidden(diagram):
        reserve_relation_labels = False
    # Every box in a row grows with an element that draws an icon, exactly as a
    # wrapped label grows the row: the grid stays aligned and no text moves.
    from docforge.diagrams.icons.theme import resolve_diagram_icons

    icons = resolve_diagram_icons(diagram).elements
    column_sizes, row_sizes = _track_sizes(diagram, rows, columns, icons)
    gap_x, gap_y = base_gaps(diagram)
    (
        starting_x,
        ending_x,
        starting_y,
        ending_y,
        starting_y_headers,
        ending_y_extra,
        x_labels,
    ) = _frame_depths(
        diagram, frame_headers, reserve_relation_labels, pad, column_sizes
    )
    minimum_rows, minimum_columns = stroke_gap_minimums(
        diagram, rows, columns, _element_insets(diagram)
    )
    x_offsets = _axis_offsets(
        len(columns),
        CELL_W,
        gap_x,
        ending_x,
        starting_x,
        label_rooms=x_labels,
        sizes=column_sizes,
        pad=pad,
        track_extra=_track_extra_list(diagram, 1, len(columns)),
        minimum_gaps=minimum_columns,
    )
    y_offsets = _axis_offsets(
        len(rows),
        CELL_H,
        gap_y,
        ending_y,
        starting_y,
        starting_y_headers,
        ending_y_extra,
        row_sizes,
        pad=pad,
        track_extra=_track_extra_list(diagram, 0, len(rows)),
        minimum_clearance=_frame_clearance(diagram),
        minimum_gaps=minimum_rows,
    )
    cells: Dict[str, Tuple[float, float, float, float]] = {}
    sized_tracks = uses_sized_tracks(diagram)
    for element in diagram.elements:
        first_row, first_column, last_row, last_column = _element_index_block(
            element, rows, columns
        )
        x = x_offsets[first_column] + margin
        y = y_offsets[first_row] + margin
        width = x_offsets[last_column] + column_sizes[last_column] - x_offsets[first_column]
        height = y_offsets[last_row] + row_sizes[last_row] - y_offsets[first_row]
        if (
            sized_tracks
            and first_row == last_row
            and first_column == last_column
        ):
            # A single-cell element keeps its own box inside a track another
            # element made wider or taller, centred both ways. A spanned element
            # fills its whole block.
            own_width, own_height = element_size(element)
            if getattr(element, "size", "normal") == "small":
                own_height = _small_box_height(element)
            if element.id in icons:
                own_height += ICON_ROW_EXTRA
            own_width = min(own_width, width)
            own_height = min(own_height, height)
            x += (width - own_width) / 2
            y += (height - own_height) / 2
            width, height = own_width, own_height
        if sized_tracks:
            # A spanned size shared across tracks leaves 240.00000000000003 in
            # a sum; the scene and the emitters should see the same clean value.
            x, y, width, height = (
                round(x, 6),
                round(y, 6),
                round(width, 6),
                round(height, 6),
            )
        cells[element.id] = (x, y, width, height)
    return cells


def _track_extra_list(diagram, axis: int, count: int) -> List[float]:
    """The extra room before each track, as a list indexed by track (phase 15 R5)."""
    extra = track_gap_extra(diagram, axis)
    if not extra:
        return []
    return [extra.get(index, 0.0) for index in range(count)]


def _frame_clearance(diagram) -> float:
    """The clearance a phase 13+ grid keeps under a frame's bottom border."""
    if uses_new_layout(diagram) or uses_phase_geometry(diagram):
        return MIN_FRAME_CLEARANCE
    return 0.0


def frame_rows(diagram) -> Tuple[Dict[str, Tuple[int, int]], Dict[str, str]]:
    """The grid rows each frame covers, and the parent of every frame.

    Resolves nested frames to their element members, in the diagram's own row
    numbers; a frame with no members is left out. Phase 15 R6 aligns the root
    frames that share a row band.
    """
    frames = _frame_list(diagram)
    by_id = {frame.id: frame for frame in frames}
    elements = {element.id: element for element in getattr(diagram, "elements", ())}
    parents: Dict[str, str] = {}
    for frame in frames:
        for member in frame.contains:
            if member in by_id:
                parents[member] = frame.id

    bands: Dict[str, Tuple[int, int]] = {}

    def resolve(frame_id: str, stack: frozenset) -> Optional[Tuple[int, int]]:
        if frame_id in bands:
            return bands[frame_id]
        frame = by_id.get(frame_id)
        if frame is None or frame_id in stack:
            return None
        found: List[Tuple[int, int]] = []
        for member in frame.contains:
            element = elements.get(member)
            if element is not None and element.at is not None:
                first, _, last, _ = element_block(element)
                found.append((first, last))
            elif member in by_id:
                child = resolve(member, stack | {frame_id})
                if child is not None:
                    found.append(child)
        if not found:
            return None
        bands[frame_id] = (
            min(item[0] for item in found),
            max(item[1] for item in found),
        )
        return bands[frame_id]

    for frame in frames:
        resolve(frame.id, frozenset())
    return bands, parents


def align_root_frame_tops(frames: List[SceneFrame], diagram) -> List[SceneFrame]:
    """Draw the root frames that share a grid row band with the same top edge.

    Phase 15 R6: two frames side by side in one band used to start at the
    different tops of their members (a compact box centred in a tall row, or a
    two-line header). They now start at the highest of those tops, so the band
    reads as one row. Only the frames that share a band move, and only once the
    diagram uses a phase 13 feature: a historical diagram keeps its output.
    """
    if not (uses_new_layout(diagram) or uses_phase_geometry(diagram)):
        return list(frames)
    bands, parents = frame_rows(diagram)
    groups: Dict[Tuple[int, int], List[int]] = {}
    for index, frame in enumerate(frames):
        if parents.get(frame.id) is not None:
            continue
        band = bands.get(frame.id)
        if band is None:
            continue
        groups.setdefault(band, []).append(index)
    aligned = list(frames)
    for indices in groups.values():
        if len(indices) < 2:
            continue
        top = min(aligned[index].y for index in indices)
        for index in indices:
            frame = aligned[index]
            if abs(frame.y - top) < 1e-9:
                continue
            delta = top - frame.y
            aligned[index] = replace(
                frame,
                y=top,
                h=frame.h - delta,
                label_y=(
                    frame.label_y if frame.label_y is None else frame.label_y + delta
                ),
            )
    return aligned


def frame_covers_tracks(diagram) -> bool:
    """Whether a frame is measured by grid tracks instead of its members.

    Phase 15 R6: ``columns:``/``rows:`` extend a frame over whole tracks, and a
    frame extended that way has the same edges as another frame with the same
    range, whatever its members are.
    """
    return any(
        getattr(frame, "columns", None) or getattr(frame, "rows", None)
        for frame in _frame_list(diagram)
    )


def _frame_list(diagram):
    """The frames of a diagram: C4 boundaries or deployment nodes."""
    nodes = getattr(diagram, "nodes", None)
    return nodes if nodes is not None else getattr(diagram, "boundaries", ())


def track_block_edges(
    diagram: Diagram,
    margin: float = MARGIN,
    pad: float = BOUNDARY_PAD,
) -> Tuple[Dict[int, Tuple[float, float]], Dict[int, Tuple[float, float]]]:
    """The cell-block edges of every grid track, rows first then columns.

    Each entry maps a grid coordinate to the ``(start, end)`` of that track's
    block, margin included. Phase 15 R6 measures a frame that declares
    ``columns:``/``rows:`` by these edges, so two frames over the same tracks
    share their edges exactly.
    """
    if getattr(diagram, "boundaries", None) is None:
        from docforge.diagrams.deployment import translated_diagram

        diagram = translated_diagram(diagram)
    rows, columns = _grid(diagram)
    gap_x, gap_y = base_gaps(diagram)
    from docforge.diagrams.icons.theme import resolve_diagram_icons

    icons = resolve_diagram_icons(diagram).elements
    column_sizes, row_sizes = _track_sizes(diagram, rows, columns, icons)
    (
        starting_x,
        ending_x,
        starting_y,
        ending_y,
        starting_y_headers,
        ending_y_extra,
        x_labels,
    ) = _frame_depths(diagram, None, True, pad, column_sizes)
    minimum_rows, minimum_columns = stroke_gap_minimums(
        diagram, rows, columns, _element_insets(diagram)
    )
    x_offsets = _axis_offsets(
        len(columns),
        CELL_W,
        gap_x,
        ending_x,
        starting_x,
        label_rooms=x_labels,
        sizes=column_sizes,
        pad=pad,
        track_extra=_track_extra_list(diagram, 1, len(columns)),
        minimum_gaps=minimum_columns,
    )
    y_offsets = _axis_offsets(
        len(rows),
        CELL_H,
        gap_y,
        ending_y,
        starting_y,
        starting_y_headers,
        ending_y_extra,
        row_sizes,
        pad=pad,
        track_extra=_track_extra_list(diagram, 0, len(rows)),
        minimum_clearance=_frame_clearance(diagram),
        minimum_gaps=minimum_rows,
    )
    row_edges = {
        coordinate: (
            y_offsets[index] + margin,
            y_offsets[index] + row_sizes[index] + margin,
        )
        for coordinate, index in rows.items()
    }
    column_edges = {
        coordinate: (
            x_offsets[index] + margin,
            x_offsets[index] + column_sizes[index] + margin,
        )
        for coordinate, index in columns.items()
    }
    return row_edges, column_edges


def frame_track_rect(
    frame,
    row_edges: Dict[int, Tuple[float, float]],
    column_edges: Dict[int, Tuple[float, float]],
) -> Optional[Tuple[float, float, float, float]]:
    """The cell block a frame declares, or ``None`` when it declares no track.

    Only the declared axis is answered: ``(left, top, right, bottom)`` with the
    member-derived value passed through as ``None`` on an undeclared axis.
    """
    declared_columns = track_span(getattr(frame, "columns", None))
    declared_rows = track_span(getattr(frame, "rows", None))
    if declared_columns is None and declared_rows is None:
        return None
    left, top, right, bottom = 0.0, 0.0, 0.0, 0.0
    if declared_columns is not None:
        first, last = declared_columns
        edges = [column_edges.get(value) for value in range(first, last + 1)]
        found = [edge for edge in edges if edge is not None]
        if not found:
            return None
        left = min(edge[0] for edge in found)
        right = max(edge[1] for edge in found)
    if declared_rows is not None:
        first, last = declared_rows
        edges = [row_edges.get(value) for value in range(first, last + 1)]
        found = [edge for edge in edges if edge is not None]
        if not found:
            return None
        top = min(edge[0] for edge in found)
        bottom = max(edge[1] for edge in found)
    return left, top, right, bottom


def boundary_rects(
    diagram: Diagram,
    margin: float = MARGIN,
    pad: float = BOUNDARY_PAD,
) -> Dict[str, Tuple[float, float, float, float]]:
    """Padded bounding box of each boundary's elements (nested boundaries too).

    Each nesting level adds ``BOUNDARY_PAD``, so an inner frame never touches
    its parent. A boundary with a type line reserves the extra line in its
    bottom pad, where the label block is drawn. A boundary that declares
    ``columns:``/``rows:`` is measured by those grid tracks instead of by its
    members (phase 15 R6).
    """
    cells = element_cells(diagram, margin=margin, pad=pad)
    boundaries = {boundary.id: boundary for boundary in diagram.boundaries}
    element_ids = {element.id for element in diagram.elements}
    rects: Dict[str, Tuple[float, float, float, float]] = {}
    row_edges, column_edges = (
        track_block_edges(diagram, margin=margin, pad=pad)
        if frame_covers_tracks(diagram)
        else ({}, {})
    )

    def rect(boundary_id: str, stack: frozenset) -> Optional[Tuple[float, float, float, float]]:
        if boundary_id in rects:
            return rects[boundary_id]
        boundary = boundaries.get(boundary_id)
        if boundary is None or boundary_id in stack:
            return None
        boxes: List[Tuple[float, float, float, float]] = []
        for member in boundary.contains:
            if member in element_ids and member in cells:
                boxes.append(cells[member])
            elif member in boundaries:
                child = rect(member, stack | {boundary_id})
                if child is not None:
                    boxes.append(child)
        if not boxes:
            return None
        left = min(box[0] for box in boxes) - pad
        top = min(box[1] for box in boxes) - pad
        right = max(box[0] + box[2] for box in boxes) + pad
        bottom = max(box[1] + box[3] for box in boxes) + boundary_bottom_pad(
            boundary, diagram, right - left, pad=pad
        )
        member_left = left
        member_top = top
        member_right = right
        member_bottom = bottom
        declared = frame_track_rect(boundary, row_edges, column_edges)
        if declared is not None:
            # Phase 15 R6: a declared range covers whole grid tracks, so two
            # frames over the same tracks share their edges. The track edges
            # come from a second measurement of the grid, so a member that the
            # declared range does not actually reach still has to stay inside
            # the frame with its pad (review 1: a frame always holds its
            # members).
            if getattr(boundary, "columns", None):
                left = min(declared[0] - pad, member_left)
                right = max(declared[2] + pad, member_right)
            if getattr(boundary, "rows", None):
                top = min(declared[1] - pad, member_top)
                bottom = max(
                    declared[3] + boundary_bottom_pad(
                        boundary, diagram, right - left, pad=pad
                    ),
                    member_bottom,
                )
        rects[boundary_id] = (left, top, right - left, bottom - top)
        return rects[boundary_id]

    for boundary in diagram.boundaries:
        rect(boundary.id, frozenset())
    return rects


def _element_box(element: Element, cell: Tuple[float, float, float, float]) -> Tuple[float, float, float, float]:
    """A person's box leaves room for the head circle inside the same cell."""
    x, y, width, height = cell
    if element.kind == "person":
        return x, y + PERSON_HEAD_DIAMETER, width, height - PERSON_HEAD_DIAMETER
    return x, y, width, height


def element_boxes(
    diagram: Diagram,
    frame_headers: Optional[Dict[str, float]] = None,
    reserve_relation_labels: bool = False,
    margin: float = MARGIN,
    pad: float = BOUNDARY_PAD,
) -> Dict[str, Tuple[float, float, float, float]]:
    """The drawn box of each element, with person boxes below their head circle."""
    cells = element_cells(
        diagram, frame_headers, reserve_relation_labels, margin, pad
    )
    return {
        element.id: _element_box(element, cells[element.id])
        for element in diagram.elements
    }


def element_type_text(element: Element) -> str:
    """The C4 type line under the label, such as [Container: Java]."""
    name = ELEMENT_TYPE_NAMES.get(element.kind, element.kind.title())
    if element.technology:
        return f"[{name}: {element.technology}]"
    return f"[{name}]"


def element_text_width(element: Element, box_width: Optional[float] = None) -> float:
    """The text measure inside an element box, leaving room for shape marks.

    A compact queue draws its three marker strokes at the right edge, so its
    label keeps clear of them; every other box uses the full inner width.
    """
    if box_width is None:
        box_width = element_size(element)[0]
    width = box_width - 2 * TEXT_PAD
    if element.kind == "queue" and getattr(element, "size", "normal") == "small":
        width -= 20.0
    return max(width, 1.0)


def element_text_wraps(
    element: Element, width: Optional[float] = None
) -> Dict[str, List[str]]:
    """Every wrapped line of an element's label, type line and description."""
    if width is None:
        width = element_text_width(element)
    return {
        "label": wrap_text(element.label, width, LABEL_SIZE),
        "type": wrap_text(element_type_text(element), width, TECHNOLOGY_SIZE),
        "description": wrap_text(element.description, width, DESCRIPTION_SIZE) if element.description else [],
    }


def box_text_lines(
    element: Element, width: Optional[float] = None
) -> Tuple[SceneText, ...]:
    """The text actually drawn inside an element box, capped at the fitting limits.

    A ``size: small`` box grows its height to hold every label and technology
    line, so those are not capped; its description keeps the cap, which is what
    still reports ``diagram_text_overflow`` for text the box cannot hold
    (phase 14 R3).
    """
    if width is None:
        width = element_text_width(element)
    wrapped = element_text_wraps(element, width)
    compact = getattr(element, "size", "normal") == "small"
    label_cap = len(wrapped["label"]) if compact else MAX_LABEL_LINES
    type_cap = len(wrapped["type"]) if compact else MAX_TECHNOLOGY_LINES
    lines: List[SceneText] = []
    for label_line in wrapped["label"][:label_cap]:
        lines.append(SceneText(label_line, LABEL_SIZE, bold=True))
    for type_line in wrapped["type"][:type_cap]:
        lines.append(SceneText(type_line, TECHNOLOGY_SIZE))
    for description_line in wrapped["description"][:MAX_DESCRIPTION_LINES]:
        lines.append(SceneText(description_line, DESCRIPTION_SIZE))
    return tuple(lines)


def element_outline(element: Element) -> BoxOutline:
    """How one C4 element is drawn, for clipping a line to its visible edge."""
    return BoxOutline(
        shape=element_shape(element),
        head=element.kind == "person",
        compact=element_is_compact(element),
    )


def element_outlines(diagram: Diagram) -> Dict[str, BoxOutline]:
    """The outline of every element in a diagram, by element id."""
    return {element.id: element_outline(element) for element in diagram.elements}


def _box_ray_roots(
    box: Tuple[float, float, float, float],
    start_x: float,
    start_y: float,
    dx: float,
    dy: float,
) -> Optional[Tuple[float, float]]:
    """The near and far parameters where a ray meets an axis-aligned box."""
    half_w, half_h = box[2] / 2, box[3] / 2
    px, py = start_x - (box[0] + half_w), start_y - (box[1] + half_h)
    near, far = float("-inf"), float("inf")
    for position, direction, half in ((px, dx, half_w), (py, dy, half_h)):
        if direction == 0:
            if abs(position) > half:
                return None
            continue
        first = (-half - position) / direction
        second = (half - position) / direction
        if first > second:
            first, second = second, first
        near = max(near, first)
        far = min(far, second)
        if near > far:
            return None
    if far <= 0:
        return None
    return near, far


def _ellipse_ray_roots(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    start_x: float,
    start_y: float,
    dx: float,
    dy: float,
) -> Optional[Tuple[float, float]]:
    """The near and far parameters where a ray meets an ellipse."""
    if rx <= 0 or ry <= 0:
        return None
    px, py = start_x - cx, start_y - cy
    a = (dx / rx) ** 2 + (dy / ry) ** 2
    if a == 0:
        return None
    b = 2 * (px * dx / (rx * rx) + py * dy / (ry * ry))
    c = (px / rx) ** 2 + (py / ry) ** 2 - 1
    discriminant = b * b - 4 * a * c
    if discriminant < 0:
        return None
    root = math.sqrt(discriminant)
    near = (-b - root) / (2 * a)
    far = (-b + root) / (2 * a)
    if far <= 0:
        return None
    return near, far


def _diamond_ray_roots(
    box: Tuple[float, float, float, float],
    start_x: float,
    start_y: float,
    dx: float,
    dy: float,
) -> Optional[Tuple[float, float]]:
    """The near and far parameters where a ray meets a diamond's four edges."""
    half_w, half_h = box[2] / 2, box[3] / 2
    if half_w <= 0 or half_h <= 0:
        return None
    cx, cy = box[0] + half_w, box[1] + half_h
    px, py = start_x - cx, start_y - cy
    hits: List[float] = []
    for sign_x in (1.0, -1.0):
        for sign_y in (1.0, -1.0):
            # The edge of one quadrant: sign_x * x / half_w + sign_y * y / half_h = 1
            offset = sign_x * px / half_w + sign_y * py / half_h
            slope = sign_x * dx / half_w + sign_y * dy / half_h
            if slope == 0:
                continue
            parameter = (1 - offset) / slope
            if parameter <= 0:
                continue
            hit_x = px + parameter * dx
            hit_y = py + parameter * dy
            if sign_x * hit_x >= -1e-9 and sign_y * hit_y >= -1e-9:
                hits.append(parameter)
    if not hits:
        return None
    return min(hits), max(hits)


def _polygon_ray_roots(
    points: Tuple[Tuple[float, float], ...],
    start_x: float,
    start_y: float,
    dx: float,
    dy: float,
) -> Optional[Tuple[float, float]]:
    """The near and far parameters where a ray meets a convex polygon's edges."""
    hits: List[float] = []
    count = len(points)
    for index in range(count):
        x1, y1 = points[index]
        x2, y2 = points[(index + 1) % count]
        ex, ey = x2 - x1, y2 - y1
        denominator = dx * ey - dy * ex
        if abs(denominator) < 1e-12:
            continue
        qx, qy = x1 - start_x, y1 - start_y
        parameter = (qx * ey - qy * ex) / denominator
        across = (qx * dy - qy * dx) / denominator
        if parameter > 1e-9 and -1e-9 <= across <= 1 + 1e-9:
            hits.append(parameter)
    if not hits:
        return None
    return min(hits), max(hits)


def _inside_polygon(
    points: Tuple[Tuple[float, float], ...], x: float, y: float
) -> bool:
    """Is the point inside a convex polygon whose vertices are in order?"""
    sign = 0.0
    count = len(points)
    for index in range(count):
        x1, y1 = points[index]
        x2, y2 = points[(index + 1) % count]
        cross = (x2 - x1) * (y - y1) - (y2 - y1) * (x - x1)
        if abs(cross) < 1e-12:
            continue
        if sign == 0.0:
            sign = cross
        elif cross * sign < 0:
            return False
    return True


def _inside_box(box: Tuple[float, float, float, float], x: float, y: float) -> bool:
    return box[0] <= x <= box[0] + box[2] and box[1] <= y <= box[1] + box[3]


def _inside_ellipse(cx: float, cy: float, rx: float, ry: float, x: float, y: float) -> bool:
    if rx <= 0 or ry <= 0:
        return False
    return ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1


def _shape_ray_roots(
    box: Tuple[float, float, float, float],
    start_x: float,
    start_y: float,
    dx: float,
    dy: float,
    shape: str,
    head: bool,
    compact: bool = False,
) -> Tuple[Optional[Tuple[float, float]], bool]:
    """The outline of one shape as root pairs, plus whether the start is inside it."""
    if shape == "diamond":
        return _diamond_ray_roots(box, start_x, start_y, dx, dy), (
            abs((start_x - (box[0] + box[2] / 2)) / (box[2] / 2))
            + abs((start_y - (box[1] + box[3] / 2)) / (box[3] / 2))
            <= 1
        )
    if shape in ("ellipse", "circle"):
        rx, ry = box[2] / 2, box[3] / 2
        if shape == "circle":
            rx = ry = min(rx, ry)
        cx, cy = box[0] + box[2] / 2, box[1] + box[3] / 2
        return (
            _ellipse_ray_roots(cx, cy, rx, ry, start_x, start_y, dx, dy),
            _inside_ellipse(cx, cy, rx, ry, start_x, start_y),
        )

    inside = _inside_box(box, start_x, start_y)
    if shape == "can" and box[3] > 2 * can_radius(box[3], compact):
        # The visible outline is the side rectangle between the two caps plus the
        # caps themselves; the bounding-box corners are not part of the shape.
        radius = can_radius(box[3], compact)
        body = (box[0], box[1] + radius, box[2], box[3] - 2 * radius)
        roots = [
            _roots
            for _roots in [
                _box_ray_roots(body, start_x, start_y, dx, dy),
                _ellipse_ray_roots(
                    box[0] + box[2] / 2, box[1] + radius, box[2] / 2, radius,
                    start_x, start_y, dx, dy,
                ),
                _ellipse_ray_roots(
                    box[0] + box[2] / 2, box[1] + box[3] - radius, box[2] / 2,
                    radius, start_x, start_y, dx, dy,
                ),
            ]
            if _roots is not None
        ]
        return _merge_roots(roots), inside

    if shape == "bucket":
        radius = min(10.0, box[3] * 0.2)
        inset = min(10.0, box[2] * 0.12)
        cx = box[0] + box[2] / 2
        body = (
            (box[0], box[1] + radius),
            (box[0] + box[2], box[1] + radius),
            (box[0] + box[2] - inset, box[1] + box[3] - radius),
            (box[0] + inset, box[1] + box[3] - radius),
        )
        roots = [
            _roots
            for _roots in [
                _polygon_ray_roots(body, start_x, start_y, dx, dy),
                _ellipse_ray_roots(
                    cx, box[1] + radius, box[2] / 2, radius, start_x, start_y, dx, dy
                ),
                _ellipse_ray_roots(
                    cx, box[1] + box[3] - radius, box[2] / 2 - inset, radius,
                    start_x, start_y, dx, dy,
                ),
            ]
            if _roots is not None
        ]
        inside = _inside_polygon(body, start_x, start_y) or any(
            _inside_ellipse(cx, box[1] + radius, box[2] / 2, radius, start_x, start_y)
            or _inside_ellipse(
                cx, box[1] + box[3] - radius, box[2] / 2 - inset, radius, start_x, start_y
            )
            for _ in (0,)
        )
        return _merge_roots(roots), inside

    roots = [_box_ray_roots(box, start_x, start_y, dx, dy)]
    if head:
        radius = PERSON_HEAD_DIAMETER / 2
        cx, head_cy = box[0] + box[2] / 2, box[1] - radius
        head_roots = _ellipse_ray_roots(
            cx, head_cy, radius, radius, start_x, start_y, dx, dy
        )
        if head_roots is not None:
            roots.append(head_roots)
        inside = inside or _inside_ellipse(cx, head_cy, radius, radius, start_x, start_y)
    return _merge_roots([pair for pair in roots if pair is not None]), inside


def _merge_roots(
    roots: List[Tuple[float, float]],
) -> Optional[Tuple[float, float]]:
    if not roots:
        return None
    return min(pair[0] for pair in roots), max(pair[1] for pair in roots)


def ray_outline_hit(
    box: Tuple[float, float, float, float],
    start_x: float,
    start_y: float,
    dx: float,
    dy: float,
    shape: str = "rect",
    head: bool = False,
    compact: bool = False,
) -> Optional[float]:
    """Where a ray meets a shape's visible outline, as a fraction of (dx, dy).

    A ray that starts outside the shape returns its entry point; a ray that
    starts inside returns where it leaves. The person's head (drawn above the
    body rectangle) and a cylinder's caps are part of the outline: a line must
    stop on them, never half way through them.
    """
    if dx == 0 and dy == 0:
        return None
    roots, inside = _shape_ray_roots(
        box, start_x, start_y, dx, dy, shape, head, compact
    )
    if roots is None:
        return None
    near, far = roots
    if inside:
        return far if far > 1e-9 else None
    if near > 1e-9:
        return near
    return far if far > 1e-9 else None


def outline_point(
    box: Tuple[float, float, float, float],
    toward_x: float,
    toward_y: float,
    shape: str = "rect",
    head: bool = False,
    compact: bool = False,
) -> Tuple[float, float]:
    """Where the ray from a box centre towards a point leaves the visible outline.

    Every ``SceneBox.shape`` is covered, plus the person's head circle: an arrow
    that ends here touches the outline instead of stopping at the bounding
    rectangle of a circle, a diamond or a cylinder.
    """
    cx, cy = box[0] + box[2] / 2, box[1] + box[3] / 2
    dx, dy = toward_x - cx, toward_y - cy
    if dx == 0 and dy == 0:
        return cx, cy
    parameter = ray_outline_hit(box, cx, cy, dx, dy, shape, head, compact)
    if parameter is None:
        return cx, cy
    return cx + dx * parameter, cy + dy * parameter


def clip_to_outline(
    box: Tuple[float, float, float, float],
    from_x: float,
    from_y: float,
    toward_x: float,
    toward_y: float,
    shape: str = "rect",
    head: bool = False,
    compact: bool = False,
) -> Tuple[float, float]:
    """Where a line coming from ``(from_x, from_y)`` first meets the visible outline.

    ``from`` is expected outside the shape: the point is the entry, which is what
    a segment aimed at the box from another element needs. When no intersection
    exists the starting point is returned unchanged.
    """
    dx, dy = toward_x - from_x, toward_y - from_y
    if dx == 0 and dy == 0:
        return from_x, from_y
    parameter = ray_outline_hit(box, from_x, from_y, dx, dy, shape, head, compact)
    if parameter is None:
        return from_x, from_y
    return from_x + dx * parameter, from_y + dy * parameter


def scene_min_font_size(scene: Scene) -> float:
    """The smallest font size the scene draws, in scene points."""
    sizes: List[float] = [line.size for box in scene.boxes for line in box.text]
    sizes.extend(line.size for line in scene.lines for line in line.label)
    sizes.extend(line.size for label in scene.labels for line in label.text)
    sizes.extend(pill.text.size for pill in scene.pills)
    for frame in scene.frames:
        sizes.extend(line.size for line in frame_label_lines(frame))
    if scene.legend is not None:
        for item in scene.legend.items:
            sizes.extend(line.size for line in item.text)
    return min(sizes) if sizes else 0.0


def printed_scale(scene: Scene, width: float) -> float:
    """How much a scene is scaled to fit a text width; it is never enlarged."""
    if scene.width <= 0 or width <= 0:
        return 1.0
    return min(1.0, width / scene.width)


def max_safe_diagram_width(portrait_width: float, text_width: float) -> float:
    """The widest scene that prints as well as three columns do on a portrait page.

    ``MAX_SAFE_DIAGRAM_WIDTH`` (660 pt) is the phase 1 measure behind
    ``diagram_too_wide``. Turned or wider pages have room in proportion, so the
    same rule follows the page instead of the paper.
    """
    if portrait_width <= 0:
        return MAX_SAFE_DIAGRAM_WIDTH
    return MAX_SAFE_DIAGRAM_WIDTH * text_width / portrait_width


def diagram_page_orientation(
    scene: Scene, portrait_width: float, landscape_width: float
) -> str:
    """The page a diagram needs: its own landscape page, or the portrait flow.

    Landscape wins only when the diagram is wider than the three columns that
    ``diagram_too_wide`` accepts on a portrait page *and* the landscape page
    prints it larger. One pure decision, shared by both renderers and by the
    validator, so the three never disagree: a diagram that never raised
    ``diagram_too_wide`` in portrait stays on a portrait page.
    """
    if printed_scale(scene, landscape_width) <= printed_scale(scene, portrait_width):
        return "portrait"
    if scene.width <= max_safe_diagram_width(portrait_width, portrait_width) + 0.5:
        return "portrait"
    return "landscape"


def relation_label_lines(relation: Relation, dx: float, dy: float) -> List[SceneText]:
    """Wrap a relation label, narrower when the line runs mostly horizontally.

    The technology goes on its own line, in brackets, at ``0.8`` of the label
    size, as the C4 examples do.
    """
    width = RELATION_LABEL_GAP_WIDTH if abs(dx) > abs(dy) else RELATION_LABEL_WIDTH
    lines = [SceneText(line, RELATION_SIZE) for line in wrap_text(relation.label, width, RELATION_SIZE)]
    if relation.technology:
        lines.extend(
            SceneText(line, RELATION_TECHNOLOGY_SIZE)
            for line in wrap_text(f"[{relation.technology}]", width, RELATION_TECHNOLOGY_SIZE)
        )
    return lines


def element_shape(element: Element) -> str:
    """The scene shape of an element: its C4 icon, or the kind's phase 1 shape."""
    if element.shape:
        return element.shape
    return DEFAULT_BOX_SHAPES.get(element.kind, "round")


def element_chrome_height(element: Element) -> float:
    """The height a container shape's chrome reserves above the text."""
    return BOX_CHROME_HEIGHT.get(element.shape or "", 0.0)


def box_decorations(
    kind: str, shape: str, box: SceneBox, compact: bool = False, ink: Optional[str] = None
) -> Tuple[SceneDecoration, ...]:
    """The chrome, icon and glyph a shape draws over its box.

    Positions are relative to the drawn box, so a legend swatch (a smaller box)
    shows the same cues without any emitter scaling them by hand. ``compact``
    keeps every decoration inside the box, which a legend swatch needs. ``ink``
    is the colour of the chrome; the phase 1-8 default is white, and the outline
    theme passes the shape's own outline colour so the cues read on white.
    """
    x, y, w, h = box.x, box.y, box.w, box.h
    decorations: List[SceneDecoration] = []
    ink = ink or "#FFFFFF"

    if shape == "web-browser":
        bar = min(12.0, h * 0.18)
        decorations.append(
            SceneDecoration("line", x, y + bar, w, 0.0, stroke=ink, stroke_width=1.0)
        )
        dot = min(2.8, h * 0.2)
        step_x = min(5.0, w * 0.18)
        for step in range(3):
            decorations.append(
                SceneDecoration(
                    "ellipse",
                    x + min(5.0, w * 0.18) + step * step_x,
                    y + max(0.0, bar / 2 - dot / 2),
                    dot,
                    dot,
                    fill=ink,
                    stroke=ink,
                )
            )
    elif shape == "mobile-app":
        speaker_w = min(20.0, w * 0.7)
        decorations.append(
            SceneDecoration(
                "rect",
                x + w / 2 - speaker_w / 2,
                y + min(4.0, h * 0.28),
                speaker_w,
                min(2.0, h * 0.14),
                fill=ink,
            )
        )
        button = min(6.0, h * 0.4)
        decorations.append(
            SceneDecoration(
                "ellipse",
                x + w / 2 - button / 2,
                y + h - button - min(3.0, h * 0.12),
                button,
                button,
                fill=ink,
                stroke=ink,
            )
        )
    elif shape == "terminal":
        decorations.append(
            SceneDecoration(
                "text",
                x + 4.0,
                y + 2.0,
                22.0,
                9.0,
                text=">_",
                size=7.0,
                align="left",
                fill=ink,
            )
        )
    if kind == "component":
        # The UML component icon: two small rectangles over the left edge.
        icon_w = min(12.0, w * 0.45)
        icon_h = min(7.0, h * 0.28)
        offset = 0.0 if compact else -min(5.0, w * 0.1)
        top = y + min(7.0, h * 0.25)
        for step in range(2):
            decorations.append(
                SceneDecoration(
                    "rect",
                    x + offset,
                    top + step * icon_h,
                    icon_w,
                    icon_h,
                    fill="#FFFFFF",
                    stroke=box.stroke,
                )
            )
    return tuple(decorations)


def parallel_offsets(diagram: Diagram) -> Dict[int, float]:
    """Centre parallel relations on evenly spaced perpendicular offsets."""
    groups: Dict[Tuple[str, str], List[int]] = {}
    for index, relation in enumerate(diagram.relations):
        key = tuple(sorted((relation.from_, relation.to)))
        groups.setdefault(key, []).append(index)

    offsets: Dict[int, float] = {}
    for indices in groups.values():
        count = len(indices)
        for position, index in enumerate(indices):
            offsets[index] = (position - (count - 1) / 2) * PARALLEL_RELATION_STEP
    return offsets


def _axis_aligned_segment(
    source: Tuple[float, float, float, float],
    target: Tuple[float, float, float, float],
) -> Optional[Tuple[float, float, float, float]]:
    """A horizontal or vertical segment through the middle of the overlap.

    Two boxes side by side with overlapping vertical ranges join at the middle
    of that overlap, so a person box (shorter than its cell) is not joined
    diagonally. Stacked boxes with overlapping horizontal ranges join the same
    way on the vertical axis. ``None`` keeps the centre-to-centre clipping.
    """
    source_left, source_top = source[0], source[1]
    source_right = source[0] + source[2]
    source_bottom = source[1] + source[3]
    target_left, target_top = target[0], target[1]
    target_right = target[0] + target[2]
    target_bottom = target[1] + target[3]

    overlap_top = max(source_top, target_top)
    overlap_bottom = min(source_bottom, target_bottom)
    overlap_left = max(source_left, target_left)
    overlap_right = min(source_right, target_right)

    if overlap_bottom > overlap_top and (
        source_right <= target_left or target_right <= source_left
    ):
        y = (overlap_top + overlap_bottom) / 2
        if source_right <= target_left:
            return source_right, y, target_left, y
        return source_left, y, target_right, y

    if overlap_right > overlap_left and (
        source_bottom <= target_top or target_bottom <= source_top
    ):
        x = (overlap_left + overlap_right) / 2
        if source_bottom <= target_top:
            return x, source_bottom, x, target_top
        return x, source_top, x, target_bottom

    return None


def segment_between(
    source: Tuple[float, float, float, float],
    target: Tuple[float, float, float, float],
    source_outline: BoxOutline = BoxOutline(),
    target_outline: BoxOutline = BoxOutline(),
) -> Tuple[float, float, float, float]:
    """The segment between two boxes, ending on their visible outlines."""
    aligned = _axis_aligned_segment(source, target)
    if aligned is not None:
        # Keep the phase 1-3 lines for rectangles: the same middle of the
        # overlap, now clipped to the shape that is really drawn.
        start_x, start_y, end_x, end_y = aligned
        x1, y1 = clip_to_outline(
            source, end_x, end_y, start_x, start_y,
            source_outline.shape, source_outline.head, source_outline.compact,
        )
        x2, y2 = clip_to_outline(
            target, start_x, start_y, end_x, end_y,
            target_outline.shape, target_outline.head, target_outline.compact,
        )
        return x1, y1, x2, y2

    source_centre = (source[0] + source[2] / 2, source[1] + source[3] / 2)
    target_centre = (target[0] + target[2] / 2, target[1] + target[3] / 2)
    x1, y1 = clip_to_outline(
        source, target_centre[0], target_centre[1],
        source_centre[0], source_centre[1],
        source_outline.shape, source_outline.head, source_outline.compact,
    )
    x2, y2 = clip_to_outline(
        target, source_centre[0], source_centre[1],
        target_centre[0], target_centre[1],
        target_outline.shape, target_outline.head, target_outline.compact,
    )
    return x1, y1, x2, y2


def _segment_geometry(
    relation: Relation,
    boxes: Dict[str, Tuple[float, float, float, float]],
    offsets: Dict[int, float],
    index: int,
    outlines: Dict[str, BoxOutline],
) -> Optional[Tuple[float, float, float, float, float, float]]:
    """Clipped segment plus the canonical perpendicular used for its offset."""
    source = boxes.get(relation.from_)
    target = boxes.get(relation.to)
    if source is None or target is None:
        return None
    x1, y1, x2, y2 = segment_between(
        source,
        target,
        outlines.get(relation.from_, BoxOutline()),
        outlines.get(relation.to, BoxOutline()),
    )

    perpendicular_x = perpendicular_y = 0.0
    offset = offsets.get(index, 0.0)
    if offset:
        # Opposite directions between the same pair must share one perpendicular.
        key = tuple(sorted((relation.from_, relation.to)))
        canonical = segment_between(
            boxes[key[0]],
            boxes[key[1]],
            outlines.get(key[0], BoxOutline()),
            outlines.get(key[1], BoxOutline()),
        )
        dx = canonical[2] - canonical[0]
        dy = canonical[3] - canonical[1]
        length = math.hypot(dx, dy) or 1.0
        perpendicular_x = -dy / length
        perpendicular_y = dx / length
        x1 += offset * perpendicular_x
        y1 += offset * perpendicular_y
        x2 += offset * perpendicular_x
        y2 += offset * perpendicular_y
        # The shifted line must still end on the outline of each shape.
        x1, y1 = clip_to_outline(
            source, x2, y2, x1, y1,
            outlines.get(relation.from_, BoxOutline()).shape,
            outlines.get(relation.from_, BoxOutline()).head,
            outlines.get(relation.from_, BoxOutline()).compact,
        )
        x2, y2 = clip_to_outline(
            target, x1, y1, x2, y2,
            outlines.get(relation.to, BoxOutline()).shape,
            outlines.get(relation.to, BoxOutline()).head,
            outlines.get(relation.to, BoxOutline()).compact,
        )
    return x1, y1, x2, y2, perpendicular_x, perpendicular_y


def relation_segments(
    diagram: Diagram,
    frame_headers: Optional[Dict[str, float]] = None,
    boxes: Optional[Dict[str, Tuple[float, float, float, float]]] = None,
    outlines: Optional[Dict[str, BoxOutline]] = None,
) -> List[Tuple[Relation, float, float, float, float]]:
    """Clipped, parallel-offset segments for every relation, in YAML order."""
    if boxes is None:
        boxes = element_boxes(diagram, frame_headers)
    if outlines is None:
        outlines = element_outlines(diagram)
    offsets = parallel_offsets(diagram)
    segments: List[Tuple[Relation, float, float, float, float]] = []
    for index, relation in enumerate(diagram.relations):
        geometry = _segment_geometry(relation, boxes, offsets, index, outlines)
        if geometry is not None:
            segments.append((relation, *geometry[:4]))
    return segments


def relation_line_kind(diagram, relation) -> Optional[object]:
    """The named line kind a relation uses, or None."""
    key = getattr(relation, "line", None)
    if not key:
        return None
    return (getattr(diagram, "lines", None) or {}).get(key)


def has_diagonal_segment(line: SceneLine) -> bool:
    """Does the line draw a segment that is neither horizontal nor vertical?"""
    points = line_points(line)
    return any(
        abs(end[0] - start[0]) > 0.01 and abs(end[1] - start[1]) > 0.01
        for start, end in zip(points, points[1:])
    )


def long_diagonal_pairs(lines: Sequence[SceneLine], diagram) -> set:
    """Relations whose diagonal runs further than a neighbouring cell.

    A compact (phase 13) diagram routes those relations orthogonally: a long
    diagonal across several tracks reads as a stray stroke, while a short
    diagonal between neighbouring cells still shows the direction of the flow.
    The check uses the element blocks, not the drawn distance, so a short
    diagonal that still crosses a whole column or row is routed too. With sized
    tracks a neighbouring cell can itself be wide, so a diagonal longer than the
    larger end box plus one gap is routed as well.
    """
    by_id = {element.id: element for element in getattr(diagram, "elements", ())}
    pairs = set()
    for line in lines:
        if not has_diagonal_segment(line):
            continue
        source = by_id.get(line.source)
        target = by_id.get(line.target)
        if source is None or target is None:
            continue
        if getattr(source, "at", None) is None or getattr(target, "at", None) is None:
            continue
        source_block = element_block(source)
        target_block = element_block(target)
        row_gap = max(
            source_block[0] - target_block[2],
            target_block[0] - source_block[2],
            0,
        )
        column_gap = max(
            source_block[1] - target_block[3],
            target_block[1] - source_block[3],
            0,
        )
        if row_gap <= 1 and column_gap <= 1:
            # A diagonal between neighbouring cells may stay; a spanned box is
            # large enough that the diagonal reads as a stray stroke across it.
            source_span = element_span(source)
            target_span = element_span(target)
            if source_span == (1, 1) and target_span == (1, 1):
                points = line_points(line)
                length = math.dist(points[0], points[-1])
                largest = max(
                    *element_size(source),
                    *element_size(target),
                )
                if length <= largest + 24.0:
                    continue
        pairs.add((line.source, line.target))
    return pairs


def relation_lines(
    diagram: Diagram,
    frame_headers: Optional[Dict[str, float]] = None,
    boxes: Optional[Dict[str, Tuple[float, float, float, float]]] = None,
    outlines: Optional[Dict[str, BoxOutline]] = None,
) -> List[SceneLine]:
    """The drawn relation segments of a diagram, in YAML order.

    ``boxes`` and ``outlines`` let a layout that redraws elements in other
    shapes (a data flow process is an ellipse, a store is open) reuse the same
    geometry: the line ends on the shape that is actually drawn.
    """
    if boxes is None:
        boxes = element_boxes(diagram, frame_headers)
    if outlines is None:
        outlines = element_outlines(diagram)
    offsets = parallel_offsets(diagram)
    pair_counts: Dict[Tuple[str, str], int] = {}
    for relation in diagram.relations:
        key = tuple(sorted((relation.from_, relation.to)))
        pair_counts[key] = pair_counts.get(key, 0) + 1
    lines: List[SceneLine] = []
    hidden = relation_labels_hidden(diagram)
    for index, relation in enumerate(diagram.relations):
        geometry = _segment_geometry(relation, boxes, offsets, index, outlines)
        if geometry is None:
            continue
        x1, y1, x2, y2, perpendicular_x, perpendicular_y = geometry
        source = boxes[relation.from_]
        target = boxes[relation.to]
        dx = (target[0] + target[2] / 2) - (source[0] + source[2] / 2)
        dy = (target[1] + target[3] / 2) - (source[1] + source[3] / 2)
        label = () if hidden else tuple(relation_label_lines(relation, dx, dy))
        kind = relation_line_kind(diagram, relation)
        stroke = None
        dashed = False
        dash = ""
        tone = ""
        if kind is not None:
            from docforge.diagrams.theme import line_tone_stroke

            stroke = line_tone_stroke(diagram, kind.tone)
            dash = kind.line_dash
            dashed = dash != "solid"
            tone = relation.line or ""

        label_dx = label_dy = 0.0
        offset = offsets.get(index, 0.0)
        if offset and label:
            block_height = sum(line.size * LINE_HEIGHT for line in label)
            direction = 1.0 if offset > 0 else -1.0
            shift = (block_height / 2 + 2) * direction
            label_dx = shift * perpendicular_x
            label_dy = shift * perpendicular_y
        lines.append(
            SceneLine(
                x1, y1, x2, y2,
                label,
                arrow=True,
                label_dx=label_dx,
                label_dy=label_dy,
                source=relation.from_,
                target=relation.to,
                parallel=pair_counts[tuple(sorted((relation.from_, relation.to)))] > 1,
                bidirectional=relation.bidirectional,
                label_text=relation.label,
                label_technology=relation.technology or "",
                stroke=stroke,
                dashed=dashed,
                dash=dash,
                tone=tone,
                # A compact diagram draws exactly the geometry the scene
                # computed; a glued connector would snap to a box's side
                # midpoint and turn a clean line into a diagonal.
                glued=not uses_new_layout(diagram),
            )
        )
    return lines



def scene_content_bounds(
    frames: List[SceneFrame],
    boxes: List[SceneBox],
    circles: List[SceneCircle],
    lines: Optional[List[SceneLine]] = None,
    pills: Optional[List[ScenePill]] = None,
) -> Tuple[float, float, float, float]:
    """The left, top, right and bottom of everything a scene draws.

    Frame rects and their label blocks count, so an outer nested frame and its
    type line are never outside the canvas. Relation labels and markers count as
    well: a label that slides beside the content must not be clipped. Technology
    pills count too, so a key never lands on one.
    """
    rects: List[Tuple[float, float, float, float]] = [
        (frame.x, frame.y, frame.w, frame.h) for frame in frames
    ]
    for frame in frames:
        label = frame_label_rect(frame)
        if label is not None:
            rects.append(label)
    rects.extend((box.x, box.y, box.w, box.h) for box in boxes)
    rects.extend(
        (circle.cx - circle.r, circle.cy - circle.r, 2 * circle.r, 2 * circle.r)
        for circle in circles
    )
    for line in lines or []:
        rect = line_obstacle_rect(line)
        if rect is not None:
            rects.append(rect)
    rects.extend((pill.x, pill.y, pill.w, pill.h) for pill in pills or [])
    if not rects:
        return 0.0, 0.0, MARGIN, MARGIN
    left = min(rect[0] for rect in rects)
    top = min(rect[1] for rect in rects)
    right = max(rect[0] + rect[2] for rect in rects)
    bottom = max(rect[1] + rect[3] for rect in rects)
    return left, top, right, bottom


def _icon_tile(diagram) -> bool:
    """Classic-style icons sit on a white tile; outline icons do not."""
    from docforge.diagrams.theme import diagram_style

    return diagram_style(diagram) != "outline"


def with_frame_icons(
    frames: List[SceneFrame], diagram, tile: Optional[bool] = None
) -> List[SceneFrame]:
    """A copy of the frames with their resolved header icons attached.

    Used before relation labels are placed, so a label keeps clear of the icon
    and of the header label that the icon pushes right. Positions are not
    shifted here; the caller injects the final icons after any canvas shift.
    """
    from docforge.diagrams.icons.theme import resolve_diagram_icons

    if tile is None:
        tile = _icon_tile(diagram)
    resolution = resolve_diagram_icons(diagram)
    placed: List[SceneFrame] = []
    for frame in frames:
        icon = resolution.frames.get(frame.id)
        if icon is not None and frame.label_position != "left-header":
            x, y, width, height = frame_icon_rect(frame, icon)
            placed.append(
                replace(
                    frame,
                    icon=SceneIcon(
                        x,
                        y,
                        width,
                        height,
                        icon,
                        tile=tile,
                        box_width=FRAME_ICON_SIZE,
                        box_height=FRAME_ICON_SIZE,
                    ),
                )
            )
        else:
            placed.append(frame)
    return placed


def with_icons(scene: Scene, diagram, tile: Optional[bool] = None) -> Scene:
    """Place each resolved icon and record it in first-use order.

    Elements get the 24 pt box above their label; boundaries and deployment
    nodes get the 16 pt header icon left of the label. A diagram with no synced
    icon keeps its exact previous geometry and output.
    """
    from docforge.diagrams.icons.theme import resolve_diagram_icons

    if tile is None:
        tile = _icon_tile(diagram)
    resolution = resolve_diagram_icons(diagram)
    boxes: List[SceneBox] = []
    for box in scene.boxes:
        icon = resolution.elements.get(box.id)
        boxes.append(
            replace(box, icon=box_icon_rect(box, icon, tile=tile)) if icon else box
        )
    frames = with_frame_icons(scene.frames, diagram, tile=tile)
    scene.boxes = boxes
    scene.frames = frames
    scene.icons = [box.icon for box in boxes if box.icon is not None] + [
        frame.icon for frame in frames if frame.icon is not None
    ]
    scene.warnings = list(resolution.warnings)
    return scene


def build_scene(
    diagram: Diagram,
    caption: bool = True,
    style: Optional[str] = None,
    icon_theme=None,
    *,
    region: Optional[Tuple[float, float]] = None,
) -> Scene:
    """Lay out one diagram as boxes, frames and lines in points.

    Pass ``caption=False`` when the caller draws the title itself, so the canvas
    does not reserve an empty caption band. A diagram with ``layout: auto`` is
    placed first, so every emitter sees the same grid coordinates.

    ``style`` is the document-wide default theme (the draft's ``diagram_style``);
    a diagram's own ``style`` wins. The theme only recolours the scene, so every
    geometry stays identical between the classic and outline looks.

    ``icon_theme`` is the draft's ``icon_theme`` default; a diagram's own value
    wins. Icons are resolved from the local cache and never downloaded.

    ``region`` is an optional ``(width_pt, height_pt)`` slide body region: when
    given, ``orientation`` is ignored and automatic layouts wrap to the region's
    aspect ratio.
    """
    if getattr(diagram, "type", None) == "infra-model":
        # An infrastructure model draws nothing; its views do (phase 17).
        return Scene(width=0.0, height=0.0)
    updates = {}
    if icon_theme and not getattr(diagram, "icon_theme", None):
        updates["icon_theme"] = icon_theme
    if style and hasattr(diagram, "style") and not getattr(diagram, "style", None):
        updates["style"] = style
    if updates:
        diagram = diagram.model_copy(update=updates)

    if getattr(diagram, "min_text", None) or getattr(diagram, "key", None) == "auto":
        # Phase 16 R3-R4: resolve ``key: auto`` and ``min_text`` first; every
        # candidate is an ordinary render with both fields settled.
        from docforge.diagrams.economy import economise, without_region

        if region is None:
            settled = without_region(diagram)
        else:
            settled = economise(
                diagram,
                region,
                lambda candidate: scene_slide_font_size(
                    build_scene(candidate, caption, style, icon_theme, region=region),
                    region,
                ),
            ).diagram
        for name in ("_direction_explicit", "_plain_boundaries", "_room"):
            if hasattr(diagram, name):
                setattr(settled, name, getattr(diagram, name))
        from docforge.diagrams.room import room_applies

        if hasattr(settled, "_room"):
            settled._room = room_applies(diagram)
        return build_scene(settled, caption, style, icon_theme, region=region)

    from docforge.diagrams.economy import effective_diagram
    from docforge.diagrams.room import grow_room, room_applies

    from docforge.diagrams.bundles import merged_reverse

    from docforge.diagrams.contrast import with_presentation as with_contrast

    room = room_applies(diagram)
    diagram = merged_reverse(effective_diagram(diagram))
    if room:
        # Phase 16 R6: widen the gaps short pill runs and ``length`` ask for.
        return with_contrast(
            grow_room(
                diagram,
                region,
                lambda candidate: compose_scene(candidate, caption, style, region),
                printed=lambda scene: scene_slide_font_size(scene, region),
            ),
            diagram,
        )
    return with_contrast(compose_scene(diagram, caption, style, region), diagram)


def compose_scene(
    diagram: Diagram,
    caption: bool,
    style: Optional[str],
    region: Optional[Tuple[float, float]],
) -> Scene:
    """The body of :func:`build_scene` once every phase 16 field is settled."""

    def render(candidate: Diagram, candidate_region: Optional[Tuple[float, float]]) -> Scene:
        if getattr(candidate, "style", None) == "cloud":
            from docforge.diagrams.cloud import build_cloud_scene

            scene = build_cloud_scene(candidate, caption, region=candidate_region)
        else:
            scene, dash_relations = _scene_for(candidate, caption, region=candidate_region)
            from docforge.diagrams.theme import apply_diagram_style

            scene = apply_diagram_style(
                scene, candidate, style, dash_relations=dash_relations
            )
        return scene

    def finish(candidate: Diagram, raw: Scene) -> Scene:
        """Place a non-bottom key and keep the caption inside the canvas."""
        from docforge.diagrams.legend import apply_key_position

        raw = apply_key_position(raw, candidate)
        if (
            raw.caption
            and hasattr(candidate, "elements")
            and uses_new_layout(candidate)
        ):
            # A compact figure is often narrower than its caption; widen the
            # canvas so the SVG caption is never clipped (phase 14 R7).
            needed = text_width(raw.caption, 10.0) + 2 * MARGIN
            if raw.width < needed:
                raw.width = needed
        return raw

    scene = finish(diagram, render(diagram, region))
    if region is not None:
        # Phase 15 R4: use the room of the slide region. The fit runs on the
        # finished scene so the key block beside the drawing is measured too;
        # the caption band keeps its width for the wider figure.
        scene = fit_scene_to_region(scene, diagram, region)
        if scene.caption and hasattr(diagram, "elements") and uses_new_layout(diagram):
            needed = text_width(scene.caption, 10.0) + 2 * MARGIN
            if scene.width < needed:
                scene.width = needed
    # A frozen grid has the same geometry in every orientation, and a flow
    # arrangement ignores the region entirely, so the page render would only
    # repeat the work (phase 14 R7). A diagram without element cells (a
    # sequence or swimlane) never compares the two renders either.
    same_in_every_orientation = (
        hasattr(diagram, "elements") and layout_mode(diagram) == "grid"
    ) or getattr(diagram, "arrange", "layers") == "flow"
    if (
        region is not None
        and "orientation" in type(diagram).model_fields
        and not same_in_every_orientation
    ):
        # A slide region must never be worse than today's landscape page layout.
        landscape = diagram.model_copy(update={"orientation": "landscape"})
        page_scene = finish(landscape, render(landscape, None))
        page_score = scene_slide_font_size(page_scene, region)
        region_score = scene_slide_font_size(scene, region)
        if page_score > region_score + 1e-9:
            return page_scene
        if abs(page_score - region_score) <= 1e-9 and (
            scene_box_crossings(page_scene) < scene_box_crossings(scene)
        ):
            return page_scene
    return scene


def scene_slide_font_size(scene: Scene, region: Tuple[float, float]) -> float:
    """Smallest printed text size when a scene is fitted to a slide region in points."""
    if scene.width <= 0 or scene.height <= 0:
        return 0.0
    scale = min(region[0] / scene.width, region[1] / scene.height)
    return scene_min_font_size(scene) * scale


def scene_box_crossings(scene: Scene) -> int:
    """How many foreign element boxes the scene's lines run through or along."""
    return sum(_box_crossing_count(line, scene.boxes) for line in scene.lines)



def _box_crossing_count(line: SceneLine, boxes: List[SceneBox]) -> int:
    """How many foreign element boxes a line runs through or along."""
    points = line_points(line)
    count = 0
    for box in boxes:
        if box.id in (line.source, line.target):
            continue
        rect = (box.x, box.y, box.w, box.h)
        if rect[2] <= 0 or rect[3] <= 0:
            continue
        if any(
            segment_crosses_rect(start, end, rect)
            for start, end in zip(points, points[1:])
        ):
            count += 1
    return count


def route_box_lines(
    lines: List[SceneLine],
    boxes: List[SceneBox],
    frames: List[SceneFrame],
    strict_frames: bool = False,
) -> List[SceneLine]:
    """Re-route a line that crosses a foreign box, keeping every clear line.

    A frozen grid inside boundaries may ask for a straight relation that a box
    sits in the way of. The orthogonal router already knows how to go around
    boxes and frame headers, so the line is drawn around the obstacle instead
    of failing the diagram. Only a line whose crossing count falls is replaced.
    """
    from docforge.diagrams.routing import orthogonal_route

    routed: List[SceneLine] = []
    for line in lines:
        hits = _box_crossing_count(line, boxes)
        if hits == 0:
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
        if candidate is None or _box_crossing_count(candidate, boxes) >= hits:
            # Another routed line may occupy the only clear channel; a crossing
            # of a line is preferable to a line through a box.
            candidate = orthogonal_route(line, boxes, frames)
        if candidate is not None and _box_crossing_count(candidate, boxes) < hits:
            routed.append(candidate)
        else:
            routed.append(line)
    return routed


# A reader must be able to tell two relations drawn along the same corridor
# apart; phase 10f review 2 asks for at least this much air between them.
def label_obstacle_boxes(boxes: List[SceneBox]) -> List[SceneBox]:
    """The boxes a relation label must avoid, with a person's head included.

    A person is drawn as a head circle above a shorter box, so the box alone
    leaves the head free for a label to sit on (phase 10f review 2).
    """
    return [
        replace(
            box,
            y=box.y - PERSON_HEAD_DIAMETER,
            h=box.h + PERSON_HEAD_DIAMETER,
        )
        if box.kind == "person"
        else box
        for box in boxes
    ]


PARALLEL_LINE_CLEARANCE = 6.0
PARALLEL_OVERLAP_MIN = 10.0
# In strict (phase 13) mode two relations may not share a collinear stretch
# longer than an arrowhead, even when the router put them there independently.
PARALLEL_ARROWHEAD = 8.0
# Two runs closer than this are drawn as one segment; a wider pair already
# reads as two lines and is left alone.
PARALLEL_SAME_LINE = 1.0


def lines_share_corridor(
    first: SceneLine,
    second: SceneLine,
    minimum_overlap: float = PARALLEL_ARROWHEAD,
    max_distance: Optional[float] = PARALLEL_SAME_LINE,
) -> bool:
    """Do two relations draw a collinear run as one line?

    A router may not choose a corridor another relation already uses: the
    reader would see one line, and the separator cannot always move it without
    shadowing a box border.
    """
    return (
        _collinear_overlap(first, second, minimum_overlap, max_distance)
        is not None
    )


def _collinear_overlap(
    first: SceneLine,
    second: SceneLine,
    minimum_overlap: float = PARALLEL_OVERLAP_MIN,
    max_distance: Optional[float] = None,
) -> Optional[Tuple[int, float, int]]:
    """Orientation, distance and second-line segment of the closest shared run.

    Orientation is 0 for two horizontal runs (same y) and 1 for vertical runs
    (same x). Only a run longer than ``minimum_overlap`` counts; a short
    crossing at a corner is not a corridor. The index names the segment of
    ``second`` that has to move. ``max_distance`` ignores a pair that is already
    far enough apart to read as two lines.
    """
    best: Optional[Tuple[int, float, int]] = None
    first_points = line_points(first)
    second_points = line_points(second)
    for a1, a2 in zip(first_points, first_points[1:]):
        for index, (b1, b2) in enumerate(zip(second_points, second_points[1:])):
            if abs(a1[1] - a2[1]) < 0.1 and abs(b1[1] - b2[1]) < 0.1:
                distance = abs(a1[1] - b1[1])
                if max_distance is not None and distance >= max_distance:
                    continue
                low = max(min(a1[0], a2[0]), min(b1[0], b2[0]))
                high = min(max(a1[0], a2[0]), max(b1[0], b2[0]))
                if high - low > minimum_overlap:
                    if best is None or distance < best[1]:
                        best = (0, distance, index)
            elif abs(a1[0] - a2[0]) < 0.1 and abs(b1[0] - b2[0]) < 0.1:
                distance = abs(a1[0] - b1[0])
                if max_distance is not None and distance >= max_distance:
                    continue
                low = max(min(a1[1], a2[1]), min(b1[1], b2[1]))
                high = min(max(a1[1], a2[1]), max(b1[1], b2[1]))
                if high - low > minimum_overlap:
                    if best is None or distance < best[1]:
                        best = (1, distance, index)
    return best


def offset_run(
    line: SceneLine,
    orientation: int,
    amount: float,
    index: Optional[int] = None,
    replace_junctions: bool = False,
) -> SceneLine:
    """Move one parallel run aside, keeping every other segment orthogonal."""
    points = list(line_points(line))
    other = 0 if orientation == 1 else 1
    if len(points) == 2:
        # A straight relation keeps its straight look; the endpoints slide
        # along the box sides they were attached to.
        shifted = [
            (point[0] + amount if other == 0 else point[0],
             point[1] + amount if other == 1 else point[1])
            for point in points
        ]
        return replace(
            line,
            x1=shifted[0][0],
            y1=shifted[0][1],
            x2=shifted[1][0],
            y2=shifted[1][1],
            points=(),
            label_x=None,
            label_y=None,
        )
    best_index = 0
    if index is not None and 0 <= index < len(points) - 1:
        best_index = index
    else:
        best_length = -1.0
        for candidate, (start, end) in enumerate(zip(points, points[1:])):
            if abs(start[other] - end[other]) >= 0.1:
                continue
            length = abs(start[0] - end[0]) + abs(start[1] - end[1])
            if length > best_length:
                best_index = candidate
                best_length = length
    start, end = points[best_index], points[best_index + 1]
    shifted_start = list(start)
    shifted_end = list(end)
    shifted_start[other] += amount
    shifted_end[other] += amount
    shifted_start_point = (shifted_start[0], shifted_start[1])
    shifted_end_point = (shifted_end[0], shifted_end[1])

    replacement: List[Tuple[float, float]] = []
    if best_index == 0:
        replacement = [points[0]]
        if replace_junctions:
            # Leave the side along the run first, so the shift does not draw a
            # stub down the border the line just left. The fan is at most half
            # the run, so a short first run still has room to turn.
            along = 0 if abs(points[1][0] - points[0][0]) >= abs(points[1][1] - points[0][1]) else 1
            run_length = abs(points[1][along] - points[0][along])
            fan = min(abs(amount), run_length / 2)
            direction = 1.0 if points[1][along] >= points[0][along] else -1.0
            fan_point = list(points[0])
            fan_point[along] += direction * fan
            replacement.append((fan_point[0], fan_point[1]))
            replacement.append(shifted_start_point)
        elif other == 1:
            replacement.append((points[0][0], shifted_start_point[1]))
        else:
            replacement.append((shifted_start_point[0], points[0][1]))
    else:
        replacement = points[:best_index]
    replacement.append(shifted_start_point)
    replacement.append(shifted_end_point)
    if best_index + 1 == len(points) - 1:
        replacement.append(points[-1])
    elif best_index == 0:
        # The run starts at the first point: return to the junction it left so
        # the next segment keeps its attachment.
        replacement.extend(points[1:])
    elif not replace_junctions:
        # The historical separator keeps its own tail for a middle run.
        replacement.extend(points[best_index + 1 :])
    else:
        # A middle run replaces both of its junctions; the previous segment
        # continues straight into the shifted start and the next one leaves the
        # shifted end, so re-adding the original junctions would draw a diagonal.
        replacement.extend(points[best_index + 2 :])
    cleaned: List[Tuple[float, float]] = []
    for point in replacement:
        if cleaned and abs(point[0] - cleaned[-1][0]) < 0.01 and abs(
            point[1] - cleaned[-1][1]
        ) < 0.01:
            continue
        cleaned.append(point)
    if len(cleaned) < 2:
        return line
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


def separate_parallel_lines(lines: List[SceneLine]) -> List[SceneLine]:
    """Keep relations that share a corridor at least six points apart.

    Routing two relations independently can land them on the same long run;
    one of them then reads as a single line. The later line in YAML order moves
    aside by ``PARALLEL_LINE_CLEARANCE`` on the offending run, with small jogs at
    the run ends so every segment stays axis-aligned.
    """
    separated = list(lines)
    for first in range(len(separated)):
        for second in range(first + 1, len(separated)):
            for _ in range(4):
                overlap = _collinear_overlap(separated[first], separated[second])
                if overlap is None or overlap[1] >= PARALLEL_LINE_CLEARANCE:
                    break
                amount = PARALLEL_LINE_CLEARANCE - overlap[1]
                separated[second] = offset_run(
                    separated[second], overlap[0], amount, overlap[2]
                )
    return separated


def _on_box_border(point: Tuple[float, float], box: SceneBox, tolerance: float = 1.0) -> bool:
    """Is a point on the visible border of an element box?"""
    x, y = point
    left, top = box.x, box.y
    right, bottom = left + box.w, top + box.h
    if abs(x - left) <= tolerance and top - tolerance <= y <= bottom + tolerance:
        return True
    if abs(x - right) <= tolerance and top - tolerance <= y <= bottom + tolerance:
        return True
    if abs(y - top) <= tolerance and left - tolerance <= x <= right + tolerance:
        return True
    if abs(y - bottom) <= tolerance and left - tolerance <= x <= right + tolerance:
        return True
    return False


def _segment_shadows_frame_border(
    start: Tuple[float, float], end: Tuple[float, float], frame: SceneFrame
) -> bool:
    """A run parallel to a frame border closer than 4 pt looks like a second border."""
    left, top = frame.x, frame.y
    right, bottom = left + frame.w, top + frame.h
    if abs(start[1] - end[1]) < 0.1:
        y = start[1]
        low, high = sorted((start[0], end[0]))
        if high <= left or low >= right:
            return False
        return min(abs(y - top), abs(y - bottom)) < 4.0
    if abs(start[0] - end[0]) < 0.1:
        x = start[0]
        low, high = sorted((start[1], end[1]))
        if high <= top or low >= bottom:
            return False
        return min(abs(x - left), abs(x - right)) < 4.0
    return False


def _strict_separation_is_clear(
    line: SceneLine,
    frames: List[SceneFrame],
    obstacles: Dict[str, Sequence[Tuple[float, float, float, float]]],
    point_ok,
    line_ok=None,
) -> bool:
    """A shifted run may not detach, turn diagonal, or strike a box or header.

    ``line_ok`` adds the router's own line checks, so a move the separator
    makes is one ``check_diagram`` would accept.
    """
    if line_ok is not None and not line_ok(line):
        return False
    points = line_points(line)
    if len(points) < 2:
        return False
    for start, end in zip(points, points[1:]):
        if abs(start[0] - end[0]) >= 0.1 and abs(start[1] - end[1]) >= 0.1:
            return False
        for element_id, rects in obstacles.items():
            if element_id in (line.source, line.target):
                continue
            for rect in rects:
                shrunk = (rect[0] + 0.5, rect[1] + 0.5, rect[2] - 1.0, rect[3] - 1.0)
                if shrunk[2] <= 0 or shrunk[3] <= 0:
                    continue
                if segment_rect_interval(start, end, shrunk) is not None:
                    return False
        for frame in frames:
            if _segment_shadows_frame_border(start, end, frame):
                return False
            header = frame_label_rect(frame)
            if header is None:
                continue
            shrunk = (
                header[0] + 0.5,
                header[1] + 0.5,
                header[2] - 1.0,
                header[3] - 1.0,
            )
            if shrunk[2] <= 0 or shrunk[3] <= 0:
                continue
            if segment_rect_interval(start, end, shrunk) is not None:
                return False
    return point_ok(line.source, points[0]) and point_ok(line.target, points[-1])


def _move_away_from_corridors(
    line: SceneLine,
    other: SceneLine,
    orientation: int,
    amount: float,
    segment: Optional[int],
    frames: List[SceneFrame],
    obstacles: Dict[str, Sequence[Tuple[float, float, float, float]]],
    point_ok,
    minimum_overlap: float,
    line_ok=None,
) -> Optional[SceneLine]:
    """Shift one line aside until it shares no corridor with the other.

    Two relations in opposite directions can share both runs (a horizontal
    out and the same horizontal back, then the same vertical). Moving one run
    only trades one shared corridor for the other, so the shifted line keeps
    moving the next shared run until none is left. Each step must stay clear
    and attached; a line that cannot be freed is left alone.
    """
    shifted = offset_run(
        line, orientation, amount, segment, replace_junctions=True
    )
    if shifted == line:
        return None
    for _ in range(3):
        if not _strict_separation_is_clear(
            shifted, frames, obstacles, point_ok, line_ok
        ):
            return None
        remaining = _collinear_overlap(
            other, shifted, minimum_overlap, PARALLEL_SAME_LINE
        )
        if remaining is None:
            return shifted
        further = offset_run(
            shifted, remaining[0], amount, remaining[2], replace_junctions=True
        )
        if further == shifted:
            return None
        shifted = further
    return None


def separate_parallel_lines_strict(
    lines: List[SceneLine],
    boxes: List[SceneBox],
    frames: List[SceneFrame],
    point_ok,
    obstacles: Optional[Dict[str, Sequence[Tuple[float, float, float, float]]]] = None,
    minimum_overlap: float = PARALLEL_ARROWHEAD,
    clearance: float = PARALLEL_LINE_CLEARANCE,
    line_ok=None,
    reroute=None,
) -> List[SceneLine]:
    """Phase 13 separator: no two relations share a run longer than an arrowhead.

    The router treats every relation independently, so two of them can land on
    the same corridor. The later line moves aside by the clearance, but only
    when the shifted path stays attached to both boxes, keeps every segment
    axis-aligned and does not strike a foreign box, a frame header or a frame
    border. A run that cannot move safely is left alone rather than detached;
    when ``reroute`` is given, the later relation is re-routed around the other
    lines instead, so the separator never produces a route the check rejects.
    """
    if obstacles is None:
        obstacles = {
            box.id: [(box.x, box.y, box.w, box.h)] for box in boxes
        }
    separated = list(lines)
    for _ in range(8):
        moved = False
        for first in range(len(separated)):
            for second in range(first + 1, len(separated)):
                overlap = _collinear_overlap(
                    separated[first],
                    separated[second],
                    minimum_overlap,
                    PARALLEL_SAME_LINE,
                )
                if overlap is None:
                    continue
                orientation, distance, index = overlap
                amount = max(clearance - distance, clearance)
                # The full clearance reads best, but a frame border or another
                # box can sit exactly there. A smaller gap still draws two
                # lines, so try that before leaving the corridor shared.
                amounts = (amount, max(3.0, round(amount / 2, 6)))
                candidates = [
                    (second, 1, index),
                    (second, -1, index),
                    (first, 1, None),
                    (first, -1, None),
                ]
                for target, direction, segment in candidates:
                    other = first if target == second else second
                    for shift_amount in amounts:
                        shifted = _move_away_from_corridors(
                            separated[target],
                            separated[other],
                            orientation,
                            direction * shift_amount,
                            segment,
                            frames,
                            obstacles,
                            point_ok,
                            minimum_overlap,
                            line_ok,
                        )
                        if shifted is None:
                            continue
                        separated[target] = shifted
                        moved = True
                        break
                    if moved:
                        break
                if not moved and reroute is not None:
                    candidate = reroute(
                        separated[second], separated[first], separated
                    )
                    if candidate is not None and candidate != separated[second]:
                        attached = _strict_separation_is_clear(
                            candidate,
                            frames,
                            obstacles,
                            point_ok,
                            line_ok,
                        )
                        free = not lines_share_corridor(
                            candidate, separated[first]
                        )
                        if attached and free:
                            separated[second] = candidate
                            moved = True
                            break
                if moved:
                    break
            if moved:
                break
        if not moved:
            break
    return separated


def _scene_for(
    diagram: Diagram,
    caption: bool,
    *,
    region: Optional[Tuple[float, float]] = None,
) -> Tuple[Scene, bool]:
    """The classic scene of one diagram, and whether its relations are dashed."""
    from docforge.diagrams.deployment import DeploymentDiagram, build_deployment_scene
    from docforge.diagrams.sequence import SequenceDiagram, build_sequence_scene

    if isinstance(diagram, DeploymentDiagram):
        return build_deployment_scene(diagram, caption, region=region), True
    if isinstance(diagram, SequenceDiagram):
        # A reply is the only dashed message; the outline theme must not turn
        # every message dashed and lose that distinction.
        return build_sequence_scene(diagram, caption), False

    # A local import: autolayout needs the cell metrics declared in this module.
    from docforge.diagrams.autolayout import place_diagram
    from docforge.diagrams.extended5 import EXTENDED_TYPES, scene_for_extended

    if diagram.type in EXTENDED_TYPES:
        return scene_for_extended(diagram, caption, region=region), True

    diagram = place_diagram(diagram, region=region)
    margin = scene_margin(diagram, caption)
    pad = boundary_pad(diagram)
    compact = relation_labels_hidden(diagram)
    cells = element_cells(diagram, margin=margin, pad=pad)
    rects = boundary_rects(diagram, margin=margin, pad=pad)
    depths = boundary_depths(diagram)

    ordered = sorted(
        (boundary for boundary in diagram.boundaries if boundary.id in rects),
        key=lambda boundary: (depths[boundary.id], diagram.boundaries.index(boundary)),
    )
    frames = [
        SceneFrame(
            id=boundary.id,
            label=boundary.label,
            x=rects[boundary.id][0],
            y=rects[boundary.id][1],
            w=rects[boundary.id][2],
            h=rects[boundary.id][3],
            sublabel=None if compact else boundary_type_text(boundary, diagram),
        )
        for boundary in ordered
    ]
    frames = align_root_frame_tops(frames, diagram)

    boxes: List[SceneBox] = []
    circles: List[SceneCircle] = []
    for element in diagram.elements:
        cell = cells[element.id]
        x, y, w, h = _element_box(element, cell)
        style = DIAGRAM_STYLES["external"] if element.external else DIAGRAM_STYLES[element.kind]
        box = SceneBox(
            id=element.id,
            kind=element.kind,
            x=x,
            y=y,
            w=w,
            h=h,
            fill=style["fill"],
            stroke=style["fill"],
            text=box_text_lines(element, element_text_width(element, w)),
            external=element.external,
            shape=element_shape(element),
            compact=element_is_compact(element),
            spanned=list(getattr(element, "span", [1, 1])) != [1, 1],
        )
        box = replace(box, decorations=box_decorations(element.kind, box.shape, box))
        boxes.append(box)
        if element.kind == "person":
            circles.append(
                SceneCircle(
                    cx=cell[0] + cell[2] / 2,
                    cy=cell[1] + PERSON_HEAD_DIAMETER / 2,
                    r=PERSON_HEAD_DIAMETER / 2,
                    fill=style["fill"],
                    stroke=style["fill"],
                )
            )

    from docforge.diagrams.routing import line_defects, orthogonal_route, route_frame_lines

    frames_with_icons = with_frame_icons(frames, diagram)
    drawn_boxes = {box.id: (box.x, box.y, box.w, box.h) for box in boxes}
    initial_lines = relation_lines(diagram, boxes=drawn_boxes)
    if uses_new_layout(diagram):
        # A straight relation into a frame clears its header label instead of
        # detouring around it (phase 14 R1).
        frames_with_icons = clear_frame_headers(
            initial_lines, frames_with_icons, boxes
        )
        frames = frames_with_icons
    force_orthogonal = (
        long_diagonal_pairs(initial_lines, diagram)
        if uses_new_layout(diagram)
        else set()
    )
    lines = route_frame_lines(
        initial_lines,
        boxes,
        frames_with_icons,
        strict_frames=uses_new_layout(diagram),
        force_orthogonal=force_orthogonal,
    )
    if diagram.boundaries and layout_mode(diagram) == "grid":
        # A frozen grid inside frames draws clear of the boxes when it can; the
        # same scene is what the crossing check measures (phase 10f R5).
        lines = route_box_lines(
            lines,
            boxes,
            frames_with_icons,
            strict_frames=uses_new_layout(diagram),
        )
    if not uses_new_layout(diagram):
        lines = separate_parallel_lines(lines)
    else:
        by_id = {box.id: box for box in boxes}

        def _classic_attached(element_id: str, point: Tuple[float, float]) -> bool:
            box = by_id[element_id]
            if _on_box_border(point, box):
                return True
            # A cylinder's cap is inset from its bounding rectangle, so an
            # attachment may sit just inside the box rather than on the border.
            return (
                box.shape == "can"
                and box.x - 1.0 <= point[0] <= box.x + box.w + 1.0
                and box.y - 1.0 <= point[1] <= box.y + box.h + 1.0
            )

        def _line_ok(line: SceneLine) -> bool:
            # The separator may only draw a route the check accepts: the hug
            # defect (and every other line defect) is part of line_defects.
            return not line_defects(
                line, frames_with_icons, boxes, check_hugs=True
            )

        def _reroute(
            line: SceneLine,
            other: SceneLine,
            others: Sequence[SceneLine],
        ) -> Optional[SceneLine]:
            # Prefer a route clear of every other relation; if the diagram is
            # too dense for that, at least leave the corridor of this pair.
            tiers = [
                [item for item in others if item is not line],
                [other],
            ]
            for reserved in tiers:
                for settings in (
                    {"strict_frames": True, "max_bends": 2},
                    {"strict_frames": True},
                ):
                    candidate = orthogonal_route(
                        line,
                        boxes,
                        frames_with_icons,
                        reserved=reserved,
                        **settings,
                    )
                    if candidate is None or candidate == line:
                        continue
                    if not _line_ok(candidate):
                        continue
                    if any(
                        lines_share_corridor(candidate, item)
                        for item in reserved
                    ):
                        continue
                    return candidate
            return None

        lines = separate_parallel_lines_strict(
            lines,
            boxes,
            frames_with_icons,
            _classic_attached,
            line_ok=_line_ok,
            reroute=_reroute,
        )
    lines = place_line_labels(lines, frames_with_icons, label_obstacle_boxes(boxes))

    # The canvas must include every frame and every frame label: a nested outer
    # frame starts left of the first cell (or above it), and its label block sits
    # on the frame. Shift the drawing only when it would fall outside the canvas,
    # so a non-nested diagram keeps its historical coordinates.
    left, top, right, bottom = scene_content_bounds(frames, boxes, circles, lines)
    dx = max(0.0, 1.0 - left)
    dy = max(0.0, 1.0 - top)
    if dx or dy:
        frames = [shift_frame(frame, dx, dy) for frame in frames]
        shifted_boxes: List[SceneBox] = []
        for box in boxes:
            shifted = replace(box, x=box.x + dx, y=box.y + dy)
            shifted_boxes.append(
                replace(
                    shifted,
                    decorations=box_decorations(shifted.kind, shifted.shape, shifted),
                )
            )
        boxes = shifted_boxes
        circles = [
            replace(circle, cx=circle.cx + dx, cy=circle.cy + dy) for circle in circles
        ]
        lines = [
            replace(
                line,
                x1=line.x1 + dx,
                y1=line.y1 + dy,
                x2=line.x2 + dx,
                y2=line.y2 + dy,
                points=tuple((x + dx, y + dy) for x, y in line.points),
                label_x=None if line.label_x is None else line.label_x + dx,
                label_y=None if line.label_y is None else line.label_y + dy,
            )
            for line in lines
        ]

    width = right + dx + margin
    height = bottom + dy + margin
    caption_text = diagram_caption(diagram) if caption else None
    if caption_text:
        height += CAPTION_HEIGHT

    scene = Scene(
        width=width,
        height=height,
        frames=frames,
        lines=lines,
        boxes=boxes,
        circles=circles,
        caption=caption_text,
    )
    scene = with_pills(scene, diagram)
    from docforge.diagrams.legend import with_legend

    return with_legend(with_icons(scene, diagram), diagram), True
