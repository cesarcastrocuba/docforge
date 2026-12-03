"""Text contrast to WCAG AA (``contrast: aa``).

The Azure Well-Architected diagram guidance asks for enough colour contrast.
The C4 palette the classic style follows prints white on ``#438DD5`` (3.5:1)
and on ``#999999`` (2.9:1), under the 4.5:1 that WCAG AA asks of normal text.
With ``contrast: aa`` the finished scene is adjusted pair by pair:

- white text on a coloured box darkens the box fill;
- dark or coloured text on a light ground darkens the text;
- a frame label is treated like that text.

The hue is kept, so a container stays blue. Nothing changes without the field,
so every existing figure keeps its colours.
"""

from __future__ import annotations

import colorsys
from dataclasses import replace
from typing import Optional

NORMAL = 4.5
LARGE = 3.0
PAGE = "#FFFFFF"


def _rgb(colour: str):
    text = colour.lstrip("#")
    if len(text) == 3:
        text = "".join(c * 2 for c in text)
    return tuple(int(text[i : i + 2], 16) / 255 for i in (0, 2, 4))


def _hex(rgb) -> str:
    return "#" + "".join(f"{round(max(0.0, min(1.0, c)) * 255):02X}" for c in rgb)


def luminance(colour: str) -> float:
    def channel(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(c) for c in _rgb(colour))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(first: str, second: str) -> float:
    light, dark = sorted((luminance(first), luminance(second)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def darkened(colour: str, against: str, need: float) -> str:
    """The colour with its lightness lowered until it reaches ``need`` on ``against``."""
    if ratio(colour, against) >= need:
        return colour
    hue, lightness, saturation = colorsys.rgb_to_hls(*_rgb(colour))
    while lightness > 0:
        lightness = max(0.0, lightness - 0.01)
        candidate = _hex(colorsys.hls_to_rgb(hue, lightness, saturation))
        if ratio(candidate, against) >= need:
            return candidate
    return "#000000"


def _valid(colour: Optional[str]) -> bool:
    return bool(colour) and colour.startswith("#") and len(colour.lstrip("#")) in (3, 6)


def _need(line) -> float:
    return LARGE if line.size >= 18 or (line.bold and line.size >= 14) else NORMAL


def with_contrast(scene, diagram):
    """Adjust every text and fill pair under WCAG AA (when ``contrast: aa``)."""
    if getattr(diagram, "contrast", None) != "aa":
        return scene
    from docforge.diagrams.layout import box_text_color, frame_label_color

    def ground(x: float, y: float) -> str:
        best = None
        for frame in scene.frames:
            if _valid(frame.fill) and frame.x <= x <= frame.x + frame.w and frame.y <= y <= frame.y + frame.h:
                if best is None or frame.w * frame.h < best.w * best.h:
                    best = frame
        return best.fill if best is not None else PAGE

    boxes = []
    fills = {}
    for box in scene.boxes:
        colour = box_text_color(box)
        need = max((_need(line) for line in box.text), default=NORMAL)
        lines = box.text
        if box.label_below or not _valid(box.fill):
            behind = ground(box.x + box.w / 2, box.y + box.h + 4 if box.label_below else box.y + box.h / 2)
            if _valid(colour) and ratio(colour, behind) < need:
                box = replace(box, text_color=darkened(colour, behind, need))
        elif _valid(colour) and ratio(colour, box.fill) < need:
            if luminance(colour) > luminance(box.fill):
                # Light text on a coloured box: a deeper fill keeps the text white.
                deeper = darkened(box.fill, colour, need)
                fills[(box.kind, box.external, box.fill)] = deeper
                box = replace(box, fill=deeper)
            else:
                box = replace(box, text_color=darkened(colour, box.fill, need))
        behind = box.fill if _valid(box.fill) and not box.label_below else ground(
            box.x + box.w / 2, box.y + box.h + 4
        )
        adjusted = tuple(
            replace(line, color=darkened(line.color, behind, _need(line)))
            if _valid(line.color) and ratio(line.color, behind) < _need(line)
            else line
            for line in lines
        )
        if adjusted != lines:
            box = replace(box, text=adjusted)
        boxes.append(box)
    scene.boxes = boxes
    # A legend swatch of a darkened kind takes the same fill, so the key still
    # matches the figure.
    if scene.legend is not None and fills:
        items = []
        for item in scene.legend.items:
            swatch = item.swatch
            key = (swatch.kind, swatch.external, swatch.fill) if swatch is not None else None
            if key in fills:
                item = replace(item, swatch=replace(swatch, fill=fills[key]))
            items.append(item)
        scene.legend = replace(scene.legend, items=tuple(items))

    frames = []
    for frame in scene.frames:
        colour = frame_label_color(frame)
        behind = frame.label_fill or (frame.fill if _valid(frame.fill) else None) or ground(
            frame.x - 1, frame.y - 1
        )
        if _valid(colour) and _valid(behind) and ratio(colour, behind) < NORMAL:
            frame = replace(frame, label_color=darkened(colour, behind, NORMAL))
        frames.append(frame)
    scene.frames = frames
    return scene


def with_presentation(scene, diagram):
    """Apply ``arrows: open`` and ``alt:`` to a finished scene."""
    if getattr(diagram, "arrows", None) == "open":
        scene.lines = [
            replace(line, arrow="open") if line.arrow == "filled" and not line.tone else line
            for line in scene.lines
        ]
        if scene.legend is not None:
            scene.legend = replace(
                scene.legend,
                items=tuple(
                    replace(item, line=replace(item.line, arrow="open"))
                    if item.line is not None and getattr(item.line, "arrow", None) == "filled"
                    and not getattr(item.line, "tone", "")
                    else item
                    for item in scene.legend.items
                ),
            )
    if getattr(diagram, "alt", None):
        scene.alt = diagram.alt
    return with_contrast(scene, diagram)
