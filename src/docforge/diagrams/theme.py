"""Visual themes for diagrams: the phase 1-8 classic look and the outline look.

The outline theme follows the newer C4 examples: white shapes with a coloured
2 pt outline and the text in the outline colour, instead of filled blue boxes
with white text. C4 does not dictate colours, so the palette lives in one table
here and every emitter reads it through the ``Scene``: the theme only recolours
the boxes, frames, circles and lines, and never moves anything.

Black-and-white print still distinguishes the kinds, because the shape and the
border style carry the meaning: a person keeps its head, a database its cap, a
queue its marker, a deployment node its solid frame and a boundary its dashed
one.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Optional, Tuple

from docforge.diagrams.layout import (
    Scene,
    SceneBox,
    SceneCircle,
    SceneFrame,
    SceneLegendItem,
    SceneLine,
    box_decorations,
)

# The outline palette: stroke and text colour per kind, all on a white fill.
from docforge.design import current_tokens, load_tokens, builtin_data, platform_data

_DEFAULT_OUTLINE = load_tokens().diagram["outline"]
OUTLINE_PALETTE = {k: v["stroke"] for k, v in _DEFAULT_OUTLINE.items()}
OUTLINE_FILL = _DEFAULT_OUTLINE["container"]["fill"]
OUTLINE_FRAME = _DEFAULT_OUTLINE["boundary"]["stroke"]
OUTLINE_NEUTRAL_FRAME = _DEFAULT_OUTLINE["neutral_frame"]["stroke"]
OUTLINE_RELATION = _DEFAULT_OUTLINE["relation"]["stroke"]


def palette():
    return current_tokens().diagram["outline"]


OUTLINE_STROKE_WIDTH = 2.0
OUTLINE_FRAME_WIDTH = 1.25

# The colour of a named line kind when a brand does not override it.
DEFAULT_LINE_TONES = {
    "accent": "#2B6CB0",
    "warning": "#C05621",
    "positive": "#2F855A",
    "critical": "#C53030",
    "muted": "#718096",
    # A near-black ink stroke: distinct from every style's grey relation line.
    "ink": "#1A1A1A",
}


def default_line_style(diagram, default: Optional[str] = None) -> Tuple[str, bool]:
    """The stroke and dash of a relation without a named line kind.

    Used by ``diagram_line_kind_indistinct``: a kind drawn like this explains
    nothing in the key (phase 14 R6). The cloud style draws its relations in the
    muted text colour; the C4 styles use the relation role, and the outline theme
    dashes them.
    """
    style = diagram_style(diagram, default)
    tokens = current_tokens().diagram.get(style, {})
    if style == "cloud":
        stroke = (
            tokens.get("muted", {}).get("text")
            or _cloud_relation_stroke()
        )
        return stroke, False
    stroke = tokens.get("relation", {}).get("stroke") or "#707070"
    return stroke, style == "outline"


def _cloud_relation_stroke() -> str:
    tokens = current_tokens().diagram.get("cloud", {})
    return tokens.get("muted", {}).get("text") or "#605E5C"


def line_tone_stroke(diagram, tone: str) -> str:
    """The stroke colour of a line tone in the diagram's style."""
    style = diagram_style(diagram)
    role = current_tokens().diagram.get(style, {}).get(f"line_{tone}", {})
    return role.get("stroke") or role.get("fill") or DEFAULT_LINE_TONES.get(
        tone, DEFAULT_LINE_TONES["muted"]
    )


def diagram_style(diagram, default: Optional[str] = None) -> str:
    """The theme of one diagram: its own ``style``, else the document default."""
    return getattr(diagram, "style", None) or default or "classic"


def outline_color(box: SceneBox) -> str:
    """The stroke and text colour of one element, ``external`` first."""
    if box.external:
        return palette()["external"]["stroke"]
    return palette().get(box.kind, palette()["container"])["stroke"]


def outline_frame_color(frame: SceneFrame) -> str:
    """The stroke and label colour of one frame.

    An explicit stroke (a data flow trust boundary is red) always wins. A
    deployment node, a UML fragment and a swimlane band keep the neutral frame
    colour; a C4 boundary takes the boundary blue.
    """
    if frame.stroke:
        return frame.stroke
    if frame.style in ("solid", "lane") or frame.label_position == "top-left":
        return palette()["neutral_frame"]["stroke"]
    return palette()["boundary"]["stroke"]


def _outline_box(box: SceneBox, compact: bool = False) -> SceneBox:
    """One element: white fill, coloured 2 pt outline, text in that colour.

    The chrome is rebuilt from the themed box, so a browser's dots, a phone's
    speaker and a terminal's glyph use the outline colour, while the UML
    component icon stays a white rectangle with a coloured border.
    """
    colour = outline_color(box)
    themed = replace(
        box,
        fill=palette().get(
            "external" if box.external else box.kind, palette()["container"]
        )["fill"],
        stroke=colour,
        text_color=palette()
        .get("external" if box.external else box.kind, palette()["container"])
        .get("text", colour),
        stroke_width=OUTLINE_STROKE_WIDTH,
        chrome_color=colour,
    )
    return replace(
        themed,
        decorations=box_decorations(
            themed.kind, themed.shape, themed, compact=compact, ink=colour
        ),
    )


def _outline_frame(frame: SceneFrame) -> SceneFrame:
    return replace(
        frame,
        stroke=outline_frame_color(frame),
        stroke_width=OUTLINE_FRAME_WIDTH,
    )


def _outline_line(line: SceneLine, dash_relations: bool) -> SceneLine:
    if line.tone:
        # A named line kind keeps the tone and dash its author chose.
        return line
    return replace(
        line,
        stroke=palette()["relation"]["stroke"],
        dashed=True if dash_relations else line.dashed,
        # The theme decides the pattern from ``dashed``; a line kind's own
        # pattern only applies while it keeps its tone.
        dash="",
    )


def _outline_head(
    head: SceneCircle, colour: str, fill: Optional[str] = None
) -> SceneCircle:
    return replace(
        head,
        fill=fill or palette()["person"]["fill"],
        stroke=colour,
        stroke_width=OUTLINE_STROKE_WIDTH,
    )


def _outline_legend_item(
    item: SceneLegendItem, dash_relations: bool
) -> SceneLegendItem:
    swatch = (
        _outline_box(item.swatch, compact=True) if item.swatch is not None else None
    )
    head = None
    if item.head is not None:
        colour = (
            outline_color(item.swatch)
            if item.swatch is not None
            else palette()["person"]["stroke"]
        )
        head = _outline_head(item.head, colour, swatch.fill if swatch else None)
    return replace(
        item,
        swatch=swatch,
        head=head,
        frame=_outline_frame(item.frame) if item.frame is not None else None,
        line=_outline_line(item.line, dash_relations)
        if item.line is not None
        else None,
    )


def apply_diagram_style(
    scene: Scene,
    diagram,
    default: Optional[str] = None,
    dash_relations: bool = True,
) -> Scene:
    """Recolour a classic scene in the requested theme and return it.

    ``classic`` (the default) returns the scene untouched, so every phase 1-8
    golden stays byte-identical. ``dash_relations`` is false for a sequence
    diagram, where a dashed line already means a reply.
    """
    # Diagram text keeps the metric-compatible key font that its layout is
    # measured with; only a project brand's own font replaces it.
    if current_tokens().type.text_family != platform_data()["type"]["text_family"]:
        scene.font_family = current_tokens().type.text_family
    if getattr(diagram, "type", "") in ("capability-map", "units", "context-map", "layered-view", "value-stream", "class-diagram", "er-diagram", "state-machine", "module-dependencies"):
        # Heat and unit counts are the diagram's own semantic colour; a theme
        # must not repaint them.
        return scene
    if diagram_style(diagram, default) != "outline":
        return apply_classic_tokens(scene, diagram)

    scene.boxes = [_outline_box(box) for box in scene.boxes]

    # A head belongs to a person; box order and circle order agree, so each
    # circle takes the colour of its person (an external person's head is red).
    person_colours = [outline_color(box) for box in scene.boxes if box.kind == "person"]
    scene.circles = [
        _outline_head(
            circle,
            person_colours[index]
            if index < len(person_colours)
            else palette()["person"]["stroke"],
            [box for box in scene.boxes if box.kind == "person"][index].fill
            if index < len(person_colours)
            else None,
        )
        for index, circle in enumerate(scene.circles)
    ]
    scene.frames = [_outline_frame(frame) for frame in scene.frames]
    scene.lines = [_outline_line(line, dash_relations) for line in scene.lines]

    if scene.legend is not None:
        scene.legend = replace(
            scene.legend,
            items=tuple(
                _outline_legend_item(item, dash_relations)
                for item in scene.legend.items
            ),
        )
    return scene


def apply_classic_tokens(scene: Scene, diagram=None) -> Scene:
    """Recolor per-kind classic primitives without touching default golden scenes."""
    if getattr(diagram, "type", "") in ("dataflow", "swimlane", "units", "context-map", "layered-view", "value-stream", "class-diagram", "er-diagram", "state-machine", "module-dependencies"):
        return scene
    tokens = current_tokens()
    default = load_tokens().diagram["classic"]
    colors = tokens.diagram["classic"]
    if colors == default:
        return scene

    def box_color(box):
        spec = colors.get("external" if box.external else box.kind, colors["container"])
        themed = replace(
            box,
            fill=spec.get("fill", box.fill),
            stroke=spec.get("stroke", spec.get("fill", box.stroke)),
            text_color=spec.get("text", box.text_color),
        )
        return replace(
            themed,
            decorations=box_decorations(
                themed.kind, themed.shape, themed, ink=spec.get("text")
            ),
        )

    scene.boxes = [box_color(box) for box in scene.boxes]
    persons = [b for b in scene.boxes if b.kind == "person"]
    scene.circles = [
        replace(
            c,
            fill=persons[min(i, len(persons) - 1)].fill,
            stroke=persons[min(i, len(persons) - 1)].stroke,
        )
        if persons
        else c
        for i, c in enumerate(scene.circles)
    ]
    scene.frames = [
        replace(f, stroke=colors["boundary"]["stroke"])
        if f.stroke in (None, default["boundary"]["stroke"])
        else f
        for f in scene.frames
    ]
    scene.lines = [
        line if line.tone else replace(line, stroke=colors["relation"]["stroke"])
        for line in scene.lines
    ]
    if scene.legend:
        items = []
        for item in scene.legend.items:
            swatch = box_color(item.swatch) if item.swatch else None
            head = (
                replace(item.head, fill=swatch.fill, stroke=swatch.stroke)
                if item.head and swatch
                else item.head
            )
            items.append(replace(item, swatch=swatch, head=head))
        scene.legend = replace(scene.legend, items=tuple(items))
    return scene
