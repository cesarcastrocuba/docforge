"""PowerPoint (.pptx) presentation renderer for DocForge."""

from __future__ import annotations

import io
import math
import re
import shutil
import subprocess
import tempfile
import textwrap
import zipfile
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import pypdf
from diagramforge import build_scene, parse_diagram
from diagramforge.pptx import draw_scene_on_slide, fit_scale
from lxml import etree
from PIL import ImageFont
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE, PP_PLACEHOLDER
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

from docforge.build_state import clear_previews
from docforge.deck import (
    INLINE_RE,
    BodyItem,
    CondensedSheet,
    DeckCard,
    SlideData,
    TimelineAxis,
    TimelinePhase,
    calculate_column_widths,
    condensed_panel_heading,
    deck_variants,
    group_condensed_sheets,
    parse_chart_number,
    parse_deck_slides,
    plain_text,
    prepare_variant_slides,
    resolve_deck_image,
    timeline_bar_segments,
    timeline_card_lines,
    variant_artifact_path,
)
from docforge.design import (
    TokenError,
    current_tokens,
    document_brand,
    platform_data,
    resolve_tokens,
    using_tokens,
)
from docforge.models.document import DocumentIR, RenderResult
from docforge.profiles import DocumentProfile, profile_for, resolve_base_pptx
from docforge.project import find_project_root
from docforge.renderers.base import (
    BaseRenderer,
    document_author,
    document_display_title,
    draft_date,
    is_spanish,
    language_tag,
    zip_entry_datetime,
)
from docforge.renderers.deck_condensed import PANEL_PAD_EMU, PanelMeasure, plan_sheet
from docforge.renderers.package_meta import (
    clean_core_properties,
    finalize_office_package,
)
from docforge.sources import deck_markdown

_PRESENTATION_TYPE = b"application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"
_TEMPLATE_TYPE = b"application/vnd.openxmlformats-officedocument.presentationml.template.main+xml"
_LAYOUT_KEYWORDS = {
    "title": ["title slide", "title"],
    "section": ["section header", "section"],
    "appendix": ["section header", "section"],
    "content": ["title and content", "content"],
    "timeline": ["title and content", "title only", "content"],
    "cards": ["title and content", "title only", "content"],
    "comparison": ["title and content", "title only", "content"],
    "two-column": ["two content", "two column", "comparison"],
    "image": ["picture with caption", "picture", "title only", "blank"],
    "closing": ["closing", "title slide", "title"],
}
# Position of each layout in the standard Office master, for templates in other languages.
_LAYOUT_POSITIONS = {
    "title": 0,
    "content": 1,
    "timeline": 1,
    "cards": 1,
    "comparison": 1,
    "section": 2,
    "appendix": 2,
    "two-column": 3,
    "image": 5,
    "closing": 0,
}
_FOOTER_TYPES = {PP_PLACEHOLDER.DATE, PP_PLACEHOLDER.FOOTER, PP_PLACEHOLDER.SLIDE_NUMBER}
_NEUTRAL_TABLE_STYLE = "{5940675A-B579-460E-94D1-54222C63F5DA}"
TABLE_FONT_PT = 14
COMPARISON_FONT_PT = 11.0
SOURCE_FONT_PT = 11
KICKER_FONT_PT = 12.0
CARD_TITLE_FONT_PT = 12.5
CARD_BODY_FONT_PT = 10.5
TIMELINE_HEADER_FONT_PT = 10.5
TIMELINE_SPAN_FONT_PT = 9.0
TIMELINE_DETAIL_FONT_PT = 9.5
TIMELINE_GATE_FONT_PT = 8.5
_MAX_ROW_INCHES = 0.55
_LIBREOFFICE_TIMEOUT = 180
# Condensed sheets (phase 12): one body size from 12 pt down to 8 pt.
CONDENSED_MIN_FONT_PT = 8.0
CONDENSED_MAX_FONT_PT = 12.0
_CONDENSED_HEADING_RATIO = 1.18
_CONDENSED_HEADING_LINE = 1.2
_CONDENSED_HEADING_GAP_PT = 3.0
_CONDENSED_TEXT_LINE = 1.28
_CONDENSED_TEXT_AFTER_PT = 4.0
_CONDENSED_SOURCE_PT = 8.0
_CONDENSED_SOURCE_GAP = int(Inches(0.03))
_CONDENSED_LEAD_GAP = int(Inches(0.04))
_CONDENSED_MIN_DIAGRAM = int(Inches(1.85))
# Space kept under a diagram when the panel is measured (the scene's own margins).
_CONDENSED_DIAGRAM_PAD_PT = 10.0
_CONDENSED_MIN_CHART = int(Inches(1.8))
_CONDENSED_MIN_IMAGE = int(Inches(1.4))

# Text sizes in this module are design points; the brand body size scales them.
# A condensed sheet picks its size as the *drawn* size, so it suppresses this
# scale while it draws and measures.
_TEXT_SCALE: ContextVar[Optional[float]] = ContextVar("docforge_pptx_text_scale", default=None)


def text_scale() -> float:
    """The factor ``_add_runs`` applies to a design-point size."""
    override = _TEXT_SCALE.get()
    if override is not None:
        return override
    return current_tokens().type.body_size_pt / platform_data()["type"]["body_size_pt"]


@contextmanager
def using_text_scale(factor: float):
    """Draw text at ``factor`` × its design size (1.0 keeps sizes as drawn)."""
    marker = _TEXT_SCALE.set(float(factor))
    try:
        yield
    finally:
        _TEXT_SCALE.reset(marker)


_CHART_TYPES = {
    "bar": XL_CHART_TYPE.BAR_CLUSTERED,
    "column": XL_CHART_TYPE.COLUMN_CLUSTERED,
    "line": XL_CHART_TYPE.LINE,
    "pie": XL_CHART_TYPE.PIE,
}

_ALIGN_MAP = {
    "left": PP_ALIGN.LEFT,
    "center": PP_ALIGN.CENTER,
    "right": PP_ALIGN.RIGHT,
}

_AXIS_LABELS = {
    "en": {
        "W": "Phase · Weeks",
        "M": "Phase · Months",
        "Q": "Phase · Quarters",
        "D": "Phase · Days",
    },
    "es": {
        "W": "Fase · Semanas",
        "M": "Fase · Meses",
        "Q": "Fase · Trimestres",
        "D": "Fase · Días",
    },
}

_SECTION_LABEL_RE = re.compile(
    r"^\s*(?:(?P<prefix>Part|Parte|Chapter|Cap[ií]tulo)\s+)?"
    r"(?P<num>\d+)\s*(?:[·:]|\.)\s*(?P<rest>.+?)\s*$",
    re.IGNORECASE,
)


def section_heading_parts(title_text: str) -> Tuple[Optional[str], str]:
    """Split '1 · Getting started' into its number and heading; without a number, (None, text)."""
    match = _SECTION_LABEL_RE.match(title_text or "")
    if match is None:
        return None, (title_text or "").strip()
    return match.group("num"), match.group("rest").strip()


def section_heading_region(prs: Any, title_text: str) -> Tuple[int, int]:
    """Left and width shared by a section slide's heading, subtitle and step ribbon."""
    width = prs.slide_width
    left = int(width * 0.075)
    number, _ = section_heading_parts(title_text)
    if number is not None:
        left += int(width * 0.10) + int(Inches(0.32))
    return left, width - left - int(width * 0.075)


def cards_grid_dims(count: int, columns: Optional[int] = None) -> Tuple[int, int]:
    """Return (rows, cols) for a cards grid of 1..6 cards.

    ``columns`` fixes the grid width (``<!-- cards: columns=N -->``); without it
    the automatic grid is kept, so existing decks do not change.
    """
    if columns:
        cols = max(1, min(columns, max(1, count)))
        return max(1, (count + cols - 1) // cols), cols
    if count <= 3:
        return 1, max(1, count)
    if count == 4:
        return 2, 2
    return 2, 3


_EMU_PER_PT = 12700
_AVERAGE_CHAR_WIDTH = 0.5
_BOLD_CHAR_WIDTH = 0.55
_FONT_QUERY_TIMEOUT = 10
_DEFAULT_LEFT_INSET_EMU = int(Inches(0.1))


class FontResolver:
    """Resolve the template theme font and measure text with its real glyphs."""

    def __init__(self, prs: Any, *, which: Callable[[str], Optional[str]] = shutil.which):
        self._which = which
        self.major, self.minor = self._theme_fonts(prs)
        self._files: dict[Tuple[str, bool], Optional[str]] = {}
        self._fonts: dict[Tuple[str, bool, int], Optional[ImageFont.FreeTypeFont]] = {}
        self.available = bool(
            self.major
            and self.minor
            and self._font_file(self.major, False)
            and self._font_file(self.minor, False)
        )

    @staticmethod
    def _theme_fonts(prs: Any) -> Tuple[str, str]:
        try:
            master = prs.slide_masters[0]
            theme = master.part.part_related_by(RT.THEME)
            root = etree.fromstring(theme.blob)
            ns = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
            major = root.find(".//a:majorFont/a:latin", ns)
            minor = root.find(".//a:minorFont/a:latin", ns)
            return (
                (major.get("typeface") or "").strip() if major is not None else "",
                (minor.get("typeface") or "").strip() if minor is not None else "",
            )
        except Exception:  # noqa: BLE001 - a missing theme must fall back to estimates
            return "", ""

    def _font_file(self, family: str, bold: bool) -> Optional[str]:
        key = (family, bold)
        if key in self._files:
            return self._files[key]
        from docforge.design import bundled_font_file

        bundled = bundled_font_file(family, bold)
        path = str(bundled) if bundled is not None else None
        fc_match = self._which("fc-match")
        if path is None and fc_match and family:
            query = f"{family}:style=Bold" if bold else family
            try:
                result = subprocess.run(
                    [fc_match, "-f", "%{file}\n", query],
                    capture_output=True,
                    text=True,
                    timeout=_FONT_QUERY_TIMEOUT,
                    check=False,
                )
                lines = (result.stdout or "").strip().splitlines()
                if lines and Path(lines[0]).is_file():
                    path = lines[0]
            except (OSError, subprocess.SubprocessError):
                path = None
        if path is None and bold:
            path = self._font_file(family, False)
        self._files[key] = path
        return path

    def font(self, size: float, bold: bool = False, is_title: bool = False) -> Optional[ImageFont.FreeTypeFont]:
        family = self.major if is_title else self.minor
        if not family:
            return None
        key = (family, bold, max(1, int(round(size))))
        if key not in self._fonts:
            path = self._font_file(family, bold)
            if path is None:
                self._fonts[key] = None
            else:
                try:
                    self._fonts[key] = ImageFont.truetype(path, key[2])
                except OSError:
                    self._fonts[key] = None
        return self._fonts[key]


def _wrap_with_font(font: ImageFont.FreeTypeFont, text: str, width_pt: float) -> int:
    """Count lines by measuring words with the real font, breaking words only when needed."""
    words = plain_text(text).split()
    if not words:
        return 1
    width_pt = max(12.0, width_pt)
    lines = 1
    current = ""
    for word in words:
        candidate = word if not current else f"{current} {word}"
        if font.getlength(candidate) <= width_pt:
            current = candidate
            continue
        if current:
            lines += 1
            current = ""
        if font.getlength(word) <= width_pt:
            current = word
            continue
        chunk = ""
        for char in word:
            if chunk and font.getlength(chunk + char) > width_pt:
                lines += 1
                chunk = char
            else:
                chunk += char
        current = chunk
    return lines


def _estimated_lines(text: str, width_pt: float, size: float, char_width: float = _AVERAGE_CHAR_WIDTH) -> int:
    per_line = max(1, int(max(12.0, width_pt) / (size * char_width)))
    return max(1, len(textwrap.wrap(plain_text(text), per_line)))


def measured_lines(
    text: str,
    width_pt: float,
    size: float,
    resolver: Optional[FontResolver],
    bold: bool = False,
    is_title: bool = False,
) -> int:
    """Measure wrapped line count using FontResolver glyphs or proportional fallback."""
    font = resolver.font(size, bold=bold, is_title=is_title) if resolver and resolver.available else None
    if font is None:
        char_width = _BOLD_CHAR_WIDTH if (bold or is_title) else _AVERAGE_CHAR_WIDTH
        return _estimated_lines(text, width_pt, size, char_width)
    return _wrap_with_font(font, text, width_pt)


def measured_width_pt(
    text: str,
    size: float,
    resolver: Optional[FontResolver],
    bold: bool = False,
) -> float:
    """Width in points of unbroken text at one size, using the same font."""
    clean = plain_text(text)
    font = resolver.font(size, bold=bold) if resolver and resolver.available else None
    if font is not None:
        return float(font.getlength(clean))
    char_width = _BOLD_CHAR_WIDTH if bold else _AVERAGE_CHAR_WIDTH
    return len(clean) * size * char_width


# Fonts are loaded at whole points; measuring a 10.5 pt word with a 10 pt face
# underestimates it by about 5 %, which is enough for a table column to split
# the word. Measure on a magnified face and scale back for an exact width.
_MEASURE_SCALE = 10


def exact_width_pt(
    text: str,
    size: float,
    resolver: Optional[FontResolver],
    *,
    bold: bool = False,
    is_title: bool = False,
) -> float:
    """Width in points of unbroken text at an exact (possibly fractional) size."""
    clean = plain_text(text)
    font = (
        resolver.font(size * _MEASURE_SCALE, bold=bold, is_title=is_title)
        if resolver and resolver.available
        else None
    )
    if font is not None:
        return float(font.getlength(clean)) / _MEASURE_SCALE
    char_width = _BOLD_CHAR_WIDTH if (bold or is_title) else _AVERAGE_CHAR_WIDTH
    return len(clean) * size * char_width


def _body_pr_left_inset(shape: Any) -> Optional[int]:
    tx_body = shape._element.find(qn("p:txBody"))
    if tx_body is None:
        return None
    body_pr = tx_body.find(qn("a:bodyPr"))
    if body_pr is None or body_pr.get("lIns") is None:
        return None
    try:
        return int(body_pr.get("lIns"))
    except (TypeError, ValueError):
        return None


def placeholder_left_inset(shape: Any, prs: Any, slide_layout: Optional[Any] = None) -> int:
    """Return the effective DrawingML left text inset (lIns) in EMU for a placeholder."""
    direct = _body_pr_left_inset(shape)
    if direct is not None:
        return direct
    if getattr(shape, "is_placeholder", False):
        ph_type = shape.placeholder_format.type
        ph_idx = shape.placeholder_format.idx
        owners = []
        if slide_layout is not None:
            owners.append(slide_layout)
            owners.append(slide_layout.slide_master)
        elif prs.slide_masters:
            owners.append(prs.slide_masters[0])
        for owner in owners:
            for candidate in owner.placeholders:
                if (
                    candidate.placeholder_format.idx == ph_idx
                    or candidate.placeholder_format.type == ph_type
                ):
                    inherited = _body_pr_left_inset(candidate)
                    if inherited is not None:
                        return inherited
    margin = shape.text_frame.margin_left
    return int(margin) if margin is not None else _DEFAULT_LEFT_INSET_EMU


def _token_hex(role: str) -> str:
    return current_tokens().color_value(role).lstrip("#").upper()


def _token_rgb(role: str) -> RGBColor:
    return RGBColor.from_string(_token_hex(role))


def _blend_token_hex(fg_role: str, bg_role: str, weight: float) -> str:
    fg = _token_hex(fg_role)
    bg = _token_hex(bg_role)
    channels = []
    for offset in (0, 2, 4):
        f_val = int(fg[offset : offset + 2], 16)
        b_val = int(bg[offset : offset + 2], 16)
        mixed = max(0, min(255, int(round(f_val * weight + b_val * (1.0 - weight)))))
        channels.append(f"{mixed:02X}")
    return "".join(channels)


def _blend_token_rgb(fg_role: str, bg_role: str, weight: float) -> RGBColor:
    return RGBColor.from_string(_blend_token_hex(fg_role, bg_role, weight))


def _pptx_body_font() -> str:
    tokens = current_tokens()
    defaults = platform_data()
    if tokens.type.text_family != defaults["type"]["text_family"]:
        return tokens.type.text_family
    return tokens.type.pptx_family


def _pptx_display_font() -> str:
    tokens = current_tokens()
    defaults = platform_data()
    if tokens.type.display_family != defaults["type"]["display_family"]:
        return tokens.type.display_family
    return tokens.type.pptx_family


def _strip_shape_effects(shape: Any) -> None:
    style = shape._element.find(qn("p:style"))
    if style is not None:
        shape._element.remove(style)
    shape.shadow.inherit = False


_HERO_MONTHS = {
    "en": (
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December",
    ),
    "es": (
        "enero", "febrero", "marzo", "abril", "mayo", "junio",
        "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
    ),
}


def hero_date_text(value: datetime, spanish: bool) -> str:
    """A date for the title grid, localized and deterministic."""
    months = _HERO_MONTHS["es" if spanish else "en"]
    if spanish:
        return f"{value.day} de {months[value.month - 1]} de {value.year}"
    return f"{value.day} {months[value.month - 1]} {value.year}"



def open_base_presentation(profile: DocumentProfile, root: Optional[Path]) -> Any:
    """Open the profile's .pptx or .potx, ready to receive slides."""
    if not profile.base_pptx:
        return Presentation()
    path = resolve_base_pptx(profile.base_pptx, root)
    if path is None:
        raise ValueError(f"Base presentation not found: {profile.base_pptx}")
    return Presentation(_presentation_stream(path))


def _presentation_stream(path: Path) -> io.BytesIO:
    """python-pptx refuses templates, which differ from a deck only in their content type."""
    data = path.read_bytes()
    with zipfile.ZipFile(io.BytesIO(data)) as source:
        if _TEMPLATE_TYPE not in source.read("[Content_Types].xml"):
            return io.BytesIO(data)
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as target:
            for item in source.infolist():
                content = source.read(item.filename)
                if item.filename == "[Content_Types].xml":
                    content = content.replace(_TEMPLATE_TYPE, _PRESENTATION_TYPE)
                target.writestr(item, content)
    output.seek(0)
    return output


def find_layout(prs: Any, layout_name: str) -> Any:
    """The template layout for a slide type, by name or by its standard position."""
    layouts = list(prs.slide_layouts)
    for keyword in _LAYOUT_KEYWORDS.get(layout_name, ["content"]):
        for layout in layouts:
            if keyword in layout.name.lower():
                return layout
    position = _LAYOUT_POSITIONS.get(layout_name, 1)
    return layouts[position] if position < len(layouts) else layouts[0]


def content_placeholders(slide_or_layout: Any) -> List[Any]:
    """Placeholders for content on a slide or layout, leaving out title and footers."""
    found = []
    for placeholder in slide_or_layout.placeholders:
        kind = placeholder.placeholder_format.type
        if kind in _FOOTER_TYPES or kind in (PP_PLACEHOLDER.TITLE, PP_PLACEHOLDER.CENTER_TITLE):
            continue
        found.append(placeholder)
    return found


def is_picture_placeholder(placeholder: Any) -> bool:
    return placeholder.placeholder_format.type == PP_PLACEHOLDER.PICTURE


def _normalize_embedded_xlsx(data: bytes, dt: datetime) -> bytes:
    """Normalize internal timestamps in chart Excel spreadsheets for deterministic builds."""
    iso = dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    in_buf = io.BytesIO(data)
    out_buf = io.BytesIO()
    zip_dt = zip_entry_datetime()
    with zipfile.ZipFile(in_buf) as src, zipfile.ZipFile(out_buf, "w") as dst:
        for item in sorted(src.infolist(), key=lambda x: x.filename):
            content = src.read(item.filename)
            if item.filename == "docProps/core.xml":
                import re

                content = re.sub(
                    rb"<dcterms:created[^>]*>.*?</dcterms:created>",
                    f'<dcterms:created xsi:type="dcterms:W3CDTF">{iso}</dcterms:created>'.encode("utf-8"),
                    content,
                )
                content = re.sub(
                    rb"<dcterms:modified[^>]*>.*?</dcterms:modified>",
                    f'<dcterms:modified xsi:type="dcterms:W3CDTF">{iso}</dcterms:modified>'.encode("utf-8"),
                    content,
                )
            info = zipfile.ZipInfo(item.filename, date_time=zip_dt.timetuple()[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = item.external_attr
            dst.writestr(info, content)
    return out_buf.getvalue()


def _save_deterministic_pptx(prs: Any, output_path: Path, date: datetime) -> None:
    """Save the presentation with fixed ZIP timestamps and stable entry ordering."""
    buffer = io.BytesIO()
    prs.save(buffer)
    buffer.seek(0)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    zip_dt = zip_entry_datetime()
    with zipfile.ZipFile(buffer) as source, zipfile.ZipFile(output_path, "w") as target:
        for item in sorted(source.infolist(), key=lambda x: x.filename):
            info = zipfile.ZipInfo(item.filename, date_time=zip_dt.timetuple()[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = item.external_attr
            content = source.read(item.filename)
            if item.filename.startswith("ppt/embeddings/") and item.filename.endswith(".xlsx"):
                content = _normalize_embedded_xlsx(content, date)
            target.writestr(info, content)


def _add_runs(
    paragraph: Any,
    text: str,
    size: Optional[Pt] = None,
    color: Optional[RGBColor] = None,
    *,
    bold_default: bool = False,
    font_family: Optional[str] = None,
) -> None:
    """Write text as runs. PowerPoint ignores formatting set on the paragraph itself."""
    position = 0
    pieces: List[Tuple[str, Optional[str], Optional[str]]] = []
    for match in INLINE_RE.finditer(text):
        if match.start() > position:
            pieces.append((text[position : match.start()], None, None))
        kind = next(name for name in ("bold", "italic", "code", "link") if match.group(name))
        pieces.append((match.group(kind), kind, match.group("url")))
        position = match.end()
    if position < len(text):
        pieces.append((text[position:], None, None))

    for content, style, url in pieces:
        run = paragraph.add_run()
        run.text = content
        if bold_default or style == "bold":
            run.font.bold = True
        if style == "italic":
            run.font.italic = True
        if style == "code":
            run.font.name = current_tokens().type.code_family
        elif font_family is not None:
            run.font.name = font_family
        if style == "link" and url and url.startswith(("http://", "https://")):
            run.hyperlink.address = url
        if size is not None:
            run.font.size = Pt(size.pt * text_scale())
        if color is not None:
            run.font.color.rgb = color


def _set_list_style(
    paragraph: Any,
    item: BodyItem,
    is_textbox: bool,
    *,
    bullet_hex: Optional[str] = None,
    indent_emu: Optional[int] = None,
    bullet_full_size: bool = False,
) -> None:
    """Placeholders inherit bullets, so plain text must turn them off and text boxes on."""
    properties = paragraph._p.get_or_add_pPr()
    if item.kind == "paragraph":
        properties.set("marL", "0")
        properties.set("indent", "0")
        etree.SubElement(properties, qn("a:buNone"))
    elif item.kind == "numbered":
        etree.SubElement(properties, qn("a:buAutoNum")).set("type", "arabicPeriod")
    elif is_textbox:
        if indent_emu is not None:
            properties.set("marL", str(indent_emu))
            properties.set("indent", str(-indent_emu))
        else:
            properties.set("marL", "228600" if bullet_hex else "285750")
            properties.set("indent", "-228600" if bullet_hex else "-285750")
        if bullet_hex:
            bu_clr = etree.SubElement(properties, qn("a:buClr"))
            etree.SubElement(bu_clr, qn("a:srgbClr")).set("val", bullet_hex)
        if bullet_full_size:
            etree.SubElement(properties, qn("a:buSzPct")).set("val", "100000")
            etree.SubElement(properties, qn("a:buFont")).set("typeface", _pptx_body_font())
        etree.SubElement(properties, qn("a:buChar")).set("char", "•")


def _colour_callout(paragraph: Any, item: BodyItem) -> None:
    """A callout's title, its first run, takes the kind's accent, as on the page."""
    if not item.callout or not paragraph.runs:
        return
    from docforge.design.handbook import callout_tokens

    accent = callout_tokens()[item.callout]["accent"]["print"].lstrip("#")
    paragraph.runs[0].font.color.rgb = RGBColor.from_string(accent)


def _fill_text(text_frame: Any, items: List[BodyItem], is_textbox: bool = False) -> None:
    text_frame.word_wrap = True
    for position, item in enumerate(items):
        paragraph = text_frame.paragraphs[0] if position == 0 else text_frame.add_paragraph()
        if item.level:
            paragraph.level = item.level
        _add_runs(paragraph, item.text)
        _colour_callout(paragraph, item)
        _set_list_style(paragraph, item, is_textbox)


def _fill_styled_items(
    text_frame: Any,
    items: Sequence[BodyItem],
    *,
    size_pt: float,
    color_role: str = "text",
    bullet_role: Optional[str] = "accent",
    space_after_pt: float = 3.0,
    space_before_pt: float = 0.0,
    indent_emu: Optional[int] = None,
    bullet_full_size: bool = False,
) -> None:
    text_frame.word_wrap = True
    color = _token_rgb(color_role)
    font_name = _pptx_body_font()
    bullet_hex = _token_hex(bullet_role) if bullet_role else None
    for position, item in enumerate(items):
        paragraph = text_frame.paragraphs[0] if position == 0 else text_frame.add_paragraph()
        if space_before_pt:
            paragraph.space_before = Pt(space_before_pt)
        paragraph.space_after = Pt(space_after_pt)
        if item.level:
            paragraph.level = item.level
        _add_runs(paragraph, item.text, Pt(size_pt), color, font_family=font_name)
        _colour_callout(paragraph, item)
        _set_list_style(
            paragraph,
            item,
            True,
            bullet_hex=bullet_hex,
            indent_emu=indent_emu,
            bullet_full_size=bullet_full_size,
        )


def _clip_text_frame(text_frame: Any) -> None:
    """Clip overflow inside a fixed box instead of letting text leave its frame."""
    body_pr = text_frame._txBody.find(qn("a:bodyPr"))
    if body_pr is not None:
        body_pr.set("vertOverflow", "clip")
        body_pr.set("horzOverflow", "clip")


def _set_text(shape: Any, text: str) -> None:
    frame = shape.text_frame
    frame.word_wrap = True
    _add_runs(frame.paragraphs[0], text)


def _set_cell_borders(cell: Any, border_hex: str, width_pt: float = 0.5) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    for tag in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
        for existing in tc_pr.findall(qn(tag)):
            tc_pr.remove(existing)
        ln = etree.SubElement(tc_pr, qn(tag))
        ln.set("w", str(int(Pt(width_pt))))
        solid = etree.SubElement(ln, qn("a:solidFill"))
        etree.SubElement(solid, qn("a:srgbClr")).set("val", border_hex)
    for child in list(tc_pr):
        if child.tag in (qn("a:solidFill"), qn("a:noFill")):
            tc_pr.remove(child)
            tc_pr.append(child)


def _set_cell_rules(cell: Any, border_hex: str, width_pt: float = 0.5) -> None:
    """Handbook table rules: hairlines above and below a cell, none at its sides."""
    tc_pr = cell._tc.get_or_add_tcPr()
    for tag in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
        for existing in tc_pr.findall(qn(tag)):
            tc_pr.remove(existing)
        ln = etree.SubElement(tc_pr, qn(tag))
        if tag in ("a:lnL", "a:lnR"):
            ln.set("w", "0")
            etree.SubElement(ln, qn("a:noFill"))
            continue
        ln.set("w", str(int(Pt(width_pt))))
        solid = etree.SubElement(ln, qn("a:solidFill"))
        etree.SubElement(solid, qn("a:srgbClr")).set("val", border_hex)
    for child in list(tc_pr):
        if child.tag in (qn("a:solidFill"), qn("a:noFill")):
            tc_pr.remove(child)
            tc_pr.append(child)


def _handbook_deck_table(table: Any) -> None:
    """A plain deck table in the Handbook look: teal header, surface rows, horizontal rules."""
    from docforge.design import handbook_components

    if not handbook_components():
        return
    border_hex = _token_hex("border")
    for row_index, row in enumerate(table.rows):
        header = row_index == 0
        for cell in row.cells:
            cell.fill.solid()
            cell.fill.fore_color.rgb = _token_rgb("accent_solid" if header else "surface")
            _set_cell_rules(cell, _token_hex("accent_solid") if header else border_hex)
            if header:
                for paragraph in cell.text_frame.paragraphs:
                    for run in paragraph.runs:
                        run.font.bold = True
                        run.font.color.rgb = _token_rgb("on_solid")


def body_region(prs: Any, shape: Optional[Any]) -> Tuple[int, int, int, int]:
    """Left, top, width and height of a placeholder, or the usual body area."""
    if shape is not None:
        return shape.left, shape.top, shape.width, shape.height
    return (
        int(prs.slide_width * 0.08),
        int(prs.slide_height * 0.25),
        int(prs.slide_width * 0.84),
        int(prs.slide_height * 0.62),
    )


# --- Card grid geometry, shared by the renderer and the overflow check ------

_CARD_GAP_X = int(Inches(0.18))
_CARD_GAP_Y = int(Inches(0.18))
_CARD_PAD_X = int(Inches(0.14))
_CARD_HEADING_TOP = int(Inches(0.15))
_CARD_HEADING_GAP = int(Inches(0.09))
_CARD_BOTTOM_PAD = int(Inches(0.14))
# Condensed sheets tighten the card frame so four dense cards still fit at 8 pt.
_CONDENSED_CARD_GAP_X = int(Inches(0.12))
_CONDENSED_CARD_GAP_Y = int(Inches(0.12))
_CONDENSED_CARD_PAD_X = int(Inches(0.08))
_CONDENSED_CARD_HEADING_TOP = int(Inches(0.06))
_CONDENSED_CARD_BOTTOM_PAD = int(Inches(0.05))


def _condensed_card_heading_gap(body_pt: float) -> int:
    """Space under a card heading, about 0.4x the body size."""
    return int(Pt(body_pt * 0.4))


def _condensed_card_indent_pt(body_pt: float) -> float:
    """Bullet hanging indent, about 1.2x the body size."""
    return body_pt * 1.2
_CARD_BADGE_HEIGHT = int(Inches(0.24))
_CARD_BADGE_TOP = int(Inches(0.13))
_CARD_BADGE_FONT_PT = 8.0
_CARD_TITLE_LINE_HEIGHT = 1.28
_CARD_BODY_LINE_HEIGHT = 1.32
_CARD_BODY_INDENT_PT = 18.0
_CARD_SIZE_STEP = 0.05
_CARD_BODY_FILL_TARGET = 0.82


@dataclass(frozen=True)
class CardSizing:
    """Measured geometry and font sizes of one cards slide."""

    rows: int
    cols: int
    card_w: int
    row_heights: Tuple[int, ...]
    title_pt: float
    body_pt: float
    after_pt: float
    heading_heights: Tuple[int, ...]
    badge_widths: Tuple[int, ...]
    space_before_pts: Tuple[float, ...]


def _text_width_pt(
    text: str,
    size: float,
    resolver: Optional["FontResolver"],
    *,
    bold: bool = True,
    is_title: bool = True,
) -> float:
    """Width of a single line of text in points, measured with the theme font."""
    plain = plain_text(text)
    font = resolver.font(size, bold=bold, is_title=is_title) if resolver and resolver.available else None
    if font is None:
        return len(plain) * size * (_BOLD_CHAR_WIDTH if bold else _AVERAGE_CHAR_WIDTH)
    return float(font.getlength(plain))


def card_badge_label(card: DeckCard, spanish: bool) -> Optional[str]:
    """Badge text: the custom one, the localized default, or None for no badge."""
    if card.badge is not None:
        return card.badge or None
    return "Recomendado" if spanish else "Recommended"


def card_badge_width(card: DeckCard, spanish: bool, resolver: Optional["FontResolver"]) -> int:
    """Width of a card badge, sized so the label never wraps."""
    if not card.highlight:
        return 0
    label = card_badge_label(card, spanish)
    if label is None:
        return 0
    scale = current_tokens().type.body_size_pt / platform_data()["type"]["body_size_pt"]
    base = int(Inches(1.18 if spanish and card.badge is None else 1.12))
    if card.badge is not None:
        base = int(Inches(0.5))
    measured = int(Pt(_text_width_pt(label, _CARD_BADGE_FONT_PT * scale, resolver) + 12.0))
    return max(base, measured)


def _card_grid_geometry(
    count: int,
    region: Tuple[int, int, int, int],
    *,
    gap_x: int = _CARD_GAP_X,
    gap_y: int = _CARD_GAP_Y,
    columns: Optional[int] = None,
) -> Tuple[int, int, int, Tuple[int, ...]]:
    """Rows, columns, card width and row heights (equal, filling the region)."""
    _, _, rw, rh = region
    rows_count, cols_count = cards_grid_dims(count, columns)
    card_w = (rw - (cols_count - 1) * gap_x) // cols_count
    usable = rh - (rows_count - 1) * gap_y
    base_h = usable // rows_count
    heights = [base_h] * rows_count
    heights[-1] = usable - base_h * (rows_count - 1)
    return rows_count, cols_count, card_w, tuple(heights)


def _card_heading_height(
    card: DeckCard,
    card_w: int,
    title_pt: float,
    badge_w: int,
    resolver: Optional["FontResolver"],
    scale: float,
    *,
    pad_x: int = _CARD_PAD_X,
    min_height_pt: float = 24.5,
) -> int:
    reserve = badge_w + int(Inches(0.08)) if badge_w else 0
    t_w_pt = max(24.0, (card_w - 2 * pad_x - reserve) / _EMU_PER_PT)
    lines = measured_lines(
        card.title, t_w_pt, title_pt * scale, resolver, bold=True, is_title=True
    )
    h_pt = max(min_height_pt, lines * title_pt * scale * _CARD_TITLE_LINE_HEIGHT + 4.0)
    return int(Pt(h_pt))


def _card_body_required_pt(
    card: DeckCard,
    card_w: int,
    body_pt: float,
    after_pt: float,
    resolver: Optional["FontResolver"],
    scale: float,
    *,
    pad_x: int = _CARD_PAD_X,
    indent_pt: float = _CARD_BODY_INDENT_PT,
) -> float:
    b_w_pt = max(24.0, (card_w - 2 * pad_x) / _EMU_PER_PT - indent_pt)
    return sum(
        measured_lines(bullet, b_w_pt, body_pt * scale, resolver)
        * body_pt
        * scale
        * _CARD_BODY_LINE_HEIGHT
        + after_pt
        for bullet in card.bullets
    )


def _card_base_sizes(rows_count: int) -> Tuple[float, float, float]:
    title_pt = CARD_TITLE_FONT_PT if rows_count == 1 else 11.5
    body_pt = CARD_BODY_FONT_PT if rows_count == 1 else 10.0
    after_pt = 4.5 if rows_count == 1 else 3.5
    return title_pt, body_pt, after_pt


def _spread_space_before_pt(
    used_pt: float, available_pt: float, gaps: int, line_pt: float
) -> float:
    """Space between bullets that lifts a short text block to ~80% of its card.

    ``line_pt`` is one body line advance plus the paragraph gap already used after
    each bullet, the most the space-before may add.
    """
    if gaps <= 0 or available_pt <= 0:
        return 0.0
    target = _CARD_BODY_FILL_TARGET * available_pt
    if used_pt >= target:
        return 0.0
    return max(0.0, min(line_pt, (target - used_pt) / gaps))


def _card_caps(scale: float) -> Tuple[float, float]:
    """Design-point caps: body 1.5x the token body, heading 1.4x the token heading."""
    tokens = current_tokens()
    body_cap = 1.5 * tokens.type.body_size_pt / scale
    heading_cap = 1.4 * tokens.type.heading_scale[0] / scale
    return body_cap, heading_cap


def _card_fit_issues(
    cards: Sequence[DeckCard],
    card_w: int,
    row_heights: Sequence[int],
    title_pt: float,
    body_pt: float,
    after_pt: float,
    badge_widths: Sequence[int],
    resolver: Optional["FontResolver"],
    scale: float,
    *,
    columns: Optional[int] = None,
) -> List[Tuple[DeckCard, str]]:
    """Cards whose text does not fit a row at the given font sizes."""
    issues: List[Tuple[DeckCard, str]] = []
    cols_count = cards_grid_dims(len(cards), columns)[1]
    for idx, card in enumerate(cards):
        row_h = row_heights[idx // cols_count]
        heading_h = _card_heading_height(card, card_w, title_pt, badge_widths[idx], resolver, scale)
        if _CARD_HEADING_TOP + heading_h + _CARD_BOTTOM_PAD > row_h:
            issues.append(
                (
                    card,
                    f"about {heading_h / _EMU_PER_PT:.0f} pt of heading in a "
                    f"{row_h / _EMU_PER_PT:.0f} pt card",
                )
            )
            continue
        body_avail = (
            row_h - _CARD_HEADING_TOP - heading_h - _CARD_HEADING_GAP - _CARD_BOTTOM_PAD
        ) / _EMU_PER_PT
        body_used = _card_body_required_pt(card, card_w, body_pt, after_pt, resolver, scale)
        gaps = len(card.bullets)
        spread = _spread_space_before_pt(
            body_used,
            max(0, body_avail),
            gaps,
            (body_pt * _CARD_BODY_LINE_HEIGHT + after_pt) * scale,
        )
        if body_used + spread * gaps > max(0, body_avail) + 0.5:
            issues.append(
                (
                    card,
                    f"about {body_used:.0f} pt of text in a {max(0, body_avail):.0f} pt card",
                )
            )
    return issues


def card_sizing(
    cards: Sequence[DeckCard],
    region: Tuple[int, int, int, int],
    spanish: bool,
    resolver: Optional["FontResolver"],
    *,
    columns: Optional[int] = None,
) -> CardSizing:
    """Fill the region with the grid at the largest font size where every card fits."""
    rows_count, cols_count, card_w, row_heights = _card_grid_geometry(
        len(cards), region, columns=columns
    )
    scale = current_tokens().type.body_size_pt / platform_data()["type"]["body_size_pt"]
    base_title, base_body, after_pt = _card_base_sizes(rows_count)
    body_cap, heading_cap = _card_caps(scale)
    badge_widths = [card_badge_width(card, spanish, resolver) for card in cards]

    max_scale = min(body_cap / base_body, heading_cap / base_title)
    max_scale = max(1.0, max_scale)
    steps = max(1, int(round((max_scale - 1.0) / _CARD_SIZE_STEP)))
    candidates = [round(max_scale - step * _CARD_SIZE_STEP, 2) for step in range(steps + 1)]
    if 1.0 not in candidates:
        candidates.append(1.0)

    chosen = 1.0
    for factor in candidates:
        title_pt = base_title * factor
        body_pt = base_body * factor
        fits = not _card_fit_issues(
            cards, card_w, row_heights, title_pt, body_pt, after_pt, badge_widths,
            resolver, scale, columns=columns,
        )
        if fits:
            chosen = factor
            break

    title_pt = min(heading_cap, base_title * chosen)
    body_pt = min(body_cap, base_body * chosen)
    heading_heights = tuple(
        _card_heading_height(card, card_w, title_pt, badge_widths[idx], resolver, scale)
        for idx, card in enumerate(cards)
    )
    space_before: List[float] = []
    for idx, card in enumerate(cards):
        row_h = row_heights[idx // cols_count]
        body_avail = (
            row_h - _CARD_HEADING_TOP - heading_heights[idx] - _CARD_HEADING_GAP - _CARD_BOTTOM_PAD
        ) / _EMU_PER_PT
        body_used = _card_body_required_pt(card, card_w, body_pt, after_pt, resolver, scale)
        gaps = len(card.bullets)
        space_before.append(
            _spread_space_before_pt(
                body_used / scale,
                body_avail / scale,
                gaps,
                body_pt * _CARD_BODY_LINE_HEIGHT + after_pt,
            )
        )
    return CardSizing(
        rows=rows_count,
        cols=cols_count,
        card_w=card_w,
        row_heights=row_heights,
        title_pt=title_pt,
        body_pt=body_pt,
        after_pt=after_pt,
        heading_heights=heading_heights,
        badge_widths=tuple(badge_widths),
        space_before_pts=tuple(space_before),
    )


def card_overflow_details(
    cards: Sequence[DeckCard],
    region: Tuple[int, int, int, int],
    spanish: bool,
    resolver: Optional["FontResolver"],
    *,
    columns: Optional[int] = None,
) -> List[Tuple[DeckCard, str]]:
    """Per-card overflow at the base size, for ``deck_text_overflow``."""
    rows_count, _, card_w, row_heights = _card_grid_geometry(
        len(cards), region, columns=columns
    )
    scale = current_tokens().type.body_size_pt / platform_data()["type"]["body_size_pt"]
    title_pt, body_pt, after_pt = _card_base_sizes(rows_count)
    badge_widths = [card_badge_width(card, spanish, resolver) for card in cards]
    return _card_fit_issues(
        cards, card_w, row_heights, title_pt, body_pt, after_pt, badge_widths,
        resolver, scale, columns=columns,
    )


def card_sizing_at_body(
    cards: Sequence[DeckCard],
    region: Tuple[int, int, int, int],
    spanish: bool,
    resolver: Optional["FontResolver"],
    body_pt: float,
    *,
    columns: Optional[int] = None,
) -> CardSizing:
    """Card grid at one fixed body size, as a condensed sheet uses it.

    Rows are drawn at the heights their content needs, so an unbalanced grid
    never clips while the measurement above still sees the same heights.
    """
    rows_count, cols_count, card_w, _ = _card_grid_geometry(
        len(cards), region, gap_x=_CONDENSED_CARD_GAP_X, gap_y=_CONDENSED_CARD_GAP_Y,
        columns=columns,
    )
    required = _condensed_card_row_heights(
        cards, region[2], body_pt, spanish, resolver, columns=columns
    )
    usable = max(0, region[3] - (rows_count - 1) * _CONDENSED_CARD_GAP_Y)
    total_required = sum(required)
    if total_required <= usable:
        # Rows never go below their measured height; spare height is shared so
        # the grid fills its panel without clipping.
        leftover = usable - total_required
        row_heights = tuple(
            height + (int(leftover * height / total_required) if total_required else 0)
            for height in required
        )
        extra = usable - sum(row_heights)
        if row_heights:
            row_heights = row_heights[:-1] + (row_heights[-1] + extra,)
    else:
        # Does not fit even at the minimum size: keep it buildable and let the
        # validator report the overflow.
        row_heights = tuple(
            int(usable * height / total_required) if total_required else 0
            for height in required
        )
    title_pt = body_pt * (CARD_TITLE_FONT_PT / CARD_BODY_FONT_PT)
    after_pt = max(2.0, body_pt * 0.35)
    badge_widths = [card_badge_width(card, spanish, resolver) for card in cards]
    heading_heights = tuple(
        _card_heading_height(
            card, card_w, title_pt, badge_widths[idx], resolver, 1.0,
            pad_x=_CONDENSED_CARD_PAD_X, min_height_pt=title_pt * 1.5,
        )
        for idx, card in enumerate(cards)
    )
    return CardSizing(
        rows=rows_count,
        cols=cols_count,
        card_w=card_w,
        row_heights=row_heights,
        title_pt=title_pt,
        body_pt=body_pt,
        after_pt=after_pt,
        heading_heights=heading_heights,
        badge_widths=tuple(badge_widths),
        space_before_pts=tuple(0.0 for _ in cards),
    )


# --- Cards footer line (R9) -------------------------------------------------

_CARDS_FOOTER_GAP_PT = 6.0
_CARDS_FOOTER_LINE = 1.28


def cards_footer_pt(body_pt: Optional[float]) -> float:
    """The footer size: the panel body size, or the full deck's card base size."""
    if body_pt is not None:
        return body_pt
    return CARD_BODY_FONT_PT * current_tokens().type.body_size_pt / platform_data()["type"]["body_size_pt"]


def cards_footer_height(
    slide: SlideData,
    width_emu: int,
    body_pt: float,
    resolver: Optional["FontResolver"],
) -> int:
    """EMU reserved under the grid for the footer line, gap included."""
    if not slide.cards_footer:
        return 0
    width_pt = max(24.0, width_emu / _EMU_PER_PT)
    lines = measured_lines(plain_text(slide.cards_footer), width_pt, body_pt, resolver)
    return int(Pt(_CARDS_FOOTER_GAP_PT + lines * body_pt * _CARDS_FOOTER_LINE))


def cards_regions(
    slide: SlideData,
    region: Tuple[int, int, int, int],
    body_pt: float,
    resolver: Optional["FontResolver"],
) -> Tuple[Tuple[int, int, int, int], Optional[Tuple[int, int, int, int]]]:
    """The grid region and the footer region under it (shared by renderer and validator)."""
    left, top, width, height = region
    footer_h = cards_footer_height(slide, width, body_pt, resolver)
    if not footer_h:
        return region, None
    gap = int(Pt(_CARDS_FOOTER_GAP_PT))
    text_h = max(0, footer_h - gap)
    grid_height = max(int(Inches(0.5)), height - footer_h)
    grid = (left, top, width, grid_height)
    footer = (left, top + grid_height + gap, width, text_h)
    return grid, footer


def _draw_cards_footer(
    pptx_slide: Any, slide: SlideData, region: Tuple[int, int, int, int], body_pt: float
) -> None:
    if not slide.cards_footer:
        return
    left, top, width, height = region
    box = pptx_slide.shapes.add_textbox(Emu(left), Emu(top), Emu(width), Emu(height))
    box.name = "Cards footer"
    _clip_text_frame(box.text_frame)
    box.text_frame.margin_left = box.text_frame.margin_right = Emu(0)
    box.text_frame.margin_top = box.text_frame.margin_bottom = Emu(0)
    box.text_frame.vertical_anchor = MSO_ANCHOR.TOP
    _fill_styled_items(
        box.text_frame,
        [BodyItem(slide.cards_footer, "paragraph")],
        size_pt=body_pt,
        color_role="text",
        bullet_role=None,
        space_after_pt=0.0,
    )


# --- Timeline phase cards, filling the space under the bars -----------------

_TIMELINE_CARD_GAP = int(Inches(0.10))
_TIMELINE_GATE_H = int(Inches(0.38))
_TIMELINE_GATE_GAP = int(Inches(0.05))
_TIMELINE_CARD_PAD = int(Inches(0.08))
_TIMELINE_CARD_BOTTOM = int(Inches(0.06))
_TIMELINE_TITLE_GAP = int(Inches(0.02))
_TIMELINE_TITLE_LINE_HEIGHT = 1.28
_TIMELINE_DETAIL_LINE_HEIGHT = 1.32
_TIMELINE_DETAIL_AFTER_PT = 3.0


@dataclass(frozen=True)
class TimelineCardSizing:
    """Measured phase-card layout under a timeline."""

    col_w: int
    panel_h: int
    gate_h: int
    title_pt: float
    detail_pt: float
    space_before_pts: Tuple[float, ...]


def _timeline_title_height(
    name: str,
    col_w: int,
    title_pt: float,
    resolver: Optional["FontResolver"],
    scale: float,
) -> int:
    inner_w_pt = max(20.0, (col_w - 2 * _TIMELINE_CARD_PAD) / _EMU_PER_PT)
    lines = measured_lines(
        name, inner_w_pt, title_pt * scale, resolver, bold=True, is_title=True
    )
    return max(
        int(Inches(0.26)),
        int(Pt(lines * title_pt * scale * _TIMELINE_TITLE_LINE_HEIGHT + 2.0)),
    )


def _timeline_detail_used_pt(
    phase: TimelinePhase,
    col_w: int,
    detail_pt: float,
    resolver: Optional["FontResolver"],
    scale: float,
) -> float:
    body_w_pt = max(
        20.0, (col_w - 2 * _TIMELINE_CARD_PAD) / _EMU_PER_PT - _CARD_BODY_INDENT_PT
    )
    return sum(
        measured_lines(item, body_w_pt, detail_pt * scale, resolver)
        * detail_pt
        * scale
        * _TIMELINE_DETAIL_LINE_HEIGHT
        + _TIMELINE_DETAIL_AFTER_PT
        for item in timeline_card_lines(phase)
    )


def _segment_rect(
    track_x: int,
    track_w: int,
    total_units: float,
    axis: TimelineAxis,
    segment,
    *,
    inset_left: int = 0,
    inset_right: int = 0,
    minimum: Optional[int] = None,
) -> Tuple[int, int]:
    """Left and width of one bar segment, in EMU, inside the axis track.

    ``segment.left``/``right`` are in axis units and already split a shared
    boundary week, so neighbouring segments never paint over each other. The
    insets leave a hair of white between them.
    """
    span = max(1e-6, float(total_units))
    open_ended = segment.open_ended or segment.end is None
    first = float(segment.left if segment.left is not None else segment.start)
    # The axis cannot draw past its trailing column; a phase that starts after a
    # gap still lands in that column, and its lane label names the real span.
    first = max(float(axis.start), min(float(axis.end + 1), first))
    left = track_x + int(track_w * (first - axis.start) / span) + inset_left
    if open_ended:
        right = track_x + track_w
    else:
        last = float(
            segment.right if segment.right is not None else segment.end + 1
        )
        last = max(first, min(float(axis.end + 1), last))
        right = track_x + int(track_w * (last - axis.start) / span) - inset_right
    if minimum is None:
        return left, max(1, right - left)
    return left, max(minimum, min(right, track_x + track_w) - left)


@dataclass(frozen=True)
class TimelineBarStyle:
    """How one renderer draws a phase bar: its text size, margins and role."""

    label_pt: float
    margin: int
    resolver: Optional["FontResolver"] = None


# The white hair between two sub-phase segments of the same bar.
_TIMELINE_SEGMENT_GAP = int(Inches(0.02))


def _draw_timeline_bar(
    pptx_slide: Any,
    phase: TimelinePhase,
    axis: TimelineAxis,
    index: int,
    *,
    track_x: int,
    track_w: int,
    bar_y: int,
    bar_h: int,
    role: str,
    style: TimelineBarStyle,
    total_units: float,
) -> None:
    """Draw a phase bar, split into its sub-phases and styled open when needed.

    A phase without sub-phases draws exactly the bar it always drew: one rounded
    rectangle in the alternating role colour, with its span inside. A phase with
    sub-phases draws one labelled segment per sub-phase, side by side and
    separated by a hair of white, alternating the two roles. An open-ended
    stretch runs to the axis end on a muted fill with a dashed outline, so it
    never reads as a finished phase.
    """
    segments = timeline_bar_segments(phase)
    other = "accent" if role == "heading" else "heading"
    for position, segment in enumerate(segments):
        open_ended = segment.open_ended or segment.end is None
        left, width = _segment_rect(
            track_x,
            track_w,
            total_units,
            axis,
            segment,
            inset_left=_TIMELINE_SEGMENT_GAP if position else 0,
            inset_right=_TIMELINE_SEGMENT_GAP if position < len(segments) - 1 else 0,
            minimum=(
                None
                if len(segments) > 1
                else int(min(Inches(0.32), track_w / max(1.0, total_units)))
            ),
        )
        if open_ended:
            fill = _blend_token_rgb(role, "canvas", 0.72)
            stroke = _token_rgb(role)
        else:
            fill = _token_rgb(role if position % 2 == 0 else other)
            stroke = None
        text_color = _token_rgb("heading" if open_ended else "on_solid")
        bar = pptx_slide.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE, Emu(left), Emu(bar_y), Emu(width), Emu(bar_h)
        )
        bar.name = (
            f"Timeline bar {index + 1}"
            if position == 0
            else f"Timeline bar {index + 1} segment {position + 1}"
        )
        bar.adjustments[0] = 0.22
        bar.fill.solid()
        bar.fill.fore_color.rgb = fill
        if stroke is None:
            bar.line.fill.background()
        else:
            bar.line.color.rgb = stroke
            bar.line.width = Pt(1.0)
            bar.line.dash_style = MSO_LINE_DASH_STYLE.DASH
        _strip_shape_effects(bar)

        # A plain bar keeps its span text as before. A segment or an open-ended
        # stretch draws its label only when it fits, down to the 8 pt floor; the
        # phase card names the sub-phase either way.
        size = style.label_pt
        if len(segments) > 1 or open_ended:
            available = max(0.0, (width - 2 * style.margin) / _EMU_PER_PT)
            if measured_width_pt(segment.label, size, style.resolver) > available:
                size = CONDENSED_MIN_FONT_PT
                if measured_width_pt(segment.label, size, style.resolver) > available:
                    continue
        frame = bar.text_frame
        frame.word_wrap = False
        frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        frame.margin_left = frame.margin_right = Emu(style.margin)
        frame.margin_top = frame.margin_bottom = Emu(0)
        frame.paragraphs[0].alignment = PP_ALIGN.CENTER
        _add_runs(
            frame.paragraphs[0],
            segment.label,
            Pt(size),
            text_color,
            bold_default=True,
            font_family=_pptx_body_font(),
        )


def _draw_open_tick(
    pptx_slide: Any,
    phase: TimelinePhase,
    axis: TimelineAxis,
    *,
    track_x: int,
    track_w: int,
    top: int,
    height: int,
    size_pt: float,
    total_units: float,
) -> None:
    """Label the trailing column an open-ended phase adds to the axis."""
    span = max(1e-6, float(total_units))
    left = track_x + int(track_w * (axis.end - axis.start + 1) / span)
    width = max(int(Inches(0.25)), track_x + track_w - left)
    box = pptx_slide.shapes.add_textbox(Emu(left), Emu(top), Emu(width), Emu(height))
    box.name = f"Timeline tick {phase.span}"
    box.text_frame.margin_left = box.text_frame.margin_right = Emu(0)
    box.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    box.text_frame.paragraphs[0].alignment = PP_ALIGN.CENTER
    _add_runs(
        box.text_frame.paragraphs[0],
        phase.span,
        Pt(size_pt),
        _token_rgb("muted"),
        bold_default=True,
        font_family=_pptx_body_font(),
    )



def timeline_card_sizing(
    phases: Sequence[TimelinePhase],
    region: Tuple[int, int, int, int],
    *,
    show_phase_title: bool,
    resolver: Optional["FontResolver"],
) -> TimelineCardSizing:
    """Fill the remaining height and grow the phase text as far as it fits."""
    _, _, rw, rh = region
    n = max(1, len(phases))
    col_w = (rw - (n - 1) * _TIMELINE_CARD_GAP) // n
    has_gates = any(phase.gate for phase in phases)
    gate_h = _TIMELINE_GATE_H
    panel_h = rh - (gate_h + _TIMELINE_GATE_GAP if has_gates else 0)
    scale = current_tokens().type.body_size_pt / platform_data()["type"]["body_size_pt"]
    body_cap, heading_cap = _card_caps(scale)
    base = TIMELINE_DETAIL_FONT_PT
    max_scale = max(1.0, min(body_cap / base, heading_cap / base))
    steps = max(1, int(round((max_scale - 1.0) / _CARD_SIZE_STEP)))
    candidates = [round(max_scale - step * _CARD_SIZE_STEP, 2) for step in range(steps + 1)]
    if 1.0 not in candidates:
        candidates.append(1.0)

    def fits(factor: float) -> bool:
        return not _timeline_card_issues(
            phases, col_w, panel_h, show_phase_title, base * factor, base * factor, resolver, scale
        )

    chosen = 1.0
    for factor in candidates:
        if fits(factor):
            chosen = factor
            break
    title_pt = detail_pt = base * chosen
    space_before: List[float] = []
    for phase in phases:
        title_h = (
            _timeline_title_height(phase.name, col_w, title_pt, resolver, scale)
            if show_phase_title
            else 0
        )
        inner = _TIMELINE_CARD_PAD + title_h + (_TIMELINE_TITLE_GAP if show_phase_title else 0)
        available = (panel_h - inner - _TIMELINE_CARD_BOTTOM) / _EMU_PER_PT
        used = _timeline_detail_used_pt(phase, col_w, detail_pt, resolver, scale)
        gaps = len(timeline_card_lines(phase))
        spread = _spread_space_before_pt(
            used,
            available,
            gaps,
            (detail_pt * _TIMELINE_DETAIL_LINE_HEIGHT + _TIMELINE_DETAIL_AFTER_PT) * scale,
        )
        space_before.append(spread / scale)
    return TimelineCardSizing(
        col_w=col_w,
        panel_h=panel_h,
        gate_h=gate_h,
        title_pt=title_pt,
        detail_pt=detail_pt,
        space_before_pts=tuple(space_before),
    )


def _timeline_card_issues(
    phases: Sequence[TimelinePhase],
    col_w: int,
    panel_h: int,
    show_phase_title: bool,
    title_pt: float,
    detail_pt: float,
    resolver: Optional["FontResolver"],
    scale: float,
) -> List[str]:
    issues: List[str] = []
    for phase in phases:
        in_card = _TIMELINE_CARD_PAD
        if show_phase_title:
            in_card += _timeline_title_height(phase.name, col_w, title_pt, resolver, scale)
            in_card += _TIMELINE_TITLE_GAP
        available = (panel_h - in_card - _TIMELINE_CARD_BOTTOM) / _EMU_PER_PT
        used = _timeline_detail_used_pt(phase, col_w, detail_pt, resolver, scale)
        gaps = len(timeline_card_lines(phase))
        spread = _spread_space_before_pt(
            used,
            available,
            gaps,
            (detail_pt * _TIMELINE_DETAIL_LINE_HEIGHT + _TIMELINE_DETAIL_AFTER_PT) * scale,
        )
        if used + spread * gaps > max(0, available) + 0.5:
            issues.append(phase.name)
    return issues


# --- Condensed sheets: the measurement shared by renderer and validator -----

_CONDENSED_AXIS_H = int(Inches(0.20))
_CONDENSED_TIMELINE_GAP = int(Inches(0.08))
_CONDENSED_CARD_PAD = int(Inches(0.06))
_CONDENSED_CARD_BOTTOM = int(Inches(0.04))
_CONDENSED_GATE_H = int(Inches(0.26))
_CONDENSED_GATE_GAP = int(Inches(0.03))
_CONDENSED_CHEVRON_PAD_PT = 10.0
_CONDENSED_CELL_MARGIN_PT = 7.2
# A hair of slack so a word that measures exactly to the cell width never
# breaks inside itself in the PDF/PPTX renderer.
_CONDENSED_WORD_SAFETY_PT = 0.75
# LibreOffice lays a word out slightly wider than Pillow measures it; give every
# word this much headroom (2 %) so it never splits in the drawn table.
_CONDENSED_WORD_HEADROOM = 1.02
# Chevron text frames: the first (pentagon) has a small left inset, the rest
# need room for the arrow. Right inset is the same for every chevron.
_CONDENSED_CHEVRON_LEFT_EMU = int(Inches(0.20))
_CONDENSED_CHEVRON_FIRST_LEFT_EMU = int(Inches(0.10))
_CONDENSED_CHEVRON_RIGHT_EMU = int(Inches(0.14))


def _condensed_chevron_margins(index: int) -> int:
    left = (
        _CONDENSED_CHEVRON_FIRST_LEFT_EMU if index == 0 else _CONDENSED_CHEVRON_LEFT_EMU
    )
    return left + _CONDENSED_CHEVRON_RIGHT_EMU


SHEET_TITLE_MAX_PT = 22.0
SHEET_TITLE_MIN_PT = 18.0
_SHEET_TITLE_SIZES = (22.0, 21.0, 20.0, 19.0, 18.0)
_SHEET_TITLE_LINE = 1.15
_SHEET_TOP_MARGIN = int(Inches(0.26))
_SHEET_BODY_GAP = int(Inches(0.07))
_SHEET_KICKER_GAP = int(Inches(0.02))
_SHEET_RIBBON_GAP = int(Inches(0.04))
_SHEET_BOTTOM_MARGIN = int(Inches(0.45))
_SHEET_FOOTER_GAP = int(Inches(0.05))


@dataclass(frozen=True)
class SheetGeometry:
    """Kicker, title, ribbon and body regions of one condensed sheet."""

    kicker: Tuple[int, int, int, int]
    title: Tuple[int, int, int, int]
    title_pt: float
    ribbon: Tuple[int, int, int, int]
    body: Tuple[int, int, int, int]


def condensed_sheet_geometry(
    prs: Any,
    title: str,
    kicker: str,
    resolver: Optional["FontResolver"],
    *,
    font_scale: float = 1.0,
    steps: Sequence[str] = (),
    show_ribbon: bool = False,
) -> SheetGeometry:
    """Measure the sheet header (and step ribbon) and return the body region under it.

    The title is measured (one or two lines) instead of trusting the placeholder
    box, so the body starts right below it and reaches the content-slide footer
    line. A section with ``Steps:`` reserves the ribbon height measured by
    ``deck_ribbon.ribbon_height`` at the same width. The renderer and the
    validator both call this function.
    """
    layout = find_layout(prs, "content")
    boxes = [p for p in content_placeholders(layout) if not is_picture_placeholder(p)]
    if boxes:
        left = boxes[0].left
        width = boxes[0].width
    else:
        left = int(prs.slide_width * 0.08)
        width = int(prs.slide_width * 0.84)
    # Condensed sheets have no footer of their own: run the body down to the
    # bottom margin, but stop above any footer/slide-number placeholder.
    bottom = prs.slide_height - _SHEET_BOTTOM_MARGIN
    footer_tops = [
        placeholder.top
        for placeholder in layout.placeholders
        if placeholder.placeholder_format.type in _FOOTER_TYPES
        and placeholder.top is not None
    ]
    if footer_tops:
        bottom = min(bottom, min(footer_tops) - _SHEET_FOOTER_GAP)
    title_shape = next(
        (
            placeholder
            for placeholder in layout.placeholders
            if placeholder.placeholder_format.type
            in (PP_PLACEHOLDER.TITLE, PP_PLACEHOLDER.CENTER_TITLE)
        ),
        None,
    )
    top = title_shape.top if title_shape is not None and title_shape.top is not None else _SHEET_TOP_MARGIN
    width_pt = max(24.0, width / _EMU_PER_PT)

    kicker_h = 0
    if kicker:
        lines = measured_lines(
            kicker, width_pt, KICKER_FONT_PT * font_scale, resolver, bold=True
        )
        kicker_h = int(Pt(lines * KICKER_FONT_PT * font_scale * 1.15 + 1.0))
    title_h = 0
    title_size = SHEET_TITLE_MAX_PT
    if title:
        title_lines = None
        for candidate in _SHEET_TITLE_SIZES:
            lines = measured_lines(
                title,
                width_pt,
                candidate * font_scale,
                resolver,
                bold=True,
                is_title=True,
            )
            title_size = candidate
            if lines <= 1:
                title_lines = lines
                break
            title_lines = lines
        assert title_lines is not None
        title_h = int(
            Pt(title_lines * title_size * font_scale * _SHEET_TITLE_LINE + 1.0)
        )

    y = top
    kicker_region = (left, y, width, kicker_h)
    y += kicker_h + (_SHEET_KICKER_GAP if kicker else 0)
    title_region = (left, y, width, title_h)
    y += title_h + _SHEET_BODY_GAP

    ribbon_h = 0
    if show_ribbon and steps:
        from docforge.renderers.deck_ribbon import ribbon_height

        ribbon_h = ribbon_height(
            list(steps),
            width,
            resolver,
            font_scale=font_scale,
            compact=True,
        )
    ribbon_region = (left, y, width, ribbon_h)
    y += ribbon_h + (_SHEET_RIBBON_GAP if ribbon_h else 0)

    body_h = max(int(Inches(1.0)), bottom - y)
    return SheetGeometry(
        kicker=kicker_region,
        title=title_region,
        title_pt=title_size,
        ribbon=ribbon_region,
        body=(left, y, width, body_h),
    )


def condensed_heading_height(
    heading: Optional[str],
    width_emu: int,
    body_pt: float,
    resolver: Optional["FontResolver"],
) -> int:
    """Height of one panel heading line (and its accent rule) at ``body_pt``."""
    if not heading:
        return 0
    heading_pt = body_pt * _CONDENSED_HEADING_RATIO
    width_pt = max(24.0, width_emu / _EMU_PER_PT)
    lines = measured_lines(heading, width_pt, heading_pt, resolver, bold=True, is_title=True)
    return int(Pt(lines * heading_pt * _CONDENSED_HEADING_LINE + _CONDENSED_HEADING_GAP_PT + 4.0))


def _condensed_text_required(
    items: Sequence[BodyItem], width_emu: int, body_pt: float, resolver: Optional["FontResolver"]
) -> int:
    width_pt = max(20.0, width_emu / _EMU_PER_PT)
    used = 0.0
    for item in items:
        indent = (18.0 + 18.0 * item.level) if item.kind != "paragraph" else 0.0
        lines = measured_lines(item.text, max(16.0, width_pt - indent), body_pt, resolver)
        used += lines * body_pt * _CONDENSED_TEXT_LINE + _CONDENSED_TEXT_AFTER_PT
    return int(Pt(max(body_pt * 1.4, used)))


def _condensed_card_row_heights(
    cards: Sequence[DeckCard],
    width_emu: int,
    body_pt: float,
    spanish: bool,
    resolver: Optional["FontResolver"],
    *,
    columns: Optional[int] = None,
) -> List[int]:
    """Required height of every card row at one size (the renderer uses these too)."""
    if not cards:
        return []
    rows_count, cols_count = cards_grid_dims(len(cards), columns)
    card_w = (width_emu - (cols_count - 1) * _CONDENSED_CARD_GAP_X) // cols_count
    title_pt = body_pt * (CARD_TITLE_FONT_PT / CARD_BODY_FONT_PT)
    after_pt = max(2.0, body_pt * 0.35)
    row_heights: List[int] = []
    for row in range(rows_count):
        row_cards = cards[row * cols_count : (row + 1) * cols_count]
        required = 0
        for card in row_cards:
            badge_w = card_badge_width(card, spanish, resolver)
            heading_h = _card_heading_height(
                card, card_w, title_pt, badge_w, resolver, 1.0,
                pad_x=_CONDENSED_CARD_PAD_X, min_height_pt=title_pt * 1.5,
            )
            body_h = int(
                Pt(_card_body_required_pt(
                    card, card_w, body_pt, after_pt, resolver, 1.0,
                    pad_x=_CONDENSED_CARD_PAD_X,
                    indent_pt=_condensed_card_indent_pt(body_pt),
                ))
            )
            required = max(
                required,
                _CONDENSED_CARD_HEADING_TOP + heading_h
                + _condensed_card_heading_gap(body_pt) + body_h
                + _CONDENSED_CARD_BOTTOM_PAD,
            )
        row_heights.append(required)
    return row_heights


def _condensed_cards_required(
    cards: Sequence[DeckCard],
    width_emu: int,
    body_pt: float,
    spanish: bool,
    resolver: Optional["FontResolver"],
    *,
    columns: Optional[int] = None,
) -> int:
    if not cards:
        return 0
    row_heights = _condensed_card_row_heights(
        cards, width_emu, body_pt, spanish, resolver, columns=columns
    )
    return sum(row_heights) + (len(row_heights) - 1) * _CONDENSED_CARD_GAP_Y


def _condensed_table_layout(
    rows: Sequence[Sequence[str]],
    width_emu: int,
    body_pt: float,
    resolver: Optional["FontResolver"],
    *,
    comparison: bool = False,
) -> Tuple[List[int], List[int], bool]:
    """Column widths (EMU), row heights (EMU) and whether every word fits.

    Columns are at least as wide as their longest word at this size plus cell
    margins; the extra comes from the columns with the most slack. When even
    that cannot fit, ``fits`` is false so the sheet tries a smaller size.
    """
    if not rows:
        return [], [], True
    columns = max(len(row) for row in rows)
    total_pt = width_emu / _EMU_PER_PT
    base_widths = calculate_column_widths(
        [list(row) for row in rows], columns, total_pt
    )

    minimums: List[float] = []
    for column in range(columns):
        longest = 0.0
        for row_index, row in enumerate(rows):
            cell = row[column] if column < len(row) else ""
            is_header = comparison and row_index == 0
            bold = comparison and (row_index == 0 or column == 0)
            for word in plain_text(cell).split():
                # The header row is drawn bold in the display font; the first
                # column bold in the body font.
                longest = max(
                    longest,
                    exact_width_pt(
                        word, body_pt, resolver, bold=bold, is_title=is_header
                    ),
                )
        minimums.append(
            longest * _CONDENSED_WORD_HEADROOM
            + 2 * _CONDENSED_CELL_MARGIN_PT
            + _CONDENSED_WORD_SAFETY_PT
        )

    fits = sum(minimums) <= total_pt
    if fits:
        widths = [max(base_widths[index], minimums[index]) for index in range(columns)]
        excess = [widths[index] - minimums[index] for index in range(columns)]
        overflow = sum(widths) - total_pt
        total_excess = sum(excess)
        if overflow > 1e-9 and total_excess > 1e-9:
            factor = max(0.0, (total_excess - overflow) / total_excess)
            widths = [
                minimums[index] + excess[index] * factor for index in range(columns)
            ]
    else:
        # No size can keep whole words at this width: split as a last resort.
        widths = list(base_widths)

    col_widths = [int(round(width * _EMU_PER_PT)) for width in widths]
    if fits:
        # Rounding must never leave a column narrower than its longest word.
        minimum_emu = [
            int(math.ceil(minimum * _EMU_PER_PT)) for minimum in minimums
        ]
        for index in range(columns):
            col_widths[index] = max(col_widths[index], minimum_emu[index])
        overflow = sum(col_widths) - width_emu
        while overflow > 0:
            donors = sorted(
                range(columns),
                key=lambda index: col_widths[index] - minimum_emu[index],
                reverse=True,
            )
            reduced = False
            for index in donors:
                slack = col_widths[index] - minimum_emu[index]
                if slack <= 0:
                    continue
                take = min(slack, overflow)
                col_widths[index] -= take
                overflow -= take
                reduced = True
                if overflow <= 0:
                    break
            if not reduced:
                break
    if col_widths:
        difference = width_emu - sum(col_widths)
        if difference >= 0 or not fits:
            col_widths[-1] += difference

    heights: List[int] = []
    for row_index, row in enumerate(rows):
        is_header = comparison and row_index == 0
        lines = max(
            measured_lines(
                cell,
                col_widths[column] / _EMU_PER_PT - _CONDENSED_CELL_MARGIN_PT,
                body_pt,
                resolver,
                bold=is_header or (comparison and column == 0),
                is_title=is_header,
            )
            for column, cell in enumerate(row)
            if column < len(col_widths)
        )
        heights.append(int(Pt(lines * body_pt * 1.28 + 2 * _CONDENSED_CELL_MARGIN_PT)))
    return col_widths, heights, fits


def _condensed_table_row_heights(
    rows: Sequence[Sequence[str]],
    width_emu: int,
    body_pt: float,
    resolver: Optional["FontResolver"],
    *,
    comparison: bool = False,
) -> List[int]:
    """One EMU height per row, sized to the wrapped text of its tallest cell."""
    return _condensed_table_layout(
        rows, width_emu, body_pt, resolver, comparison=comparison
    )[1]


def _condensed_table_required(
    rows: Sequence[Sequence[str]],
    width_emu: int,
    body_pt: float,
    resolver: Optional["FontResolver"],
    *,
    comparison: bool = False,
) -> int:
    return sum(
        _condensed_table_row_heights(
            rows, width_emu, body_pt, resolver, comparison=comparison
        )
    )


def _condensed_diagram_required(slide: SlideData, width_emu: int) -> int:
    """The panel height a diagram needs at this width, by its own aspect ratio."""
    if not slide.diagram_source:
        return _CONDENSED_MIN_DIAGRAM
    try:
        scene = build_scene(
            parse_diagram(slide.diagram_source),
            caption=False,
            style=getattr(slide, "diagram_style", None) or None,
            region=(
                width_emu / _EMU_PER_PT,
                width_emu / _EMU_PER_PT * 0.45,
            ),
        )
    except Exception:  # noqa: BLE001 - diagram checks report the syntax problem
        return _CONDENSED_MIN_DIAGRAM
    if scene.width <= 0 or scene.height <= 0:
        return _CONDENSED_MIN_DIAGRAM
    width_pt = width_emu / _EMU_PER_PT
    # The scene keeps its aspect and is never scaled up past its natural size:
    # at this width it needs this height, whatever the panel later offers. A
    # fixed minimum measured taller than the drawing and left a blank band
    # above the figure.
    height_pt = scene.height * min(1.0, width_pt / scene.width)
    return int(Pt(height_pt + _CONDENSED_DIAGRAM_PAD_PT))


def diagram_draw_region(
    scene: Any, region: Tuple[int, int, int, int]
) -> Tuple[int, int, int, int]:
    """The top-aligned part of a region that a scene fills at its own aspect.

    The scene is never stretched: when the region is taller than the diagram's
    natural height at the region width, the spare height stays below the figure.
    """
    if scene.width <= 0 or scene.height <= 0:
        return region
    scale = fit_scale(scene, region)
    used = max(1, int(Pt(scene.height * scale)))
    return (region[0], region[1], region[2], min(region[3], used))


def _condensed_columns_required(
    slide: SlideData, width_emu: int, body_pt: float, resolver: Optional["FontResolver"]
) -> int:
    left, right = slide.two_columns()
    gap = int(Inches(0.24))
    column_width = max(int(Inches(0.5)), (width_emu - gap) // 2)
    return max(
        _condensed_text_required(left, column_width, body_pt, resolver),
        _condensed_text_required(right, column_width, body_pt, resolver),
    )


def _condensed_gate_height(
    phase: TimelinePhase,
    col_w: int,
    body_pt: float,
    resolver: Optional["FontResolver"],
) -> int:
    """The gate text box height at one column width, with its real margins."""
    if not phase.gate:
        return 0
    gate_w_pt = max(int(Inches(0.3)), col_w - int(Inches(0.32))) / _EMU_PER_PT
    gate_pt = max(CONDENSED_MIN_FONT_PT, body_pt * 0.9)
    lines = measured_lines(phase.gate, gate_w_pt, gate_pt, resolver, bold=True)
    return max(_CONDENSED_GATE_H, int(Pt(lines * gate_pt * 1.2 + 2.0)))


def _condensed_timeline_cards_required(
    phases: Sequence[TimelinePhase],
    width_emu: int,
    body_pt: float,
    resolver: Optional["FontResolver"],
    *,
    show_phase_title: bool,
    has_gates: bool,
) -> int:
    count = max(1, len(phases))
    col_w = (width_emu - (count - 1) * _TIMELINE_CARD_GAP) // count
    inner_w_pt = max(20.0, (col_w - 2 * _CONDENSED_CARD_PAD) / _EMU_PER_PT)
    required = 0
    for phase in phases:
        height = _CONDENSED_CARD_PAD
        if show_phase_title:
            title_lines = measured_lines(
                phase.name, inner_w_pt, body_pt * 1.1, resolver, bold=True, is_title=True
            )
            height += int(Pt(title_lines * body_pt * 1.1 * 1.25 + 2.0))
        used = 0.0
        for item in timeline_card_lines(phase):
            lines = measured_lines(
                item,
                max(16.0, inner_w_pt - _condensed_card_indent_pt(body_pt)),
                body_pt,
                resolver,
            )
            used += lines * body_pt * 1.32 + 2.5
        height += int(Pt(used)) + _CONDENSED_CARD_BOTTOM
        required = max(required, height)
    if has_gates:
        gate_h = max(
            (_condensed_gate_height(phase, col_w, body_pt, resolver) for phase in phases),
            default=0,
        )
        required += gate_h + _CONDENSED_GATE_GAP
    return required


def _condensed_timeline_required(
    slide: SlideData, width_emu: int, body_pt: float, resolver: Optional["FontResolver"]
) -> int:
    phases = slide.timeline_phases
    if not phases:
        return 0
    count = len(phases)
    has_details = any(timeline_card_lines(phase) for phase in phases)
    has_gates = any(phase.gate for phase in phases)
    if slide.timeline_axis is not None:
        gutter_w_pt = max(20.0, (width_emu * 0.22 - int(Inches(0.1))) / _EMU_PER_PT)
        label_lines = max(
            measured_lines(
                f"{phase.name}  {phase.span}", gutter_w_pt, body_pt, resolver, bold=True
            )
            for phase in phases
        )
        lane_h = max(
            int(Pt(body_pt * 1.7)),
            int(Pt(label_lines * body_pt * 1.12 + 2.0)),
        )
        total = _CONDENSED_AXIS_H + int(Inches(0.04)) + lane_h * count
        if has_details or has_gates:
            total += _CONDENSED_TIMELINE_GAP + _condensed_timeline_cards_required(
                phases, width_emu, body_pt, resolver,
                show_phase_title=True, has_gates=has_gates,
            )
        return total
    gap = int(Inches(0.10))
    col_w = (width_emu - (count - 1) * gap) // count
    chevron = max(
        int(Pt(
            (
                measured_lines(
                    phase.name,
                    max(20.0, (col_w - _condensed_chevron_margins(index)) / _EMU_PER_PT),
                    body_pt,
                    resolver,
                    bold=True,
                )
                + measured_lines(
                    phase.span,
                    max(20.0, (col_w - _condensed_chevron_margins(index)) / _EMU_PER_PT),
                    body_pt,
                    resolver,
                )
            ) * body_pt * 1.2
            + _CONDENSED_CHEVRON_PAD_PT
        ))
        for index, phase in enumerate(phases)
    )
    total = max(int(Inches(0.5)), chevron)
    if has_details or has_gates:
        total += int(Inches(0.10)) + _condensed_timeline_cards_required(
            phases, width_emu, body_pt, resolver,
            show_phase_title=False, has_gates=has_gates,
        )
    return total


def _condensed_source_text(slide: SlideData, spanish: bool) -> Optional[str]:
    if not slide.source_citation:
        return None
    label = "Fuente" if spanish else "Source"
    return f"{label}: {slide.source_citation}"


def condensed_source_height(
    slide: SlideData,
    width_emu: int,
    spanish: bool,
    resolver: Optional["FontResolver"],
) -> int:
    """EMU reserved at the bottom of a panel for its ``Source:`` line."""
    text = _condensed_source_text(slide, spanish)
    if text is None:
        return 0
    width_pt = max(20.0, width_emu / _EMU_PER_PT)
    lines = measured_lines(text, width_pt, _CONDENSED_SOURCE_PT, resolver)
    return int(Pt(lines * _CONDENSED_SOURCE_PT * 1.2 + 2.0)) + _CONDENSED_SOURCE_GAP


def condensed_lead_items(slide: SlideData) -> List[BodyItem]:
    """The text a panel draws above a table, chart or diagram."""
    if content_primary_kind(slide) is None or not slide.body:
        return []
    lead_items, _trailing = split_content_lead(slide)
    return list(lead_items)


def condensed_trailing_items(slide: SlideData) -> List[BodyItem]:
    """The text a panel draws under a table, chart or diagram."""
    if content_primary_kind(slide) is None or not slide.body:
        return []
    _lead, trailing = split_content_lead(slide)
    return list(trailing)


def condensed_lead_height(
    slide: SlideData,
    width_emu: int,
    body_pt: float,
    resolver: Optional["FontResolver"],
) -> int:
    items = condensed_lead_items(slide)
    if not items:
        return 0
    return _condensed_text_required(items, width_emu, body_pt, resolver) + _CONDENSED_LEAD_GAP


def condensed_trailing_height(
    slide: SlideData,
    width_emu: int,
    body_pt: float,
    resolver: Optional["FontResolver"],
) -> int:
    items = condensed_trailing_items(slide)
    if not items:
        return 0
    return _condensed_text_required(items, width_emu, body_pt, resolver) + _CONDENSED_LEAD_GAP


@dataclass(frozen=True)
class CondensedPanelRegions:
    """Lead, figure, trailing and source regions inside one condensed panel."""

    lead: Optional[Tuple[int, int, int, int]]
    primary: Tuple[int, int, int, int]
    source: Optional[Tuple[int, int, int, int]]
    lead_items: Tuple[BodyItem, ...]
    trailing: Optional[Tuple[int, int, int, int]]
    trailing_items: Tuple[BodyItem, ...]


def condensed_panel_regions(
    slide: SlideData,
    region: Tuple[int, int, int, int],
    body_pt: float,
    spanish: bool,
    resolver: Optional["FontResolver"],
) -> CondensedPanelRegions:
    """Split a panel's content region into lead, primary, trailing and source regions."""
    left, top, width, height = region
    lead_items = condensed_lead_items(slide)
    trailing_items = condensed_trailing_items(slide)
    lead_h = condensed_lead_height(slide, width, body_pt, resolver) if lead_items else 0
    trailing_h = (
        condensed_trailing_height(slide, width, body_pt, resolver)
        if trailing_items
        else 0
    )
    source_h = condensed_source_height(slide, width, spanish, resolver)
    primary_h = max(int(Inches(0.2)), height - lead_h - trailing_h - source_h)
    lead_region = (left, top, width, lead_h) if lead_items else None
    primary_top = top + lead_h
    primary_region = (left, primary_top, width, primary_h)
    trailing_region = (
        (left, primary_top + primary_h, width, trailing_h) if trailing_items else None
    )
    source_region = (
        (left, primary_top + primary_h + trailing_h, width, source_h)
        if source_h
        else None
    )
    return CondensedPanelRegions(
        lead=lead_region,
        primary=primary_region,
        source=source_region,
        lead_items=tuple(lead_items),
        trailing=trailing_region,
        trailing_items=tuple(trailing_items),
    )


def condensed_panel_measure(
    slide: SlideData,
    width_emu: int,
    body_pt: float,
    spanish: bool,
    resolver: Optional["FontResolver"],
) -> PanelMeasure:
    """Required panel height at one width and body size (renderer == validator)."""
    content_width = max(int(Inches(0.5)), width_emu - 2 * PANEL_PAD_EMU)
    heading = condensed_panel_heading(slide)
    heading_h = condensed_heading_height(heading, content_width, body_pt, resolver)
    lead_h = condensed_lead_height(
        slide, content_width, body_pt, resolver
    ) if condensed_lead_items(slide) else 0
    trailing_h = condensed_trailing_height(
        slide, content_width, body_pt, resolver
    ) if condensed_trailing_items(slide) else 0
    source_h = condensed_source_height(slide, content_width, spanish, resolver)
    fits = True

    if slide.layout == "cards":
        content_h = _condensed_cards_required(
            slide.cards, content_width, body_pt, spanish, resolver,
            columns=slide.cards_columns,
        ) + cards_footer_height(slide, content_width, body_pt, resolver)
    elif slide.layout == "timeline":
        content_h = _condensed_timeline_required(slide, content_width, body_pt, resolver)
    elif slide.layout == "two-column":
        content_h = _condensed_columns_required(slide, content_width, body_pt, resolver)
    elif slide.layout == "comparison":
        _, heights, fits = _condensed_table_layout(
            slide.table_rows, content_width, body_pt, resolver, comparison=True
        )
        content_h = sum(heights)
    elif slide.layout == "image":
        content_h = _CONDENSED_MIN_IMAGE
    elif slide.has_diagram:
        content_h = lead_h + trailing_h + _condensed_diagram_required(slide, content_width)
    elif slide.chart_type and slide.table_rows:
        content_h = lead_h + trailing_h + _CONDENSED_MIN_CHART
    elif slide.table_rows:
        _, heights, fits = _condensed_table_layout(
            slide.table_rows, content_width, body_pt, resolver
        )
        content_h = lead_h + trailing_h + sum(heights)
    else:
        content_h = _condensed_text_required(slide.body, content_width, body_pt, resolver)

    return PanelMeasure(
        required=2 * PANEL_PAD_EMU + heading_h + content_h + source_h,
        heading_height=heading_h,
        content_height=content_h + source_h,
        fits=fits,
    )
# Public names for sibling renderer modules such as deck_ribbon (the underscore
# names stay private to this module).
token_rgb = _token_rgb
add_runs = _add_runs
strip_shape_effects = _strip_shape_effects
pptx_body_font = _pptx_body_font
pptx_display_font = _pptx_display_font


class PptxRenderer(BaseRenderer):
    """Renders presentation Markdown into PowerPoint (.pptx) slides."""

    @property
    def target_format(self) -> str:
        return "pptx"

    @document_brand
    def render(self, ir: DocumentIR, output_path: Path, template_dir: Path) -> RenderResult:
        try:
            full_result = self._render_variant(ir, output_path, variant="full")
            if not full_result.success:
                return full_result

            variants = deck_variants(ir.frontmatter)
            for name in ("share", "condensed", "condensed-share"):
                companion = variant_artifact_path(output_path, name)
                if name in variants:
                    result = self._render_variant(ir, companion, variant=name)
                    if not result.success:
                        return result
                else:
                    if companion.is_file():
                        companion.unlink()
                    clear_previews(output_path.parent, companion.stem)
            return full_result
        except Exception as exc:  # noqa: BLE001 - reported to the user as a failed format
            return RenderResult(format="pptx", success=False, output_path=output_path, error_message=f"Failed to render PPTX: {exc}")

    def render_variant(
        self,
        ir: DocumentIR,
        output_path: Path,
        *,
        variant: str = "full",
    ) -> RenderResult:
        """Render a single deck variant ('full', 'share' or condensed) with resolved tokens."""
        try:
            tokens = resolve_tokens(ir.frontmatter, draft=ir.source_file)
            with using_tokens(tokens):
                return self._render_variant(ir, output_path, variant=variant)
        except TokenError as error:
            return RenderResult(
                format=self.target_format,
                success=False,
                output_path=output_path,
                error_message=str(error),
            )
        except Exception as exc:  # noqa: BLE001
            return RenderResult(
                format=self.target_format,
                success=False,
                output_path=output_path,
                error_message=f"Failed to render PPTX: {exc}",
            )

    def _render_variant(
        self,
        ir: DocumentIR,
        output_path: Path,
        *,
        variant: str = "full",
    ) -> RenderResult:
        profile = profile_for(ir)
        draft_dir = ir.source_file.parent if ir.source_file else Path.cwd()
        root = find_project_root(draft_dir) if ir.source_file else None

        prs = open_base_presentation(profile, root)
        from docforge.design.office import apply_pptx_tokens
        apply_pptx_tokens(prs, current_tokens())
        self.diagram_style = ir.frontmatter.diagram_style
        self.icon_theme = ir.frontmatter.icon_theme
        for position in range(len(prs.slides) - 1, -1, -1):
            prs.part.drop_rel(prs.slides._sldIdLst[position].rId)
            del prs.slides._sldIdLst[position]

        parsed_slides = parse_deck_slides(
            deck_markdown(ir, root), line_offset=ir.body_line_offset
        )
        slides = prepare_variant_slides(parsed_slides, variant)
        spanish = is_spanish(ir.frontmatter)
        resolver = FontResolver(prs)
        items = group_condensed_sheets(slides) if variant.startswith("condensed") else list(slides)
        for item in items:
            if isinstance(item, CondensedSheet):
                self._render_condensed_sheet(
                    prs, item, draft_dir, root or draft_dir, spanish, resolver, ir
                )
            else:
                self._render_slide(
                    prs, item, draft_dir, root or draft_dir, spanish, resolver, ir
                )

        date = draft_date(ir)
        self._set_metadata(prs, ir, date, profile)
        _save_deterministic_pptx(prs, output_path, date)
        finalize_office_package(
            output_path,
            kind="pptx",
            application=ir.frontmatter.application,
            remove_thumbnail=True,
        )
        return RenderResult(format="pptx", success=True, output_path=output_path, page_count=len(prs.slides))

    @staticmethod
    def _set_metadata(prs: Any, ir: DocumentIR, date: datetime, profile: DocumentProfile) -> None:
        author = document_author(ir.frontmatter, profile)
        core = prs.core_properties
        core.author = author
        core.last_modified_by = author
        core.title = document_display_title(ir.frontmatter, profile)
        core.language = language_tag(ir.frontmatter.language)
        core.created = date
        core.modified = date
        core.revision = 1
        clean_core_properties(core)

    def _render_slide(
        self,
        prs: Any,
        slide: SlideData,
        draft_dir: Path,
        root: Path,
        spanish: bool,
        resolver: Optional[FontResolver] = None,
        ir: Optional[DocumentIR] = None,
    ) -> None:
        slide_layout = find_layout(prs, slide.layout)
        pptx_slide = prs.slides.add_slide(slide_layout)

        effective_title = slide.title
        if not effective_title and (slide.layout == "appendix" or slide.has_appendix_index):
            effective_title = "Anexo" if spanish else "Appendix"

        effective_kicker = slide.kicker
        if (
            not effective_kicker
            and slide.layout == "appendix"
            and effective_title
            and plain_text(effective_title).strip().casefold()
            not in {"appendix", "anexo", "appendices", "anexos"}
        ):
            effective_kicker = "Anexo" if spanish else "Appendix"

        title_shape = pptx_slide.shapes.title
        if slide.layout == "appendix":
            self._render_appendix_divider(
                prs,
                pptx_slide,
                slide_layout,
                title_shape,
                slide,
                effective_title,
                effective_kicker,
                resolver,
            )
            if slide.notes:
                pptx_slide.notes_slide.notes_text_frame.text = plain_text(slide.notes)
            if slide.source_citation:
                self._render_source(
                    prs,
                    pptx_slide,
                    slide.source_citation,
                    spanish,
                    narrow=bool(slide.appendix_label),
                )
            for placeholder in content_placeholders(pptx_slide):
                if is_picture_placeholder(placeholder) or not placeholder.text_frame.text.strip():
                    placeholder._element.getparent().remove(placeholder._element)
            return

        if slide.layout in ("title", "closing", "section"):
            self._render_hero_slide(
                prs, pptx_slide, slide, title_shape, effective_title, effective_kicker,
                spanish, ir, resolver,
            )
            if slide.notes:
                pptx_slide.notes_slide.notes_text_frame.text = plain_text(slide.notes)
            if slide.source_citation:
                self._render_source(prs, pptx_slide, slide.source_citation, spanish)
            for placeholder in content_placeholders(pptx_slide):
                placeholder._element.getparent().remove(placeholder._element)
            return

        if effective_kicker:
            self._render_kicker(prs, pptx_slide, slide_layout, title_shape, slide.layout, effective_kicker)

        if title_shape is not None and effective_title:
            title_shape.text_frame.word_wrap = True
            _add_runs(title_shape.text_frame.paragraphs[0], effective_title)
        elif title_shape is not None:
            title_shape._element.getparent().remove(title_shape._element)
        elif effective_title:
            top_frac = 0.085 if effective_kicker else 0.05
            box = self._textbox(prs, pptx_slide, 0.07, top_frac, 0.86, 0.14)
            _set_text(box, effective_title)

        if slide.notes:
            pptx_slide.notes_slide.notes_text_frame.text = plain_text(slide.notes)

        placeholders = content_placeholders(pptx_slide)
        text_boxes = [p for p in placeholders if not is_picture_placeholder(p)]

        if slide.layout == "two-column":
            self._render_columns(prs, pptx_slide, slide, text_boxes)
        elif slide.layout == "image":
            self._render_image_slide(prs, pptx_slide, slide, placeholders, text_boxes, draft_dir, root)
        elif slide.layout == "timeline":
            region = body_region(prs, text_boxes[0] if text_boxes else None)
            self._render_timeline(pptx_slide, slide, region, spanish, resolver)
        elif slide.layout == "cards":
            region = body_region(prs, text_boxes[0] if text_boxes else None)
            self._render_cards(pptx_slide, slide, region, spanish, resolver)
        elif slide.layout == "comparison":
            region = body_region(prs, text_boxes[0] if text_boxes else None)
            self._render_comparison(pptx_slide, slide, region)
        elif slide.has_appendix_index:
            self._render_appendix_index_slide(prs, pptx_slide, slide, text_boxes)
        else:
            self._render_content(prs, pptx_slide, slide, text_boxes, draft_dir, root)

        if slide.source_citation:
            self._render_source(
                prs,
                pptx_slide,
                slide.source_citation,
                spanish,
                narrow=bool(slide.appendix_label),
            )
        if slide.appendix_label:
            self._render_appendix_number(prs, pptx_slide, slide.appendix_label)

        # An empty placeholder would show "Click to add text" in PowerPoint.
        for placeholder in content_placeholders(pptx_slide):
            if is_picture_placeholder(placeholder) or not placeholder.text_frame.text.strip():
                placeholder._element.getparent().remove(placeholder._element)

    def _render_condensed_sheet(
        self,
        prs: Any,
        sheet: CondensedSheet,
        draft_dir: Path,
        root: Path,
        spanish: bool,
        resolver: Optional[FontResolver],
        ir: Optional[DocumentIR],
    ) -> None:
        """One sheet, drawn at the measured size (the brand scale does not apply)."""
        with using_text_scale(1.0):
            self._render_condensed_sheet_unscaled(
                prs, sheet, draft_dir, root, spanish, resolver, ir
            )

    def _render_condensed_sheet_unscaled(
        self,
        prs: Any,
        sheet: CondensedSheet,
        draft_dir: Path,
        root: Path,
        spanish: bool,
        resolver: Optional[FontResolver],
        ir: Optional[DocumentIR],
    ) -> None:
        """One sheet: kicker, title, then every member as a panel below it."""
        slide_layout = find_layout(prs, "content")
        pptx_slide = prs.slides.add_slide(slide_layout)
        for placeholder in list(pptx_slide.placeholders):
            placeholder._element.getparent().remove(placeholder._element)

        if sheet.notes:
            pptx_slide.notes_slide.notes_text_frame.text = plain_text(sheet.notes)

        steps = list(getattr(ir.frontmatter, "steps", None) or []) if ir is not None else []
        show_ribbon = bool(steps and sheet.section.steps_active)
        geometry = condensed_sheet_geometry(
            prs,
            sheet.title,
            sheet.kicker,
            resolver,
            font_scale=1.0,
            steps=steps,
            show_ribbon=show_ribbon,
        )
        if sheet.kicker:
            kx, ky, kw, kh = geometry.kicker
            kicker_box = pptx_slide.shapes.add_textbox(Emu(kx), Emu(ky), Emu(kw), Emu(kh))
            kicker_box.name = "Sheet kicker"
            kicker_box.text_frame.word_wrap = True
            kicker_box.text_frame.margin_left = kicker_box.text_frame.margin_right = Emu(0)
            kicker_box.text_frame.margin_top = kicker_box.text_frame.margin_bottom = Emu(0)
            kicker_box.text_frame.vertical_anchor = MSO_ANCHOR.BOTTOM
            _add_runs(
                kicker_box.text_frame.paragraphs[0],
                sheet.kicker,
                Pt(KICKER_FONT_PT),
                _token_rgb("accent"),
                bold_default=True,
                font_family=_pptx_display_font(),
            )
        if sheet.title:
            tx, ty, tw, th = geometry.title
            title_box = pptx_slide.shapes.add_textbox(Emu(tx), Emu(ty), Emu(tw), Emu(th))
            title_box.name = "Sheet title"
            title_box.text_frame.word_wrap = True
            title_box.text_frame.margin_left = title_box.text_frame.margin_right = Emu(0)
            title_box.text_frame.margin_top = title_box.text_frame.margin_bottom = Emu(0)
            title_box.text_frame.vertical_anchor = MSO_ANCHOR.TOP
            _add_runs(
                title_box.text_frame.paragraphs[0],
                sheet.title,
                Pt(geometry.title_pt),
                _token_rgb("heading"),
                bold_default=True,
                font_family=_pptx_display_font(),
            )

        region = geometry.body
        if show_ribbon:
            from docforge.renderers.deck_ribbon import active_steps, draw_step_ribbon

            draw_step_ribbon(
                pptx_slide,
                geometry.ribbon,
                steps,
                active_steps(steps, sheet.section),
                resolver,
                compact=True,
            )
        # The plan starts below the measured ribbon, so panels never overlap it.
        layout = plan_sheet(
            sheet,
            region,
            lambda member, width, body_pt: condensed_panel_measure(
                member, width, body_pt, spanish, resolver
            ),
            max_body_pt=CONDENSED_MAX_FONT_PT,
            min_body_pt=CONDENSED_MIN_FONT_PT,
        )
        for index, panel in enumerate(layout.panels, start=1):
            self._draw_condensed_panel(pptx_slide, panel, index, draft_dir, root, spanish, resolver)

    def _draw_condensed_panel(
        self,
        pptx_slide: Any,
        panel: Any,
        index: int,
        draft_dir: Path,
        root: Path,
        spanish: bool,
        resolver: Optional[FontResolver],
    ) -> None:
        """Panel frame, heading and content, all clipped to the panel's region."""
        frame = pptx_slide.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE,
            Emu(panel.left),
            Emu(panel.top),
            Emu(panel.width),
            Emu(panel.height),
        )
        frame.name = f"Panel {index}"
        frame.adjustments[0] = 0.03
        frame.fill.solid()
        frame.fill.fore_color.rgb = _blend_token_rgb("accent", "canvas", 0.04)
        frame.line.color.rgb = _token_rgb("border")
        frame.line.width = Pt(0.75)
        _strip_shape_effects(frame)

        if panel.heading:
            self._draw_condensed_heading(pptx_slide, panel, index, resolver)

        self._draw_condensed_content(
            pptx_slide, panel, index, draft_dir, root, spanish, resolver
        )

    def _draw_condensed_heading(
        self, pptx_slide: Any, panel: Any, index: int, resolver: Optional[FontResolver]
    ) -> None:
        pad = PANEL_PAD_EMU
        top = panel.top + pad
        height = max(int(Inches(0.16)), panel.content_region[1] - top - int(Pt(4.0)))
        box = pptx_slide.shapes.add_textbox(
            Emu(panel.left + pad), Emu(top), Emu(panel.width - 2 * pad), Emu(height)
        )
        box.name = f"Panel {index} heading"
        _clip_text_frame(box.text_frame)
        box.text_frame.word_wrap = True
        box.text_frame.margin_left = box.text_frame.margin_right = Emu(0)
        box.text_frame.margin_top = box.text_frame.margin_bottom = Emu(0)
        box.text_frame.vertical_anchor = MSO_ANCHOR.TOP
        _add_runs(
            box.text_frame.paragraphs[0],
            panel.heading,
            Pt(panel.body_pt * _CONDENSED_HEADING_RATIO),
            _token_rgb("heading"),
            bold_default=True,
            font_family=_pptx_display_font(),
        )
        rule = pptx_slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE,
            Emu(panel.left + pad),
            Emu(panel.content_region[1] - int(Pt(4.0))),
            Emu(min(int(Inches(1.2)), panel.width - 2 * pad)),
            Emu(int(Pt(1.5))),
        )
        rule.name = f"Panel {index} rule"
        rule.fill.solid()
        rule.fill.fore_color.rgb = _token_rgb("accent")
        rule.line.fill.background()
        _strip_shape_effects(rule)

    def _draw_condensed_content(
        self,
        pptx_slide: Any,
        panel: Any,
        index: int,
        draft_dir: Path,
        root: Path,
        spanish: bool,
        resolver: Optional[FontResolver],
    ) -> None:
        slide = panel.slide
        body_pt = panel.body_pt
        regions = condensed_panel_regions(
            slide, panel.content_region, body_pt, spanish, resolver
        )
        lead_region = regions.lead
        region = regions.primary
        source_region = regions.source
        lead_items = regions.lead_items
        if lead_region is not None and lead_items:
            self._draw_condensed_text(
                pptx_slide, lead_items, lead_region, body_pt, index, name="lead"
            )
        if slide.layout == "cards":
            self._render_cards(pptx_slide, slide, region, spanish, resolver, body_pt=body_pt)
        elif slide.layout == "timeline":
            self._draw_condensed_timeline(pptx_slide, slide, region, body_pt, spanish, resolver)
        elif slide.layout == "comparison":
            col_widths, row_heights, _ = _condensed_table_layout(
                slide.table_rows, region[2], body_pt, resolver, comparison=True
            )
            self._render_comparison(
                pptx_slide,
                slide,
                region,
                size_pt=body_pt,
                row_heights=row_heights,
                col_widths=col_widths,
            )
        elif slide.layout == "two-column":
            self._draw_condensed_columns(pptx_slide, slide, region, body_pt)
        elif slide.layout == "image" and slide.images:
            self._add_fitted_picture(pptx_slide, slide.images[0], draft_dir, root, region)
        elif slide.has_diagram and slide.diagram_source:
            scene = build_scene(
                parse_diagram(slide.diagram_source),
                caption=False,
                style=getattr(self, "diagram_style", None),
                icon_theme=getattr(self, "icon_theme", None),
                region=region_size_pt(region),
            )
            draw_scene_on_slide(pptx_slide, scene, diagram_draw_region(scene, region))
        elif slide.chart_type and slide.table_rows:
            self._render_chart(pptx_slide, slide.chart_type, slide.table_rows, region)
        elif slide.table_rows:
            col_widths, row_heights, _ = _condensed_table_layout(
                slide.table_rows, region[2], body_pt, resolver
            )
            self._render_table(
                pptx_slide,
                slide.table_rows,
                region,
                slide.table_alignments,
                size_pt=body_pt,
                row_heights=row_heights,
                col_widths=col_widths,
            )
        elif slide.images:
            self._add_fitted_picture(pptx_slide, slide.images[0], draft_dir, root, region)
        else:
            self._draw_condensed_text(pptx_slide, slide.body, region, body_pt, index)
        if regions.trailing is not None and regions.trailing_items:
            self._draw_condensed_text(
                pptx_slide,
                regions.trailing_items,
                regions.trailing,
                body_pt,
                index,
                name="trailing",
            )
        if source_region is not None:
            self._draw_condensed_source(pptx_slide, slide, source_region, spanish, index)

    @staticmethod
    def _draw_condensed_source(
        pptx_slide: Any,
        slide: SlideData,
        region: Tuple[int, int, int, int],
        spanish: bool,
        index: int,
    ) -> None:
        text = _condensed_source_text(slide, spanish)
        if text is None:
            return
        left, top, width, height = region
        box = pptx_slide.shapes.add_textbox(Emu(left), Emu(top), Emu(width), Emu(height))
        box.name = f"Panel {index} source"
        _clip_text_frame(box.text_frame)
        box.text_frame.word_wrap = True
        box.text_frame.margin_left = box.text_frame.margin_right = Emu(0)
        box.text_frame.margin_top = box.text_frame.margin_bottom = Emu(0)
        box.text_frame.vertical_anchor = MSO_ANCHOR.BOTTOM
        _add_runs(
            box.text_frame.paragraphs[0],
            text,
            Pt(_CONDENSED_SOURCE_PT),
            _token_rgb("muted_soft"),
        )

    @staticmethod
    def _draw_condensed_text(
        pptx_slide: Any,
        items: Sequence[BodyItem],
        region: Tuple[int, int, int, int],
        body_pt: float,
        index: int,
        *,
        name: str = "text",
    ) -> None:
        if not items:
            return
        left, top, width, height = region
        box = pptx_slide.shapes.add_textbox(Emu(left), Emu(top), Emu(width), Emu(height))
        box.name = f"Panel {index} {name}"
        _clip_text_frame(box.text_frame)
        box.text_frame.margin_left = box.text_frame.margin_right = Emu(0)
        box.text_frame.margin_top = box.text_frame.margin_bottom = Emu(0)
        _fill_styled_items(
            box.text_frame,
            list(items),
            size_pt=body_pt,
            color_role="text",
            bullet_role="accent",
            space_after_pt=_CONDENSED_TEXT_AFTER_PT,
            indent_emu=int(Pt(_condensed_card_indent_pt(body_pt))),
            bullet_full_size=True,
        )

    @staticmethod
    def _draw_condensed_columns(
        pptx_slide: Any,
        slide: SlideData,
        region: Tuple[int, int, int, int],
        body_pt: float,
    ) -> None:
        left, right = slide.two_columns()
        left_emu, top, width, height = region
        gap = int(Inches(0.24))
        column_w = max(int(Inches(0.5)), (width - gap) // 2)
        for column, items, offset in (
            (1, left, 0),
            (2, right, column_w + gap),
        ):
            if not items:
                continue
            box = pptx_slide.shapes.add_textbox(
                Emu(left_emu + offset), Emu(top), Emu(column_w), Emu(height)
            )
            box.name = f"Column {column} text"
            _clip_text_frame(box.text_frame)
            box.text_frame.margin_left = box.text_frame.margin_right = Emu(0)
            box.text_frame.margin_top = box.text_frame.margin_bottom = Emu(0)
            _fill_styled_items(
                box.text_frame,
                list(items),
                size_pt=body_pt,
                color_role="text",
                bullet_role="accent",
                space_after_pt=_CONDENSED_TEXT_AFTER_PT,
                indent_emu=int(Pt(_condensed_card_indent_pt(body_pt))),
                bullet_full_size=True,
            )

    def _draw_condensed_timeline(
        self,
        pptx_slide: Any,
        slide: SlideData,
        region: Tuple[int, int, int, int],
        body_pt: float,
        spanish: bool,
        resolver: Optional[FontResolver],
    ) -> None:
        phases = slide.timeline_phases
        if not phases:
            return
        if slide.timeline_axis is not None:
            self._draw_condensed_timeline_bars(
                pptx_slide, slide, region, body_pt, spanish, resolver
            )
        else:
            self._draw_condensed_timeline_chevrons(pptx_slide, slide, region, body_pt, resolver)

    def _draw_condensed_timeline_bars(
        self,
        pptx_slide: Any,
        slide: SlideData,
        region: Tuple[int, int, int, int],
        body_pt: float,
        spanish: bool,
        resolver: Optional[FontResolver],
    ) -> None:
        phases = slide.timeline_phases
        axis = slide.timeline_axis
        if axis is None:
            return
        rx, ry, rw, rh = region
        count = len(phases)
        has_details = any(timeline_card_lines(phase) for phase in phases)
        has_gates = any(phase.gate for phase in phases)

        gutter_w = int(rw * 0.22)
        label_w = max(int(Inches(0.4)), gutter_w - int(Inches(0.1)))
        label_lines = max(
            measured_lines(
                f"{phase.name}  {phase.span}",
                max(20.0, label_w / _EMU_PER_PT),
                body_pt,
                resolver,
                bold=True,
            )
            for phase in phases
        )
        lane_h = max(
            int(Pt(body_pt * 1.7)),
            int(Pt(label_lines * body_pt * 1.12 + 2.0)),
        )
        track_x = rx + gutter_w
        track_w = rw - gutter_w
        total_units = max(1.0, axis.total_units)

        lang_key = "es" if spanish else "en"
        unit_label = _AXIS_LABELS[lang_key].get(axis.unit, _AXIS_LABELS[lang_key]["W"])
        hdr_box = pptx_slide.shapes.add_textbox(
            Emu(rx), Emu(ry), Emu(gutter_w), Emu(_CONDENSED_AXIS_H)
        )
        hdr_box.name = "Timeline axis label"
        hdr_box.text_frame.margin_left = hdr_box.text_frame.margin_right = Emu(0)
        hdr_box.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        _add_runs(
            hdr_box.text_frame.paragraphs[0],
            unit_label,
            Pt(body_pt),
            _token_rgb("muted"),
            bold_default=True,
            font_family=_pptx_display_font(),
        )

        numbered = axis.end - axis.start + 1
        step = 1 if numbered <= 16 else (2 if numbered <= 32 else max(1, numbered // 12))
        for unit in range(axis.start, axis.end + 1, step):
            span_units = min(step, axis.end + 1 - unit)
            tx = track_x + int(track_w * (unit - axis.start) / total_units)
            tw = max(int(Inches(0.25)), int(track_w * span_units / total_units))
            tick = pptx_slide.shapes.add_textbox(
                Emu(tx), Emu(ry), Emu(tw), Emu(_CONDENSED_AXIS_H)
            )
            tick.name = f"Timeline tick {axis.display_unit}{unit}"
            tick.text_frame.margin_left = tick.text_frame.margin_right = Emu(0)
            tick.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
            tick.text_frame.paragraphs[0].alignment = PP_ALIGN.CENTER
            _add_runs(
                tick.text_frame.paragraphs[0],
                f"{axis.display_unit}{unit}",
                Pt(max(CONDENSED_MIN_FONT_PT, body_pt * 0.85)),
                _token_rgb("muted"),
                bold_default=True,
                font_family=_pptx_body_font(),
            )

        rule = pptx_slide.shapes.add_connector(
            MSO_CONNECTOR.STRAIGHT,
            Emu(rx),
            Emu(ry + _CONDENSED_AXIS_H),
            Emu(rx + rw),
            Emu(ry + _CONDENSED_AXIS_H),
        )
        rule.name = "Timeline axis line"
        rule.line.color.rgb = _token_rgb("rule")
        rule.line.width = Pt(1.0)
        _strip_shape_effects(rule)

        lanes_top = ry + _CONDENSED_AXIS_H + int(Inches(0.04))
        bar_h = min(int(Inches(0.24)), max(int(Inches(0.15)), int(lane_h * 0.62)))
        for index, phase in enumerate(phases):
            lane_y = lanes_top + index * lane_h
            bar_y = lane_y + (lane_h - bar_h) // 2

            label = pptx_slide.shapes.add_textbox(
                Emu(rx), Emu(lane_y), Emu(label_w), Emu(lane_h)
            )
            label.name = f"Timeline phase {index + 1} label"
            label.text_frame.word_wrap = True
            label.text_frame.margin_left = label.text_frame.margin_right = Emu(0)
            label.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
            para = label.text_frame.paragraphs[0]
            _add_runs(
                para,
                phase.name,
                Pt(body_pt),
                _token_rgb("heading"),
                bold_default=True,
                font_family=_pptx_display_font(),
            )
            _add_runs(
                para,
                f"  {phase.span}",
                Pt(max(CONDENSED_MIN_FONT_PT, body_pt * 0.9)),
                _token_rgb("muted"),
                font_family=_pptx_body_font(),
            )

            track = pptx_slide.shapes.add_shape(
                MSO_SHAPE.ROUNDED_RECTANGLE,
                Emu(track_x),
                Emu(bar_y),
                Emu(track_w),
                Emu(bar_h),
            )
            track.name = f"Timeline track {index + 1}"
            track.adjustments[0] = 0.2
            track.fill.solid()
            track.fill.fore_color.rgb = _token_rgb("surface")
            track.line.fill.background()
            _strip_shape_effects(track)

            role = "heading" if index % 2 == 0 else "accent"
            _draw_timeline_bar(
                pptx_slide,
                phase,
                axis,
                index,
                track_x=track_x,
                track_w=track_w,
                bar_y=bar_y,
                bar_h=bar_h,
                role=role,
                total_units=total_units,
                style=TimelineBarStyle(
                    label_pt=max(CONDENSED_MIN_FONT_PT, body_pt * 0.85),
                    margin=int(Inches(0.05)),
                    resolver=resolver,
                ),
            )

            if phase.gate:
                bx, bw = _segment_rect(
                    track_x,
                    track_w,
                    total_units,
                    axis,
                    timeline_bar_segments(phase)[-1],
                )
                size = min(int(Inches(0.18)), int(bar_h * 0.8))
                gx = min(rx + rw - size, bx + bw - size // 2)
                gy = bar_y + (bar_h - size) // 2
                diamond = pptx_slide.shapes.add_shape(
                    MSO_SHAPE.DIAMOND, Emu(gx), Emu(gy), Emu(size), Emu(size)
                )
                diamond.name = f"Timeline gate marker {index + 1}"
                diamond.fill.solid()
                diamond.fill.fore_color.rgb = _token_rgb("accent" if role == "heading" else "heading")
                diamond.line.color.rgb = _token_rgb("canvas")
                diamond.line.width = Pt(0.75)
                _strip_shape_effects(diamond)

        if axis.open_ended:
            _draw_open_tick(
                pptx_slide,
                phases[-1],
                axis,
                track_x=track_x,
                track_w=track_w,
                top=ry,
                height=_CONDENSED_AXIS_H,
                size_pt=max(CONDENSED_MIN_FONT_PT, body_pt * 0.85),
                total_units=total_units,
            )

        if has_details or has_gates:
            cards_top = lanes_top + lane_h * count + _CONDENSED_TIMELINE_GAP
            cards_h = max(int(Inches(0.4)), (ry + rh) - cards_top)
            self._draw_condensed_phase_cards(
                pptx_slide,
                phases,
                (rx, cards_top, rw, cards_h),
                body_pt,
                resolver,
                show_phase_title=True,
                has_gates=has_gates,
            )

    def _draw_condensed_timeline_chevrons(
        self,
        pptx_slide: Any,
        slide: SlideData,
        region: Tuple[int, int, int, int],
        body_pt: float,
        resolver: Optional[FontResolver],
    ) -> None:
        phases = slide.timeline_phases
        rx, ry, rw, rh = region
        count = max(1, len(phases))
        gap = int(Inches(0.10))
        col_w = (rw - (count - 1) * gap) // count
        has_lower = any(timeline_card_lines(phase) or phase.gate for phase in phases)
        has_gates = any(phase.gate for phase in phases)
        chev_h = max(
            int(Inches(0.5)),
            max(
                int(Pt(
                    (
                        measured_lines(
                            phase.name,
                            max(
                                20.0,
                                (col_w - _condensed_chevron_margins(index)) / _EMU_PER_PT,
                            ),
                            body_pt,
                            resolver,
                            bold=True,
                        )
                        + measured_lines(
                            phase.span,
                            max(
                                20.0,
                                (col_w - _condensed_chevron_margins(index)) / _EMU_PER_PT,
                            ),
                            body_pt,
                            resolver,
                        )
                    ) * body_pt * 1.2
                    + _CONDENSED_CHEVRON_PAD_PT
                ))
                for index, phase in enumerate(phases)
            ),
        )
        for index, phase in enumerate(phases):
            cx = rx + index * (col_w + gap)
            shape_kind = MSO_SHAPE.PENTAGON if index == 0 else MSO_SHAPE.CHEVRON
            chevron = pptx_slide.shapes.add_shape(
                shape_kind, Emu(cx), Emu(ry), Emu(col_w), Emu(chev_h)
            )
            chevron.name = f"Timeline chevron {index + 1}"
            chevron.adjustments[0] = 0.24
            chevron.fill.solid()
            chevron.fill.fore_color.rgb = _token_rgb("heading")
            chevron.line.fill.background()
            _strip_shape_effects(chevron)
            tf = chevron.text_frame
            tf.word_wrap = True
            tf.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf.margin_left = Emu(
                _CONDENSED_CHEVRON_FIRST_LEFT_EMU if index == 0 else _CONDENSED_CHEVRON_LEFT_EMU
            )
            tf.margin_right = Emu(_CONDENSED_CHEVRON_RIGHT_EMU)
            tf.margin_top = tf.margin_bottom = Emu(0)
            tf.paragraphs[0].alignment = PP_ALIGN.CENTER
            _add_runs(
                tf.paragraphs[0],
                phase.name,
                Pt(body_pt),
                _token_rgb("on_solid"),
                bold_default=True,
                font_family=_pptx_display_font(),
            )
            span_para = tf.add_paragraph()
            span_para.alignment = PP_ALIGN.CENTER
            _add_runs(
                span_para,
                phase.span,
                Pt(max(CONDENSED_MIN_FONT_PT, body_pt * 0.9)),
                _token_rgb("on_solid"),
                font_family=_pptx_body_font(),
            )

        if has_lower:
            cards_top = ry + chev_h + int(Inches(0.10))
            cards_h = max(int(Inches(0.4)), (ry + rh) - cards_top)
            self._draw_condensed_phase_cards(
                pptx_slide,
                phases,
                (rx, cards_top, rw, cards_h),
                body_pt,
                resolver,
                show_phase_title=False,
                has_gates=has_gates,
            )

    def _draw_condensed_phase_cards(
        self,
        pptx_slide: Any,
        phases: Sequence[TimelinePhase],
        region: Tuple[int, int, int, int],
        body_pt: float,
        resolver: Optional[FontResolver],
        *,
        show_phase_title: bool,
        has_gates: bool,
    ) -> None:
        rx, ry, rw, rh = region
        count = max(1, len(phases))
        col_w = (rw - (count - 1) * _TIMELINE_CARD_GAP) // count
        gate_h = (
            max(
                (
                    _condensed_gate_height(phase, col_w, body_pt, resolver)
                    for phase in phases
                ),
                default=0,
            )
            if has_gates
            else 0
        )
        panel_h = rh - (gate_h + _CONDENSED_GATE_GAP if has_gates else 0)
        any_details = any(timeline_card_lines(phase) for phase in phases)
        for index, phase in enumerate(phases):
            cx = rx + index * (col_w + _TIMELINE_CARD_GAP)
            if any_details:
                card = pptx_slide.shapes.add_shape(
                    MSO_SHAPE.RECTANGLE, Emu(cx), Emu(ry), Emu(col_w), Emu(panel_h)
                )
                card.name = f"Timeline detail card {index + 1}"
                card.fill.solid()
                card.fill.fore_color.rgb = _token_rgb("canvas")
                card.line.color.rgb = _token_rgb("border")
                card.line.width = Pt(0.75)
                _strip_shape_effects(card)

                top_bar = pptx_slide.shapes.add_shape(
                    MSO_SHAPE.RECTANGLE,
                    Emu(cx),
                    Emu(ry),
                    Emu(col_w),
                    Emu(int(Inches(0.04))),
                )
                top_bar.fill.solid()
                top_bar.fill.fore_color.rgb = _token_rgb("heading" if index % 2 == 0 else "accent")
                top_bar.line.fill.background()
                _strip_shape_effects(top_bar)

                inner_top = ry + _CONDENSED_CARD_PAD
                inner_w = max(int(Inches(0.4)), col_w - 2 * _CONDENSED_CARD_PAD)
                if show_phase_title:
                    title_lines = measured_lines(
                        phase.name,
                        max(20.0, inner_w / _EMU_PER_PT),
                        body_pt * 1.1,
                        resolver,
                        bold=True,
                        is_title=True,
                    )
                    title_h = int(Pt(title_lines * body_pt * 1.1 * 1.25 + 2.0))
                    title_box = pptx_slide.shapes.add_textbox(
                        Emu(cx + _CONDENSED_CARD_PAD),
                        Emu(inner_top),
                        Emu(inner_w),
                        Emu(title_h),
                    )
                    title_box.name = f"Timeline phase title {index + 1}"
                    _clip_text_frame(title_box.text_frame)
                    title_box.text_frame.word_wrap = True
                    title_box.text_frame.margin_left = title_box.text_frame.margin_right = Emu(0)
                    title_box.text_frame.margin_top = title_box.text_frame.margin_bottom = Emu(0)
                    _add_runs(
                        title_box.text_frame.paragraphs[0],
                        phase.name,
                        Pt(body_pt * 1.1),
                        _token_rgb("heading"),
                        bold_default=True,
                        font_family=_pptx_display_font(),
                    )
                    inner_top += title_h

                if timeline_card_lines(phase):
                    detail_h = max(int(Inches(0.2)), (ry + panel_h) - inner_top - _CONDENSED_CARD_BOTTOM)
                    detail_box = pptx_slide.shapes.add_textbox(
                        Emu(cx + _CONDENSED_CARD_PAD),
                        Emu(inner_top),
                        Emu(inner_w),
                        Emu(detail_h),
                    )
                    detail_box.name = f"Timeline phase details {index + 1}"
                    _clip_text_frame(detail_box.text_frame)
                    detail_box.text_frame.margin_left = detail_box.text_frame.margin_right = Emu(0)
                    detail_box.text_frame.margin_top = detail_box.text_frame.margin_bottom = Emu(0)
                    _fill_styled_items(
                        detail_box.text_frame,
                        [
                            BodyItem(item, "bullet")
                            for item in timeline_card_lines(phase)
                        ],
                        size_pt=body_pt,
                        color_role="text",
                        bullet_role="accent",
                        space_after_pt=3.0,
                        indent_emu=int(Pt(_condensed_card_indent_pt(body_pt))),
                        bullet_full_size=True,
                    )

            if has_gates:
                gy = (ry + panel_h + _CONDENSED_GATE_GAP) if any_details else ry
                gate_bg = pptx_slide.shapes.add_shape(
                    MSO_SHAPE.RECTANGLE, Emu(cx), Emu(gy), Emu(col_w), Emu(gate_h)
                )
                gate_bg.name = f"Timeline gate {index + 1}"
                gate_bg.fill.solid()
                gate_bg.fill.fore_color.rgb = _blend_token_rgb("accent", "canvas", 0.14)
                gate_bg.line.fill.background()
                _strip_shape_effects(gate_bg)
                if phase.gate:
                    size = int(Inches(0.14))
                    diamond = pptx_slide.shapes.add_shape(
                        MSO_SHAPE.DIAMOND,
                        Emu(cx + int(Inches(0.07))),
                        Emu(gy + (gate_h - size) // 2),
                        Emu(size),
                        Emu(size),
                    )
                    diamond.name = f"Timeline gate badge {index + 1}"
                    diamond.fill.solid()
                    diamond.fill.fore_color.rgb = _token_rgb("accent")
                    diamond.line.fill.background()
                    _strip_shape_effects(diamond)
                    gate_box = pptx_slide.shapes.add_textbox(
                        Emu(cx + int(Inches(0.26))),
                        Emu(gy),
                        Emu(max(int(Inches(0.3)), col_w - int(Inches(0.32)))),
                        Emu(gate_h),
                    )
                    gate_box.name = f"Timeline gate text {index + 1}"
                    _clip_text_frame(gate_box.text_frame)
                    gate_box.text_frame.word_wrap = True
                    gate_box.text_frame.margin_left = gate_box.text_frame.margin_right = Emu(0)
                    gate_box.text_frame.margin_top = gate_box.text_frame.margin_bottom = Emu(0)
                    gate_box.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
                    _add_runs(
                        gate_box.text_frame.paragraphs[0],
                        phase.gate,
                        Pt(max(CONDENSED_MIN_FONT_PT, body_pt * 0.9)),
                        _token_rgb("heading"),
                        bold_default=True,
                        font_family=_pptx_body_font(),
                    )

    @staticmethod
    def _fill_appendix_entries(
        text_frame: Any,
        entries: Sequence[Tuple[str, str]],
        *,
        size_pt: float = 13.0,
    ) -> None:
        text_frame.word_wrap = True
        accent_rgb = _token_rgb("accent")
        body_rgb = _token_rgb("text")
        display_font = _pptx_display_font()
        body_font = _pptx_body_font()
        for idx, (label, entry_title) in enumerate(entries):
            para = text_frame.paragraphs[0] if idx == 0 else text_frame.add_paragraph()
            para.space_after = Pt(6.0)
            p_pr = para._p.get_or_add_pPr()
            p_pr.set("marL", "0")
            p_pr.set("indent", "0")
            etree.SubElement(p_pr, qn("a:buNone"))
            _add_runs(para, label, Pt(size_pt), accent_rgb, bold_default=True, font_family=display_font)
            _add_runs(para, f"   {entry_title}", Pt(size_pt), body_rgb, font_family=body_font)

    def _render_appendix_divider(
        self,
        prs: Any,
        pptx_slide: Any,
        slide_layout: Any,
        title_shape: Optional[Any],
        slide: SlideData,
        effective_title: str,
        effective_kicker: Optional[str],
        resolver: Optional[FontResolver],
    ) -> None:
        font_scale = current_tokens().type.body_size_pt / platform_data()["type"]["body_size_pt"]
        if title_shape is not None:
            orig_left = title_shape.left
            orig_width = title_shape.width
            l_ins = placeholder_left_inset(title_shape, prs, slide_layout)
        else:
            orig_left = int(prs.slide_width * 0.08)
            orig_width = int(prs.slide_width * 0.84)
            l_ins = 0

        text_left = orig_left + l_ins
        text_width = max(int(Inches(1.0)), orig_width - l_ins)
        has_index = bool(slide.has_appendix_index and slide.appendix_entries)
        cursor_y = int(Inches(1.30 if has_index else 2.00))

        if effective_kicker:
            k_h = int(Inches(0.26))
            k_box = pptx_slide.shapes.add_textbox(Emu(text_left), Emu(cursor_y), Emu(text_width), Emu(k_h))
            k_box.name = "Kicker"
            ktf = k_box.text_frame
            ktf.word_wrap = True
            ktf.margin_left = ktf.margin_right = Emu(0)
            ktf.margin_top = ktf.margin_bottom = Emu(0)
            ktf.vertical_anchor = MSO_ANCHOR.BOTTOM
            _add_runs(
                ktf.paragraphs[0],
                effective_kicker,
                Pt(KICKER_FONT_PT),
                _token_rgb("accent"),
                bold_default=True,
                font_family=_pptx_display_font(),
            )
            cursor_y += k_h + int(Inches(0.04))

        title_w_pt = text_width / _EMU_PER_PT
        t_lines = measured_lines(
            effective_title, title_w_pt, 30.0 * font_scale, resolver, bold=True, is_title=True
        )
        title_h = max(int(Inches(0.72)), int(Pt(t_lines * 30.0 * font_scale * 1.25 + 10.0)))
        if title_shape is not None and effective_title:
            title_shape.left = orig_left
            title_shape.top = cursor_y
            title_shape.width = orig_width
            title_shape.height = title_h
            title_shape.text_frame.word_wrap = True
            title_shape.text_frame.vertical_anchor = MSO_ANCHOR.TOP
            _add_runs(title_shape.text_frame.paragraphs[0], effective_title)
        elif title_shape is not None:
            title_shape._element.getparent().remove(title_shape._element)
        elif effective_title:
            t_box = pptx_slide.shapes.add_textbox(Emu(text_left), Emu(cursor_y), Emu(text_width), Emu(title_h))
            _add_runs(
                t_box.text_frame.paragraphs[0],
                effective_title,
                Pt(28.0),
                _token_rgb("heading"),
                bold_default=True,
                font_family=_pptx_display_font(),
            )
        cursor_y += title_h + int(Inches(0.08))

        subtitle_lines = ([slide.subtitle] if slide.subtitle else []) + [item.text for item in slide.body]
        if subtitle_lines:
            sub_pt = 14.0 * font_scale
            sub_line_count = sum(
                measured_lines(line, title_w_pt, sub_pt, resolver) for line in subtitle_lines
            )
            sub_h = max(int(Inches(0.36)), int(Pt(sub_line_count * sub_pt * 1.3 + 8.0)))
            sub_box = pptx_slide.shapes.add_textbox(Emu(text_left), Emu(cursor_y), Emu(text_width), Emu(sub_h))
            sub_box.name = "Appendix subtitle"
            stf = sub_box.text_frame
            stf.word_wrap = True
            stf.margin_left = stf.margin_right = Emu(0)
            stf.margin_top = stf.margin_bottom = Emu(0)
            stf.vertical_anchor = MSO_ANCHOR.TOP
            for s_idx, s_line in enumerate(subtitle_lines):
                sp = stf.paragraphs[0] if s_idx == 0 else stf.add_paragraph()
                sp.space_after = Pt(4.0)
                p_pr = sp._p.get_or_add_pPr()
                p_pr.set("marL", "0")
                p_pr.set("indent", "0")
                etree.SubElement(p_pr, qn("a:buNone"))
                _add_runs(sp, s_line, Pt(14.0), _token_rgb("muted"), font_family=_pptx_body_font())
            cursor_y += sub_h + int(Inches(0.24))
        else:
            cursor_y += int(Inches(0.16))

        if has_index:
            entries = slide.appendix_entries
            idx_pt = 13.0 * font_scale
            avail_h = max(int(Inches(0.6)), int(prs.slide_height * 0.90) - cursor_y)
            if len(entries) > 6:
                mid = (len(entries) + 1) // 2
                col_gap = int(Inches(0.30))
                col_w = (text_width - col_gap) // 2
                left_box = pptx_slide.shapes.add_textbox(Emu(text_left), Emu(cursor_y), Emu(col_w), Emu(avail_h))
                left_box.name = "Appendix index"
                left_box.text_frame.margin_left = left_box.text_frame.margin_right = Emu(0)
                left_box.text_frame.margin_top = left_box.text_frame.margin_bottom = Emu(0)
                left_box.text_frame.vertical_anchor = MSO_ANCHOR.TOP
                self._fill_appendix_entries(left_box.text_frame, entries[:mid])

                right_box = pptx_slide.shapes.add_textbox(
                    Emu(text_left + col_w + col_gap), Emu(cursor_y), Emu(col_w), Emu(avail_h)
                )
                right_box.name = "Appendix index right"
                right_box.text_frame.margin_left = right_box.text_frame.margin_right = Emu(0)
                right_box.text_frame.margin_top = right_box.text_frame.margin_bottom = Emu(0)
                right_box.text_frame.vertical_anchor = MSO_ANCHOR.TOP
                self._fill_appendix_entries(right_box.text_frame, entries[mid:])
            else:
                idx_lines = sum(
                    measured_lines(f"{lbl}   {ttl}", title_w_pt, idx_pt, resolver)
                    for lbl, ttl in entries
                )
                idx_h = min(avail_h, max(int(Inches(0.5)), int(Pt(idx_lines * idx_pt * 1.35 + len(entries) * 6.0 + 8.0))))
                idx_box = pptx_slide.shapes.add_textbox(Emu(text_left), Emu(cursor_y), Emu(text_width), Emu(idx_h))
                idx_box.name = "Appendix index"
                idx_box.text_frame.margin_left = idx_box.text_frame.margin_right = Emu(0)
                idx_box.text_frame.margin_top = idx_box.text_frame.margin_bottom = Emu(0)
                idx_box.text_frame.vertical_anchor = MSO_ANCHOR.TOP
                self._fill_appendix_entries(idx_box.text_frame, entries)

    def _render_appendix_index_slide(
        self, prs: Any, pptx_slide: Any, slide: SlideData, text_boxes: List[Any]
    ) -> None:
        entries = slide.appendix_entries
        region = body_region(prs, text_boxes[0] if text_boxes else None)
        rx, ry, rw, rh = region
        cursor_y = ry
        if slide.body:
            lead_h = int(Inches(0.6))
            lead_box = pptx_slide.shapes.add_textbox(Emu(rx), Emu(cursor_y), Emu(rw), Emu(lead_h))
            lead_box.text_frame.margin_left = lead_box.text_frame.margin_right = Emu(0)
            _fill_styled_items(lead_box.text_frame, slide.body, size_pt=12.0, color_role="muted", bullet_role="accent")
            cursor_y += lead_h + int(Inches(0.12))
        if not entries:
            return
        rem_h = max(int(Inches(0.6)), (ry + rh) - cursor_y)
        if len(entries) > 6:
            mid = (len(entries) + 1) // 2
            col_gap = int(Inches(0.30))
            col_w = (rw - col_gap) // 2
            left_box = pptx_slide.shapes.add_textbox(Emu(rx), Emu(cursor_y), Emu(col_w), Emu(rem_h))
            left_box.name = "Appendix index"
            left_box.text_frame.margin_left = left_box.text_frame.margin_right = Emu(0)
            self._fill_appendix_entries(left_box.text_frame, entries[:mid])
            right_box = pptx_slide.shapes.add_textbox(Emu(rx + col_w + col_gap), Emu(cursor_y), Emu(col_w), Emu(rem_h))
            right_box.name = "Appendix index right"
            right_box.text_frame.margin_left = right_box.text_frame.margin_right = Emu(0)
            self._fill_appendix_entries(right_box.text_frame, entries[mid:])
        else:
            idx_box = pptx_slide.shapes.add_textbox(Emu(rx), Emu(cursor_y), Emu(rw), Emu(rem_h))
            idx_box.name = "Appendix index"
            idx_box.text_frame.margin_left = idx_box.text_frame.margin_right = Emu(0)
            self._fill_appendix_entries(idx_box.text_frame, entries)

    # --- title, section and closing slides: a deliberate hero grid ---------

    _HERO_SECTION_PT = 32.0
    _HERO_NUMERAL_PT = 60.0
    _HERO_SUBTITLE_PT = 15.0
    _HERO_META_PT = 10.5
    _HERO_KICKER_PT = 12.0
    _HERO_TITLE_WIDTH_SAFETY = 0.92

    @staticmethod
    def _hero_textbox(
        pptx_slide: Any,
        name: str,
        left: int,
        top: int,
        width: int,
        height: int,
        text: str,
        size_pt: float,
        role: str,
        *,
        bold: bool = False,
        family: Optional[str] = None,
        anchor: Any = MSO_ANCHOR.TOP,
    ) -> Any:
        box = pptx_slide.shapes.add_textbox(Emu(left), Emu(top), Emu(width), Emu(height))
        box.name = name
        frame = box.text_frame
        frame.word_wrap = True
        frame.margin_left = frame.margin_right = Emu(0)
        frame.margin_top = frame.margin_bottom = Emu(0)
        frame.vertical_anchor = anchor
        paragraph = frame.paragraphs[0]
        paragraph.alignment = PP_ALIGN.LEFT
        _add_runs(
            paragraph,
            text,
            Pt(size_pt),
            _token_rgb(role),
            bold_default=bold,
            font_family=family or _pptx_body_font(),
        )
        return box

    @staticmethod
    def _hero_block_height(
        text: str,
        width: int,
        size_pt: float,
        resolver: Optional[FontResolver],
        *,
        bold: bool = False,
        is_title: bool = False,
    ) -> int:
        scale = current_tokens().type.body_size_pt / platform_data()["type"]["body_size_pt"]
        lines = measured_lines(
            text, max(24.0, width / _EMU_PER_PT), size_pt * scale, resolver,
            bold=bold, is_title=is_title,
        )
        return int(Pt(lines * size_pt * scale * 1.2 + 4.0))

    @staticmethod
    def _title_size_pt(prs: Any, layout_name: str) -> float:
        """Title size from the layout, master placeholder or master title style."""
        layout = find_layout(prs, layout_name)
        master = layout.slide_master
        title_types = (PP_PLACEHOLDER.TITLE, PP_PLACEHOLDER.CENTER_TITLE)

        def level_size(element: Any) -> Optional[float]:
            if element is None:
                return None
            level = element.find(qn("a:lvl1pPr"))
            if level is None:
                return None
            run = level.find(qn("a:defRPr"))
            if run is None:
                return None
            size = run.get("sz")
            return int(size) / 100.0 if size else None

        for owner in (layout, master):
            for placeholder in owner.placeholders:
                if placeholder.placeholder_format.type in title_types:
                    size = level_size(placeholder._element.txBody.find(qn("a:lstStyle")))
                    if size:
                        return size
        styles = master._element.find(qn("p:txStyles"))
        if styles is not None:
            size = level_size(styles.find(qn("p:titleStyle")))
            if size:
                return size
        return 30.0

    def _hero_title_size(
        self,
        text: str,
        width: int,
        max_height: int,
        resolver: Optional[FontResolver],
        base_pt: float,
    ) -> float:
        """Larger of 1.25x the token title and what fits in three lines, capped at 1.6x."""
        minimum = base_pt * 1.25
        scale = current_tokens().type.body_size_pt / platform_data()["type"]["body_size_pt"]
        width_pt = max(24.0, width * self._HERO_TITLE_WIDTH_SAFETY / _EMU_PER_PT)
        height_pt = max_height / _EMU_PER_PT
        size = round(base_pt * 1.6, 1)
        while size >= minimum:
            lines = measured_lines(
                text, width_pt, size * scale, resolver, bold=True, is_title=True
            )
            if lines <= 3 and lines * size * scale * 1.2 + 4.0 <= height_pt:
                return size
            size = round(size - 0.5, 1)
        return minimum

    def _render_hero_slide(
        self,
        prs: Any,
        pptx_slide: Any,
        slide: SlideData,
        title_shape: Optional[Any],
        title_text: str,
        kicker_text: Optional[str],
        spanish: bool,
        ir: Optional[DocumentIR],
        resolver: Optional[FontResolver] = None,
    ) -> None:
        """Title, section and closing slides: brand accent, clear grid, no empty half."""
        if slide.layout == "section":
            self._render_section_hero(
                prs, pptx_slide, slide, title_shape, title_text, kicker_text, resolver, ir
            )
        else:
            self._render_title_hero(
                prs, pptx_slide, slide, title_shape, title_text, kicker_text,
                spanish, ir, resolver,
            )

    def _render_title_hero(
        self,
        prs: Any,
        pptx_slide: Any,
        slide: SlideData,
        title_shape: Optional[Any],
        title_text: str,
        kicker_text: Optional[str],
        spanish: bool,
        ir: Optional[DocumentIR],
        resolver: Optional[FontResolver],
    ) -> None:
        width, height = prs.slide_width, prs.slide_height
        left = int(width * 0.075)
        text_w = int(width * 0.56)
        panel_x = int(width * 0.68)
        panel = pptx_slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, Emu(panel_x), Emu(0), Emu(width - panel_x), Emu(height)
        )
        panel.name = "Accent panel"
        panel.fill.solid()
        panel.fill.fore_color.rgb = _token_rgb("accent")
        panel.line.fill.background()
        _strip_shape_effects(panel)

        if kicker_text:
            self._hero_textbox(
                pptx_slide, "Hero kicker", left, int(height * 0.145), text_w,
                int(height * 0.045), kicker_text, self._HERO_KICKER_PT, "accent",
                bold=True, family=_pptx_display_font(),
            )
            rule_top = int(height * 0.215)
        else:
            rule_top = int(height * 0.255)
        rule = pptx_slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE,
            Emu(left), Emu(rule_top), Emu(int(width * 0.09)), Emu(int(Inches(0.045))),
        )
        rule.name = "Hero rule"
        rule.fill.solid()
        rule.fill.fore_color.rgb = _token_rgb("accent")
        rule.line.fill.background()
        _strip_shape_effects(rule)

        title_top = rule_top + int(Inches(0.045)) + int(height * 0.05)
        title_h = 0
        if title_text:
            subtitle_reserve = 0
            if slide.subtitle:
                subtitle_reserve = (
                    self._hero_block_height(
                        slide.subtitle, text_w, self._HERO_SUBTITLE_PT, resolver
                    )
                    + int(height * 0.04)
                )
            max_title_h = (
                int(height * 0.80) - title_top - subtitle_reserve - int(height * 0.03)
            )
            title_pt = self._hero_title_size(
                title_text, text_w, max_title_h, resolver,
                self._title_size_pt(prs, slide.layout),
            )
            measure_w = int(text_w * self._HERO_TITLE_WIDTH_SAFETY)
            title_h = self._hero_block_height(
                title_text, measure_w, title_pt, resolver, bold=True, is_title=True
            )
            self._place_hero_title(
                pptx_slide, title_shape, title_text, left, title_top, text_w, title_h,
                title_pt,
            )

        cursor = title_top + title_h
        if slide.subtitle:
            cursor += int(height * 0.04)
            subtitle_h = self._hero_block_height(
                slide.subtitle, text_w, self._HERO_SUBTITLE_PT, resolver
            )
            self._hero_textbox(
                pptx_slide, "Hero subtitle", left, cursor, text_w, subtitle_h,
                slide.subtitle, self._HERO_SUBTITLE_PT, "muted",
            )
            cursor += subtitle_h
        if slide.body:
            body_top = cursor + int(Inches(0.12))
            body_h = int(height * 0.10)
            body_box = pptx_slide.shapes.add_textbox(
                Emu(left), Emu(body_top), Emu(text_w), Emu(body_h)
            )
            body_box.name = "Hero body"
            body_box.text_frame.margin_left = body_box.text_frame.margin_right = Emu(0)
            body_box.text_frame.margin_top = body_box.text_frame.margin_bottom = Emu(0)
            _fill_styled_items(
                body_box.text_frame, slide.body, size_pt=12.0,
                color_role="muted", bullet_role="accent",
            )
            cursor = body_top + body_h

        cursor += int(Inches(0.20))
        author = document_author(ir.frontmatter, profile_for(ir)) if ir is not None else ""
        if author:
            author_h = self._hero_block_height(
                str(author), text_w, self._HERO_META_PT, resolver, bold=True
            )
            self._hero_textbox(
                pptx_slide, "Hero author", left, cursor, text_w, author_h, str(author),
                self._HERO_META_PT, "heading", bold=True, family=_pptx_display_font(),
            )
            cursor += author_h + int(Inches(0.06))
        if ir is not None:
            date_text = hero_date_text(draft_date(ir), spanish)
            date_h = self._hero_block_height(date_text, text_w, self._HERO_META_PT - 0.5, resolver)
            self._hero_textbox(
                pptx_slide, "Hero date", left, cursor, text_w, date_h,
                date_text, self._HERO_META_PT - 0.5, "muted",
            )

    def _render_section_hero(
        self,
        prs: Any,
        pptx_slide: Any,
        slide: SlideData,
        title_shape: Optional[Any],
        title_text: str,
        kicker_text: Optional[str],
        resolver: Optional[FontResolver],
        ir: Optional[DocumentIR] = None,
    ) -> None:
        width, height = prs.slide_width, prs.slide_height
        left = int(width * 0.075)

        if kicker_text:
            self._hero_textbox(
                pptx_slide, "Section kicker", left, int(height * 0.145), int(width * 0.8),
                int(height * 0.045), kicker_text, self._HERO_KICKER_PT, "accent",
                bold=True, family=_pptx_display_font(),
            )

        number, heading = section_heading_parts(title_text)

        heading_top = int(height * 0.33)
        heading_h = 0
        subtitle_h = 0
        heading_left, heading_w = section_heading_region(prs, title_text)
        if heading:
            heading_h = self._hero_block_height(
                heading, heading_w, self._HERO_SECTION_PT, resolver, bold=True, is_title=True
            )
        if slide.subtitle:
            subtitle_h = self._hero_block_height(
                slide.subtitle, heading_w, self._HERO_SUBTITLE_PT, resolver
            )

        steps = list(getattr(ir.frontmatter, "steps", None) or []) if ir is not None else []
        ribbon_h = 0
        ribbon_gap = int(Inches(0.18))
        active: set[int] = set()
        if steps and slide.steps_active:
            from docforge.renderers.deck_ribbon import active_steps, ribbon_height

            active = active_steps(steps, slide)
            ribbon_h = ribbon_height(steps, heading_w, resolver)

        if number is not None:
            numeral_w = int(width * 0.10)
            self._hero_textbox(
                pptx_slide, "Section number", left, int(height * 0.27), numeral_w,
                int(height * 0.18), number, self._HERO_NUMERAL_PT, "accent",
                bold=True, family=_pptx_display_font(), anchor=MSO_ANCHOR.MIDDLE,
            )
            rule_x = left + numeral_w + int(Inches(0.10))
            subtitle_gap = int(height * 0.035) if slide.subtitle else 0
            rule_h = max(
                int(Inches(0.6)),
                heading_h
                + subtitle_gap
                + subtitle_h
                + (ribbon_h + ribbon_gap if ribbon_h else 0)
                + int(Inches(0.10)),
            )
            rule = pptx_slide.shapes.add_shape(
                MSO_SHAPE.RECTANGLE, Emu(rule_x), Emu(heading_top - int(Inches(0.04))),
                Emu(int(Inches(0.05))), Emu(rule_h),
            )
            rule.name = "Section rule"
            rule.fill.solid()
            rule.fill.fore_color.rgb = _token_rgb("accent")
            rule.line.fill.background()
            _strip_shape_effects(rule)
        else:
            rule = pptx_slide.shapes.add_shape(
                MSO_SHAPE.RECTANGLE, Emu(left), Emu(heading_top - int(Inches(0.22))),
                Emu(int(Inches(1.1))), Emu(int(Inches(0.045))),
            )
            rule.name = "Section rule"
            rule.fill.solid()
            rule.fill.fore_color.rgb = _token_rgb("accent")
            rule.line.fill.background()
            _strip_shape_effects(rule)

        if heading:
            self._place_hero_title(
                pptx_slide, title_shape, heading, heading_left, heading_top, heading_w,
                heading_h, self._HERO_SECTION_PT,
            )

        subtitle_top = heading_top + heading_h + int(height * 0.035)
        sub_h = 0
        if slide.subtitle:
            sub_h = self._hero_block_height(
                slide.subtitle, heading_w, self._HERO_SUBTITLE_PT, resolver
            )
            self._hero_textbox(
                pptx_slide, "Section subtitle", heading_left, subtitle_top, heading_w,
                sub_h, slide.subtitle, self._HERO_SUBTITLE_PT, "muted",
            )
        if ribbon_h:
            from docforge.renderers.deck_ribbon import draw_step_ribbon

            draw_step_ribbon(
                pptx_slide,
                (heading_left, subtitle_top + sub_h + ribbon_gap, heading_w, ribbon_h),
                steps,
                active,
                resolver,
            )
            sub_h += ribbon_h + ribbon_gap
        if slide.body:
            body_top = subtitle_top + sub_h + int(Inches(0.12))
            body_box = pptx_slide.shapes.add_textbox(
                Emu(heading_left), Emu(body_top), Emu(heading_w),
                Emu(max(int(Inches(0.4)), int(height * 0.86) - body_top)),
            )
            body_box.name = "Section body"
            body_box.text_frame.margin_left = body_box.text_frame.margin_right = Emu(0)
            body_box.text_frame.margin_top = body_box.text_frame.margin_bottom = Emu(0)
            _fill_styled_items(
                body_box.text_frame, slide.body, size_pt=13.0,
                color_role="muted", bullet_role="accent",
            )

    @staticmethod
    def _place_hero_title(
        pptx_slide: Any,
        title_shape: Optional[Any],
        text: str,
        left: int,
        top: int,
        width: int,
        height: int,
        size_pt: float,
    ) -> None:
        if title_shape is not None:
            title_shape.left = Emu(left)
            title_shape.top = Emu(top)
            title_shape.width = Emu(width)
            title_shape.height = Emu(height)
            title_shape.text_frame.word_wrap = True
            title_shape.text_frame.auto_size = MSO_AUTO_SIZE.NONE
            title_shape.text_frame.margin_left = title_shape.text_frame.margin_right = Emu(0)
            title_shape.text_frame.margin_top = title_shape.text_frame.margin_bottom = Emu(0)
            title_shape.text_frame.vertical_anchor = MSO_ANCHOR.TOP
            title_shape.text_frame.clear()
            paragraph = title_shape.text_frame.paragraphs[0]
        else:
            box = pptx_slide.shapes.add_textbox(Emu(left), Emu(top), Emu(width), Emu(height))
            box.name = "Hero title"
            box.text_frame.word_wrap = True
            box.text_frame.auto_size = MSO_AUTO_SIZE.NONE
            box.text_frame.margin_left = box.text_frame.margin_right = Emu(0)
            box.text_frame.margin_top = box.text_frame.margin_bottom = Emu(0)
            paragraph = box.text_frame.paragraphs[0]
        paragraph.alignment = PP_ALIGN.LEFT
        _add_runs(
            paragraph,
            text,
            Pt(size_pt),
            _token_rgb("heading"),
            bold_default=True,
            font_family=_pptx_display_font(),
        )

    def _render_kicker(
        self,
        prs: Any,
        pptx_slide: Any,
        slide_layout: Any,
        title_shape: Optional[Any],
        layout_name: str,
        kicker_text: str,
    ) -> None:
        kicker_h = int(Inches(0.28))
        if title_shape is not None:
            orig_left = title_shape.left
            orig_top = title_shape.top
            orig_width = title_shape.width
            orig_height = title_shape.height
            l_ins = placeholder_left_inset(title_shape, prs, slide_layout)
            kicker_left = orig_left + l_ins
            kicker_width = max(int(Inches(1.0)), orig_width - l_ins)
            if layout_name in ("title", "closing") and orig_top >= Inches(1.5):
                top = max(int(Inches(0.2)), orig_top - kicker_h - int(Inches(0.04)))
            elif layout_name == "section" and orig_top >= Inches(2.5):
                top = orig_top
                shift = kicker_h + int(Inches(0.02))
                title_shape.left = orig_left
                title_shape.top = orig_top + shift
                title_shape.width = orig_width
                title_shape.height = max(int(Inches(0.6)), orig_height - shift)
            else:
                kicker_h = int(Inches(0.24))
                top = max(int(Inches(0.14)), orig_top - int(Inches(0.16)))
                new_title_top = top + kicker_h + int(Inches(0.02))
                title_shape.left = orig_left
                title_shape.top = new_title_top
                title_shape.width = orig_width
                title_shape.height = orig_height
                title_shape.text_frame.vertical_anchor = MSO_ANCHOR.TOP
            box = pptx_slide.shapes.add_textbox(Emu(kicker_left), Emu(top), Emu(kicker_width), Emu(kicker_h))
        else:
            box = self._textbox(prs, pptx_slide, 0.07, 0.035, 0.86, 0.04)

        box.name = "Kicker"
        tf = box.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = Emu(0)
        tf.margin_top = tf.margin_bottom = Emu(0)
        tf.vertical_anchor = MSO_ANCHOR.BOTTOM
        _add_runs(
            tf.paragraphs[0],
            kicker_text,
            Pt(KICKER_FONT_PT),
            _token_rgb("accent"),
            bold_default=True,
            font_family=_pptx_display_font(),
        )

    def _render_timeline(
        self,
        pptx_slide: Any,
        slide: SlideData,
        region: Tuple[int, int, int, int],
        spanish: bool,
        resolver: Optional[FontResolver] = None,
    ) -> None:
        phases = slide.timeline_phases
        if not phases:
            return
        if slide.timeline_axis is not None:
            self._render_timeline_bars(pptx_slide, phases, slide.timeline_axis, region, spanish, resolver)
        else:
            self._render_timeline_chevrons(pptx_slide, phases, region, resolver)

    def _render_timeline_bars(
        self,
        pptx_slide: Any,
        phases: Sequence[TimelinePhase],
        axis: TimelineAxis,
        region: Tuple[int, int, int, int],
        spanish: bool,
        resolver: Optional[FontResolver] = None,
    ) -> None:
        rx, ry, rw, rh = region
        n = len(phases)
        has_details = any(timeline_card_lines(p) for p in phases)
        has_gates = any(p.gate for p in phases)

        axis_header_h = int(Inches(0.30))
        max_lanes_h = max(
            int(Inches(0.5)),
            int(rh * (0.44 if (has_details or has_gates) else 0.78)) - axis_header_h - int(Inches(0.06)),
        )
        lane_step = min(int(Inches(0.42)), max(int(Inches(0.28)), max_lanes_h // n))
        lanes_h = lane_step * n
        bars_band_h = axis_header_h + int(Inches(0.06)) + lanes_h
        gutter_w = int(rw * 0.22)
        track_x = rx + gutter_w
        track_w = rw - gutter_w
        total_units = max(1.0, axis.total_units)

        # Axis header label (localized) and tick marks
        lang_key = "es" if spanish else "en"
        unit_label = _AXIS_LABELS[lang_key].get(axis.unit, _AXIS_LABELS[lang_key]["W"])
        hdr_box = pptx_slide.shapes.add_textbox(Emu(rx), Emu(ry), Emu(gutter_w), Emu(axis_header_h))
        hdr_box.name = "Timeline axis label"
        hdr_box.text_frame.margin_left = hdr_box.text_frame.margin_right = Emu(0)
        hdr_box.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        _add_runs(
            hdr_box.text_frame.paragraphs[0],
            unit_label,
            Pt(TIMELINE_SPAN_FONT_PT),
            _token_rgb("muted"),
            bold_default=True,
            font_family=_pptx_display_font(),
        )

        numbered = axis.end - axis.start + 1
        step = 1 if numbered <= 16 else (2 if numbered <= 32 else max(1, numbered // 12))
        for u in range(axis.start, axis.end + 1, step):
            span_units = min(step, axis.end + 1 - u)
            tx = track_x + int(track_w * (u - axis.start) / total_units)
            tw = max(int(Inches(0.25)), int(track_w * span_units / total_units))
            tick_box = pptx_slide.shapes.add_textbox(Emu(tx), Emu(ry), Emu(tw), Emu(axis_header_h))
            tick_box.name = f"Timeline tick {axis.display_unit}{u}"
            tick_box.text_frame.margin_left = tick_box.text_frame.margin_right = Emu(0)
            tick_box.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = tick_box.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER
            _add_runs(
                p,
                f"{axis.display_unit}{u}",
                Pt(8.5),
                _token_rgb("muted"),
                bold_default=True,
                font_family=_pptx_body_font(),
            )

        axis_rule = pptx_slide.shapes.add_connector(
            MSO_CONNECTOR.STRAIGHT,
            Emu(rx),
            Emu(ry + axis_header_h),
            Emu(rx + rw),
            Emu(ry + axis_header_h),
        )
        axis_rule.name = "Timeline axis line"
        axis_rule.line.color.rgb = _token_rgb("rule")
        axis_rule.line.width = Pt(1.0)
        _strip_shape_effects(axis_rule)

        lanes_top = ry + axis_header_h + int(Inches(0.06))
        bar_h = min(int(Inches(0.30)), max(int(Inches(0.20)), int(lane_step * 0.74)))

        for idx, phase in enumerate(phases):
            lane_y = lanes_top + idx * lane_step
            bar_y = lane_y + (lane_step - bar_h) // 2

            # Phase label on left gutter
            lbl_box = pptx_slide.shapes.add_textbox(
                Emu(rx), Emu(lane_y), Emu(gutter_w - int(Inches(0.1))), Emu(lane_step)
            )
            lbl_box.name = f"Timeline phase {idx + 1} label"
            lbl_box.text_frame.word_wrap = True
            lbl_box.text_frame.margin_left = lbl_box.text_frame.margin_right = Emu(0)
            lbl_box.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
            lp = lbl_box.text_frame.paragraphs[0]
            _add_runs(
                lp,
                phase.name,
                Pt(TIMELINE_HEADER_FONT_PT),
                _token_rgb("heading"),
                bold_default=True,
                font_family=_pptx_display_font(),
            )
            _add_runs(
                lp,
                f"  {phase.span}",
                Pt(TIMELINE_SPAN_FONT_PT),
                _token_rgb("muted"),
                font_family=_pptx_body_font(),
            )

            # Track background
            track = pptx_slide.shapes.add_shape(
                MSO_SHAPE.ROUNDED_RECTANGLE,
                Emu(track_x),
                Emu(bar_y),
                Emu(track_w),
                Emu(bar_h),
            )
            track.name = f"Timeline track {idx + 1}"
            track.adjustments[0] = 0.2
            track.fill.solid()
            track.fill.fore_color.rgb = _token_rgb("surface")
            track.line.fill.background()
            _strip_shape_effects(track)

            # Active overlapping phase bar, split into its sub-phases
            bar_role = "heading" if idx % 2 == 0 else "accent"
            _draw_timeline_bar(
                pptx_slide,
                phase,
                axis,
                idx,
                track_x=track_x,
                track_w=track_w,
                bar_y=bar_y,
                bar_h=bar_h,
                role=bar_role,
                total_units=total_units,
                style=TimelineBarStyle(
                    label_pt=8.5, margin=int(Inches(0.06)), resolver=resolver
                ),
            )
            if phase.gate:
                bx, bw = _segment_rect(
                    track_x,
                    track_w,
                    total_units,
                    axis,
                    timeline_bar_segments(phase)[-1],
                )
                d_size = min(int(Inches(0.20)), int(bar_h * 0.78))
                dx = min(rx + rw - d_size, bx + bw - d_size // 2)
                dy = bar_y + (bar_h - d_size) // 2
                gate_diamond = pptx_slide.shapes.add_shape(
                    MSO_SHAPE.DIAMOND, Emu(dx), Emu(dy), Emu(d_size), Emu(d_size)
                )
                gate_diamond.name = f"Timeline gate marker {idx + 1}"
                gate_diamond.fill.solid()
                gate_diamond.fill.fore_color.rgb = _token_rgb("accent" if bar_role == "heading" else "heading")
                gate_diamond.line.color.rgb = _token_rgb("canvas")
                gate_diamond.line.width = Pt(1.0)
                _strip_shape_effects(gate_diamond)

        if axis.open_ended:
            _draw_open_tick(
                pptx_slide,
                phases[-1],
                axis,
                track_x=track_x,
                track_w=track_w,
                top=ry,
                height=axis_header_h,
                size_pt=8.5,
                total_units=total_units,
            )

        if has_details or has_gates:
            cards_top = ry + bars_band_h + int(Inches(0.14))
            cards_h = max(int(Inches(0.9)), (ry + rh) - cards_top)
            self._render_timeline_phase_cards(
                pptx_slide,
                phases,
                (rx, cards_top, rw, cards_h),
                show_phase_title=True,
                resolver=resolver,
            )

    def _render_timeline_chevrons(
        self,
        pptx_slide: Any,
        phases: Sequence[TimelinePhase],
        region: Tuple[int, int, int, int],
        resolver: Optional[FontResolver] = None,
    ) -> None:
        rx, ry, rw, rh = region
        n = len(phases)
        has_lower = any(p.details or p.gate for p in phases)
        gap = int(Inches(0.10))
        col_w = (rw - (n - 1) * gap) // n
        chev_h = int(Inches(0.68)) if has_lower else min(int(Inches(0.95)), int(rh * 0.40))
        chev_top = ry

        for idx, phase in enumerate(phases):
            cx = rx + idx * (col_w + gap)
            shape_kind = MSO_SHAPE.PENTAGON if idx == 0 else MSO_SHAPE.CHEVRON
            chev = pptx_slide.shapes.add_shape(
                shape_kind, Emu(cx), Emu(chev_top), Emu(col_w), Emu(chev_h)
            )
            chev.name = f"Timeline chevron {idx + 1}"
            chev.adjustments[0] = 0.24
            chev.fill.solid()
            chev.fill.fore_color.rgb = _token_rgb("heading")
            chev.line.fill.background()
            _strip_shape_effects(chev)

            tf = chev.text_frame
            tf.word_wrap = True
            tf.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf.margin_left = Inches(0.10 if idx == 0 else 0.20)
            tf.margin_right = Inches(0.14)
            tf.margin_top = tf.margin_bottom = Emu(0)
            p_name = tf.paragraphs[0]
            p_name.alignment = PP_ALIGN.CENTER
            _add_runs(
                p_name,
                phase.name,
                Pt(TIMELINE_HEADER_FONT_PT),
                _token_rgb("on_solid"),
                bold_default=True,
                font_family=_pptx_display_font(),
            )
            p_span = tf.add_paragraph()
            p_span.alignment = PP_ALIGN.CENTER
            _add_runs(
                p_span,
                phase.span,
                Pt(TIMELINE_SPAN_FONT_PT),
                _token_rgb("on_solid"),
                font_family=_pptx_body_font(),
            )

        if has_lower:
            cards_top = chev_top + chev_h + int(Inches(0.10))
            cards_h = max(int(Inches(0.9)), (ry + rh) - cards_top)
            self._render_timeline_phase_cards(
                pptx_slide,
                phases,
                (rx, cards_top, rw, cards_h),
                show_phase_title=False,
                resolver=resolver,
            )

    def _render_timeline_phase_cards(
        self,
        pptx_slide: Any,
        phases: Sequence[TimelinePhase],
        region: Tuple[int, int, int, int],
        *,
        show_phase_title: bool,
        resolver: Optional[FontResolver] = None,
    ) -> None:
        rx, ry, _, _ = region
        sizing = timeline_card_sizing(
            phases, region, show_phase_title=show_phase_title, resolver=resolver
        )
        col_w = sizing.col_w
        panel_h = sizing.panel_h
        detail_pt = sizing.detail_pt
        title_pt = sizing.title_pt
        gate_h = sizing.gate_h
        has_gates = any(p.gate for p in phases)
        any_details = any(p.details for p in phases)
        scale = current_tokens().type.body_size_pt / platform_data()["type"]["body_size_pt"]

        for idx, phase in enumerate(phases):
            cx = rx + idx * (col_w + _TIMELINE_CARD_GAP)
            if any_details:
                card = pptx_slide.shapes.add_shape(
                    MSO_SHAPE.RECTANGLE, Emu(cx), Emu(ry), Emu(col_w), Emu(panel_h)
                )
                card.name = f"Timeline detail card {idx + 1}"
                card.fill.solid()
                card.fill.fore_color.rgb = _token_rgb("canvas")
                card.line.color.rgb = _token_rgb("border")
                card.line.width = Pt(0.85)
                _strip_shape_effects(card)

                inner_top = ry + _TIMELINE_CARD_PAD
                if show_phase_title:
                    top_bar = pptx_slide.shapes.add_shape(
                        MSO_SHAPE.RECTANGLE, Emu(cx), Emu(ry), Emu(col_w), Emu(int(Inches(0.045)))
                    )
                    top_bar.fill.solid()
                    top_bar.fill.fore_color.rgb = _token_rgb("heading" if idx % 2 == 0 else "accent")
                    top_bar.line.fill.background()
                    _strip_shape_effects(top_bar)

                    t_h = _timeline_title_height(phase.name, col_w, title_pt, resolver, scale)
                    t_box = pptx_slide.shapes.add_textbox(
                        Emu(cx + _TIMELINE_CARD_PAD),
                        Emu(inner_top),
                        Emu(col_w - 2 * _TIMELINE_CARD_PAD),
                        Emu(t_h),
                    )
                    t_box.text_frame.word_wrap = True
                    t_box.text_frame.margin_left = t_box.text_frame.margin_right = Emu(0)
                    t_box.text_frame.margin_top = t_box.text_frame.margin_bottom = Emu(0)
                    _add_runs(
                        t_box.text_frame.paragraphs[0],
                        phase.name,
                        Pt(title_pt),
                        _token_rgb("heading"),
                        bold_default=True,
                        font_family=_pptx_display_font(),
                    )
                    inner_top += t_h + _TIMELINE_TITLE_GAP

                if timeline_card_lines(phase):
                    d_h = max(
                        int(Inches(0.22)),
                        (ry + panel_h) - inner_top - _TIMELINE_CARD_BOTTOM,
                    )
                    d_box = pptx_slide.shapes.add_textbox(
                        Emu(cx + _TIMELINE_CARD_PAD),
                        Emu(inner_top),
                        Emu(col_w - 2 * _TIMELINE_CARD_PAD),
                        Emu(d_h),
                    )
                    d_box.text_frame.margin_left = d_box.text_frame.margin_right = Emu(0)
                    d_box.text_frame.margin_top = d_box.text_frame.margin_bottom = Emu(0)
                    _fill_styled_items(
                        d_box.text_frame,
                        [
                            BodyItem(item, "bullet")
                            for item in timeline_card_lines(phase)
                        ],
                        size_pt=detail_pt,
                        color_role="text",
                        bullet_role="accent",
                        space_after_pt=_TIMELINE_DETAIL_AFTER_PT,
                        space_before_pt=sizing.space_before_pts[idx],
                    )

            if has_gates:
                gy = (ry + panel_h + _TIMELINE_GATE_GAP) if any_details else ry
                gate_bg = pptx_slide.shapes.add_shape(
                    MSO_SHAPE.RECTANGLE, Emu(cx), Emu(gy), Emu(col_w), Emu(gate_h)
                )
                gate_bg.name = f"Timeline gate {idx + 1}"
                gate_bg.fill.solid()
                gate_bg.fill.fore_color.rgb = _blend_token_rgb("accent", "canvas", 0.14)
                gate_bg.line.fill.background()
                _strip_shape_effects(gate_bg)

            if phase.gate:
                d_sz = int(Inches(0.15))
                diamond = pptx_slide.shapes.add_shape(
                    MSO_SHAPE.DIAMOND,
                    Emu(cx + int(Inches(0.08))),
                    Emu(gy + (gate_h - d_sz) // 2),
                    Emu(d_sz),
                    Emu(d_sz),
                )
                diamond.name = f"Timeline gate badge {idx + 1}"
                diamond.fill.solid()
                diamond.fill.fore_color.rgb = _token_rgb("accent")
                diamond.line.fill.background()
                _strip_shape_effects(diamond)

                g_box = pptx_slide.shapes.add_textbox(
                    Emu(cx + int(Inches(0.28))),
                    Emu(gy),
                    Emu(max(int(Inches(0.3)), col_w - int(Inches(0.34)))),
                    Emu(gate_h),
                )
                g_box.text_frame.word_wrap = True
                g_box.text_frame.margin_left = g_box.text_frame.margin_right = Emu(0)
                g_box.text_frame.margin_top = g_box.text_frame.margin_bottom = Emu(0)
                g_box.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
                _add_runs(
                    g_box.text_frame.paragraphs[0],
                    phase.gate,
                    Pt(TIMELINE_GATE_FONT_PT),
                    _token_rgb("heading"),
                    bold_default=True,
                    font_family=_pptx_body_font(),
                )

    def _render_cards(
        self,
        pptx_slide: Any,
        slide: SlideData,
        region: Tuple[int, int, int, int],
        spanish: bool,
        resolver: Optional[FontResolver] = None,
        *,
        body_pt: Optional[float] = None,
    ) -> None:
        cards = slide.cards
        if not cards:
            return
        footer_pt = cards_footer_pt(body_pt)
        grid_region, footer_region = cards_regions(slide, region, footer_pt, resolver)
        rx, ry, rw, _ = grid_region
        sizing = (
            card_sizing(
                cards, grid_region, spanish, resolver, columns=slide.cards_columns
            )
            if body_pt is None
            else card_sizing_at_body(
                cards, grid_region, spanish, resolver, body_pt,
                columns=slide.cards_columns,
            )
        )
        card_w = sizing.card_w
        compact = body_pt is not None
        pad_x = _CONDENSED_CARD_PAD_X if compact else _CARD_PAD_X
        gap_x = _CONDENSED_CARD_GAP_X if compact else _CARD_GAP_X
        gap_y = _CONDENSED_CARD_GAP_Y if compact else _CARD_GAP_Y
        heading_top_offset = _CONDENSED_CARD_HEADING_TOP if compact else _CARD_HEADING_TOP
        heading_gap = (
            _condensed_card_heading_gap(body_pt) if compact and body_pt is not None else _CARD_HEADING_GAP
        )
        bottom_pad = _CONDENSED_CARD_BOTTOM_PAD if compact else _CARD_BOTTOM_PAD

        row_tops: List[int] = []
        current_top = ry
        for row_h in sizing.row_heights:
            row_tops.append(current_top)
            current_top += row_h + gap_y

        for idx, card in enumerate(cards):
            r_idx = idx // sizing.cols
            c_idx = idx % sizing.cols
            card_h = sizing.row_heights[r_idx]
            items_in_row = min(sizing.cols, len(cards) - r_idx * sizing.cols)
            row_offset = (
                (rw - (items_in_row * card_w + (items_in_row - 1) * gap_x)) // 2
                if items_in_row < sizing.cols
                else 0
            )
            cx = rx + row_offset + c_idx * (card_w + gap_x)
            cy = row_tops[r_idx]

            bg = pptx_slide.shapes.add_shape(
                MSO_SHAPE.ROUNDED_RECTANGLE, Emu(cx), Emu(cy), Emu(card_w), Emu(card_h)
            )
            bg.name = f"Card {idx + 1}"
            bg.adjustments[0] = 0.025
            bg.fill.solid()
            if card.highlight:
                bg.fill.fore_color.rgb = _blend_token_rgb("accent", "canvas", 0.08)
                bg.line.color.rgb = _token_rgb("accent")
                bg.line.width = Pt(2.25)
            else:
                bg.fill.fore_color.rgb = _token_rgb("canvas")
                bg.line.color.rgb = _token_rgb("border")
                bg.line.width = Pt(1.0)
                bar_inset = 0 if compact else int(Inches(0.04))
                bar_h = int(Inches(0.05))
                top_bar = pptx_slide.shapes.add_shape(
                    MSO_SHAPE.RECTANGLE,
                    Emu(cx + bar_inset),
                    Emu(cy),
                    Emu(
                        card_w
                        if compact
                        else max(int(Inches(0.2)), card_w - 2 * bar_inset)
                    ),
                    Emu(bar_h),
                )
                top_bar.name = f"Card {idx + 1} bar"
                top_bar.fill.solid()
                top_bar.fill.fore_color.rgb = _token_rgb("heading")
                top_bar.line.fill.background()
                _strip_shape_effects(top_bar)
            _strip_shape_effects(bg)

            badge_w = sizing.badge_widths[idx]
            badge_label = card_badge_label(card, spanish)
            if card.highlight and badge_label is not None and badge_w > 0:
                badge_h = _CARD_BADGE_HEIGHT
                bx = cx + card_w - badge_w - pad_x
                by = cy + _CARD_BADGE_TOP
                badge = pptx_slide.shapes.add_shape(
                    MSO_SHAPE.ROUNDED_RECTANGLE, Emu(bx), Emu(by), Emu(badge_w), Emu(badge_h)
                )
                badge.name = f"Card {idx + 1} badge"
                badge.adjustments[0] = 0.45
                badge.fill.solid()
                badge.fill.fore_color.rgb = _token_rgb("accent")
                badge.line.fill.background()
                _strip_shape_effects(badge)
                btf = badge.text_frame
                btf.word_wrap = False
                btf.margin_left = btf.margin_right = Emu(0)
                btf.margin_top = btf.margin_bottom = Emu(0)
                btf.vertical_anchor = MSO_ANCHOR.MIDDLE
                bp = btf.paragraphs[0]
                bp.alignment = PP_ALIGN.CENTER
                _add_runs(
                    bp,
                    badge_label,
                    Pt(_CARD_BADGE_FONT_PT),
                    _token_rgb("on_solid"),
                    bold_default=True,
                    font_family=_pptx_body_font(),
                )

            heading_top = cy + heading_top_offset
            heading_h = sizing.heading_heights[idx]
            reserve = badge_w + int(Inches(0.08)) if badge_w else 0
            h_box = pptx_slide.shapes.add_textbox(
                Emu(cx + pad_x),
                Emu(heading_top),
                Emu(max(int(Inches(0.5)), card_w - 2 * pad_x - reserve)),
                Emu(heading_h),
            )
            h_box.name = f"Card {idx + 1} title"
            if compact:
                _clip_text_frame(h_box.text_frame)
            h_box.text_frame.word_wrap = True
            h_box.text_frame.margin_left = h_box.text_frame.margin_right = Emu(0)
            h_box.text_frame.margin_top = h_box.text_frame.margin_bottom = Emu(0)
            h_box.text_frame.vertical_anchor = MSO_ANCHOR.TOP
            _add_runs(
                h_box.text_frame.paragraphs[0],
                card.title,
                Pt(sizing.title_pt),
                _token_rgb("heading"),
                bold_default=True,
                font_family=_pptx_display_font(),
            )

            if card.bullets:
                b_top = heading_top + heading_h + heading_gap
                b_h = max(
                    int(Inches(0.24)), (cy + card_h) - b_top - bottom_pad
                )
                b_box = pptx_slide.shapes.add_textbox(
                    Emu(cx + pad_x),
                    Emu(b_top),
                    Emu(max(int(Inches(0.5)), card_w - 2 * pad_x)),
                    Emu(b_h),
                )
                b_box.name = f"Card {idx + 1} body"
                if compact:
                    _clip_text_frame(b_box.text_frame)
                b_box.text_frame.margin_left = b_box.text_frame.margin_right = Emu(0)
                b_box.text_frame.margin_top = b_box.text_frame.margin_bottom = Emu(0)
                _fill_styled_items(
                    b_box.text_frame,
                    [BodyItem(bullet, "bullet") for bullet in card.bullets],
                    size_pt=sizing.body_pt,
                    color_role="text",
                    bullet_role="accent",
                    space_after_pt=sizing.after_pt,
                    space_before_pt=sizing.space_before_pts[idx],
                    indent_emu=(
                        int(Pt(_condensed_card_indent_pt(sizing.body_pt)))
                        if compact
                        else None
                    ),
                    bullet_full_size=compact,
                )
        if footer_region is not None:
            _draw_cards_footer(pptx_slide, slide, footer_region, footer_pt)

    @staticmethod
    def _render_comparison(
        pptx_slide: Any,
        slide: SlideData,
        region: Tuple[int, int, int, int],
        *,
        size_pt: float = COMPARISON_FONT_PT,
        row_heights: Optional[Sequence[int]] = None,
        col_widths: Optional[Sequence[int]] = None,
    ) -> None:
        rows = slide.table_rows
        if not rows:
            return
        left, top, width, height = region
        columns = max(len(row) for row in rows)
        row_height = min(height // len(rows), Inches(_MAX_ROW_INCHES))
        total_height = sum(row_heights) if row_heights else row_height * len(rows)
        shape = pptx_slide.shapes.add_table(len(rows), columns, left, top, width, total_height)
        if row_heights:
            for table_row, row_h in zip(shape.table.rows, row_heights, strict=False):
                table_row.height = Emu(int(row_h))
        shape.name = "Comparison table"
        tbl = shape.table
        tbl_pr = tbl._tbl.tblPr
        style_el = tbl_pr.find(qn("a:tableStyleId"))
        if style_el is not None:
            style_el.text = _NEUTRAL_TABLE_STYLE

        widths_float = (
            [float(value) for value in col_widths]
            if col_widths is not None
            else calculate_column_widths(rows, columns, float(width))
        )
        col_widths_int = [int(round(w)) for w in widths_float]
        if col_widths is None:
            diff = width - sum(col_widths_int)
            if col_widths_int:
                col_widths_int[-1] += diff
        for c_idx, col in enumerate(tbl.columns):
            if c_idx < len(col_widths_int):
                col.width = Emu(col_widths_int[c_idx])

        highlighted_set = set(slide.highlighted_rows)
        header_rgb = _token_rgb("heading")
        on_solid_rgb = _token_rgb("on_solid")
        hi_fill_rgb = _blend_token_rgb("accent", "canvas", 0.16)
        stripe_rgb = _token_rgb("stripe")
        canvas_rgb = _token_rgb("canvas")
        heading_rgb = _token_rgb("heading")
        text_rgb = _token_rgb("text")
        border_hex = _token_hex("border")
        accent_hex = _token_hex("accent")
        body_font = _pptx_body_font()
        display_font = _pptx_display_font()
        from docforge.design import handbook_components

        handbook = handbook_components()

        for row_index, row in enumerate(rows):
            is_header = row_index == 0
            is_hi = (not is_header) and (row_index in highlighted_set)
            for column_index in range(columns):
                cell_text = row[column_index] if column_index < len(row) else ""
                cell = tbl.cell(row_index, column_index)
                if col_widths is not None:
                    # The condensed measurement assumes this exact side margin;
                    # a template's table style may use a wider one and split words.
                    margin = Emu(int(Pt(_CONDENSED_CELL_MARGIN_PT)))
                    cell.margin_left = cell.margin_right = margin
                cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                cell.fill.solid()
                if handbook:
                    # Handbook look: teal header, surface rows, horizontal rules only.
                    if is_header:
                        cell.fill.fore_color.rgb = _token_rgb("accent_solid")
                        _set_cell_rules(cell, _token_hex("accent_solid"), 0.5)
                    elif is_hi:
                        cell.fill.fore_color.rgb = hi_fill_rgb
                        _set_cell_rules(cell, accent_hex, 1.0)
                    else:
                        cell.fill.fore_color.rgb = _token_rgb("surface")
                        _set_cell_rules(cell, border_hex, 0.5)
                elif is_header:
                    cell.fill.fore_color.rgb = header_rgb
                    _set_cell_borders(cell, border_hex, 0.5)
                elif is_hi:
                    cell.fill.fore_color.rgb = hi_fill_rgb
                    _set_cell_borders(cell, accent_hex, 1.0)
                else:
                    cell.fill.fore_color.rgb = stripe_rgb if row_index % 2 == 0 else canvas_rgb
                    _set_cell_borders(cell, border_hex, 0.5)

                if row_heights is not None:
                    _clip_text_frame(cell.text_frame)
                cell_para = cell.text_frame.paragraphs[0]
                if is_header:
                    _add_runs(
                        cell_para,
                        cell_text,
                        Pt(size_pt),
                        on_solid_rgb,
                        bold_default=True,
                        font_family=display_font,
                    )
                else:
                    is_first_col = column_index == 0
                    fg_color = heading_rgb if (is_first_col or is_hi) else text_rgb
                    _add_runs(
                        cell_para,
                        cell_text,
                        Pt(size_pt),
                        fg_color,
                        bold_default=is_first_col,
                        font_family=body_font,
                    )
                if slide.table_alignments and column_index < len(slide.table_alignments):
                    align = slide.table_alignments[column_index]
                    if align in _ALIGN_MAP:
                        cell_para.alignment = _ALIGN_MAP[align]

    @staticmethod
    def _textbox(prs: Any, pptx_slide: Any, left: float, top: float, width: float, height: float) -> Any:
        """A text box whose position is given as fractions of the slide."""
        return pptx_slide.shapes.add_textbox(
            Emu(int(prs.slide_width * left)),
            Emu(int(prs.slide_height * top)),
            Emu(int(prs.slide_width * width)),
            Emu(int(prs.slide_height * height)),
        )

    def _place_text(self, prs: Any, pptx_slide: Any, text_boxes: List[Any], items: List[BodyItem]) -> None:
        if not items:
            return
        if text_boxes:
            _fill_text(text_boxes[0].text_frame, items)
        else:
            _fill_text(self._textbox(prs, pptx_slide, 0.08, 0.25, 0.84, 0.6).text_frame, items, is_textbox=True)

    def _render_columns(self, prs: Any, pptx_slide: Any, slide: SlideData, text_boxes: List[Any]) -> None:
        left, right = slide.two_columns()
        if len(text_boxes) >= 2:
            _fill_text(text_boxes[0].text_frame, left)
            _fill_text(text_boxes[1].text_frame, right)
            return
        _fill_text(self._textbox(prs, pptx_slide, 0.07, 0.25, 0.41, 0.6).text_frame, left, is_textbox=True)
        _fill_text(self._textbox(prs, pptx_slide, 0.52, 0.25, 0.41, 0.6).text_frame, right, is_textbox=True)

    @staticmethod
    def _add_fitted_picture(
        pptx_slide: Any, reference: Tuple[str, str], draft_dir: Path, root: Path, region: Tuple[int, int, int, int]
    ) -> None:
        """Insert an image centered in a region, whole and with its proportions."""
        alt, path_text = reference
        path, _, reason = resolve_deck_image(path_text, draft_dir, root)
        if path is None:
            raise ValueError(reason)
        left, top, width, height = region
        picture = pptx_slide.shapes.add_picture(str(path), left, top)
        scale = min(width / picture.width, height / picture.height)
        picture.width, picture.height = int(picture.width * scale), int(picture.height * scale)
        picture.left = left + (width - picture.width) // 2
        picture.top = top + (height - picture.height) // 2
        picture._element.nvPicPr.cNvPr.set("descr", alt)

    def _render_image_slide(
        self,
        prs: Any,
        pptx_slide: Any,
        slide: SlideData,
        placeholders: List[Any],
        text_boxes: List[Any],
        draft_dir: Path,
        root: Path,
    ) -> None:
        picture_area = next((p for p in placeholders if is_picture_placeholder(p)), None)
        if picture_area is None:
            self._render_content(prs, pptx_slide, slide, text_boxes, draft_dir, root)
            return
        if slide.images:
            self._add_fitted_picture(pptx_slide, slide.images[0], draft_dir, root, body_region(prs, picture_area))
        self._place_text(prs, pptx_slide, text_boxes, slide.body)

    def _render_content(
        self, prs: Any, pptx_slide: Any, slide: SlideData, text_boxes: List[Any], draft_dir: Path, root: Path
    ) -> None:
        region = body_region(prs, text_boxes[0] if text_boxes else None)
        if getattr(self, "_content_resolver_prs", None) is not prs:
            self._content_resolver = FontResolver(prs)
            self._content_resolver_prs = prs
        resolver = self._content_resolver
        font_scale = current_tokens().type.body_size_pt / platform_data()["type"]["body_size_pt"]
        regions = content_subregions(slide, region, resolver, font_scale=font_scale)
        main_region = regions.primary
        if regions.lead is not None and regions.lead_items:
            lx, ly, lw, lh = regions.lead
            lead_box = pptx_slide.shapes.add_textbox(Emu(lx), Emu(ly), Emu(lw), Emu(lh))
            lead_box.name = "Content lead"
            lead_box.text_frame.margin_left = lead_box.text_frame.margin_right = Emu(0)
            lead_box.text_frame.margin_top = lead_box.text_frame.margin_bottom = Emu(0)
            lead_box.text_frame.vertical_anchor = MSO_ANCHOR.TOP
            _fill_styled_items(
                lead_box.text_frame,
                list(regions.lead_items),
                size_pt=CONTENT_LEAD_FONT_PT,
                color_role="text",
                bullet_role="accent",
                space_after_pt=CONTENT_LEAD_AFTER_PT,
            )
        if regions.trailing is not None and regions.trailing_items:
            tx, ty, tw, th = regions.trailing
            trailing_box = pptx_slide.shapes.add_textbox(Emu(tx), Emu(ty), Emu(tw), Emu(th))
            trailing_box.name = "Content trailing"
            trailing_box.text_frame.margin_left = trailing_box.text_frame.margin_right = Emu(0)
            trailing_box.text_frame.margin_top = trailing_box.text_frame.margin_bottom = Emu(0)
            trailing_box.text_frame.vertical_anchor = MSO_ANCHOR.TOP
            _fill_styled_items(
                trailing_box.text_frame,
                list(regions.trailing_items),
                size_pt=CONTENT_LEAD_FONT_PT,
                color_role="text",
                bullet_role="accent",
                space_after_pt=CONTENT_LEAD_AFTER_PT,
            )
        if slide.has_diagram and slide.diagram_source:
            scene = build_scene(
                parse_diagram(slide.diagram_source),
                caption=False,
                style=getattr(self, "diagram_style", None),
                icon_theme=getattr(self, "icon_theme", None),
                region=region_size_pt(main_region),
            )
            draw_scene_on_slide(pptx_slide, scene, main_region)
        elif slide.chart_type and slide.table_rows:
            self._render_chart(pptx_slide, slide.chart_type, slide.table_rows, main_region)
        elif slide.table_rows:
            self._render_table(pptx_slide, slide.table_rows, main_region, slide.table_alignments)
        elif slide.images and slide.body:
            left, top, width, height = region
            half = (width - Inches(0.3)) // 2
            if text_boxes:
                box = text_boxes[0]
                box.left, box.top, box.width, box.height = left, top, half, height
            self._place_text(prs, pptx_slide, text_boxes, slide.body)
            self._add_fitted_picture(
                pptx_slide, slide.images[0], draft_dir, root, (left + half + Inches(0.3), top, half, height)
            )
        elif slide.images:
            self._add_fitted_picture(pptx_slide, slide.images[0], draft_dir, root, region)
        else:
            self._place_text(prs, pptx_slide, text_boxes, slide.body)

    @staticmethod
    def _render_table(
        pptx_slide: Any,
        rows: List[List[str]],
        region: Tuple[int, int, int, int],
        alignments: Optional[List[str]] = None,
        *,
        size_pt: float = TABLE_FONT_PT,
        row_heights: Optional[Sequence[int]] = None,
        col_widths: Optional[Sequence[int]] = None,
    ) -> None:
        left, top, width, height = region
        columns = max(len(row) for row in rows)
        row_height = min(height // len(rows), Inches(_MAX_ROW_INCHES))
        total_height = sum(row_heights) if row_heights else row_height * len(rows)
        shape = pptx_slide.shapes.add_table(len(rows), columns, left, top, width, total_height)
        if row_heights:
            for table_row, row_h in zip(shape.table.rows, row_heights, strict=False):
                table_row.height = Emu(int(row_h))

        # Distribute column widths proportionally to content with min and max bounds
        widths_float = (
            [float(value) for value in col_widths]
            if col_widths is not None
            else calculate_column_widths(rows, columns, float(width))
        )
        col_widths_int = [int(round(w)) for w in widths_float]
        if col_widths is None:
            diff = width - sum(col_widths_int)
            if col_widths_int:
                col_widths_int[-1] += diff
        for c, col in enumerate(shape.table.columns):
            if c < len(col_widths_int):
                col.width = Emu(col_widths_int[c])

        # The table style sets the header colors, so they stay readable with any template.
        for row_index, row in enumerate(rows):
            for column_index, text in enumerate(row):
                cell = shape.table.cell(row_index, column_index)
                if col_widths is not None:
                    # Match the condensed measurement's side margin exactly.
                    margin = Emu(int(Pt(_CONDENSED_CELL_MARGIN_PT)))
                    cell.margin_left = cell.margin_right = margin
                cell_frame = cell.text_frame
                if row_heights is not None:
                    _clip_text_frame(cell_frame)
                cell_para = cell_frame.paragraphs[0]
                _add_runs(cell_para, text, Pt(size_pt))
                if alignments and column_index < len(alignments):
                    align = alignments[column_index]
                    if align in _ALIGN_MAP:
                        cell_para.alignment = _ALIGN_MAP[align]
        _handbook_deck_table(shape.table)

    @staticmethod
    def _render_chart(
        pptx_slide: Any, chart_type: str, rows: List[List[str]], region: Tuple[int, int, int, int]
    ) -> Any:
        left, top, width, height = region
        xl_type = _CHART_TYPES.get(chart_type.lower())
        if xl_type is None:
            raise ValueError(f"Unknown chart type: {chart_type}")

        header = rows[0]
        data_rows = rows[1:]

        chart_data = CategoryChartData()
        chart_data.categories = [plain_text(r[0]) if r else "" for r in data_rows]

        for col_idx in range(1, len(header)):
            series_name = plain_text(header[col_idx])
            series_values: List[float] = []
            for row in data_rows:
                cell_text = row[col_idx] if col_idx < len(row) else ""
                val = parse_chart_number(cell_text)
                series_values.append(val if val is not None else 0.0)
            chart_data.add_series(series_name, tuple(series_values))

        shape = pptx_slide.shapes.add_chart(xl_type, left, top, width, height, chart_data)
        chart = shape.chart
        if len(chart.series) > 1 or chart_type.lower() == "pie":
            chart.has_legend = True
        return shape

    def _render_source(
        self,
        prs: Any,
        pptx_slide: Any,
        citation: str,
        spanish: bool,
        *,
        narrow: bool = False,
    ) -> None:
        box = self._textbox(prs, pptx_slide, 0.08, 0.915, 0.74 if narrow else 0.84, 0.06)
        box.text_frame.word_wrap = True
        label = "Fuente" if spanish else "Source"
        _add_runs(box.text_frame.paragraphs[0], f"{label}: {citation}", Pt(SOURCE_FONT_PT), _token_rgb("muted_soft"))

    def _render_appendix_number(self, prs: Any, pptx_slide: Any, appendix_label: str) -> None:
        box = self._textbox(prs, pptx_slide, 0.84, 0.915, 0.08, 0.06)
        box.name = "Appendix number"
        box.text_frame.word_wrap = False
        para = box.text_frame.paragraphs[0]
        para.alignment = PP_ALIGN.RIGHT
        _add_runs(
            para,
            appendix_label,
            Pt(SOURCE_FONT_PT),
            _token_rgb("muted_soft"),
            bold_default=True,
            font_family=_pptx_body_font(),
        )


CONTENT_LEAD_FONT_PT = 14.5
CONTENT_LEAD_AFTER_PT = 4.0
CONTENT_LEAD_GAP_EMU = int(Inches(0.14))
CONTENT_LEAD_MAX_SHARE = 0.45
# Lead and trailing text together may not eat more than this share of the body.
CONTENT_TEXT_MAX_SHARE = 0.6


def content_primary_kind(slide: SlideData) -> Optional[str]:
    """Return 'diagram', 'chart', or 'table' for a content slide's main visual block."""
    if slide.layout != "content" or slide.has_appendix_index:
        return None
    if slide.has_diagram:
        return "diagram"
    if slide.chart_type and slide.table_rows:
        return "chart"
    if slide.table_rows:
        return "table"
    return None


def split_content_lead(slide: SlideData) -> Tuple[List[BodyItem], List[BodyItem]]:
    """Split slide.body into (items_before_primary, items_after_primary)."""
    from docforge.deck import (
        CHART_RE,
        COLUMN_RE,
        COMMENT_RE,
        IMAGE_RE,
        KICKER_RE,
        NOTE_RE,
        SOURCE_RE,
        is_table_candidate,
    )

    if not slide.body:
        return [], []
    if slide.has_diagram and slide.diagram_line is not None and slide.diagram_line <= slide.start_line:
        return [], list(slide.body)

    body_part = slide.raw_markdown
    note_match = NOTE_RE.search(body_part)
    if note_match is not None:
        body_part = body_part[: note_match.start()]

    title_val = ""
    seen_primary = False
    before_count = 0
    for offset, raw_line in enumerate(body_part.splitlines()):
        line_no = slide.start_line + offset
        if slide.has_diagram and slide.diagram_line is not None and line_no >= slide.diagram_line:
            seen_primary = True
        line = raw_line.strip()
        if is_table_candidate(line, is_comparison=False):
            if not slide.has_diagram:
                seen_primary = True
            continue
        if not line or SOURCE_RE.match(line):
            continue
        if KICKER_RE.match(raw_line) is not None:
            continue
        if COLUMN_RE.fullmatch(line):
            continue
        if CHART_RE.search(line):
            if not slide.has_diagram:
                seen_primary = True
            continue
        if COMMENT_RE.fullmatch(line):
            continue
        if IMAGE_RE.findall(line):
            line = IMAGE_RE.sub("", line).strip()
            if not line:
                continue
        if line.startswith("#"):
            heading = line.lstrip("#").strip()
            if not title_val:
                title_val = heading
                continue
        if not seen_primary:
            before_count += 1

    before_count = min(before_count, len(slide.body))
    return list(slide.body[:before_count]), list(slide.body[before_count:])


def content_lead_height_emu(
    items: Sequence[BodyItem],
    width_emu: int,
    resolver: Optional[FontResolver] = None,
    *,
    font_scale: float = 1.0,
) -> int:
    """Measure the vertical height in EMU needed for a short lead or trailing textbox."""
    eff_pt = CONTENT_LEAD_FONT_PT * font_scale
    width_pt = max(24.0, width_emu / _EMU_PER_PT)
    used_pt = 0.0
    for item in items:
        indent_pt = (18.0 + 18.0 * item.level) if item.kind != "paragraph" else 0.0
        lines = measured_lines(item.text, max(24.0, width_pt - indent_pt), eff_pt, resolver)
        used_pt += lines * eff_pt * 1.28 + CONTENT_LEAD_AFTER_PT
    return int(Pt(max(22.0, used_pt + 2.0)))


def content_trailing_height_emu(
    items: Sequence[BodyItem],
    width_emu: int,
    resolver: Optional[FontResolver] = None,
    *,
    font_scale: float = 1.0,
) -> int:
    """Measure the text drawn under a figure; the same size as the lead."""
    return content_lead_height_emu(items, width_emu, resolver, font_scale=font_scale)


@dataclass(frozen=True)
class ContentRegions:
    """Lead, figure and trailing regions of a content slide."""

    lead: Optional[Tuple[int, int, int, int]]
    primary: Tuple[int, int, int, int]
    lead_items: Tuple[BodyItem, ...]
    trailing: Optional[Tuple[int, int, int, int]]
    trailing_items: Tuple[BodyItem, ...]


def _describe_body_items(items: Sequence[BodyItem]) -> str:
    n_paras = sum(1 for item in items if item.kind == "paragraph")
    n_bullets = len(items) - n_paras
    parts: List[str] = []
    if n_paras:
        parts.append(f"{n_paras} paragraph{'s' if n_paras != 1 else ''}")
    if n_bullets:
        parts.append(f"{n_bullets} bullet{'s' if n_bullets != 1 else ''}")
    return " and ".join(parts)


def _content_text_problem(
    items: Sequence[BodyItem],
    width_emu: int,
    region_height: int,
    resolver: Optional[FontResolver],
    font_scale: float,
) -> Optional[str]:
    """Why a lead or trailing text block would not fit, or None."""
    n_paras = sum(1 for item in items if item.kind == "paragraph")
    n_bullets = len(items) - n_paras
    if n_paras > 0 and n_bullets > 0:
        return f"it mixes {_describe_body_items(items)}"
    if n_paras > 1:
        return (
            f"it has {n_paras} paragraphs ({n_paras - 1} extra paragraph"
            f"{'s' if n_paras - 1 != 1 else ''} would not fit)"
        )
    if n_bullets > 3:
        return (
            f"it has {n_bullets} bullets ({n_bullets - 3} extra bullet"
            f"{'s' if n_bullets - 3 != 1 else ''} would not fit)"
        )
    used = content_lead_height_emu(items, width_emu, resolver, font_scale=font_scale)
    if used + CONTENT_LEAD_GAP_EMU > int(region_height * CONTENT_LEAD_MAX_SHARE):
        used_pt = used / _EMU_PER_PT
        max_pt = (region_height * CONTENT_LEAD_MAX_SHARE) / _EMU_PER_PT
        return f"it needs {used_pt:.0f} pt (the limit is {max_pt:.0f} pt)"
    return None


def content_lead_error(
    slide: SlideData,
    region: Tuple[int, int, int, int],
    resolver: Optional[FontResolver] = None,
    *,
    font_scale: float = 1.0,
) -> Optional[str]:
    """Return a validation error if text around a table/chart/diagram would not fit."""
    target_kind = content_primary_kind(slide)
    if target_kind is None or not slide.body:
        return None
    if slide.has_diagram and (slide.table_rows or slide.chart_type or slide.images):
        return None
    if not slide.has_diagram and slide.table_rows and slide.images:
        return None

    lead_items, trailing_items = split_content_lead(slide)
    fix = "Move the extra text to speaker notes ('Note:') or to another slide."
    width, height = region[2], region[3]

    if trailing_items:
        problem = _content_text_problem(trailing_items, width, height, resolver, font_scale)
        if problem is not None:
            trail_desc = _describe_body_items(trailing_items)
            if lead_items:
                lead_desc = _describe_body_items(lead_items)
                return (
                    f"Slide {slide.index} has {lead_desc} before and {trail_desc} after the "
                    f"{target_kind}; the text after the {target_kind} would not fit: {problem}. "
                    f"At most 1 short paragraph or 3 bullets fit under a {target_kind}. {fix}"
                )
            return (
                f"Slide {slide.index} has {trail_desc} after the {target_kind} that would not "
                f"fit: {problem}. At most 1 short paragraph or 3 bullets fit under a "
                f"{target_kind}. {fix}"
            )

    if lead_items:
        problem = _content_text_problem(lead_items, width, height, resolver, font_scale)
        if problem is not None:
            return (
                f"Slide {slide.index} has {_describe_body_items(lead_items)} before the "
                f"{target_kind} that would not fit: {problem}. At most 1 short paragraph or "
                f"3 bullets fit above a {target_kind}. {fix}"
            )

    if lead_items and trailing_items:
        lead_h = content_lead_height_emu(lead_items, width, resolver, font_scale=font_scale)
        trail_h = content_trailing_height_emu(
            trailing_items, width, resolver, font_scale=font_scale
        )
        combined = lead_h + trail_h + 2 * CONTENT_LEAD_GAP_EMU
        if combined > int(height * CONTENT_TEXT_MAX_SHARE):
            used_pt = combined / _EMU_PER_PT
            max_pt = (height * CONTENT_TEXT_MAX_SHARE) / _EMU_PER_PT
            return (
                f"Slide {slide.index} has {_describe_body_items(lead_items)} before and "
                f"{_describe_body_items(trailing_items)} after the {target_kind}; together "
                f"they need {used_pt:.0f} pt (the limit is {max_pt:.0f} pt). {fix}"
            )
    return None


def content_subregions(
    slide: SlideData,
    region: Tuple[int, int, int, int],
    resolver: Optional[FontResolver] = None,
    *,
    font_scale: float = 1.0,
) -> ContentRegions:
    """Split a content slide region into lead, figure and trailing regions."""
    if content_primary_kind(slide) is None or not slide.body:
        return ContentRegions(None, region, (), None, ())

    lead_items, trailing_items = split_content_lead(slide)
    rx, ry, rw, rh = region
    lead_h = (
        content_lead_height_emu(lead_items, rw, resolver, font_scale=font_scale)
        if lead_items
        else 0
    )
    trail_h = (
        content_trailing_height_emu(trailing_items, rw, resolver, font_scale=font_scale)
        if trailing_items
        else 0
    )
    # A block that breaks its own limits is left to the validator; do not let it
    # squeeze the figure to nothing.
    if lead_items and (
        lead_h + CONTENT_LEAD_GAP_EMU > int(rh * CONTENT_LEAD_MAX_SHARE)
        or _content_text_problem(lead_items, rw, rh, resolver, font_scale)
    ):
        lead_items, lead_h = [], 0
    if trailing_items and (
        trail_h + CONTENT_LEAD_GAP_EMU > int(rh * CONTENT_LEAD_MAX_SHARE)
        or _content_text_problem(trailing_items, rw, rh, resolver, font_scale)
    ):
        trailing_items, trail_h = [], 0
    if (
        lead_items
        and trailing_items
        and lead_h + trail_h + 2 * CONTENT_LEAD_GAP_EMU
        > int(rh * CONTENT_TEXT_MAX_SHARE)
    ):
        trailing_items, trail_h = [], 0

    body_top = ry + (lead_h + CONTENT_LEAD_GAP_EMU if lead_items else 0)
    trailing = None
    if trailing_items:
        trailing_top = ry + rh - trail_h
        trailing = (rx, trailing_top, rw, trail_h)
        primary_bottom = trailing_top - CONTENT_LEAD_GAP_EMU
    else:
        primary_bottom = ry + rh
    primary_h = max(int(Inches(0.2)), primary_bottom - body_top)
    primary = (rx, body_top, rw, primary_h)
    lead = (rx, ry, rw, lead_h) if lead_items else None
    return ContentRegions(
        lead=lead,
        primary=primary,
        lead_items=tuple(lead_items),
        trailing=trailing,
        trailing_items=tuple(trailing_items),
    )


def region_size_pt(region: Tuple[int, int, int, int]) -> Tuple[float, float]:
    """Convert an EMU slide region (left, top, width, height) to (width_pt, height_pt)."""
    return (region[2] / _EMU_PER_PT, region[3] / _EMU_PER_PT)


def deck_font_scale(ir: DocumentIR) -> float:
    """Brand body-size scale used by the renderer for leads and diagram regions."""
    try:
        from docforge.design import resolve_tokens

        return resolve_tokens(ir.frontmatter, draft=ir.source_file).type.body_size_pt / platform_data()["type"]["body_size_pt"]
    except Exception:  # noqa: BLE001 - a bad brand is reported by the renderer
        return 1.0


class DiagramRegionMap:
    """Slide diagram regions keyed by diagram id or absolute source line."""

    def __init__(
        self,
        full_region: Tuple[float, float],
        by_id: Dict[str, Tuple[float, float]],
        by_line: Dict[int, Tuple[float, float]],
    ) -> None:
        self.full_region = full_region
        self._by_id = by_id
        self._by_line = by_line

    def resolve(
        self, *, diagram_id: Optional[str] = None, line: Optional[int] = None
    ) -> Tuple[Tuple[float, float], Optional[str]]:
        """The region for one diagram, or the full body region and a warning."""
        if diagram_id:
            region = self._by_id.get(str(diagram_id))
            if region is not None:
                return region, None
        if line is not None:
            region = self._by_line.get(int(line))
            if region is not None:
                return region, None
        key = diagram_id or f"line {line}"
        return (
            self.full_region,
            f"Diagram '{key}' does not match a slide diagram block; "
            "using the full body region.",
        )


def deck_diagram_regions(
    ir: DocumentIR, root: Optional[Path] = None, variant: str = "full"
) -> DiagramRegionMap:
    """Map each diagram block to the region it is drawn in for one variant."""
    from diagramforge import find_diagram_blocks

    profile = profile_for(ir)
    prs: Optional[Any] = None
    try:
        prs = open_base_presentation(profile, root)
        resolver: Optional[FontResolver] = FontResolver(prs, which=shutil.which)
        c_layout = find_layout(prs, "content")
        c_boxes = [p for p in content_placeholders(c_layout) if not is_picture_placeholder(p)]
        base_region = body_region(prs, c_boxes[0] if c_boxes else None)
    except Exception:  # noqa: BLE001 - a broken template falls back to the body default
        resolver = None
        base_region = (
            int(48 * _EMU_PER_PT),
            int(126 * _EMU_PER_PT),
            int(864 * _EMU_PER_PT),
            int(356.4 * _EMU_PER_PT),
        )

    font_scale = deck_font_scale(ir)
    slides = parse_deck_slides(
        deck_markdown(ir, root),
        line_offset=ir.body_line_offset,
        strict=False,
    )
    prepared = prepare_variant_slides(slides, variant)
    panel_regions: Dict[int, Tuple[float, float]] = {}
    if variant.startswith("condensed"):
        spanish = is_spanish(ir.frontmatter)
        steps = list(getattr(ir.frontmatter, "steps", None) or [])
        for item in group_condensed_sheets(prepared):
            if not isinstance(item, CondensedSheet):
                continue
            sheet_region = (
                condensed_sheet_geometry(
                    prs,
                    item.title,
                    item.kicker,
                    resolver,
                    font_scale=1.0,
                    steps=steps,
                    show_ribbon=bool(steps and item.section.steps_active),
                ).body
                if prs is not None
                else base_region
            )
            layout = plan_sheet(
                item,
                sheet_region,
                lambda member, width, body_pt: condensed_panel_measure(
                    member, width, body_pt, spanish, resolver
                ),
            )
            for panel in layout.panels:
                diagram_region = condensed_panel_regions(
                    panel.slide, panel.content_region, panel.body_pt, spanish, resolver
                ).primary
                panel_regions[panel.slide.index] = region_size_pt(diagram_region)

    blocks = find_diagram_blocks(ir.markdown_content)
    blocks_by_line = {ir.body_line_offset + block.line: block for block in blocks}
    by_id: Dict[str, Tuple[float, float]] = {}
    by_line: Dict[int, Tuple[float, float]] = {}
    for slide in prepared:
        if not slide.diagram_count or slide.diagram_line is None:
            continue
        block = blocks_by_line.get(slide.diagram_line)
        if block is None:
            continue
        if variant.startswith("condensed"):
            diag_pt = panel_regions.get(slide.index, region_size_pt(base_region))
        else:
            diag_region = content_subregions(
                slide, base_region, resolver, font_scale=font_scale
            ).primary
            diag_pt = region_size_pt(diag_region)
        try:
            diagram_id = getattr(parse_diagram(block.source), "id", None)
        except Exception:  # noqa: BLE001 - the diagram checks report syntax
            diagram_id = None
        if diagram_id:
            by_id[str(diagram_id)] = diag_pt
        by_line[slide.diagram_line] = diag_pt

    # A slide this variant leaves out (`only` in full, `omit` in condensed) must
    # not shift the other diagrams' regions: map its blocks by their own line to
    # the full body region so the diagram check never reports a false mismatch.
    for line, block in blocks_by_line.items():
        if line in by_line:
            continue
        try:
            diagram_id = getattr(parse_diagram(block.source), "id", None)
        except Exception:  # noqa: BLE001 - the diagram checks report syntax
            diagram_id = None
        if diagram_id:
            by_id.setdefault(str(diagram_id), region_size_pt(base_region))
        by_line[line] = region_size_pt(base_region)
    return DiagramRegionMap(region_size_pt(base_region), by_id, by_line)


def render_pdf_from_pptx(
    ir: DocumentIR,
    output_path: Path,
    template_dir: Path,
    *,
    share: bool = False,
    variant: Optional[str] = None,
) -> RenderResult:
    """Build the slides from the current draft and convert them with LibreOffice."""
    active_variant = variant or ("share" if share else "full")
    soffice = shutil.which("soffice")
    if soffice is None:
        return RenderResult(
            format="pdf",
            success=False,
            output_path=output_path,
            error_message="LibreOffice ('soffice') is required to convert a presentation to PDF.",
        )
    try:
        with tempfile.TemporaryDirectory(prefix="docforge-deck-") as tmp:
            workdir = Path(tmp)
            pptx_path = workdir / f"{output_path.stem}.pptx"
            slides = PptxRenderer().render_variant(
                ir, pptx_path, variant=active_variant
            )
            if not slides.success:
                return RenderResult(format="pdf", success=False, output_path=output_path, error_message=slides.error_message)
            from docforge.design import ensure_fontconfig

            ensure_fontconfig()
            subprocess.run(
                [
                    soffice,
                    f"-env:UserInstallation={(workdir / 'profile').as_uri()}",
                    "--headless",
                    "--convert-to",
                    "pdf",
                    "--outdir",
                    str(workdir),
                    str(pptx_path),
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=True,
                timeout=_LIBREOFFICE_TIMEOUT,
            )
            converted = workdir / f"{output_path.stem}.pdf"
            if not converted.is_file():
                return RenderResult(format="pdf", success=False, output_path=output_path, error_message="LibreOffice produced no PDF.")
            output_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(converted), str(output_path))
            from docforge.renderers.pdf_renderer import set_pdf_metadata

            set_pdf_metadata(ir, output_path, draft_date(ir))
        if active_variant == "full":
            variants = deck_variants(ir.frontmatter)
            for name in ("share", "condensed", "condensed-share"):
                companion = variant_artifact_path(output_path, name)
                if name in variants:
                    # Companion PDFs go through this same path, so metadata is cleaned too.
                    companion_result = render_pdf_from_pptx(
                        ir, companion, template_dir, variant=name
                    )
                    if not companion_result.success:
                        return companion_result
                elif companion.is_file():
                    companion.unlink()
        return RenderResult(
            format="pdf",
            success=True,
            output_path=output_path,
            page_count=len(pypdf.PdfReader(str(output_path)).pages),
        )
    except (OSError, subprocess.SubprocessError, pypdf.errors.PyPdfError) as error:
        return RenderResult(format="pdf", success=False, output_path=output_path, error_message=f"Failed to convert PPTX to PDF: {error}")
