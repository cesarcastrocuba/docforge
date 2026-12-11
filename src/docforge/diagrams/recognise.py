"""Draft diagram YAML from a raster image (platform N 20c, R14-R16).

``docforge diagram import image.png --recognise`` reads a picture with no
embedded source and gives a **draft for review**:

- text: the Tesseract binary, with a fixed language, engine and page
  segmentation mode, one thread; each line keeps its box and confidence;
- boxes: the holes of the ink contours, so a line touching a box does not
  change its outline; a fill ratio tells rectangles from ellipses, and an
  ellipse on top of a box of the same width makes a cylinder;
- arrowheads: the blobs that survive an opening that erases thin strokes;
- lines: horizontal and vertical runs, joined at their corners and through the
  pills that interrupt them, each end extended to the tip of its arrowhead.

The result goes through the same reading as an approximate SVG import
(:func:`docforge.diagrams.svg_import.diagram_from_drawing`): texts to their
shapes, frames, relations, ``at`` cells and ``layout: grid``. Icons are not
identified: an icon becomes ``icon: none`` with an ``import_icon_unknown``
info. Same image and same tool versions give the same YAML.
"""

from __future__ import annotations

import csv
import io
import math
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from statistics import median
from typing import Dict, List, Optional, Tuple

from docforge.diagrams.importers import DiagramImportError, ImportedDiagram

INK = 210  # grey levels darker than this are drawing, lighter are paper
MIN_WIDTH = 1400
OCR_SCALE = 2
SMALL_TEXT = 24  # px: a line of text shorter than this is read again, enlarged  # smaller images are enlarged first, for the OCR
LANGUAGE = "eng"
EXTRA = "vision"


def tools() -> Tuple[str, str]:
    """The Tesseract and OpenCV versions, or an error naming what is missing."""
    try:
        import cv2
    except ImportError as error:
        raise DiagramImportError(
            f"--recognise needs OpenCV: install DocForge with the '{EXTRA}' extra "
            f"(uv sync --extra {EXTRA})"
        ) from error
    binary = shutil.which("tesseract")
    if binary is None:
        raise DiagramImportError("--recognise needs the tesseract binary (apt install tesseract-ocr)")
    run = subprocess.run([binary, "--version"], capture_output=True, text=True, check=False)
    first = (run.stdout or run.stderr).splitlines()[0] if (run.stdout or run.stderr) else "tesseract"
    return first.replace("tesseract ", "").strip(), cv2.__version__


def _ocr(image_path: Path) -> List[Tuple[float, float, float, float, str, float]]:
    """Text lines as ``(x0, y0, x1, y1, text, confidence)``."""
    environment = dict(os.environ, OMP_THREAD_LIMIT="1")
    run = subprocess.run(
        ["tesseract", str(image_path), "stdout", "-l", LANGUAGE, "--oem", "1", "--psm", "11", "tsv"],
        capture_output=True, text=True, check=False, env=environment, timeout=300,
    )
    if run.returncode != 0:
        raise DiagramImportError(f"tesseract failed: {run.stderr.strip()}")
    lines: Dict[Tuple[int, int, int], List[Tuple[int, int, int, int, str, float]]] = {}
    for row in csv.DictReader(io.StringIO(run.stdout), delimiter="\t", quoting=csv.QUOTE_NONE):
        text = (row.get("text") or "").strip().strip("‘’“”'\"|`")
        try:
            confidence = float(row.get("conf") or -1)
        except ValueError:
            continue
        if not text or confidence < 0:
            continue
        if not re.search(r"[A-Za-z0-9]", text) or (confidence < 40 and not re.search(r"[A-Za-z0-9]{2}", text)):
            continue  # a stroke or an icon read as a character
        key = (int(row["block_num"]), int(row["par_num"]), int(row["line_num"]))
        left, top = int(row["left"]), int(row["top"])
        lines.setdefault(key, []).append((left, top, left + int(row["width"]), top + int(row["height"]), text, confidence))
    every = [w for words in lines.values() for w in words]
    credible = [w for w in every if w[5] >= 60 and re.search(r"[A-Za-z0-9]{2}", w[4])] or every
    typical = median([w[3] - w[1] for w in credible]) if credible else 0
    runs: List[List[Tuple[int, int, int, int, str, float]]] = []
    for words in lines.values():
        words = sorted(w for w in words if w[3] - w[1] <= 2.5 * typical)
        for word in words:
            last = runs[-1][-1] if runs and runs[-1] and runs[-1][-1] in words else None
            if last is not None and word[0] - last[2] <= 1.5 * typical and abs(word[1] - last[1]) <= typical:
                runs[-1].append(word)
            else:
                runs.append([word])
    found = []
    for words in runs:
        found.append((
            min(w[0] for w in words), min(w[1] for w in words), max(w[2] for w in words),
            max(w[3] for w in words), " ".join(w[4] for w in words), sum(w[5] for w in words) / len(words),
        ))
    # Arrowheads and icon strokes read as one or two letters, with doubt.
    def plausible(line) -> bool:
        letters = len(re.findall(r"[A-Za-z0-9]", line[4]))
        words = line[4].lower().split()
        if len(words) >= 3 and max(words.count(w) for w in words) >= 0.6 * len(words):
            return False  # a dashed line read as "ee ee ee"
        return line[5] >= 30 and letters > 1 and (letters > 3 or line[5] >= 75)

    found = [f for f in found if plausible(f)]
    return sorted(found, key=lambda item: (item[1], item[0]))


LEGEND_WORDS = {
    "person", "container", "component", "database", "queue", "software system", "system",
    "external system", "external person", "external container", "relationship", "boundary",
    "external software system", "external", "node", "deployment node", "zone", "network",
}


def _without_legend(lines, boxes=()):
    """The text lines without the key DocForge draws under a C4 diagram, and its box.

    The key is one row of kind names ("Person", "Container", "Relationship")
    beside their swatches; read as a drawing it would invent elements.
    """
    def boxed(line) -> bool:
        x, y = (line[0] + line[2]) / 2, (line[1] + line[3]) / 2
        return any(bx <= x <= bx + bw and by <= y <= by + bh for bx, by, bw, bh in boxes)

    words = [line for line in lines if line[4].lower().strip(" .:") in LEGEND_WORDS and not boxed(line)]
    best: list = []
    for line in words:
        middle = (line[1] + line[3]) / 2
        row = [w for w in words if abs((w[1] + w[3]) / 2 - middle) <= (line[3] - line[1])]
        if len(row) > len(best):
            best = row
    if len(best) < 2 and not (best and len(best[0][4]) > 8):
        return lines, None  # one short word is not a key; "External Software System" alone is
    height = max(l[3] - l[1] for l in best)  # noqa: E741
    top = int(min(l[1] for l in best) - 1.5 * height)  # noqa: E741
    bottom = int(max(l[3] for l in best) + 1.5 * height)  # noqa: E741
    # The key runs across the figure, under everything but the caption.
    kept = [l for l in lines if boxed(l) or not (top <= (l[1] + l[3]) / 2 <= bottom)]  # noqa: E741
    return kept, (0, max(0, top), 100000, bottom)


def _segments(mask, axis: str, length: int):
    import cv2

    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (length, 1) if axis == "h" else (1, length))
    runs = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    count, _, stats, _ = cv2.connectedComponentsWithStats(runs, connectivity=8)
    segments = []
    for index in range(1, count):
        x, y, w, h, _ = (int(v) for v in stats[index])
        if axis == "h":
            segments.append([(float(x), y + h / 2.0), (float(x + w - 1), y + h / 2.0)])
        else:
            segments.append([(x + w / 2.0, float(y)), (x + w / 2.0, float(y + h - 1))])
    return segments


def recognise(path: Path, diagram_type: Optional[str] = None) -> ImportedDiagram:
    """A draft diagram read from a raster image; see the module docstring."""
    tesseract_version, opencv_version = tools()
    import cv2
    import numpy as np

    from docforge.diagrams.svg_import import Drawing, Line, Shape, Text, diagram_from_drawing

    cv2.setNumThreads(1)
    image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if image is None:
        raise DiagramImportError(f"cannot read '{path.name}' as an image")
    if image.shape[1] < MIN_WIDTH:
        factor = math.ceil(MIN_WIDTH / image.shape[1])
        image = cv2.resize(image, None, fx=factor, fy=factor, interpolation=cv2.INTER_CUBIC)

    _, ink = cv2.threshold(image, INK, 255, cv2.THRESH_BINARY_INV)

    def opened(size: int):
        size = max(3, int(size)) | 1
        return cv2.morphologyEx(ink, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (size, size)))

    # A first guess of the scale from the stroke-free ink, refined by the text.
    width = image.shape[1]
    unit = max(1.0, width / 900.0)

    # Filled boxes: what an opening wider than lines and arrowheads leaves,
    # once the small holes (light letters on a box) are filled.
    closed = ink.copy()
    contours, hierarchy = cv2.findContours(ink, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    for index, contour in enumerate(contours):
        if hierarchy is not None and hierarchy[0][index][3] != -1:
            _, _, w, h = cv2.boundingRect(contour)
            if h < 20 * unit:
                cv2.drawContours(closed, contours, index, 255, thickness=-1)
    filled: List[Tuple[int, int, int, int]] = []
    size = max(3, int(16 * unit)) | 1
    solid = cv2.morphologyEx(closed, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (size, size)))
    contours, _ = cv2.findContours(solid, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    people: List[Tuple[int, int, int, int]] = []
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        if w < 20 * unit or h < 16 * unit:
            continue
        # Rows as wide as the box: a person's head on top is not part of it.
        shape_mask = np.zeros((h, w), np.uint8)
        cv2.drawContours(shape_mask, [contour], -1, 255, thickness=-1, offset=(-x, -y))
        widths = (shape_mask > 0).sum(axis=1)
        rows = np.nonzero(widths >= 0.6 * widths.max())[0]
        top, bottom = int(rows[0]), int(rows[-1]) + 1
        body = shape_mask[top:bottom]
        if body.size == 0 or (body > 0).mean() <= 0.8 or bottom - top < 16 * unit:
            continue
        filled.append((x, y + top, w, bottom - top))
        if top > 8 * unit:
            people.append((x, y + top, w, bottom - top))
            ink[y:y + top, x:x + w] = 0  # the head is not a line

    # OCR on a page where light text on a filled box reads dark on light.
    page_image = image.copy()
    for x, y, w, h in filled:
        region = image[y:y + h, x:x + w]
        inside = solid[y:y + h, x:x + w] > 0
        background = float(np.median(region[inside]))
        if background < INK:
            light = (region > background + 40).astype(np.uint8)
            # light parts touching the edge are the paper round the corners
            count, parts = cv2.connectedComponents(light, connectivity=8)
            edge = set(np.unique(np.concatenate([parts[0], parts[-1], parts[:, 0], parts[:, -1]]))) - {0}
            paper = np.isin(parts, list(edge))
            text = (light > 0) & ~paper
            page_image[y:y + h, x:x + w] = np.where(paper, region, np.where(text, 0, 255)).astype(np.uint8)
    # Tesseract skips text held in an outline (a pill): erase long straight
    # strokes, longer than any letter, before reading.
    longest = max(60, image.shape[1] // 20)
    dark = (page_image < INK).astype(np.uint8) * 255
    straight = cv2.bitwise_or(
        cv2.morphologyEx(dark, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (longest, 1))),
        cv2.morphologyEx(dark, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, longest))),
    )
    page_image[cv2.dilate(straight, np.ones((3, 3), np.uint8)) > 0] = 255
    # ...and the rounded ends of outlined boxes, which read as brackets.
    outlines, hierarchy = cv2.findContours(dark, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    for index, contour in enumerate(outlines):
        if hierarchy is None or hierarchy[0][index][3] == -1:
            continue
        x, y, w, h = cv2.boundingRect(contour)
        if w >= 60 and h >= 30 and not any(
            fx <= x and fy <= y and x + w <= fx + fw and y + h <= fy + fh for fx, fy, fw, fh in filled
        ):
            cv2.drawContours(page_image, outlines, hierarchy[0][index][3], 255, thickness=6)
            cv2.drawContours(page_image, outlines, index, 255, thickness=6)
    with tempfile.TemporaryDirectory() as folder:
        page = Path(folder) / "page.png"
        cv2.imwrite(str(page), page_image)
        lines = _ocr(page)
        # Tesseract reads small letters badly: read small text again at twice the size.
        if lines and median([y1 - y0 for _, y0, _, y1, _, _ in lines]) < SMALL_TEXT:
            cv2.imwrite(str(page), cv2.resize(page_image, None, fx=OCR_SCALE, fy=OCR_SCALE, interpolation=cv2.INTER_CUBIC))
            lines = [
                (x0 / OCR_SCALE, y0 / OCR_SCALE, x1 / OCR_SCALE, y1 / OCR_SCALE, text, confidence)
                for x0, y0, x1, y1, text, confidence in _ocr(page)
            ]
    while True:
        lines, legend = _without_legend(lines, filled)
        if legend is None:
            break
        lx0, ly0, lx1, ly1 = legend
        cv2.rectangle(ink, (lx0, ly0), (lx1, ly1), 0, thickness=-1)
    heights = [y1 - y0 for _, y0, _, y1, _, _ in lines] or [9.0 * unit]
    unit = max(1.0, median(heights) / 9.0)  # text is about 9 pt in a DocForge figure
    slack = max(3.0, 2.0 * unit)
    drawing = Drawing(slack=slack, unit=unit, raster=True)
    for x0, y0, x1, y1, text, confidence in lines:
        drawing.texts.append(Text((x0 + x1) / 2.0, float(y1), text, size=float(y1 - y0), anchor="middle", confidence=confidence))

    shapes: List[Shape] = [
        Shape("rect", float(x), float(y), float(w), float(h), kind="person" if (x, y, w, h) in people else None)
        for x, y, w, h in filled
    ]

    def inside_filled(x, y, w, h) -> bool:
        return any(fx - 2 <= x and fy - 2 <= y and x + w <= fx + fw + 2 and y + h <= fy + fh + 2 for fx, fy, fw, fh in filled)

    def cuts_filled(x, y, w, h) -> bool:
        """A hole that only partly covers a filled box is the gap between lines
        and boxes, not an outlined box: one holds whole boxes or none."""
        grow = 2 * unit
        for fx, fy, fw, fh in filled:
            if x - grow > fx + fw or fx > x + w + grow or y - grow > fy + fh or fy > y + h + grow:
                continue
            holds = x - grow <= fx and y - grow <= fy and fx + fw <= x + w + grow and fy + fh <= y + h + grow
            if not holds:
                return True
        return False

    # Outlined boxes: the holes inside the ink (lines touching them do not
    # change the hole), except the gaps between letters on a filled box.
    contours, hierarchy = cv2.findContours(ink, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    stroke = max(1.0, unit)
    for index, contour in enumerate(contours):
        if hierarchy is None or hierarchy[0][index][3] == -1:
            continue
        x, y, w, h = cv2.boundingRect(contour)
        if w < 10 * unit or h < 7 * unit or inside_filled(x, y, w, h):
            continue
        fill = cv2.contourArea(contour) / float(w * h)
        tag = "rect" if fill > 0.88 else "ellipse" if fill > 0.68 else None
        if tag is None or cuts_filled(x, y, w, h):
            continue
        if not any(x <= (x0 + x1) / 2 <= x + w and y <= (y0 + y1) / 2 <= y + h for x0, y0, x1, y1, _, _ in lines):
            continue  # an outlined box always has text; this is the gap lines enclose
        shapes.append(Shape(tag, x - stroke, y - stroke, w + 2 * stroke, h + 2 * stroke))
    # An ellipse resting on a box of the same width is the lid of a cylinder.
    for lid in [s for s in shapes if s.tag == "ellipse"]:
        for body in shapes:
            if body is lid or body.tag != "rect":
                continue
            if abs(body.w - lid.w) < slack * 2 and abs(body.x - lid.x) < slack * 2 and 0 <= body.y - (lid.y + lid.h / 2) < lid.h:
                body.h, body.y = body.y + body.h - lid.y, lid.y
                body.cylinder = True
                lid.tag = "lid"
    drawing.shapes = [s for s in shapes if s.tag != "lid"]

    # Frames: dashed outlines. The dashes are short thin runs; closed along
    # their direction they make a box outline, and the gap inside it is a
    # frame when it holds text.
    thin = cv2.bitwise_and(ink, cv2.bitwise_not(cv2.dilate(solid, np.ones((3, 3), np.uint8))))
    for x0, y0, x1, y1, _, _ in lines:
        cv2.rectangle(thin, (int(x0) - 1, int(y0) - 1), (int(x1) + 1, int(y1) + 1), 0, thickness=-1)
    count, labels_map, stats, _ = cv2.connectedComponentsWithStats(thin, connectivity=8)
    dashes = np.zeros_like(thin)
    dash_most = max(12.0, 10 * unit)
    for index in range(1, count):
        x, y, w, h, _ = (int(v) for v in stats[index])
        if max(w, h) <= dash_most and min(w, h) <= 2 * stroke + 1 and max(w, h) >= 2:
            dashes[labels_map == index] = 255
    gap = int(math.ceil(8 * unit)) | 1
    outline = cv2.bitwise_or(
        cv2.morphologyEx(dashes, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (gap, 1))),
        cv2.morphologyEx(dashes, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (1, gap))),
    )
    long_run = int(40 * unit)
    outline = cv2.bitwise_or(
        cv2.morphologyEx(outline, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (long_run, 1))),
        cv2.morphologyEx(outline, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, long_run))),
    )
    # The dashes need not reach the corners, and a line crossing the outline
    # breaks it: a frame is a group of dashed sides covering most of the
    # border of the rectangle round them.
    grow = gap | 1
    joined = cv2.dilate(outline, np.ones((grow, grow), np.uint8))
    count, _, stats, _ = cv2.connectedComponentsWithStats(joined, connectivity=8)
    band = grow // 2 + 1
    for index in range(1, count):
        x, y, w, h, _ = (int(v) for v in stats[index])
        if w < 40 * unit or h < 30 * unit:
            continue
        x0, y0, x1, y1 = x + band, y + band, x + w - band, y + h - band
        sides = np.concatenate([
            outline[max(0, y0 - band):y0 + band, x0:x1].any(axis=0),
            outline[max(0, y1 - band):y1 + band, x0:x1].any(axis=0),
            outline[y0:y1, max(0, x0 - band):x0 + band].any(axis=1),
            outline[y0:y1, max(0, x1 - band):x1 + band].any(axis=1),
        ])
        if sides.size and sides.mean() >= 0.75 and any(
            x0 <= (a + c) / 2 <= x1 and y0 <= (b + d) / 2 <= y1 for a, b, c, d, _, _ in lines
        ):
            drawing.shapes.append(Shape("rect", float(x0), float(y0), float(x1 - x0), float(y1 - y0)))
    ink = cv2.bitwise_and(ink, cv2.bitwise_not(cv2.dilate(dashes, np.ones((3, 3), np.uint8))))

    # Icons: a compact drawing with a label right under it is an element drawn
    # without a box (a deployment node, a person). The icon is not named.
    loose_text = [
        line for line in lines
        if not any(fx <= (line[0] + line[2]) / 2 <= fx + fw and fy <= (line[1] + line[3]) / 2 <= fy + fh for fx, fy, fw, fh in filled)
    ]
    marks = ink.copy()
    for x0, y0, x1, y1, _, _ in lines:
        cv2.rectangle(marks, (int(x0) - 2, int(y0) - 2), (int(x1) + 2, int(y1) + 2), 0, thickness=-1)
    reach = max(40, int(32 * unit)) | 1  # longer than any icon edge
    long_strokes = cv2.bitwise_or(
        cv2.morphologyEx(marks, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (reach, 1))),
        cv2.morphologyEx(marks, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, reach))),
    )
    marks = cv2.bitwise_and(marks, cv2.bitwise_not(long_strokes))
    count, _, stats, _ = cv2.connectedComponentsWithStats(marks, connectivity=8)
    for index in range(1, count):
        x, y, w, h, area = (int(v) for v in stats[index])
        if not (5 * unit <= w <= 30 * unit and 5 * unit <= h <= 30 * unit and 0.4 <= w / h <= 2.5 and area >= 8 * unit * unit):
            continue
        cx = x + w / 2
        below = [
            line for line in loose_text
            if 0 <= line[1] - (y + h) <= 3.5 * (line[3] - line[1]) and line[0] - w <= cx <= line[2] + w
        ]
        if not below:
            continue
        first = min(below, key=lambda line: line[1])
        block = [first]
        for line in sorted(loose_text, key=lambda line: line[1]):
            last = block[-1]
            if line is not first and 0 <= line[1] - last[3] <= 0.8 * (last[3] - last[1]) and abs((line[0] + line[2]) / 2 - (first[0] + first[2]) / 2) < w + (first[2] - first[0]) / 2:
                block.append(line)
        left = min([x] + [l[0] for l in block]) - 2  # noqa: E741
        right = max([x + w] + [l[2] for l in block]) + 2  # noqa: E741
        bottom = max(l[3] for l in block) + 2  # noqa: E741
        if any(sh.contains(cx, y + h / 2) and sh.area < 4 * (right - left) * (bottom - y) for sh in drawing.shapes):
            continue  # already a box
        drawing.shapes.append(Shape("rect", float(left), float(y - 2), float(right - left), float(bottom - y + 2), icon="none"))

    # Arrowheads: blobs a thin-stroke opening keeps, away from the filled boxes.
    blobs = opened(2.5 * unit)
    grown = cv2.dilate(solid, cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3)))
    blobs = cv2.bitwise_and(blobs, cv2.bitwise_not(grown))
    contours, _ = cv2.findContours(blobs, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        if max(w, h) > 14 * unit or min(w, h) < 2 * unit:
            continue
        triangle = cv2.approxPolyDP(contour, 0.12 * cv2.arcLength(contour, True), True)
        if len(triangle) == 3:
            drawing.heads.append([(float(p[0][0]), float(p[0][1])) for p in triangle])

    # Lines: horizontal and vertical runs, without text, boxes and their outlines.
    strokes = cv2.bitwise_and(ink, cv2.bitwise_not(grown))
    pad = int(round(unit))
    for x0, y0, x1, y1, _, _ in lines:
        cv2.rectangle(strokes, (int(x0) - pad, int(y0) - pad), (int(x1) + pad, int(y1) + pad), 0, thickness=-1)
    border = int(math.ceil(stroke * 2))
    for shape in drawing.shapes:
        corner_a, corner_b = (int(shape.x), int(shape.y)), (int(shape.x + shape.w), int(shape.y + shape.h))
        cv2.rectangle(strokes, corner_a, corner_b, 0, thickness=border)
        if shape.h < 25 * unit:  # a pill or a small box: nothing runs inside it
            cv2.rectangle(strokes, corner_a, corner_b, 0, thickness=-1)
    for head in drawing.heads:
        xs, ys = [int(p[0]) for p in head], [int(p[1]) for p in head]
        cv2.rectangle(strokes, (min(xs) - 1, min(ys) - 1), (max(xs) + 1, max(ys) + 1), 0, thickness=-1)
    run = max(6, int(round(6 * unit)))
    stub = max(3, int(round(1.5 * unit)))
    segments = _segments(strokes, "h", stub) + _segments(strokes, "v", stub)
    loose = [
        (x0, y0, x1, y1) for x0, y0, x1, y1, _, _ in lines
        if not any(sh.contains((x0 + x1) / 2, (y0 + y1) / 2) for sh in drawing.shapes)
    ]

    def by_text(point) -> bool:
        reach = 3 * unit + slack
        return any(x0 - reach <= point[0] <= x1 + reach and y0 - reach <= point[1] <= y1 + reach for x0, y0, x1, y1 in loose)

    # A short run counts only beside a label: the stub of a line whose label
    # sits on it. Anything else that short is a stroke of an icon.
    def at_box(segment) -> bool:
        """A stub leaving a box side square to it: a line's first step."""
        flat = abs(segment[0][1] - segment[-1][1]) <= abs(segment[0][0] - segment[-1][0])
        near = border + slack
        for x, y in (segment[0], segment[-1]):
            for sh in drawing.shapes:
                if flat and sh.y <= y <= sh.y + sh.h and min(abs(x - sh.x), abs(x - sh.x - sh.w)) <= near:
                    return True
                if not flat and sh.x <= x <= sh.x + sh.w and min(abs(y - sh.y), abs(y - sh.y - sh.h)) <= near:
                    return True
        return False

    segments = [
        s for s in segments
        if math.dist(s[0], s[1]) >= run or by_text(s[0]) or by_text(s[1]) or at_box(s)
    ]

    def through_text(items):
        """Join two runs that stop on either side of a label written on the line."""
        reach = 3 * unit + slack
        for x0, y0, x1, y1 in loose:
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            ends = []
            for i, segment in enumerate(items):
                for j in (0, -1):
                    px, py = segment[j]
                    if x0 - reach <= px <= x1 + reach and y0 - reach <= py <= y1 + reach:
                        ends.append((i, j, px, py))
            # a horizontal line: one end left of the text, one right, same height
            pairs = [
                (a, b) for a in ends for b in ends
                if a[0] != b[0] and (
                    (a[2] < cx < b[2] and abs(a[3] - b[3]) <= slack and y0 - reach <= a[3] <= y1 + reach)
                    or (a[3] < cy < b[3] and abs(a[2] - b[2]) <= slack and x0 - reach <= a[2] <= x1 + reach)
                )
            ]
            if pairs:
                (i, ei, *_), (k, ek, *_) = pairs[0]
                first = items[i] if ei == -1 else list(reversed(items[i]))
                second = items[k] if ek == 0 else list(reversed(items[k]))
                items = [s for n, s in enumerate(items) if n not in (i, k)] + [first + second]
                return through_text(items)
        return items

    def corners(items, reach):
        """Join a horizontal and a vertical run whose ends meet at a corner."""
        joined = True
        while joined:
            joined = False
            for i, first in enumerate(items):
                for j, second in enumerate(items):
                    if i >= j:
                        continue
                    for ei in (0, -1):
                        for ej in (0, -1):
                            p, q = first[ei], second[ej]
                            if math.dist(p, q) > reach * 1.5:
                                continue
                            # the corner: x from the vertical run, y from the horizontal one
                            a_next, b_next = first[1 if ei == 0 else -2], second[1 if ej == 0 else -2]
                            a_vertical = abs(a_next[0] - p[0]) < abs(a_next[1] - p[1])
                            b_vertical = abs(b_next[0] - q[0]) < abs(b_next[1] - q[1])
                            if a_vertical == b_vertical:
                                if abs(p[0] - q[0] if a_vertical else p[1] - q[1]) > stroke + 1:
                                    continue  # parallel, not one line broken in two
                                corner = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
                            elif a_vertical:
                                corner = (p[0], q[1])
                            else:
                                corner = (q[0], p[1])
                            if math.dist(p, corner) > reach or math.dist(q, corner) > reach:
                                continue  # a T: one run goes on past the other
                            head = list(reversed(first)) if ei == 0 else list(first)
                            tail = list(second) if ej == 0 else list(reversed(second))
                            merged = head[:-1] + [corner] + tail[1:]
                            items = [s for k, s in enumerate(items) if k not in (i, j)] + [merged]
                            joined = True
                            break
                        if joined:
                            break
                    if joined:
                        break
                if joined:
                    break
        return items

    def through_pills(items):
        """Join two runs that stop on either side of a small box (a pill)."""
        small = [s for s in drawing.shapes if s.h < 25 * unit and s.area < 4000 * unit * unit]
        joined = True
        while joined:
            joined = False
            for pill in small:
                ends = []
                for i, segment in enumerate(items):
                    for j, point in enumerate(segment):
                        if pill.contains(*point, margin=slack):
                            ends.append((i, j))
                if len(ends) != 2 or ends[0][0] == ends[1][0]:
                    continue
                (a, ea), (b, eb) = ends
                first = items[a] if ea == 1 else list(reversed(items[a]))
                second = items[b] if eb == 0 else list(reversed(items[b]))
                items = [s for k, s in enumerate(items) if k not in (a, b)] + [first + second]
                joined = True
                break
        return items

    segments = corners(through_text(through_pills(segments)), 2 * stroke + 1)

    def probe(x, y, dx, dy, limit, across=1):
        """``(steps, offset)`` from (x, y) to the first drawn pixel within
        ``across`` of the path, or None within the limit."""
        across = max(1, int(across))
        for step in range(1, int(limit)):
            px, py = int(round(x + dx * step)), int(round(y + dy * step))
            if not (0 <= px < ink.shape[1] and 0 <= py < ink.shape[0]):
                return None
            if dx:
                column = bare[max(0, py - across):py + across + 1, px]
                hits = np.nonzero(column)[0]
                if hits.size:
                    return step, float(max(0, py - across) + hits[np.argmin(abs(hits + max(0, py - across) - py))] - py)
            else:
                row = bare[py, max(0, px - across):px + across + 1]
                hits = np.nonzero(row)[0]
                if hits.size:
                    return step, float(max(0, px - across) + hits[np.argmin(abs(hits + max(0, px - across) - px))] - px)
        return None

    # A label written on a line hides most of it: drawing on both sides of the
    # label, along its middle, is the line itself.
    from docforge.diagrams.svg_import import distance_to_line

    bare = ink.copy()
    for x0, y0, x1, y1, _, _ in lines:
        cv2.rectangle(bare, (int(x0) - pad, int(y0) - pad), (int(x1) + pad, int(y1) + pad), 0, thickness=-1)
    blocks: List[List[float]] = []
    for x0, y0, x1, y1 in sorted(loose, key=lambda t: t[1]):
        for block in blocks:
            if y0 - block[3] <= (y1 - y0) and min(x1, block[2]) - max(x0, block[0]) > 0:
                block[:] = [min(block[0], x0), block[1], max(block[2], x1), y1]
                break
        else:
            blocks.append([x0, y0, x1, y1])
    limit = max(30.0, 16 * unit)
    pills = [
        [sh.x - border, sh.y - border, sh.x + sh.w + border, sh.y + sh.h + border]
        for sh in drawing.shapes
        if sh.h < 25 * unit and sh.area < 4000 * unit * unit
        and any(sh.contains((a + c) / 2, (b + d) / 2) for a, b, c, d, _, _ in lines)
    ]
    for x0, y0, x1, y1 in blocks + pills:
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if any(distance_to_line((cx, cy), Line(segment)) < max(y1 - y0, x1 - x0) / 2 for segment in segments):
            continue  # a line already runs through this label
        found = None
        left = probe(x0 - unit, cy, -1, 0, limit, (y1 - y0) / 5)
        right = probe(x1 + unit, cy, 1, 0, limit, (y1 - y0) / 5)
        if left is not None and right is not None and abs(left[1] - right[1]) <= slack:
            y = cy + (left[1] + right[1]) / 2
            found = [(x0 - unit - left[0], y), (x1 + unit + right[0], y)]
        else:
            up = probe(cx, y0 - unit, 0, -1, limit, (x1 - x0) / 5)
            down = probe(cx, y1 + unit, 0, 1, limit, (x1 - x0) / 5)
            if up is not None and down is not None and abs(up[1] - down[1]) <= slack:
                x = cx + (up[1] + down[1]) / 2
                found = [(x, y0 - unit - up[0]), (x, y1 + unit + down[0])]
        if found is None:
            continue
        # the stubs it passes through, or that carry on from its ends, are part of it
        span = Line(found)
        segments = [g for g in segments if not all(distance_to_line(p, span) <= 2 * slack for p in g)]
        axis = 0 if found[0][1] == found[1][1] else 1  # 0: horizontal
        for g in list(segments):
            if len(g) != 2 or abs(g[0][1 - axis] - g[1][1 - axis]) > slack or abs(g[0][1 - axis] - found[0][1 - axis]) > slack:
                continue
            low, high = sorted((found[0][axis], found[1][axis]))
            g_low, g_high = sorted((g[0][axis], g[1][axis]))
            if g_high < low - 4 * slack or g_low > high + 4 * slack:
                continue
            low, high = min(low, g_low), max(high, g_high)
            fixed = found[0][1 - axis]
            found = [(low, fixed), (high, fixed)] if axis == 0 else [(fixed, low), (fixed, high)]
            segments.remove(g)
        segments.append(found)

    def tip(point, before):
        """Extend an end into its arrowhead, to the vertex furthest along the line."""
        dx, dy = point[0] - before[0], point[1] - before[1]
        length = math.hypot(dx, dy) or 1.0
        dx, dy = dx / length, dy / length
        reach = 4 * unit + slack
        for head in drawing.heads:
            xs, ys = [p[0] for p in head], [p[1] for p in head]
            if not (min(xs) - reach <= point[0] <= max(xs) + reach and min(ys) - reach <= point[1] <= max(ys) + reach):
                continue
            ahead = max(head, key=lambda p: (p[0] - point[0]) * dx + (p[1] - point[1]) * dy)
            if (ahead[0] - point[0]) * dx + (ahead[1] - point[1]) * dy > 0:
                return (ahead[0], point[1]) if abs(dx) > abs(dy) else (point[0], ahead[1])
        return point

    for segment in segments:
        segment[0] = tip(segment[0], segment[1])
        segment[-1] = tip(segment[-1], segment[-2])
        drawing.lines.append(Line(segment))

    imported = diagram_from_drawing(drawing, diagram_type)
    notes = [n for n in imported.notes if not n.startswith("approximate import")]
    notes.insert(0, f"recognised with Tesseract {tesseract_version} ({LANGUAGE}, psm 11) and OpenCV {opencv_version}")
    notes.append("draft for review: compare it with 'docforge diagram compare <yaml> " + path.name + "'")
    return ImportedDiagram(imported.diagram, tuple(notes), confidence=imported.confidence)


def with_confidence(text: str, confidence: Dict[str, Optional[float]]) -> str:
    """Add a ``# confidence`` comment to each recognised element and relation."""
    out: List[str] = []
    section = None
    relation = -1
    for line in text.splitlines():
        if re.match(r"^[a-z_]+:", line):
            section = line.split(":")[0]
        out.append(line)
        element = re.match(r"^(\s*)- id: (\S+)$", line)
        if section == "elements" and element:
            level = confidence.get(f"element:{element.group(2)}")
            out.append(f"{element.group(1)}  # confidence: {'%.0f%%' % level if level is not None else 'no text read'}")
        if section == "relations" and re.match(r"^\s*- from: ", line):
            relation += 1
            level = confidence.get(f"relation:{relation}")
            indent = re.match(r"^(\s*)", line).group(1)
            out.append(f"{indent}  # confidence: {'%.0f%% (label)' % level if level is not None else 'shape only'}")
    return "\n".join(out) + "\n"
