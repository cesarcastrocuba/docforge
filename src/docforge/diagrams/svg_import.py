"""Approximate import of a box-and-arrow SVG or vector PDF (platform N R13).

Used when the image carries no source (see :mod:`docforge.diagrams.embed`).
What it reads:

- rectangles, rounded rectangles, ellipses, circles and closed paths with text
  inside become elements; an ellipse across the top of a shape makes it a
  database (a cylinder);
- a shape that holds elements and has a label of its own becomes a frame
  (a deployment node);
- lines, polylines and open paths whose two ends rest on two elements become
  relations; a text on a line, or a small labelled shape the line runs
  through (a pill), is the relation's label; an arrowhead at the start end
  turns the relation round;
- a nested icon ``<svg>`` whose title is an indexed icon gives ``icon:``.

Positions snap to ``at:`` cells and the result is ``layout: grid`` for
review. Every shape that maps to nothing is listed in an
``import_unmapped`` note. A vector PDF is turned into SVG with
``pdftocairo`` and its text read with ``pdftotext -bbox``.
"""

from __future__ import annotations

import math
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from xml.etree import ElementTree

from pydantic import ValidationError

from docforge.diagrams.importers import DiagramImportError, ImportedDiagram

SVG = "{http://www.w3.org/2000/svg}"
UNMAPPED = "import_unmapped"
_SKIPPED = {"defs", "title", "desc", "style", "metadata", "clipPath", "mask", "marker", "pattern", "linearGradient", "radialGradient", "symbol", "script"}
_NUMBER = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
Matrix = Tuple[float, float, float, float, float, float]
IDENTITY: Matrix = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


def _multiply(m: Matrix, n: Matrix) -> Matrix:
    a, b, c, d, e, f = m
    a2, b2, c2, d2, e2, f2 = n
    return (a * a2 + c * b2, b * a2 + d * b2, a * c2 + c * d2, b * c2 + d * d2, a * e2 + c * f2 + e, b * e2 + d * f2 + f)


def _transform(text: Optional[str]) -> Matrix:
    matrix = IDENTITY
    for name, args in re.findall(r"(\w+)\s*\(([^)]*)\)", text or ""):
        v = [float(x) for x in _NUMBER.findall(args)]
        if name == "translate":
            step = (1, 0, 0, 1, v[0], v[1] if len(v) > 1 else 0)
        elif name == "scale":
            step = (v[0], 0, 0, v[1] if len(v) > 1 else v[0], 0, 0)
        elif name == "matrix" and len(v) == 6:
            step = tuple(v)
        elif name == "rotate" and v:
            r = math.radians(v[0])
            step = (math.cos(r), math.sin(r), -math.sin(r), math.cos(r), 0, 0)
            if len(v) == 3:
                step = _multiply(_multiply((1, 0, 0, 1, v[1], v[2]), step), (1, 0, 0, 1, -v[1], -v[2]))
        else:
            continue
        matrix = _multiply(matrix, step)  # type: ignore[arg-type]
    return matrix


def _apply(m: Matrix, x: float, y: float) -> Tuple[float, float]:
    a, b, c, d, e, f = m
    return a * x + c * y + e, b * x + d * y + f


def _num(element: ElementTree.Element, name: str, default: float = 0.0) -> float:
    match = _NUMBER.match((element.get(name) or "").strip())
    return float(match.group(0)) if match else default


@dataclass
class Shape:
    tag: str
    x: float
    y: float
    w: float
    h: float
    texts: List["Text"] = field(default_factory=list)
    icon: Optional[str] = None
    cylinder: bool = False
    kind: Optional[str] = None  # a kind the drawing shows (a person's head)

    @property
    def area(self) -> float:
        return self.w * self.h

    def contains(self, x: float, y: float, margin: float = 0.0) -> bool:
        return self.x - margin <= x <= self.x + self.w + margin and self.y - margin <= y <= self.y + self.h + margin

    @property
    def centre(self) -> Tuple[float, float]:
        return self.x + self.w / 2, self.y + self.h / 2


@dataclass
class Text:
    x: float
    y: float
    text: str
    bold: bool = False
    size: float = 0.0
    anchor: str = "middle"
    confidence: Optional[float] = None  # 0-100, from OCR (R15)

    @property
    def span(self) -> Tuple[float, float]:
        width = len(self.text) * (self.size or 9.0) * 0.5
        if self.anchor == "start":
            return self.x, self.x + width
        if self.anchor == "end":
            return self.x - width, self.x
        return self.x - width / 2, self.x + width / 2


@dataclass
class Line:
    points: List[Tuple[float, float]]


@dataclass
class Drawing:
    shapes: List[Shape] = field(default_factory=list)
    lines: List[Line] = field(default_factory=list)
    texts: List[Text] = field(default_factory=list)
    heads: List[List[Tuple[float, float]]] = field(default_factory=list)
    icons: List[Tuple[float, float, float, float, str]] = field(default_factory=list)
    unmapped: List[str] = field(default_factory=list)
    # Tolerance and size factors: 1 for vector drawings; larger for a raster
    # image, whose edges are only as exact as its pixels (R14).
    slack: float = 1.0
    unit: float = 1.0
    raster: bool = False


def _path_points(d: str) -> Tuple[List[Tuple[float, float]], bool, bool]:
    """End points of a path's segments, whether it closes, and whether it curves."""
    tokens = re.findall(r"[MmLlHhVvCcSsQqTtAaZz]|" + _NUMBER.pattern, d or "")
    points: List[Tuple[float, float]] = []
    x = y = sx = sy = 0.0
    command = ""
    closed = curved = False
    index = 0
    arity = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7}
    while index < len(tokens):
        token = tokens[index]
        if re.fullmatch(r"[A-Za-z]", token):
            command = token
            index += 1
            if command in "Zz":
                closed = True
                x, y = sx, sy
                points.append((x, y))
            continue
        upper = command.upper()
        if upper not in arity:
            index += 1
            continue
        args = [float(t) for t in tokens[index: index + arity[upper]]]
        index += arity[upper]
        if len(args) < arity[upper]:
            break
        relative = command.islower()
        if upper == "H":
            x = x + args[0] if relative else args[0]
        elif upper == "V":
            y = y + args[0] if relative else args[0]
        else:
            nx, ny = args[-2], args[-1]
            x, y = (x + nx, y + ny) if relative else (nx, ny)
            if upper in "CSQTA":
                curved = True
        if upper == "M":
            sx, sy = x, y
            command = "l" if relative else "L"
        points.append((x, y))
    return points, closed, curved


def _bbox(points: List[Tuple[float, float]]) -> Tuple[float, float, float, float]:
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)


def _text_of(element: ElementTree.Element) -> str:
    return " ".join(" ".join(element.itertext()).split())


def _walk(element: ElementTree.Element, matrix: Matrix, drawing: Drawing, root: bool = False) -> None:
    tag = element.tag.replace(SVG, "")
    if tag in _SKIPPED:
        return
    matrix = _multiply(matrix, _transform(element.get("transform")))
    if tag == "svg" and not root:
        # A nested <svg> is an icon: keep where it is and what it is called.
        x, y = _apply(matrix, _num(element, "x"), _num(element, "y"))
        title = element.get("aria-label") or ""
        found = element.find(f"{SVG}title")
        if not title and found is not None:
            title = _text_of(found)
        drawing.icons.append((x, y, _num(element, "width", 24), _num(element, "height", 24), title))
        return
    if tag == "rect":
        x, y, w, h = _num(element, "x"), _num(element, "y"), _num(element, "width"), _num(element, "height")
        corners = [_apply(matrix, px, py) for px, py in ((x, y), (x + w, y), (x, y + h), (x + w, y + h))]
        bx, by, bw, bh = _bbox(corners)
        drawing.shapes.append(Shape("rect", bx, by, bw, bh))
    elif tag in ("ellipse", "circle"):
        cx, cy = _num(element, "cx"), _num(element, "cy")
        rx = _num(element, "rx", _num(element, "r"))
        ry = _num(element, "ry", _num(element, "r"))
        corners = [_apply(matrix, px, py) for px, py in ((cx - rx, cy - ry), (cx + rx, cy + ry))]
        bx, by, bw, bh = _bbox(corners)
        drawing.shapes.append(Shape("ellipse", bx, by, bw, bh))
    elif tag in ("line", "polyline", "polygon", "path"):
        if tag == "line":
            raw = [(_num(element, "x1"), _num(element, "y1")), (_num(element, "x2"), _num(element, "y2"))]
            closed = curved = False
        elif tag in ("polyline", "polygon"):
            values = [float(v) for v in _NUMBER.findall(element.get("points") or "")]
            raw = list(zip(values[0::2], values[1::2]))
            closed, curved = tag == "polygon", False
        else:
            raw, closed, curved = _path_points(element.get("d") or "")
        points = [_apply(matrix, px, py) for px, py in raw]
        if len(points) < 2:
            return
        if closed:
            bx, by, bw, bh = _bbox(points)
            corners = {(round(px, 1), round(py, 1)) for px, py in points}
            if bw * bh < 600 and len(corners) <= 4 and not curved:
                drawing.heads.append(points)  # an arrowhead
            elif bw < 1 or bh < 1:
                drawing.lines.append(Line(points))
            else:
                drawing.shapes.append(Shape("path", bx, by, bw, bh))
        else:
            drawing.lines.append(Line(_corners(points)))
    elif tag == "text":
        x, y = _apply(matrix, _num(element, "x"), _num(element, "y"))
        text = _text_of(element)
        if text:
            weight = (element.get("font-weight") or "") + (element.get("style") or "")
            anchor = element.get("text-anchor") or "start"
            drawing.texts.append(Text(x, y, text, bold="bold" in weight or "700" in weight, size=_num(element, "font-size"), anchor=anchor))
        return
    elif tag in ("image", "use", "foreignObject"):
        if not (tag == "use" and "glyph" in (element.get("{http://www.w3.org/1999/xlink}href") or element.get("href") or "")):
            drawing.unmapped.append(f"{UNMAPPED}: <{tag}> at ({_num(element, 'x'):.0f}, {_num(element, 'y'):.0f}) is not imported")
        return
    for child in element:
        _walk(child, matrix, drawing)


def _corners(points: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    """Drop the points a straight run passes through."""
    kept = [points[0]]
    for point in points[1:]:
        if math.dist(point, kept[-1]) < 0.5:
            continue
        if len(kept) >= 2:
            (ax, ay), (bx, by) = kept[-2], kept[-1]
            if abs((bx - ax) * (point[1] - ay) - (by - ay) * (point[0] - ax)) < 0.5:
                kept[-1] = point
                continue
        kept.append(point)
    return kept


def _chain(lines: List[Line], on_shape, slack: float = 1.0) -> List[Line]:
    """Join segments drawn separately where one ends where the next starts."""
    lines = [line for line in lines if len(line.points) >= 2]
    joined = True
    while joined:
        joined = False
        for i, first in enumerate(lines):
            for j, second in enumerate(lines):
                if i == j:
                    continue
                end, start = first.points[-1], second.points[0]
                if math.dist(end, start) < 0.75 * slack and not on_shape(end):
                    lines[i] = Line(_corners(first.points + second.points[1:]))
                    del lines[j]
                    joined = True
                    break
                if math.dist(first.points[-1], second.points[-1]) < 0.75 * slack and not on_shape(end):
                    lines[i] = Line(_corners(first.points + list(reversed(second.points))[1:]))
                    del lines[j]
                    joined = True
                    break
            if joined:
                break
    return lines


def distance_to_line(point: Tuple[float, float], line: Line) -> float:
    best = math.inf
    px, py = point
    for (ax, ay), (bx, by) in zip(line.points, line.points[1:]):
        dx, dy = bx - ax, by - ay
        length = dx * dx + dy * dy
        t = 0.0 if length == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length))
        best = min(best, math.dist(point, (ax + t * dx, ay + t * dy)))
    return best


def _icon_for_title(title: str) -> Optional[str]:
    from docforge.diagrams.icons.catalog import normalise, available_packs, load_index

    wanted = normalise(title)
    if not wanted:
        return None
    found = []
    for pack in available_packs():
        try:
            entries = load_index(pack)
        except ValueError:
            continue
        found.extend(entry.id for entry in entries if normalise(entry.title) == wanted)
    return found[0] if len(found) == 1 else None


def _centre_x(text: "Text") -> float:
    left, right = text.span
    return (left + right) / 2


def _slug(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40].strip("-") or "element"
    return slug if slug[0].isalpha() else f"e-{slug}"


def drawing_from_svg(svg: str) -> Drawing:
    try:
        root = ElementTree.fromstring(svg)
    except ElementTree.ParseError as error:
        raise DiagramImportError(f"not an SVG file: {error}") from error
    drawing = Drawing()
    _walk(root, IDENTITY, drawing, root=True)
    return drawing


def diagram_from_drawing(drawing: Drawing, diagram_type: Optional[str] = None) -> ImportedDiagram:
    from docforge.diagrams.deployment import DeploymentDiagram
    from docforge.diagrams.drawio_import import snap
    from docforge.diagrams.model import Diagram

    notes = list(drawing.unmapped)
    slack, unit = drawing.slack, drawing.unit
    # The same outline drawn twice (a fill and a stroke) is one shape.
    shapes: List[Shape] = []
    for shape in sorted(drawing.shapes, key=lambda s: -s.area):
        if any(abs(s.x - shape.x) < 1.5 * slack and abs(s.y - shape.y) < 1.5 * slack and abs(s.w - shape.w) < 1.5 * slack and abs(s.h - shape.h) < 1.5 * slack for s in shapes):
            continue
        shapes.append(shape)

    # An ellipse across the top of a shape is the lid of a cylinder.
    for ellipse in [s for s in shapes if s.tag == "ellipse"]:
        for shape in shapes:
            if shape is ellipse or shape.tag == "ellipse" or shape.h <= ellipse.h:
                continue
            if abs(shape.w - ellipse.w) < max(2.0, shape.w * 0.08) and abs(ellipse.x - shape.x) < 2.5 and shape.y - 2 <= ellipse.y + ellipse.h / 2 <= shape.y + shape.h * 0.25:
                shape.cylinder = True
                ellipse.tag = "lid"
    shapes = [s for s in shapes if s.tag != "lid"]

    def innermost(x: float, y: float, candidates: List[Shape]) -> Optional[Shape]:
        inside = [s for s in candidates if s.contains(x, y)]
        return min(inside, key=lambda s: s.area) if inside else None

    # Stacked lines of text form blocks. A block with no shape fitting
    # around it (an icon-style element, or a PDF where the box is not drawn)
    # makes an element of its own.
    blocks: List[List[Text]] = []
    for text in sorted(drawing.texts, key=lambda t: (t.y, t.x)):
        size = text.size or 9.0
        for block in blocks:
            last = block[-1]
            if abs(_centre_x(last) - _centre_x(text)) < size * 3 and 0 < text.y - last.y < size * 1.8:
                block.append(text)
                break
        else:
            blocks.append([text])
    free: List[Text] = []
    for block in blocks:
        size = max(t.size or 9.0 for t in block)
        half = max(len(t.text) for t in block) * size * 0.28
        cx = _centre_x(block[0])
        top, bottom = block[0].y - size, block[-1].y + size * 0.3
        owner = innermost(cx, block[0].y - size * 0.3, shapes)
        holder = owner is not None and (
            sum(1 for o in shapes if o is not owner and o.area < owner.area and owner.contains(*o.centre)) >= 2
            or any(o is not owner and owner.area * 0.15 < o.area < owner.area and owner.contains(*o.centre) for o in shapes)
        )
        keeps = owner is not None and not holder and (drawing.raster or owner.area <= 6 * (half * 2) * (bottom - top))
        if len(block) < 2 or keeps or drawing.raster:
            free.extend(block)  # in a picture every element has a visible box
            continue
        shape = Shape("text", cx - half, top, half * 2, bottom - top, texts=list(block))
        # An unlabelled shape just above, about as wide as the block, is its icon.
        for other in [o for o in shapes if o.tag != "text" and o.area < (size * 6) ** 2]:
            ox, _ = other.centre
            if abs(ox - cx) < size * 2 and 0 <= top - (other.y + other.h) < size * 2.5:
                shape.y, shape.h = other.y, shape.y + shape.h - other.y
                other.tag = "icon-part"
                if drawing.raster:
                    shape.icon = "none"  # icons are not identified in a picture
        shapes.append(shape)
    shapes = [s for s in shapes if s.tag != "icon-part"]

    loose: List[Text] = []
    for text in free:
        owner = innermost(text.x, text.y - text.size * 0.3, [s for s in shapes if s.tag != "text"])
        (owner.texts if owner is not None else loose).append(text)
    for x, y, w, h, title in drawing.icons:
        owner = innermost(x + w / 2, y + h / 2, [s for s in shapes if s.area > w * h * 1.5])
        if owner is not None and title and owner.icon is None:
            owner.icon = _icon_for_title(title)

    def holds(outer: Shape, inner: Shape) -> bool:
        cx, cy = inner.centre
        return inner is not outer and inner.area < outer.area and outer.contains(cx, cy)

    # A one-line band across the top of a larger shape is that shape's title.
    for band in [s for s in shapes if len(s.texts) == 1]:
        size = band.texts[0].size or 9.0
        if band.h > size * 2.4:
            continue
        around = [
            s for s in shapes
            if s is not band and s.area > band.area * 2
            and s.contains(band.x, band.y, 0.5) and s.contains(band.x + band.w, band.y + band.h, 0.5)
            and band.y - s.y < 20 * unit
        ]
        if around:
            owner = min(around, key=lambda s: s.area)
            owner.texts.extend(band.texts)
            band.texts = []
            band.tag = "band"
    shapes = [s for s in shapes if s.tag != "band"]

    labelled = [s for s in shapes if s.texts]
    frames = [s for s in labelled if any(holds(s, other) for other in labelled)]
    # A labelled shape a line runs through, with no line ending on it, is a pill.
    candidates = [s for s in labelled if s not in frames]
    raw_lines = drawing.lines

    def on_element(point):
        return any(s.contains(*point, margin=1.0 * slack) for s in candidates)

    lines = _chain(raw_lines, on_element, slack)
    pills: Dict[int, List[Shape]] = {}
    elements: List[Shape] = []
    for shape in candidates:
        through = [
            i for i, line in enumerate(lines)
            if distance_to_line(shape.centre, line) < min(shape.h, shape.w) / 2
            and not any(shape.contains(*end, margin=(1.0 if drawing.raster else 3.0) * slack) for end in (line.points[0], line.points[-1]))
        ]
        if through and shape.area < 4000 * unit * unit:
            pills.setdefault(through[0], []).append(shape)
        else:
            elements.append(shape)
    if not elements:
        raise DiagramImportError("no labelled shapes found to import as elements")
    for shape in shapes:
        if shape in labelled or any(shape in group for group in pills.values()):
            continue
        if any(holds(element, shape) for element in elements) or shape.area < 60 * unit * unit:
            continue  # decoration inside a box, or a dot
        if shape.icon:
            continue
        notes.append(f"{UNMAPPED}: an unlabelled {shape.tag} at ({shape.x:.0f}, {shape.y:.0f}) is not imported")

    ids: Dict[int, str] = {}
    taken = set()

    def new_id(label: str) -> str:
        base = _slug(label)
        candidate, number = base, 2
        while candidate in taken:
            candidate = f"{base}-{number}"
            number += 1
        taken.add(candidate)
        return candidate

    def ordered(texts: List[Text]) -> List[Text]:
        return sorted(texts, key=lambda t: (round(t.y, 1), t.x))

    entries = []
    c4_marked = False  # a "[Container: ...]" line: C4, whatever frames there are
    confidence: Dict[str, Optional[float]] = {}
    for shape in elements:
        texts = ordered(shape.texts)
        bold = [t for t in texts if t.bold]
        # The label is the bold lines, or every line before a [Kind: tech] line.
        bracket = next((i for i, t in enumerate(texts) if t.text.startswith("[") or (drawing.raster and ("[" in t.text or "]" in t.text))), None)
        if bold:
            label_lines = [t for t in texts if t.bold]
        elif bracket:
            label_lines = texts[:bracket]
        else:
            label_lines = texts[:1]
        head = label_lines[0]
        rest = [t.text for t in texts if t not in label_lines]
        label = " ".join(t.text for t in label_lines)
        entry: Dict[str, object] = {"label": label, "kind": "database" if shape.cylinder else shape.kind or "container"}
        if rest and drawing.raster and ("[" in rest[0] or "]" in rest[0]):
            rest[0] = "[" + rest[0].strip("[](){}|' ") + "]"  # OCR misreads brackets
        if rest and rest[0].startswith("[") and rest[0].endswith("]"):
            from docforge.diagrams.drawio_import import C4_KINDS

            name, _, tech = rest[0][1:-1].partition(":")
            if name.strip().lower() in C4_KINDS:
                c4_marked = True
            entry["kind"] = C4_KINDS.get(name.strip().lower(), entry["kind"])
            if tech.strip():
                entry["technology"] = tech.strip()
            rest = rest[1:]
        if rest:
            entry["description"] = " ".join(rest)
        if shape.icon:
            entry["icon"] = shape.icon
        ids[id(shape)] = new_id(label)
        entries.append({"id": ids[id(shape)], **entry})
        if drawing.raster:
            known = [t.confidence for t in texts if t.confidence is not None]
            level = min(known) if known else None
            confidence[f"element:{ids[id(shape)]}"] = level
            if level is not None and level < 80:
                notes.append(f"import_low_confidence: '{label}' ({ids[id(shape)]}) was read at {level:.0f}% confidence")
            if shape.icon == "none":
                notes.append(f"import_icon_unknown: '{label}' ({ids[id(shape)]}) has an icon; name it in icon:")

    # at cells from the centres.
    widths = sorted(s.w for s in elements)
    heights = sorted(s.h for s in elements)
    columns = snap([s.centre[0] for s in elements], widths[len(widths) // 2] / 2)
    rows = snap([s.centre[1] for s in elements], heights[len(heights) // 2] / 2)
    for shape, entry in zip(elements, entries):
        entry["at"] = [rows[shape.centre[1]], columns[shape.centre[0]]]

    reach = max(10.0, heights[len(heights) // 2] * 0.5)

    def gap(shape: Shape, point) -> float:
        px, py = point
        dx = max(shape.x - px, 0.0, px - shape.x - shape.w)
        dy = max(shape.y - py, 0.0, py - shape.y - shape.h)
        return math.hypot(dx, dy)

    def element_at(point) -> Optional[Shape]:
        inside = [s for s in elements if s.contains(*point, margin=8.0 * unit)]
        if inside:
            return min(inside, key=lambda s: s.area)
        # A box drawn tighter than the element (text only, an icon above it).
        near = [s for s in elements if gap(s, point) < reach]
        return min(near, key=lambda s: gap(s, point)) if near else None

    relations = []
    used_texts = set()
    for index, line in enumerate(lines):
        start, end = element_at(line.points[0]), element_at(line.points[-1])
        if start is not None and start is end:
            continue  # part of the shape's own outline
        if start is None or end is None:
            if len(line.points) >= 2 and math.dist(line.points[0], line.points[-1]) > 20:
                notes.append(
                    f"{UNMAPPED}: a line from ({line.points[0][0]:.0f}, {line.points[0][1]:.0f}) "
                    "does not join two elements"
                )
            continue
        head_at_start = any(min(math.dist(p, line.points[0]) for p in head) < 1.5 * slack for head in drawing.heads)
        head_at_end = any(min(math.dist(p, line.points[-1]) for p in head) < 1.5 * slack for head in drawing.heads)
        if head_at_start and not head_at_end:
            start, end = end, start
        words = [t.text for pill in pills.get(index, []) for t in ordered(pill.texts)]
        for k, text in enumerate(loose):
            left, right = text.span
            middle = text.y - (text.size or 9.0) * 0.3
            near = min(distance_to_line((x, middle), line) for x in (left, (left + right) / 2, right))
            if k not in used_texts and near < 12 * unit:
                words.append(text.text)
                used_texts.add(k)
        label = " ".join(words)
        technology = None
        match = re.fullmatch(r"(.*?)\s*\[([^\]]+)\]\s*", label)
        if match:
            label, technology = match.group(1), match.group(2)
        relation: Dict[str, object] = {"from": ids[id(start)], "to": ids[id(end)], "label": label or "uses"}
        if technology:
            relation["technology"] = technology
        if head_at_start and head_at_end:
            relation["bidirectional"] = True
        if drawing.raster:
            read = [t.confidence for pill in pills.get(index, []) for t in pill.texts if t.confidence is not None]
            confidence[f"relation:{len(relations)}"] = min(read) if read else None
            if not (head_at_start or head_at_end):
                notes.append(f"import_no_arrowhead: the line from {relation['from']} to {relation['to']} has no clear arrowhead; check its direction")
        relations.append(relation)

    frame_entries = []
    for frame in sorted(frames, key=lambda s: s.area):
        own = ordered(frame.texts)
        if drawing.raster and own:
            # the title sits against a corner: nearest the left side, top or bottom
            def corner_distance(t):
                left = t.x - len(t.text) * t.size * 0.25
                kind_line = 1e6 if t.text.startswith("[") else 0.0  # "[Software System]" is not the title
                return kind_line + abs(left - frame.x) + min(abs(t.y - frame.y), abs(frame.y + frame.h - t.y))

            own = sorted(own, key=corner_distance)
        label = own[0].text if own else "Frame"
        if " · " in label:
            label, _, technology = label.partition(" · ")
        else:
            technology = None
        held = [s for s in elements if holds(frame, s) and not any(holds(inner, s) for inner in frames if holds(frame, inner))]
        held_frames = [f for f in frames if holds(frame, f) and not any(holds(mid, f) for mid in frames if holds(frame, mid))]
        ids[id(frame)] = new_id(label)
        entry = {"id": ids[id(frame)], "label": label, "contains": [ids[id(s)] for s in held]}
        if technology:
            entry["technology"] = technology
        entry["_frames"] = held_frames
        frame_entries.append(entry)
    for entry in frame_entries:
        entry["contains"] += [ids[id(f)] for f in entry.pop("_frames")]

    chosen = diagram_type or ("deployment" if frame_entries and not c4_marked else "c4-container")
    payload: Dict[str, object] = {"type": chosen, "layout": "grid", "elements": entries, "relations": relations}
    try:
        if chosen == "deployment":
            payload["nodes"] = [e for e in frame_entries if e["contains"]]
            diagram = DeploymentDiagram.model_validate(payload)
        else:
            boundaries = [{k: v for k, v in e.items() if k != "technology"} for e in frame_entries if e["contains"]]
            if boundaries:
                payload["boundaries"] = boundaries
            diagram = Diagram.model_validate(payload)
    except ValidationError as error:
        raise DiagramImportError(f"the imported diagram is not valid: {error}") from error
    notes.insert(0, "approximate import: shapes and lines were read from the drawing; review the result")
    return ImportedDiagram(diagram, tuple(notes), confidence=confidence if drawing.raster else None)


def import_svg(svg: str, diagram_type: Optional[str] = None) -> ImportedDiagram:
    return diagram_from_drawing(drawing_from_svg(svg), diagram_type)


def _pdf_texts(pdf: Path) -> List[Text]:
    """Lines of words with their position, from ``pdftotext -bbox``."""
    run = subprocess.run(
        ["pdftotext", "-bbox", "-f", "1", "-l", "1", str(pdf), "-"],
        capture_output=True, text=True, check=False, timeout=60,
    )
    words = []
    for match in re.finditer(
        r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>', run.stdout
    ):
        x0, y0, x1, y1 = (float(match.group(i)) for i in range(1, 5))
        from html import unescape

        words.append((x0, y0, x1, y1, unescape(match.group(5))))
    words.sort(key=lambda w: (round(w[1]), w[0]))
    lines: List[List[tuple]] = []
    for word in words:
        last = lines[-1][-1] if lines else None
        height = word[3] - word[1]
        if last is not None and abs(last[1] - word[1]) < height * 0.3 and 0 <= word[0] - last[2] < height * 0.8:
            lines[-1].append(word)
        else:
            lines.append([word])
    texts = []
    for line in lines:
        x0, x1 = line[0][0], line[-1][2]
        y1 = max(w[3] for w in line)
        size = max(w[3] - w[1] for w in line)
        texts.append(Text((x0 + x1) / 2, y1 - size * 0.2, " ".join(w[4] for w in line), size=size))
    return texts


def import_pdf(path: Path, diagram_type: Optional[str] = None) -> ImportedDiagram:
    if not (shutil.which("pdftocairo") and shutil.which("pdftotext")):
        raise DiagramImportError("a PDF import needs pdftocairo and pdftotext (poppler-utils)")
    with tempfile.TemporaryDirectory() as folder:
        svg = Path(folder) / "page.svg"
        run = subprocess.run(
            ["pdftocairo", "-svg", "-f", "1", "-l", "1", str(path), str(svg)],
            capture_output=True, text=True, check=False, timeout=120,
        )
        if run.returncode != 0 or not svg.is_file():
            raise DiagramImportError(f"cannot read the PDF: {run.stderr.strip()}")
        drawing = drawing_from_svg(svg.read_text(encoding="utf-8"))
    drawing.texts = _pdf_texts(path)
    # Glyphs and embedded pictures are <use> references in pdftocairo's SVG.
    drawing.unmapped = [note for note in drawing.unmapped if "<use>" not in note]
    # pdftocairo draws text as glyph outlines; they are not shapes.
    drawing.shapes = [s for s in drawing.shapes if s.area >= 60]
    return diagram_from_drawing(drawing, diagram_type)
