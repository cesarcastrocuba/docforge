"""Page geometry for diagrams: the text width a diagram is printed in.

The paper size comes from the output template, never from a constant: an HTML
template declares it in its ``@page`` rule and a Word document carries it in its
first section. Only when neither is available (a bare Markdown conversion) does
the A4 fallback apply.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional, Tuple

from docforge.diagrams.layout import Scene, diagram_page_orientation, printed_scale, scene_min_font_size

POINTS_PER_INCH = 72.0
MM_PER_INCH = 25.4
CM_PER_INCH = 2.54

# ISO A4 and US Letter, in points.
A4_WIDTH, A4_HEIGHT = 595.276, 841.890
LETTER_WIDTH, LETTER_HEIGHT = 612.0, 792.0

PAPER_SIZES = {
    "a4": (A4_WIDTH, A4_HEIGHT),
    "letter": (LETTER_WIDTH, LETTER_HEIGHT),
    "legal": (612.0, 1008.0),
}

_LENGTH = re.compile(
    r"^(?P<value>[+-]?(?:\d+\.?\d*|\.\d+))(?P<unit>pt|mm|cm|in|px)?$",
    re.IGNORECASE,
)
_LENGTH_FACTORS = {
    "pt": 1.0,
    "mm": POINTS_PER_INCH / MM_PER_INCH,
    "cm": POINTS_PER_INCH / CM_PER_INCH,
    "in": POINTS_PER_INCH,
    "px": 0.75,  # CSS reference pixel: 96 per inch
}


@dataclass(frozen=True)
class PaperGeometry:
    """One paper sheet with its margins, in points."""

    width: float
    height: float
    top: float
    right: float
    bottom: float
    left: float

    @property
    def portrait_text_width(self) -> float:
        return max(0.0, self.width - self.left - self.right)

    @property
    def landscape_text_width(self) -> float:
        """The text width once the sheet is turned: its height, same side margins."""
        return max(0.0, self.height - self.left - self.right)

    @property
    def landscape_text_height(self) -> float:
        """The text height once the sheet is turned: its width, same top margins."""
        return max(0.0, self.width - self.top - self.bottom)

    @property
    def portrait_text_height(self) -> float:
        """The text height of the sheet as it stands: its height, same margins."""
        return max(0.0, self.height - self.top - self.bottom)


# Room reserved under a drawing for its caption and the gap above it, shared by
# the PDF template's height cap and the Word height fit.
CAPTION_HEADROOM = 34.0

# A landscape figure may carry the heading and the short introduction that
# introduce it on the same page; the drawing has to leave room for them.
LANDSCAPE_LEAD_HEADROOM = 42.0

# The smallest text a print can carry, in points. The deck fit uses the same
# threshold; a drawing that has to shrink below it is reported, never silently
# shrunk.
MIN_PRINTED_FONT_PT = 8.0

# A4 with the margins every bundled HTML template starts from.
DEFAULT_MARGINS = (18.0, 18.0, 18.0, 18.0)
DEFAULT_GEOMETRY = PaperGeometry(A4_WIDTH, A4_HEIGHT, *DEFAULT_MARGINS)


def parse_css_length(value: str) -> Optional[float]:
    """A CSS length in points, or None when it is a keyword or a percentage."""
    match = _LENGTH.match(value.strip())
    if match is None:
        return None
    factor = _LENGTH_FACTORS[(match.group("unit") or "pt").lower()]
    return float(match.group("value")) * factor


def _css_rule_blocks(css: str, at_rule: str) -> Iterable[Tuple[str, str]]:
    """Yield ``(prelude, body)`` for every ``at_rule`` block, braces balanced."""
    text = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    pattern = re.compile(r"@%s\b(?P<prelude>[^{]*)\{" % re.escape(at_rule))
    for match in pattern.finditer(text):
        depth = 1
        index = match.end()
        while index < len(text) and depth:
            if text[index] == "{":
                depth += 1
            elif text[index] == "}":
                depth -= 1
            index += 1
        if depth == 0:
            yield match.group("prelude").strip(), text[match.end() : index - 1]


def _declarations(body: str) -> dict:
    """The top-level declarations of a rule body, keyed in lower case."""
    found = {}
    depth = 0
    piece = []
    for character in body:
        if character == "{":
            depth += 1
            piece = []
        elif character == "}":
            depth = max(0, depth - 1)
        elif character == ";" and depth == 0:
            _add_declaration(found, "".join(piece))
            piece = []
        else:
            piece.append(character)
    _add_declaration(found, "".join(piece))
    return found


def _add_declaration(found: dict, declaration: str) -> None:
    if ":" not in declaration:
        return
    name, value = declaration.split(":", 1)
    found.setdefault(name.strip().lower(), value.strip())


def _page_size(value: str) -> Optional[Tuple[float, float]]:
    """The paper size a CSS ``size`` declaration names, in points."""
    words = [word for word in value.replace(",", " ").split() if word]
    orientation = "portrait"
    remaining = []
    for word in words:
        if word.lower() in ("portrait", "landscape"):
            orientation = word.lower()
        else:
            remaining.append(word)
    size: Optional[Tuple[float, float]] = None
    if len(remaining) == 1 and remaining[0].lower() in PAPER_SIZES:
        size = PAPER_SIZES[remaining[0].lower()]
    elif len(remaining) == 2:
        first = parse_css_length(remaining[0])
        second = parse_css_length(remaining[1])
        if first is not None and second is not None:
            size = (first, second)
    elif len(remaining) == 1:
        first = parse_css_length(remaining[0])
        if first is not None:
            size = (first, first)
    if size is None:
        return None
    if orientation == "landscape":
        return max(size), min(size)
    return min(size), max(size)


def _margins(declarations: dict) -> Optional[Tuple[float, float, float, float]]:
    """Top, right, bottom and left margins from a CSS page rule."""
    values = []
    shorthand = declarations.get("margin")
    if shorthand is not None:
        for word in shorthand.split():
            length = parse_css_length(word)
            if length is None:
                return None
            values.append(length)
    if values:
        if len(values) == 1:
            top = right = bottom = left = values[0]
        elif len(values) == 2:
            top, bottom = values
            right = left = values[0]
        elif len(values) == 3:
            top, right, bottom = values
            left = values[1]
        else:
            top, right, bottom, left = values[:4]
        return top, right, bottom, left

    sides = {}
    for side in ("top", "right", "bottom", "left"):
        word = declarations.get(f"margin-{side}")
        if word is None:
            return None
        length = parse_css_length(word)
        if length is None:
            return None
        sides[side] = length
    return sides["top"], sides["right"], sides["bottom"], sides["left"]


def page_geometry_from_css(css: str) -> PaperGeometry:
    """The paper and margins of a template's unnamed ``@page`` rule."""
    for prelude, body in _css_rule_blocks(css, "page"):
        if ":" in prelude:  # a page-selector such as :first belongs to another rule
            continue
        declarations = _declarations(body)
        size = _page_size(declarations.get("size", ""))
        margins = _margins(declarations)
        if size is None:
            continue
        top, right, bottom, left = margins or DEFAULT_MARGINS
        return PaperGeometry(size[0], size[1], top, right, bottom, left)
    return DEFAULT_GEOMETRY


def page_geometry_for_template(template_path: Optional[Path]) -> PaperGeometry:
    """The paper a PDF template declares, or the A4 fallback."""
    if template_path is None:
        return DEFAULT_GEOMETRY
    try:
        return page_geometry_from_css(Path(template_path).read_text(encoding="utf-8"))
    except OSError:
        return DEFAULT_GEOMETRY


def _length_pt(value) -> float:
    """A python-docx length as points, or zero when the section has no value."""
    try:
        return float(value) / 12700.0  # EMU per point
    except (TypeError, ValueError):
        return 0.0


def page_geometry_for_docx(document) -> PaperGeometry:
    """The paper and margins of a Word document, from its first section."""
    try:
        section = document.sections[0]
        width = _length_pt(section.page_width)
        height = _length_pt(section.page_height)
        if width <= 0 or height <= 0:
            return DEFAULT_GEOMETRY
        return PaperGeometry(
            min(width, height),
            max(width, height),
            _length_pt(section.top_margin),
            _length_pt(section.right_margin),
            _length_pt(section.bottom_margin),
            _length_pt(section.left_margin),
        )
    except (AttributeError, IndexError):
        return DEFAULT_GEOMETRY


def resolve_orientation(orientation: str, scene: Scene, geometry: PaperGeometry) -> str:
    """``portrait`` or ``landscape`` for one diagram on one paper.

    A forced ``orientation`` wins; ``auto`` asks the shared pure decision, so the
    PDF and the Word file of the same draft put a wide diagram on the same kind
    of page whenever their templates agree on the text width.
    """
    if orientation in ("portrait", "landscape"):
        return orientation
    return diagram_page_orientation(
        scene, geometry.portrait_text_width, geometry.landscape_text_width
    )


def figure_height(geometry: PaperGeometry, orientation: str) -> float:
    """The height a drawing may occupy on a page, caption and lead-in included."""
    text_height = (
        geometry.landscape_text_height
        if orientation == "landscape"
        else geometry.portrait_text_height
    )
    headroom = CAPTION_HEADROOM
    if orientation == "landscape":
        # The heading and the short introduction may share the page.
        headroom += LANDSCAPE_LEAD_HEADROOM
    return max(120.0, text_height - headroom)


@dataclass(frozen=True)
class DiagramFit:
    """How a drawing fits a page, and whether its smallest text stays readable."""

    scale: float
    height_limited: bool
    smallest_pt: float
    warning: Optional[str] = None


def fit_diagram(
    scene: Scene,
    geometry: PaperGeometry,
    orientation: str,
) -> DiagramFit:
    """The printed scale of one diagram on one page, and a warning when too small.

    The drawing is scaled to the text width and, when it is taller than the text
    height, to the height as well. A height fit that drops the smallest text
    below :data:`MIN_PRINTED_FONT_PT` is still applied: the alternative is a
    drawing that runs onto the next page. The caller reports the warning, which
    names the diagram, instead of silently printing unreadable text.
    """
    width = (
        geometry.landscape_text_width
        if orientation == "landscape"
        else geometry.portrait_text_width
    )
    width_scale = printed_scale(scene, width)
    height_scale = 1.0
    if scene.height > 0:
        height_scale = min(1.0, figure_height(geometry, orientation) / scene.height)
    scale = min(width_scale, height_scale)
    smallest = scene_min_font_size(scene) * scale
    warning = None
    if height_scale < width_scale and 0 < smallest < MIN_PRINTED_FONT_PT:
        warning = (
            f"Diagram is {scene.height:.0f} pt tall and has to be scaled to "
            f"{scale:.0%} of its size to fit the page, which prints its smallest "
            f"text at {smallest:.1f} pt, below the {MIN_PRINTED_FONT_PT:.0f} pt "
            "minimum"
        )
    return DiagramFit(
        scale=scale,
        height_limited=height_scale < width_scale,
        smallest_pt=smallest,
        warning=warning,
    )
