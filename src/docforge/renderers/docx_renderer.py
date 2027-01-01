"""DOCX Renderer using python-docx to generate clean ATS-compatible Word documents.

The body comes from the same Markdown-to-HTML conversion as the PDF, walked with lxml.
"""

from __future__ import annotations

import io
import re
import shutil
import subprocess
import tempfile
import unicodedata
import zipfile
from copy import deepcopy
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pypdf
from diagramforge import Diagram, build_scene, find_diagram_blocks, parse_diagram
from diagramforge.docx import EMU_PER_PT, DiagramIds, add_scene_paragraph
from diagramforge.model import diagram_caption
from diagramforge.page import (
    CAPTION_HEADROOM,
    LANDSCAPE_LEAD_HEADROOM,
    page_geometry_for_docx,
    resolve_orientation,
)
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Mm, Pt, RGBColor, Twips
from lxml import html as lxml_html

from docforge.design import current_tokens, document_brand, docx_values
from docforge.models.document import DocumentIR, RenderResult
from docforge.profiles import DocumentProfile, profile_for
from docforge.renderers.base import (
    LANDSCAPE_BLOCK_CLASS,
    LANDSCAPE_LEAD_WORDS,
    BaseRenderer,
    closing_text,
    document_author,
    document_display_title,
    draft_date,
    is_spanish,
    language_tag,
    markdown_to_html,
    print_scene,
    wants_list,
    zip_entry_datetime,
)
from docforge.renderers.package_meta import (
    clean_core_properties,
    finalize_office_package,
)
from docforge.sources import document_markdown
from docforge.tables import (
    DENSE_COLUMNS,
    column_shares,
    turn_wide_tables,
    type_size,
)

FONT = docx_values()["body_font"]
CODE_FONT = docx_values()["code_font"]
BLUE = RGBColor.from_string(docx_values()["accent"].lstrip("#"))
SLATE = RGBColor.from_string(docx_values()["text"].lstrip("#"))

QUOTE_INDENT = Inches(0.25)
_TOC_SOFFICE_TIMEOUT = 180

LIST_TAGS = {"ul", "ol"}
HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
BLOCK_TAGS = HEADING_TAGS | LIST_TAGS | {
    "p", "table", "blockquote", "pre", "hr", "dl", "div", "section", "article",
}
# Elements that carry no reading text: a stylesheet, a script, an inline drawing.
NON_TEXT_TAGS = {"style", "script", "svg", "template"}
BOLD_TAGS = {"strong", "b"}
ITALIC_TAGS = {"em", "i"}
CODE_TAGS = {"code", "kbd", "samp"}


@dataclass(frozen=True)
class BlockStyle:
    """How one kind of block looks. A value of None leaves the Word default in place."""
    size: float
    bold: bool = False
    color: Optional[RGBColor] = SLATE
    before: Optional[float] = None
    after: Optional[float] = None
    line_spacing: Optional[float] = None
    keep_with_next: bool = False
    word_style: Optional[str] = None
    upper: bool = False
    font: str = FONT


def _rgb(value: Optional[str]) -> Optional[RGBColor]:
    return RGBColor.from_string(value.lstrip("#").upper()) if value else None


def _block_style(spec) -> BlockStyle:
    return BlockStyle(
        size=spec.size,
        bold=spec.bold,
        color=_rgb(spec.color),
        before=spec.before,
        after=spec.after,
        line_spacing=spec.line_spacing,
        keep_with_next=spec.keep_with_next,
        word_style=spec.word_style,
        upper=spec.upper,
        font=spec.font,
    )


def styles_for(profile: DocumentProfile, template: str) -> Dict[str, BlockStyle]:
    """Build the DOCX style map from the profile and its selected theme."""
    theme = profile.docx.themes.get(template)
    if theme is None:
        available = ", ".join(sorted(profile.docx.themes)) or "none"
        raise ValueError(f"No DOCX theme for '{template}'; available themes: {available}")

    styles = {key: _block_style(spec) for key, spec in profile.docx.styles.items()}
    if theme.font:
        styles = {key: replace(spec, font=theme.font) for key, spec in styles.items()}
    if theme.accent_color:
        accent = _rgb(theme.accent_color)
        for key in theme.accent_styles:
            if key not in styles:
                raise ValueError(f"Theme '{template}' names unknown style '{key}'")
            styles[key] = replace(styles[key], color=accent)
    for key, patch in theme.overrides.items():
        if key not in styles:
            raise ValueError(f"Theme '{template}' names unknown style '{key}'")
        styles[key] = replace(styles[key], **patch.model_dump(exclude_none=True))
    from docforge.design import builtin_data, color_replacements
    tokens = current_tokens()
    defaults = builtin_data()
    values = docx_values(tokens)
    replacements = color_replacements(tokens)
    for key, spec in styles.items():
        color = replacements.get('#' + str(spec.color), '#' + str(spec.color)) if spec.color is not None else None
        font = values['display_font'] if key in HEADING_TAGS | {'title', 'subtitle'} else values['body_font']
        # Preserve an established executive/custom font unless its brand token changed.
        if spec.font != FONT and font == defaults['type']['docx_text_family']:
            font = spec.font
        styles[key] = replace(spec, color=_rgb(color), font=font,
                              size=spec.size * tokens.type.body_size_pt / defaults['type']['body_size_pt'])
        if key in ('h1', 'h2', 'h3') and tokens.type.heading_scale != defaults['type']['heading_scale']:
            styles[key] = replace(styles[key], size=tokens.type.heading_scale[int(key[1])-1])
        if key in ('body', 'list_item') and tokens.type.line_height != defaults['type']['line_height']:
            styles[key] = replace(styles[key], line_spacing=tokens.type.line_height)
        if key == 'body' and tokens.space.paragraph_after_pt != defaults['space']['paragraph_after_pt']:
            styles[key] = replace(styles[key], after=tokens.space.paragraph_after_pt)
        if key.startswith('h') and tokens.space.section_gap_pt != defaults['space']['section_gap_pt']:
            styles[key] = replace(styles[key], before=tokens.space.section_gap_pt)
    return styles


def _emu_length(value) -> int:
    """One section length as EMU, with zero for a missing value."""
    try:
        return int(str(value))
    except (TypeError, ValueError):
        return 0


def section_text_width(section) -> float:
    """The text width of a section, in points; 451 pt when it declares none."""
    try:
        width = section.page_width - section.left_margin - section.right_margin
        emu = int(width)
    except (TypeError, ValueError):
        return 451.0
    return emu / EMU_PER_PT if emu > 0 else 451.0


def section_text_height(section) -> float:
    """The text height of a section, in points; 640 pt when it declares none."""
    try:
        height = section.page_height - section.top_margin - section.bottom_margin
        emu = int(height)
    except (TypeError, ValueError):
        return 640.0
    return emu / EMU_PER_PT if emu > 0 else 640.0


def _copy_header_footer_references(sect_pr, source) -> None:
    """Give a new section the same header and footer parts as the previous one."""
    for tag in ("w:headerReference", "w:footerReference"):
        for reference in source.findall(qn(tag)):
            sect_pr.insert_element_before(
                deepcopy(reference),
                "w:footnotePr", "w:endnotePr", "w:type", "w:pgSz", "w:pgMar",
                "w:paperSrc", "w:pgBorders", "w:lnNumType", "w:pgNumType", "w:cols",
                "w:formProt", "w:vAlign", "w:noEndnote", "w:titlePg",
                "w:textDirection", "w:bidi", "w:rtlGutter", "w:docGrid",
                "w:printerSettings", "w:sectPrChange",
            )


def _shrink_paragraph(paragraph) -> None:
    """Make an empty paragraph as short as Word allows, for a section break."""
    properties = paragraph.find(qn("w:pPr"))
    if properties is None:
        return
    spacing = properties.get_or_add_spacing()
    spacing.set(qn("w:before"), "0")
    spacing.set(qn("w:after"), "0")
    spacing.set(qn("w:line"), "20")
    spacing.set(qn("w:lineRule"), "exact")
    run_properties = properties.find(qn("w:rPr"))
    if run_properties is None:
        run_properties = OxmlElement("w:rPr")
        properties.insert_element_before(run_properties, "w:sectPr", "w:pPrChange")
    for tag in ("w:sz", "w:szCs"):
        size = run_properties.find(qn(tag))
        if size is None:
            size = OxmlElement(tag)
            run_properties.append(size)
        size.set(qn("w:val"), "2")


def _drop_first_page_flags(sect_pr) -> None:
    """A section that starts in the middle of the flow has no title page."""
    for element in sect_pr.findall(qn("w:titlePg")):
        sect_pr.remove(element)


def _single_column(sect_pr) -> None:
    """One column on the landscape page: the figure is the whole page."""
    columns = sect_pr.find(qn("w:cols"))
    if columns is None:
        columns = OxmlElement("w:cols")
        sect_pr.insert_element_before(
            columns,
            "w:formProt", "w:vAlign", "w:noEndnote", "w:titlePg", "w:textDirection",
            "w:bidi", "w:rtlGutter", "w:docGrid", "w:printerSettings", "w:sectPrChange",
        )
    columns.set(qn("w:num"), "1")


@dataclass(frozen=True)
class _InlineFormat:
    bold: bool = False
    italic: bool = False
    code: bool = False
    superscript: bool = False
    href: Optional[str] = None
    image_path: Optional[str] = None


@dataclass
class _Fragment:
    text: str
    fmt: _InlineFormat


def _save_deterministic(doc, output_path: Path, date: datetime) -> None:
    """Save the document with fixed ZIP timestamps and stable entry ordering."""
    buffer = io.BytesIO()
    doc.save(buffer)
    from designforge.docx import embed_fonts_in_docx

    from docforge.design import current_tokens
    from docforge.design.docx_page import paint_page

    tokens = current_tokens()
    typ = tokens.type
    # DocForge's own font-key salt keeps the keys of earlier Word files.
    families = (typ.docx_text_family, typ.docx_display_family, typ.code_family)
    data = embed_fonts_in_docx(buffer.getvalue(), families, salt="docforge")
    buffer = io.BytesIO(paint_page(data, tokens.color_value("paper")))
    zip_dt = zip_entry_datetime()
    with zipfile.ZipFile(buffer) as source, zipfile.ZipFile(output_path, "w") as target:
        for item in sorted(source.infolist(), key=lambda x: x.filename):
            info = zipfile.ZipInfo(item.filename, date_time=zip_dt.timetuple()[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = item.external_attr
            target.writestr(info, source.read(item.filename))


class _DocxBuilder:
    """Writes one document; holds the per-document state the renderer must not keep."""

    def __init__(
        self,
        doc,
        styles: Dict[str, BlockStyle],
        keep_role_date_with_next: bool,
        is_proposal: bool = False,
        fits_tables: bool = True,
        draft_dir: Optional[Path] = None,
        diagrams: Optional[List[Diagram]] = None,
        diagram_style: Optional[str] = None,
        icon_theme=None,
        print_look: Optional[str] = None,
    ):
        self.table_width: Optional[int] = None
        self.doc = doc
        self.styles = styles
        self.keep_role_date_with_next = keep_role_date_with_next
        self.is_proposal = is_proposal
        self.fits_tables = fits_tables
        self.draft_dir = draft_dir
        self.diagrams = diagrams or []
        self.diagram_style = diagram_style
        self.icon_theme = icon_theme
        self.print_look = print_look
        self.diagram_ids = DiagramIds()
        self.quote_depth = 0
        # The callout kind of each open blockquote, None for a plain quote.
        self.callout_kinds: List[Optional[str]] = []
        self._bookmark_id = 0
        # Section settings to restore when the current landscape run ends.
        self._landscape_original = None

    # Paragraphs and runs

    def format_paragraph(self, paragraph, spec: BlockStyle) -> None:
        fmt = paragraph.paragraph_format
        if spec.before is not None:
            fmt.space_before = Pt(spec.before)
        if spec.after is not None:
            fmt.space_after = Pt(spec.after)
        if spec.line_spacing is not None:
            fmt.line_spacing = spec.line_spacing
        if spec.keep_with_next:
            fmt.keep_with_next = True
        if self.quote_depth:
            fmt.left_indent = QUOTE_INDENT * self.quote_depth
            style_name = paragraph.style.name if paragraph.style is not None else ""
            if style_name.startswith("List"):
                # A list inside a quote keeps its hanging bullet inside the box:
                # the paragraph indent replaces the numbering's, so add it back.
                level = int(style_name[-1]) if style_name[-1].isdigit() else 1
                fmt.left_indent = QUOTE_INDENT * self.quote_depth + Inches(0.25 * level)
                if not style_name.startswith("List Continue"):
                    fmt.first_line_indent = -Inches(0.2)
            kind = self.callout_kinds[-1] if self.callout_kinds else None
            if kind:
                _callout_box(paragraph, kind)
            else:
                _handbook_box(paragraph, "quote_accent", "quote_tint", 32)

    def new_paragraph(self, spec: BlockStyle, word_style: Optional[str] = None):
        paragraph = self.doc.add_paragraph(style=word_style or spec.word_style)
        self.format_paragraph(paragraph, spec)
        return paragraph

    def add_run(self, paragraph, text: str, spec: BlockStyle, fmt: Optional[_InlineFormat] = None):
        fmt = fmt or _InlineFormat(bold=spec.bold)
        run = paragraph.add_run(text.upper() if spec.upper else text)
        run.font.name = docx_values()["code_font"] if fmt.code else spec.font
        run.font.size = Pt(spec.size)
        run.font.bold = fmt.bold
        if fmt.italic:
            run.font.italic = True
        if fmt.superscript:
            run.font.superscript = True
        if fmt.href:
            run.font.color.rgb = _rgb(docx_values()["accent"])
            run.font.underline = True
        elif spec.color is not None:
            run.font.color.rgb = spec.color
        return run

    def add_text_paragraph(self, text: str, spec: BlockStyle):
        paragraph = self.new_paragraph(spec)
        self.add_run(paragraph, text, spec)
        return paragraph

    # Inline content

    def _append_text(self, out: List[_Fragment], text: Optional[str], fmt: _InlineFormat) -> None:
        if not text:
            return
        if not fmt.code:
            text = re.sub(r"\s+", " ", text)
            if out and (out[-1].text.endswith(" ") or out[-1].text == "\n"):
                text = text.lstrip(" ")
        if not text:
            return
        if out and out[-1].fmt == fmt and out[-1].text != "\n":
            out[-1].text += text
        else:
            out.append(_Fragment(text, fmt))

    def _child_format(self, node, fmt: _InlineFormat) -> _InlineFormat:
        tag = node.tag
        if tag in BOLD_TAGS:
            return replace(fmt, bold=True)
        if tag in ITALIC_TAGS:
            return replace(fmt, italic=True)
        if tag in CODE_TAGS:
            return replace(fmt, code=True)
        if tag == "sup":
            return replace(fmt, superscript=True)
        if tag == "a" and node.get("href", "").startswith(("http://", "https://", "mailto:")):
            return replace(fmt, href=node.get("href"))
        return fmt

    def _collect(self, node, fmt: _InlineFormat, out: List[_Fragment], skip_blocks: bool) -> None:
        self._append_text(out, node.text, fmt)
        for child in node:
            tag = child.tag
            is_element = isinstance(tag, str)  # comments and processing instructions are not
            skipped = is_element and (
                (skip_blocks and tag in BLOCK_TAGS)
                or tag in NON_TEXT_TAGS
                or "footnote-backref" in child.get("class", "")
            )
            if is_element and not skipped:
                if tag == "br":
                    out.append(_Fragment("\n", fmt))
                elif tag == "img":
                    if self.is_proposal:
                        src = child.get("src")
                        img_path = (
                            (self.draft_dir / src).resolve()
                            if (self.draft_dir and src)
                            else (Path(src).resolve() if src else None)
                        )
                        if img_path and img_path.is_file():
                            out.append(_Fragment("", replace(fmt, image_path=str(img_path))))
                        else:
                            self._append_text(out, child.get("alt") or "", fmt)
                    else:
                        self._append_text(out, child.get("alt"), fmt)
                else:
                    self._collect(child, self._child_format(child, fmt), out, skip_blocks)
            self._append_text(out, child.tail, fmt)

    def _hyperlink(self, paragraph, href: str):
        element = OxmlElement("w:hyperlink")
        if href.startswith("#"):
            element.set(qn("w:anchor"), href[1:])
            element.set(qn("w:history"), "1")
        else:
            relationship = paragraph.part.relate_to(href, RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
            element.set(qn("r:id"), relationship)
        paragraph._p.append(element)
        return element

    def fill_inline(self, paragraph, node, spec: BlockStyle, skip_blocks: bool = False) -> None:
        """Add the inline content of an HTML node to a paragraph."""
        fragments: List[_Fragment] = []
        self._collect(node, _InlineFormat(bold=spec.bold), fragments, skip_blocks)
        if fragments and not fragments[0].fmt.code:
            fragments[0].text = fragments[0].text.lstrip(" ")
        if fragments and not fragments[-1].fmt.code:
            fragments[-1].text = fragments[-1].text.rstrip(" ")

        link, link_href = None, None
        for fragment in fragments:
            if fragment.fmt.image_path:
                run = paragraph.add_run()
                try:
                    from PIL import Image

                    with Image.open(fragment.fmt.image_path) as img:
                        dpi = img.info.get("dpi", (96, 96))[0] or 96
                        width_in = img.width / dpi
                    if width_in > 6.0:
                        run.add_picture(fragment.fmt.image_path, width=Inches(6.0))
                    else:
                        run.add_picture(fragment.fmt.image_path)
                except Exception:
                    run.add_picture(fragment.fmt.image_path, width=Inches(5.5))
                continue

            if not fragment.text:
                continue
            run = self.add_run(paragraph, fragment.text, spec, fragment.fmt)
            if fragment.fmt.href is None:
                link, link_href = None, None
                continue
            if fragment.fmt.href != link_href:
                link, link_href = self._hyperlink(paragraph, fragment.fmt.href), fragment.fmt.href
            if link is not None:
                link.append(run._r)

    # Blocks

    def render_children(self, parent) -> None:
        for child in parent:
            if isinstance(child.tag, str):
                self.render_block(child)

    def render_block(self, node) -> None:
        """Render one block, keeping the landscape run open around its figures."""
        tag = node.tag
        if tag in NON_TEXT_TAGS:
            return
        classes = (node.get("class") or "").split()
        if tag == "div" and LANDSCAPE_BLOCK_CLASS in classes:
            self._render_landscape_block(node)
            return
        if tag == "figure" and "diagram" in classes:
            self._render_diagram(node)
            return
        self._close_landscape_run()
        self._render_block_now(node)

    def _render_block_now(self, node) -> None:
        tag = node.tag
        classes = (node.get("class") or "").split()
        if tag == "figure":
            if "diagram" in classes:
                self._render_diagram(node)
            else:
                self._render_figure(node)
            return
        if tag == "hr":
            return
        if tag in HEADING_TAGS:
            spec = self.styles[tag]
            if self._heading_introduces_diagram(node):
                # The heading and the figure it introduces share a page.
                spec = replace(spec, keep_with_next=True)
            p = self.new_paragraph(spec)
            anchor = node.get("id")
            if anchor:
                # Word requires numeric ids and w:pPr as the first child of the paragraph.
                self._bookmark_id += 1
                bookmark_id = str(self._bookmark_id)
                bm_start = OxmlElement("w:bookmarkStart")
                bm_start.set(qn("w:id"), bookmark_id)
                bm_start.set(qn("w:name"), anchor)
                p._p.append(bm_start)
            self.fill_inline(p, node, spec)
            if anchor:
                bm_end = OxmlElement("w:bookmarkEnd")
                bm_end.set(qn("w:id"), bookmark_id)
                p._p.append(bm_end)
        elif tag == "p":
            self._render_paragraph(node)
        elif tag in LIST_TAGS:
            self._render_list(node, level=1)
        elif tag == "table":
            self._render_table(node)
        elif tag == "blockquote":
            self.quote_depth += 1
            self.callout_kinds.append(_callout_kind(node))
            self.render_children(node)
            self.callout_kinds.pop()
            self.quote_depth -= 1
        elif tag == "pre":
            self._render_preformatted(node)
        elif tag == "dl":
            self._render_definition_list(node)
        elif any(child.tag in BLOCK_TAGS | NON_TEXT_TAGS for child in node):
            self._render_container(node)
        else:
            self._render_paragraph(node)

    def _heading_introduces_diagram(self, node) -> bool:
        """Is the next block a diagram, or a short line that introduces it?"""
        sibling = node.getnext()
        if sibling is None:
            return False

        def is_diagram(element) -> bool:
            return element.tag == "figure" and "diagram" in (
                element.get("class") or ""
            ).split()

        if is_diagram(sibling):
            return True
        if sibling.tag == "p":
            following = sibling.getnext()
            if following is not None and is_diagram(following):
                # A sentence or a line ending in a colon travels with the figure.
                return len(" ".join(sibling.itertext()).split()) <= LANDSCAPE_LEAD_WORDS
        return False

    def _render_figure(self, node) -> None:
        img_el = node.find(".//img")
        fig_id = node.get("id")
        figcaption = node.find("figcaption")

        if img_el is not None:
            src = img_el.get("src")
            image_path = src
            if image_path and image_path.startswith("file://"):
                from urllib.parse import unquote, urlparse

                image_path = unquote(urlparse(src).path)
            elif image_path and self.draft_dir and not Path(image_path).is_absolute():
                image_path = str((self.draft_dir / image_path).resolve())

            spec = self.styles["body"]
            p_img = self.new_paragraph(spec)
            p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = p_img.add_run()
            try:
                from PIL import Image

                with Image.open(image_path) as img:
                    dpi = img.info.get("dpi", (96, 96))[0] or 96
                    width_in = img.width / dpi
                if width_in > 6.0:
                    run.add_picture(image_path, width=Inches(6.0))
                else:
                    run.add_picture(image_path)
            except Exception:
                run.add_picture(image_path, width=Inches(5.5))

        if figcaption is not None:
            spec = self.styles["body"]
            p_cap = self.new_paragraph(spec)
            p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_cap.paragraph_format.space_before = Pt(4)
            p_cap.paragraph_format.space_after = Pt(12)
            cap_id = fig_id or figcaption.get("id")
            if cap_id:
                self._bookmark_id += 1
                bm_id = str(self._bookmark_id)
                bm_start = OxmlElement("w:bookmarkStart")
                bm_start.set(qn("w:id"), bm_id)
                bm_start.set(qn("w:name"), cap_id)
                p_cap._p.append(bm_start)
            self.add_run(p_cap, figcaption.text_content().strip(), spec, _InlineFormat(italic=True))
            if cap_id:
                bm_end = OxmlElement("w:bookmarkEnd")
                bm_end.set(qn("w:id"), bm_id)
                p_cap._p.append(bm_end)

    def _render_paragraph(self, node) -> None:
        spec = self.styles["body"]
        # Keep a CV role's italic date line with its first responsibility.
        only_child = node[0] if len(node) == 1 else None
        if (
            self.keep_role_date_with_next
            and only_child is not None
            and only_child.tag in ITALIC_TAGS
            and not (node.text or "").strip()
            and not (only_child.tail or "").strip()
        ):
            spec = replace(spec, keep_with_next=True)
        if "callout-title" in (node.get("class") or "").split():
            spec = replace(spec, bold=True, keep_with_next=True)
            paragraph = self.new_paragraph(spec)
            self.fill_inline(paragraph, node, spec)
            kind = self.callout_kinds[-1] if self.callout_kinds else None
            _colour_callout_title(paragraph, kind)
            return
        self.fill_inline(self.new_paragraph(spec), node, spec)

    def _diagram_scene(self, node):
        """The parsed diagram and its scene for one figure node."""
        index = node.get("data-diagram-index")
        if index is None or not index.isdigit() or int(index) >= len(self.diagrams):
            raise ValueError("A diagram figure has no parsed diagram in this build")
        return self.diagrams[int(index)]

    def _wants_landscape(self, node) -> bool:
        diagram = self._diagram_scene(node)
        scene = print_scene(
            build_scene(diagram, caption=False, style=self.diagram_style, icon_theme=self.icon_theme),
            self.print_look,
            diagram.type,
        )
        return (
            resolve_orientation(
                getattr(diagram, "orientation", "auto"), scene, page_geometry_for_docx(self.doc)
            )
            == "landscape"
        )

    def _render_landscape_block(self, node) -> None:
        """A landscape figure with the heading and intro that introduce it.

        The whole block goes on the landscape page, so the heading never stands
        alone at the bottom of the portrait page before the diagram.
        """
        figure = next((child for child in node if child.tag == "figure"), None)
        if figure is None and any(child.tag == "table" for child in node):
            self._begin_landscape_run()
            for child in node:
                self._render_block_now(child)
            return
        if figure is None:
            self._close_landscape_run()
            self._render_container(node)
            return
        if not self._wants_landscape(figure):
            self._close_landscape_run()
            for child in node:
                if isinstance(child.tag, str):
                    self._render_block_now(child)
            return

        self._begin_landscape_run()
        for child in node:
            if isinstance(child.tag, str) and child is not figure:
                self._render_block_now(child)
        self._draw_landscape_figure(figure)

    def _render_diagram(self, node) -> None:
        """Draw a diagram as native Word shapes, with its title as the caption.

        A wide diagram gets a section of its own on a landscape page: a next-page
        break before the run of wide figures and another after it, with the page
        size swapped and the original portrait settings restored afterwards.
        """
        if self._wants_landscape(node):
            self._begin_landscape_run()
            self._draw_landscape_figure(node)
            return

        self._close_landscape_run()
        diagram = self._diagram_scene(node)
        scene = print_scene(
            build_scene(diagram, caption=False, style=self.diagram_style, icon_theme=self.icon_theme),
            self.print_look,
            diagram.type,
        )
        self._draw_diagram(node, diagram, scene, self.diagram_width_pt())

    def _begin_landscape_run(self) -> None:
        """Open the landscape section, or start a fresh landscape page in it."""
        if self._landscape_original is not None:
            self._next_landscape_page()
            return
        self._landscape_original = self.section_properties()
        self._start_landscape_section(self._landscape_original)

    def _draw_landscape_figure(self, node) -> None:
        diagram = self._diagram_scene(node)
        scene = print_scene(
            build_scene(diagram, caption=False, style=self.diagram_style, icon_theme=self.icon_theme),
            self.print_look,
            diagram.type,
        )
        section = self.doc.sections[-1]
        # A landscape page is shorter: the drawing is fitted to its text height,
        # minus the caption and the heading that may share the page.
        width = section_text_width(section)
        height = max(
            120.0,
            section_text_height(section) - CAPTION_HEADROOM - LANDSCAPE_LEAD_HEADROOM,
        )
        self._draw_diagram(node, diagram, scene, width, height)

    def finish(self) -> None:
        """Close the document: any open landscape run returns to portrait."""
        self._close_landscape_run()

    def _close_landscape_run(self) -> None:
        """Go back to the portrait section the document had before the figures."""
        original = self._landscape_original
        if original is None:
            return
        self._landscape_original = None
        section = self._next_page_section()
        sect_pr = section._sectPr
        for child in list(sect_pr):
            sect_pr.remove(child)
        for child in original:
            if child.tag == qn("w:titlePg"):
                # "Different first page" belongs to the document's first page;
                # keeping it here would hide the footer on this section's first page.
                continue
            sect_pr.append(deepcopy(child))
        section.start_type = WD_SECTION.NEW_PAGE

    def _next_landscape_page(self) -> None:
        """A new page inside the landscape run, so each wide figure has its own."""
        paragraph = self.doc.add_paragraph()
        paragraph.add_run().add_break(WD_BREAK.PAGE)
        _shrink_paragraph(paragraph._p)

    def _draw_diagram(
        self, node, diagram, scene, width: float, height: Optional[float] = None
    ) -> None:
        """The shapes and the caption of one diagram, on the current page."""
        spec = replace(self.styles["body"], keep_with_next=True)
        paragraph = self.new_paragraph(spec)
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_scene_paragraph(
            self,
            paragraph,
            scene,
            width,
            max_height_pt=self.diagram_height_pt() if height is None else height,
        )

        caption_spec = self.styles["body"]
        caption = self.new_paragraph(caption_spec)
        caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
        caption.paragraph_format.space_before = Pt(6)
        caption.paragraph_format.keep_together = True
        diag_id = node.get("id")
        if diag_id:
            self._bookmark_id += 1
            bm_id = str(self._bookmark_id)
            bm_start = OxmlElement("w:bookmarkStart")
            bm_start.set(qn("w:id"), bm_id)
            bm_start.set(qn("w:name"), diag_id)
            caption._p.append(bm_start)

        fc = node.find("figcaption")
        cap_text = (
            fc.text_content().strip()
            if fc is not None and fc.text_content().strip()
            else diagram_caption(diagram)
        )
        self.add_run(caption, cap_text, caption_spec, _InlineFormat(italic=True))
        if diag_id:
            bm_end = OxmlElement("w:bookmarkEnd")
            bm_end.set(qn("w:id"), bm_id)
            caption._p.append(bm_end)

    def diagram_width_pt(self) -> float:
        """The text width of the body: the page width minus its side margins."""
        section = self.doc.sections[0]
        width = section_text_width(section)
        if self.table_width is not None:
            width = min(width, self.table_width / EMU_PER_PT)
        if not width or width <= 0:
            return 451.0
        return width

    # Landscape sections

    def section_properties(self):
        """A copy of the settings the document has right now, to restore later."""
        return deepcopy(self.doc.sections[-1]._sectPr)

    def _start_landscape_section(self, original) -> float:
        """Begin a landscape section and return the text width it offers.

        The previous section's header and footer references are copied over, so
        the running footer text and its page numbers continue: Word and
        LibreOffice both keep using the same header and footer parts.
        """
        section = self._next_page_section()
        sect_pr = section._sectPr
        _copy_header_footer_references(sect_pr, original)
        _single_column(sect_pr)
        _drop_first_page_flags(sect_pr)
        size = sect_pr.get_or_add_pgSz()
        width = _emu_length(size.get(qn("w:w")))
        height = _emu_length(size.get(qn("w:h")))
        size.set(qn("w:w"), str(height))
        size.set(qn("w:h"), str(width))
        size.set(qn("w:orient"), "landscape")
        return section_text_width(section)

    def _next_page_section(self):
        """A new section at the end of the body, without an extra empty paragraph.

        python-docx leaves the section break in a paragraph of its own; Word
        stores it in the properties of the last paragraph of the section, which
        is what this does, so no blank line is added to the page.
        """
        section = self.doc.add_section(WD_SECTION.NEW_PAGE)
        self._merge_section_break()
        return section

    def _merge_section_break(self) -> None:
        body = self.doc.element.body
        paragraphs = body.findall(qn("w:p"))
        if not paragraphs:
            return
        break_paragraph = paragraphs[-1]
        if break_paragraph.xpath("./*[local-name()='r'] | ./*[local-name()='tbl']"):
            return
        properties = break_paragraph.find(qn("w:pPr"))
        if properties is None:
            return
        section_properties = properties.find(qn("w:sectPr"))
        if section_properties is None:
            return
        siblings = list(body)
        position = siblings.index(break_paragraph)
        if position == 0:
            return
        target = siblings[position - 1]
        if target.tag != qn("w:p"):
            return
        target_properties = target.find(qn("w:pPr"))
        if target_properties is None:
            target_properties = OxmlElement("w:pPr")
            target.insert(0, target_properties)
        if target_properties.find(qn("w:sectPr")) is not None:
            # That paragraph already ends a section (two diagrams in a row need
            # two breaks) and a paragraph cannot carry a second one, so the
            # break keeps its own paragraph, shrunk to a hairline.
            _shrink_paragraph(break_paragraph)
            return
        properties.remove(section_properties)
        target_properties.insert_element_before(section_properties, "w:pPrChange")
        body.remove(break_paragraph)

    def diagram_height_pt(self) -> float:
        """The text height, minus room for the caption under the drawing.

        A drawing taller than this is scaled down, so the drawing and its
        caption stay on one page (the drawing paragraph keeps with the caption).
        """
        return max(120.0, section_text_height(self.doc.sections[0]) - 34.0)

    def _render_container(self, node) -> None:
        """Render a raw HTML wrapper, including any text placed directly inside it."""
        spec = self.styles["body"]
        if (node.text or "").strip():
            self.add_text_paragraph(re.sub(r"\s+", " ", node.text).strip(), spec)
        for child in node:
            if isinstance(child.tag, str):
                self.render_block(child)
            if (child.tail or "").strip():
                self.add_text_paragraph(re.sub(r"\s+", " ", child.tail).strip(), spec)

    def _render_preformatted(self, node) -> None:
        spec = self.styles["body"]
        paragraph = self.new_paragraph(spec)
        code = _InlineFormat(code=True)
        self.add_run(paragraph, node.text_content().rstrip("\n"), spec, code)
        _handbook_box(paragraph, "border", "surface", 4)

    def _render_definition_list(self, node) -> None:
        spec = self.styles["body"]
        for child in node:
            if child.tag == "dt":
                term = replace(spec, bold=True, keep_with_next=True)
                self.fill_inline(self.new_paragraph(term), child, term)
            elif child.tag == "dd":
                self.quote_depth += 1
                self.fill_inline(self.new_paragraph(spec), child, spec)
                self.quote_depth -= 1

    def _restart_numbering(self, word_style: str, start: int) -> int:
        """Give a numbered list its own sequence, so it does not continue the previous one."""
        shared_id = self.doc.styles[word_style].element.pPr.numPr.numId.val
        numbering = self.doc.part.numbering_part.element
        abstract_id = numbering.num_having_numId(shared_id).abstractNumId.val
        num = numbering.add_num(abstract_id)
        num.add_lvlOverride(ilvl=0).add_startOverride(start)
        return num.numId

    def _render_list(self, node, level: int) -> None:
        base = "List Number" if node.tag == "ol" else "List Bullet"
        word_style = base if level == 1 else f"{base} {min(level, 3)}"
        num_id = None
        if node.tag == "ol":
            num_id = self._restart_numbering(word_style, int(node.get("start", "1")))
        for item in node:
            if item.tag == "li":
                self._render_list_item(item, word_style, num_id, level)

    def _new_list_paragraph(self, word_style: str, num_id: Optional[int], spec: BlockStyle):
        paragraph = self.new_paragraph(spec, word_style)
        if num_id is not None:
            paragraph._p.get_or_add_pPr().get_or_add_numPr().get_or_add_numId().val = num_id
        return paragraph

    def _render_list_item(self, item, word_style: str, num_id: Optional[int], level: int) -> None:
        spec = self.styles["list_item"]
        has_direct_text = (item.text or "").strip() or any(
            isinstance(child.tag, str) and child.tag not in BLOCK_TAGS for child in item
        )
        started = False
        if has_direct_text:
            self.fill_inline(self._new_list_paragraph(word_style, num_id, spec), item, spec, skip_blocks=True)
            started = True

        for child in item:
            if child.tag == "p":
                if started:
                    paragraph = self.new_paragraph(spec, "List Continue")
                else:
                    paragraph = self._new_list_paragraph(word_style, num_id, spec)
                    started = True
                self.fill_inline(paragraph, child, spec)
            elif child.tag in LIST_TAGS:
                self._render_list(child, level + 1)
            elif child.tag in BLOCK_TAGS:
                self.render_block(child)

    def _render_table(self, node) -> None:
        rows = [[c for c in tr if c.tag in ("th", "td")] for tr in node.iter("tr")]
        rows = [row for row in rows if row]
        if not rows:
            return
        table = self.doc.add_table(rows=len(rows), cols=max(len(row) for row in rows))
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        section = self.doc.sections[-1]
        width = self.table_width or section.page_width - section.left_margin - section.right_margin
        size = self.styles["table_cell"].size
        scale, shares = 1.0, None
        if self.fits_tables:
            fitted = type_size(node, width / EMU_PER_PT, size, whole_names=True)
            scale = fitted / size
            shares = column_shares(node, width / EMU_PER_PT, fitted, whole_names=True)
        if shares is None and self.table_width is not None:
            shares = [1 / len(table.columns)] * len(table.columns)
        for column, share in zip(table.columns, shares or [], strict=False):
            column.width = int(width * share)
            for cell in column.cells:
                cell.width = column.width

        if self.is_proposal and any(style.name == "Table Grid" for style in self.doc.styles):
            table.style = "Table Grid"
        if self.is_proposal and len(table.rows) > 0:
            header_tr = table.rows[0]._tr.get_or_add_trPr()
            header_tr.append(OxmlElement("w:tblHeader"))
            header_tr.append(OxmlElement("w:cantSplit"))
            for row in table.rows[1:]:
                row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))

        for row_index, row in enumerate(rows):
            is_header = row_index == 0
            spec = self.styles["table_header" if is_header else "table_cell"]
            if self.is_proposal and is_header:
                spec = replace(spec, color=_rgb(docx_values()["on_solid"]))

            if scale != 1:
                spec = replace(spec, size=spec.size * scale)

            for col_index, cell_node in enumerate(row):
                cell = table.cell(row_index, col_index)
                if self.is_proposal and is_header:
                    tcPr = cell._tc.get_or_add_tcPr()
                    shd = OxmlElement("w:shd")
                    shd.set(qn("w:val"), "clear")
                    shd.set(qn("w:color"), "auto")
                    shd.set(qn("w:fill"), docx_values()["accent_solid"].lstrip("#"))
                    tcPr.append(shd)

                paragraph = cell.paragraphs[0]
                self.format_paragraph(paragraph, spec)
                self.fill_inline(paragraph, cell_node, spec)

        _handbook_table(table, header=True, fitted=self.fits_tables)

        caption_el = node.find("caption")
        if caption_el is not None:
            # The caption follows the table: its last row stays on the caption's page.
            for cell in table.rows[-1].cells if self.fits_tables else ():
                for paragraph in cell.paragraphs:
                    paragraph.paragraph_format.keep_with_next = True
            spec = self.styles["body"]
            p_cap = self.new_paragraph(spec)
            p_cap.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p_cap.paragraph_format.space_before = Pt(4)
            p_cap.paragraph_format.space_after = Pt(12)
            cap_id = caption_el.get("id")
            if cap_id:
                self._bookmark_id += 1
                bm_id = str(self._bookmark_id)
                bm_start = OxmlElement("w:bookmarkStart")
                bm_start.set(qn("w:id"), bm_id)
                bm_start.set(qn("w:name"), cap_id)
                p_cap._p.append(bm_start)
            self.add_run(p_cap, caption_el.text_content().strip(), spec, _InlineFormat(italic=True))
            if cap_id:
                bm_end = OxmlElement("w:bookmarkEnd")
                bm_end.set(qn("w:id"), bm_id)
                p_cap._p.append(bm_end)


# Handbook print components in Word ------------------------------------------------------

_TBLPR_ORDER = ("tblStyle", "tblpPr", "tblOverlap", "bidiVisual", "tblStyleRowBandSize",
                "tblStyleColBandSize", "tblW", "jc", "tblCellSpacing", "tblInd", "tblBorders",
                "shd", "tblLayout", "tblCellMar", "tblLook")
_TCPR_ORDER = ("cnfStyle", "tcW", "gridSpan", "hMerge", "vMerge", "tcBorders", "shd", "noWrap",
               "tcMar", "textDirection", "tcFitText", "vAlign", "hideMark")
_PPR_ORDER = ("pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr", "widowControl",
              "numPr", "suppressLineNumbers", "pBdr", "shd", "tabs", "suppressAutoHyphens",
              "kinsoku", "wordWrap", "overflowPunct", "topLinePunct", "autoSpaceDE", "autoSpaceDN",
              "bidi", "adjustRightInd", "snapToGrid", "spacing", "ind")


def _put(parent, child, order) -> None:
    """Replace ``child``'s tag in ``parent`` and keep the schema order."""
    name = child.tag.split("}")[1]
    for existing in parent.findall(qn("w:" + name)):
        parent.remove(existing)
    rank = order.index(name)
    position = 0
    for index, node in enumerate(parent):
        local = node.tag.split("}")[1]
        if local in order and order.index(local) < rank:
            position = index + 1
    parent.insert(position, child)


def _border(tag: str, color: str, size: int, val: str = "single"):
    node = OxmlElement("w:" + tag)
    node.set(qn("w:val"), val)
    node.set(qn("w:sz"), str(size))
    node.set(qn("w:space"), "0")
    node.set(qn("w:color"), color.lstrip("#"))
    return node


def _shade(fill: str):
    node = OxmlElement("w:shd")
    node.set(qn("w:val"), "clear")
    node.set(qn("w:color"), "auto")
    node.set(qn("w:fill"), fill.lstrip("#"))
    return node


def _handbook_table(table, header: bool, fitted: bool = True) -> None:
    """The Handbook table: a teal header, surface rows and 0.5 pt horizontal rules only."""
    from docforge.design import handbook_components

    if not handbook_components():
        return
    values = current_tokens()
    border, surface = values.color_value("border"), values.color_value("surface")
    solid, on_solid = values.color_value("accent_solid"), values.color_value("on_solid")
    properties = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        if side in ("left", "right", "insideV"):
            borders.append(_border(side, "auto", 0, "nil"))
        else:
            borders.append(_border(side, border, 4))
    _put(properties, borders, _TBLPR_ORDER)
    margins = OxmlElement("w:tblCellMar")
    sides = 80 if fitted and len(table.columns) >= DENSE_COLUMNS else 140
    for side, value in (("top", 120), ("left", sides), ("bottom", 120), ("right", sides)):
        margin = OxmlElement("w:" + side)
        margin.set(qn("w:w"), str(value))
        margin.set(qn("w:type"), "dxa")
        margins.append(margin)
    _put(properties, margins, _TBLPR_ORDER)
    for index, row in enumerate(table.rows):
        is_header = header and index == 0
        if is_header:
            row_properties = row._tr.get_or_add_trPr()
            if row_properties.find(qn("w:tblHeader")) is None:
                row_properties.append(OxmlElement("w:tblHeader"))
        for cell in row.cells:
            cell_properties = cell._tc.get_or_add_tcPr()
            _put(cell_properties, _shade(solid if is_header else surface), _TCPR_ORDER)
            if not is_header:
                continue
            for run in cell._tc.iter(qn("w:r")):
                run_properties = run.get_or_add_rPr()
                run_properties.find(qn("w:b")) is None and run_properties.insert(0, OxmlElement("w:b"))
                for colour in run_properties.findall(qn("w:color")):
                    run_properties.remove(colour)
                colour = OxmlElement("w:color")
                colour.set(qn("w:val"), on_solid.lstrip("#"))
                run_properties.append(colour)


def _handbook_box(paragraph, accent_role: str, fill_role: str, accent_size: int) -> None:
    """Box a paragraph like a Handbook callout or code block; neighbours with the same box merge."""
    from docforge.design import handbook_components

    if not handbook_components():
        return
    tokens = current_tokens()
    border, accent = tokens.color_value("border"), tokens.color_value(accent_role)
    properties = paragraph._p.get_or_add_pPr()
    edges = OxmlElement("w:pBdr")
    for side in ("top", "left", "bottom", "right"):
        size = accent_size if side == "left" else 4
        node = _border(side, accent if side == "left" else border, size)
        node.set(qn("w:space"), "8" if side in ("left", "right") else "4")
        edges.append(node)
    _put(properties, edges, _PPR_ORDER)
    _put(properties, _shade(tokens.color_value(fill_role)), _PPR_ORDER)


def _callout_kind(node) -> Optional[str]:
    """The kind of a ``blockquote.callout-<kind>``, or None for a plain quote."""
    from docforge.design.handbook import CALLOUT_KINDS

    classes = (node.get("class") or "").split()
    if "callout" not in classes:
        return None
    return next((name[len("callout-"):] for name in classes if name[len("callout-"):] in CALLOUT_KINDS), None)


def _callout_box(paragraph, kind: str) -> None:
    """Box a callout paragraph: the kind's accent on the left, its tint behind."""
    from docforge.design import handbook_components
    from docforge.design.handbook import callout_tokens

    if not handbook_components():
        return
    colours = callout_tokens()[kind]
    accent, tint = colours["accent"]["print"], colours["tint"]["print"]
    border = current_tokens().color_value("border")
    properties = paragraph._p.get_or_add_pPr()
    edges = OxmlElement("w:pBdr")
    for side in ("top", "left", "bottom", "right"):
        node = _border(side, accent if side == "left" else border, 32 if side == "left" else 4)
        node.set(qn("w:space"), "8" if side in ("left", "right") else "4")
        edges.append(node)
    _put(properties, edges, _PPR_ORDER)
    _put(properties, _shade(tint), _PPR_ORDER)


def _colour_callout_title(paragraph, kind: Optional[str]) -> None:
    """Paint a callout's title in its accent, in documents that take the Handbook look."""
    from docforge.design import handbook_components
    from docforge.design.handbook import callout_tokens

    if not kind or not handbook_components():
        return
    accent = RGBColor.from_string(callout_tokens()[kind]["accent"]["print"].lstrip("#"))
    for run in paragraph.runs:
        run.font.color.rgb = accent


class DocxRenderer(BaseRenderer):
    """Renders DocumentIR into a structured Word document (.docx)."""

    @property
    def target_format(self) -> str:
        return "docx"

    @document_brand
    def render(self, ir: DocumentIR, output_path: Path, template_dir: Path) -> RenderResult:
        try:
            fm = ir.frontmatter
            profile = profile_for(ir)
            styles = styles_for(profile, fm.template)
            date = draft_date(ir)
            self.toc_instruction: Any = None

            from docforge.profiles import resolve_base_docx
            from docforge.project import find_project_root

            root = find_project_root(ir.source_file.parent) if ir.source_file else None
            base_docx_path = resolve_base_docx(profile.base_docx, root)

            if base_docx_path:
                doc = Document(str(base_docx_path))
                # Clear body paragraphs while preserving headers and footers
                for p in list(doc.paragraphs):
                    p._element.getparent().remove(p._element)
            else:
                doc = Document()
                self._set_up_page(doc, Inches(profile.docx.margin_inches))

            from docforge.design import builtin_data
            from docforge.design.office import apply_docx_tokens
            apply_docx_tokens(doc, current_tokens())
            if current_tokens().space.page_margin_mm != builtin_data()["space"]["page_margin_mm"]:
                for section in doc.sections:
                    section.top_margin = section.bottom_margin = section.left_margin = section.right_margin = Mm(current_tokens().space.page_margin_mm)
            self._set_up_heading_styles(doc, styles)
            self._set_metadata(doc, ir, date, profile)

            is_proposal = profile.cover_page or profile.table_of_contents or profile.section_numbering
            has_cover_page = bool(profile.cover_page or fm.cover_page)
            has_toc = bool(profile.table_of_contents or fm.table_of_contents or fm.toc)
            has_lof = wants_list(fm.list_of_figures, profile.list_of_figures)
            has_lot = wants_list(fm.list_of_tables, profile.list_of_tables)
            has_doc_control = bool(fm.document_control)
            has_glossary = bool(fm.glossary or profile.glossary)
            is_longdoc = (
                is_proposal
                or has_cover_page
                or has_toc
                or has_lof
                or has_lot
                or has_doc_control
                or has_glossary
                or bool(fm.caption_numbering or profile.caption_numbering)
                or bool(fm.annexes_from or profile.annexes_from)
            )

            draft_dir = ir.source_file.parent if ir.source_file else None
            md_content = document_markdown(ir, root)
            if has_glossary:
                from docforge.longdoc.processor import (
                    inject_glossary_markdown,
                    load_glossary_terms,
                )

                glossary_str = fm.glossary or profile.glossary
                terms = load_glossary_terms(glossary_str or "", draft_dir, root)
                md_content = inject_glossary_markdown(
                    md_content, terms, is_spanish(fm), fm.annexes_from or profile.annexes_from
                )

            from docforge.longdoc.processor import (
                extract_table_captions_from_markdown,
                process_longdoc_headings_and_captions,
            )

            md_content, tbl_captions = extract_table_captions_from_markdown(md_content)
            raw_html = markdown_to_html(
                md_content, diagram_style=fm.diagram_style, icon_theme=fm.icon_theme
            )
            # The figures carry only the block index; the builder draws the parsed model.
            diagrams = [parse_diagram(block.source) for block in find_diagram_blocks(md_content)]
            builder = _DocxBuilder(
                doc,
                styles,
                profile.keep_role_date_with_next,
                is_proposal=is_proposal or is_longdoc,
                fits_tables=profile.fits_tables,
                draft_dir=draft_dir,
                diagrams=diagrams,
                diagram_style=fm.diagram_style,
                icon_theme=fm.icon_theme,
                print_look=fm.print_look,
            )

            toc_entries: List[Tuple[Any, Any, Any]] = []
            lof_entries: List[Tuple[Any, Any, Any]] = []
            lot_entries: List[Tuple[Any, Any, Any]] = []

            if is_proposal or is_longdoc:
                proc_html, ldoc_context = process_longdoc_headings_and_captions(
                    raw_html, ir, profile, table_captions=tbl_captions
                )
                if has_cover_page:
                    self._add_proposal_cover_page(builder, ir, profile)
                    if not (has_toc or has_doc_control or has_lof or has_lot) and fm.template != "two-column":
                        builder.doc.add_page_break()

                if has_doc_control and ldoc_context.document_control:
                    if has_cover_page:
                        builder.doc.add_page_break()
                    self._add_document_control(builder, ir, profile, ldoc_context.document_control)

                toc_depth = fm.toc_depth or profile.toc_depth or 3
                if has_toc:
                    if has_cover_page or has_doc_control:
                        builder.doc.add_page_break()
                    toc_entries = self._add_proposal_toc(
                        builder, ir, profile, ldoc_context.toc_items, toc_depth=toc_depth
                    )

                # The lists follow the table of contents on the same page when they fit.
                if has_lof and ldoc_context.lof_items:
                    if (has_cover_page or has_doc_control) and not has_toc:
                        builder.doc.add_page_break()
                    lof_title = "Índice de figuras" if is_spanish(fm) else "List of Figures"
                    lof_entries = self._add_list_of_captions(
                        builder, ir, profile, ldoc_context.lof_items, lof_title
                    )

                if has_lot and ldoc_context.lot_items:
                    listed = has_toc or (has_lof and bool(ldoc_context.lof_items))
                    if (has_cover_page or has_doc_control) and not listed:
                        builder.doc.add_page_break()
                    lot_title = "Índice de tablas" if is_spanish(fm) else "List of Tables"
                    lot_entries = self._add_list_of_captions(
                        builder, ir, profile, ldoc_context.lot_items, lot_title
                    )

                if (has_toc or has_lof or has_lot) and fm.template != "two-column":
                    builder.doc.add_page_break()

                if fm.template == "two-column":
                    if has_cover_page or has_doc_control or has_toc or has_lof or has_lot:
                        body_section = builder.doc.add_section()
                    else:
                        body_section = builder.doc.sections[0]
                    cols = body_section._sectPr.find(qn("w:cols"))
                    if cols is None:
                        cols = OxmlElement("w:cols")
                        body_section._sectPr.insert_element_before(
                            cols,
                            "w:formProt", "w:vAlign", "w:noEndnote", "w:titlePg", "w:textDirection",
                            "w:bidi", "w:rtlGutter", "w:docGrid", "w:printerSettings", "w:sectPrChange",
                        )
                    cols.set(qn("w:num"), "2")
                    cols.set(qn("w:space"), "720")
                    # python-docx sizes new tables to the page, wider than one column.
                    builder.table_width = (
                        body_section.page_width - body_section.left_margin - body_section.right_margin - Pt(36)
                    ) // 2

                root = lxml_html.fragment_fromstring(proc_html, create_parent="div")
                if profile.fits_tables and fm.template != "two-column":
                    turn_wide_tables(
                        root,
                        section_text_width(builder.doc.sections[-1]),
                        styles["table_cell"].size,
                    )
            else:
                self._add_header(builder, ir, profile)
                root = lxml_html.fragment_fromstring(raw_html, create_parent="div")

            builder.render_children(root)
            if profile.signature:
                builder.finish()
                self._add_signature(builder, ir, profile)

            warnings: List[str] = []
            all_list_entries = toc_entries + lof_entries + lot_entries
            if (is_proposal or is_longdoc) and all_list_entries:
                warnings.extend(self._fill_proposal_toc_pages(doc, builder, all_list_entries, date, ir))

            output_path.parent.mkdir(parents=True, exist_ok=True)
            _save_deterministic(doc, output_path, date)
            page_count = None
            sibling_pdf = output_path.with_suffix(".pdf")
            if sibling_pdf.is_file() and ir.source_file is not None:
                from docforge.build_state import artifact_problems
                from docforge.project import find_project_root as _project_root

                if not artifact_problems(
                    ir.source_file,
                    output_path.parent,
                    root=_project_root(ir.source_file.parent),
                    formats=("pdf",),
                ):
                    try:
                        page_count = len(pypdf.PdfReader(str(sibling_pdf)).pages)
                    except pypdf.errors.PyPdfError:
                        page_count = None
            finalize_office_package(
                output_path,
                kind="docx",
                application=fm.application,
                page_count=page_count,
                remove_thumbnail=base_docx_path is None,
                preview=False,
            )

            return RenderResult(
                format="docx",
                output_path=output_path,
                page_count=None,
                success=True,
                warnings=warnings,
            )
        except Exception as e:
            return RenderResult(
                format="docx",
                output_path=output_path,
                page_count=None,
                success=False,
                error_message=str(e)
            )

    def _set_up_page(self, doc, margin) -> None:
        for section in doc.sections:
            section.page_width = Mm(210)
            section.page_height = Mm(297)
            section.top_margin = margin
            section.bottom_margin = margin
            section.left_margin = margin
            section.right_margin = margin

    def _set_up_heading_styles(self, doc, styles: Dict[str, BlockStyle]) -> None:
        """Make the Word heading styles match the look of the document."""
        for key in ("h2", "h3", "h4", "h5", "h6"):
            spec = styles[key]
            style = doc.styles[spec.word_style]
            properties = style.element.get_or_add_rPr()
            for name in ("w:rFonts", "w:color"):  # both carry theme values that would win
                existing = properties.find(qn(name))
                if existing is not None:
                    properties.remove(existing)
            style.font.name = spec.font
            style.font.size = Pt(spec.size)
            style.font.bold = spec.bold
            style.font.color.rgb = spec.color

    def _set_metadata(self, doc, ir: DocumentIR, date: datetime, profile: DocumentProfile) -> None:
        fm = ir.frontmatter
        author = document_author(fm, profile)
        language = language_tag(fm.language)

        core = doc.core_properties
        core.author = author
        core.last_modified_by = author
        core.title = document_display_title(fm, profile)
        core.language = language
        core.created = date
        core.modified = date
        core.revision = 1
        clean_core_properties(core)

        defaults = doc.styles.element.xpath("w:docDefaults/w:rPrDefault/w:rPr")[0]
        lang = defaults.find(qn("w:lang"))
        if lang is None:
            lang = OxmlElement("w:lang")
            defaults.append(lang)
        lang.set(qn("w:val"), language)

    def _add_header(self, builder: _DocxBuilder, ir: DocumentIR, profile: DocumentProfile) -> None:
        fm = ir.frontmatter
        styles = builder.styles
        builder.add_text_paragraph(fm.title, styles["title"])
        if fm.subtitle:
            builder.add_text_paragraph(fm.subtitle, styles["subtitle"])
        # A pack type without a cover page shows its fields under the title instead.
        cover_meta = getattr(fm, "cover_meta", None)
        if isinstance(cover_meta, dict) and cover_meta:
            self._add_meta_pairs(builder, [(str(k), str(v)) for k, v in cover_meta.items()], space=4)

        if fm.contact:
            parts = [str(fm.contact[key]) for key in profile.contact_keys if fm.contact.get(key)]
            if parts:
                builder.add_text_paragraph("  |  ".join(parts), styles["contact"])

        company = getattr(fm, "target_company", None)
        role = getattr(fm, "target_role", None)
        if profile.recipient and (company or role):
            spec = styles["recipient"]
            paragraph = builder.new_paragraph(spec)
            if company:
                builder.add_run(paragraph, f"{company}\n", spec)
            if role:
                label = "Referencia" if is_spanish(fm) else "Re"
                builder.add_run(paragraph, f"{label}: {role}", styles["recipient_role"])

    def _add_signature(self, builder: _DocxBuilder, ir: DocumentIR, profile: DocumentProfile) -> None:
        fm = ir.frontmatter
        spec = builder.styles["closing"]
        paragraph = builder.new_paragraph(spec)
        builder.add_run(paragraph, f"{closing_text(fm, profile)}\n\n", spec)
        builder.add_run(paragraph, fm.title, builder.styles["signature"])

    def _add_meta_pairs(
        self,
        builder: _DocxBuilder,
        pairs: List[Tuple[str, Any]],
        space: float,
        trailing_break: bool = False,
    ) -> None:
        """One paragraph of bold ``label:`` and value lines."""
        styles = builder.styles
        p_meta = builder.new_paragraph(styles["body"])
        p_meta.paragraph_format.space_before = Pt(space)
        p_meta.paragraph_format.space_after = Pt(space)
        for index, (label, val) in enumerate(pairs):
            r_lbl = p_meta.add_run(f"{label}: ")
            r_lbl.font.name = styles["body"].font
            r_lbl.font.size = Pt(styles["body"].size)
            r_lbl.font.bold = True
            r_lbl.font.color.rgb = _rgb(docx_values()["heading"])

            last = index == len(pairs) - 1
            r_val = p_meta.add_run(f"{val}\n" if trailing_break or not last else str(val))
            r_val.font.name = styles["body"].font
            r_val.font.size = Pt(styles["body"].size)
            r_val.font.color.rgb = styles["body"].color or _rgb(docx_values()["text"])

    def _add_proposal_cover_page(
        self, builder: _DocxBuilder, ir: DocumentIR, profile: DocumentProfile
    ) -> None:
        fm: Any = ir.frontmatter  # a pack may add cover fields (client, reference, valid_until)
        styles = builder.styles
        is_es = is_spanish(fm)

        p_title = builder.new_paragraph(styles["title"])
        p_title.paragraph_format.space_before = Pt(36)
        p_title.paragraph_format.space_after = Pt(12)
        builder.add_run(p_title, fm.title, styles["title"])

        if fm.subtitle:
            p_sub = builder.new_paragraph(styles["subtitle"])
            p_sub.paragraph_format.space_after = Pt(36)
            builder.add_run(p_sub, fm.subtitle, styles["subtitle"])

        labels = {
            "client": "Cliente" if is_es else "Client",
            "reference": "Referencia" if is_es else "Reference",
            "date": "Fecha" if is_es else "Date",
            "valid_until": "Válida hasta" if is_es else "Valid until",
        }

        meta_pairs = []
        if getattr(fm, "client", None):
            meta_pairs.append((labels["client"], fm.client))
        if getattr(fm, "reference", None):
            meta_pairs.append((labels["reference"], fm.reference))
        if fm.date:
            meta_pairs.append((labels["date"], fm.date))
        if getattr(fm, "valid_until", None):
            meta_pairs.append((labels["valid_until"], fm.valid_until))
        # A pack may expose extra cover fields without the renderer knowing its type.
        cover_meta = getattr(fm, "cover_meta", None)
        if isinstance(cover_meta, dict):
            for label, value in cover_meta.items():
                meta_pairs.append((str(label), str(value)))

        if meta_pairs:
            self._add_meta_pairs(builder, meta_pairs, space=24, trailing_break=True)

        if fm.contact:
            parts = [str(fm.contact[key]) for key in profile.contact_keys if fm.contact.get(key)]
            if parts:
                p_contact = builder.new_paragraph(styles["contact"])
                p_contact.paragraph_format.space_before = Pt(36)
                builder.add_run(p_contact, "  |  ".join(parts), styles["contact"])

    def _add_document_control(
        self,
        builder: _DocxBuilder,
        ir: DocumentIR,
        profile: DocumentProfile,
        dc_data: Any,
    ) -> None:
        is_es = is_spanish(ir.frontmatter)
        styles = builder.styles

        p_title = builder.new_paragraph(styles["h1"])
        builder.add_run(
            p_title, "Control del documento" if is_es else "Document Control", styles["h1"]
        )

        fields = [
            ("Versión" if is_es else "Version", dc_data.version or "—"),
            ("Estado" if is_es else "Status", dc_data.status or "—"),
            ("Responsable" if is_es else "Owner", dc_data.owner or "—"),
            (
                "Revisores" if is_es else "Reviewers",
                ", ".join(dc_data.reviewers) if dc_data.reviewers else "—",
            ),
        ]
        if dc_data.approvers:
            fields.append(
                (
                    "Aprobadores" if is_es else "Approvers",
                    ", ".join(dc_data.approvers),
                )
            )

        table = builder.doc.add_table(rows=len(fields), cols=2)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        if any(s.name == "Table Grid" for s in builder.doc.styles):
            table.style = "Table Grid"

        for i, (label, val) in enumerate(fields):
            cell_lbl = table.cell(i, 0)
            cell_val = table.cell(i, 1)
            p_lbl = cell_lbl.paragraphs[0]
            builder.add_run(p_lbl, label, styles["body"], _InlineFormat(bold=True))
            p_val = cell_val.paragraphs[0]
            builder.add_run(p_val, val, styles["body"])
        _handbook_table(table, header=False)

        if dc_data.history:
            p_hist = builder.new_paragraph(styles["h2"])
            p_hist.paragraph_format.space_before = Pt(18)
            builder.add_run(
                p_hist, "Historial de versiones" if is_es else "Revision History", styles["h2"]
            )

            cols = (
                ["Versión", "Fecha", "Autor", "Cambios"]
                if is_es
                else ["Version", "Date", "Author", "Changes"]
            )
            h_table = builder.doc.add_table(rows=len(dc_data.history) + 1, cols=4)
            h_table.alignment = WD_TABLE_ALIGNMENT.CENTER
            if any(s.name == "Table Grid" for s in builder.doc.styles):
                h_table.style = "Table Grid"

            for j, col_title in enumerate(cols):
                cell = h_table.cell(0, j)
                p = cell.paragraphs[0]
                builder.add_run(p, col_title, styles["table_header"], _InlineFormat(bold=True))

            for i, entry in enumerate(dc_data.history, start=1):
                vals = [entry.version, entry.date, entry.author, entry.changes]
                for j, val in enumerate(vals):
                    cell = h_table.cell(i, j)
                    p = cell.paragraphs[0]
                    builder.add_run(p, val, styles["table_cell"])
            _handbook_table(h_table, header=True)

    def _add_list_of_captions(
        self,
        builder: _DocxBuilder,
        ir: DocumentIR,
        profile: DocumentProfile,
        items: List[Any],
        title: str,
    ) -> List[Tuple[Any, Any, Any]]:
        if not items:
            return []
        p_heading = builder.new_paragraph(builder.styles["h1"])
        builder.add_run(p_heading, title, builder.styles["h1"])

        entries: List[Tuple[Any, Any, Any]] = []
        for index, item in enumerate(items):
            is_first = index == 0
            is_last = index == len(items) - 1
            p_entry = builder.new_paragraph(builder.styles["body"])
            hyperlink = self._add_toc_entry_xml(p_entry, item, is_first, is_last, builder.styles["body"])
            entries.append((p_entry, item, hyperlink))
        return entries

    def _add_proposal_toc(
        self,
        builder: _DocxBuilder,
        ir: DocumentIR,
        profile: DocumentProfile,
        toc_items: List[Any],
        toc_depth: int = 3,
    ) -> List[Tuple[Any, Any, Any]]:
        is_es = is_spanish(ir.frontmatter)
        toc_heading = "Índice" if is_es else "Table of Contents"
        p_heading = builder.new_paragraph(builder.styles["h1"])
        builder.add_run(p_heading, toc_heading, builder.styles["h1"])

        toc_items = [item for item in toc_items if item.level <= toc_depth]
        if not toc_items:
            return []

        entries: List[Tuple[Any, Any, Any]] = []
        for index, item in enumerate(toc_items):
            is_first = index == 0
            is_last = index == len(toc_items) - 1
            p_entry = builder.new_paragraph(builder.styles["body"])
            p_entry.paragraph_format.left_indent = Pt(12 * (item.level - 1))
            hyperlink = self._add_toc_entry_xml(
                p_entry, item, is_first, is_last, builder.styles["body"], toc_depth=toc_depth
            )
            entries.append((p_entry, item, hyperlink))
        return entries

    def _toc_run_properties(self, spec: BlockStyle) -> Any:
        rPr = OxmlElement("w:rPr")
        fonts = OxmlElement("w:rFonts")
        for attribute in ("w:ascii", "w:hAnsi", "w:cs"):
            fonts.set(qn(attribute), spec.font)
        rPr.append(fonts)
        rPr.append(OxmlElement("w:noProof"))
        size = OxmlElement("w:sz")
        size.set(qn("w:val"), str(int(spec.size * 2)))
        rPr.append(size)
        return rPr

    def _add_toc_entry_xml(
        self,
        paragraph,
        item: Any,
        is_first: bool,
        is_last: bool,
        spec: BlockStyle,
        toc_depth: int = 3,
    ) -> Any:
        if is_first:
            r_begin = OxmlElement("w:r")
            fld_begin = OxmlElement("w:fldChar")
            fld_begin.set(qn("w:fldCharType"), "begin")
            r_begin.append(fld_begin)
            paragraph._p.append(r_begin)

            r_instr = OxmlElement("w:r")
            instr = OxmlElement("w:instrText")
            instr.set(qn("xml:space"), "preserve")
            # \n omits page numbers. It is removed only after real numbers are filled.
            instr.text = f' TOC \\o "1-{toc_depth}" \\n \\h \\z \\u '
            self.toc_instruction = instr
            r_instr.append(instr)
            paragraph._p.append(r_instr)

            r_sep = OxmlElement("w:r")
            fld_sep = OxmlElement("w:fldChar")
            fld_sep.set(qn("w:fldCharType"), "separate")
            r_sep.append(fld_sep)
            paragraph._p.append(r_sep)

        hyperlink = OxmlElement("w:hyperlink")
        hyperlink.set(qn("w:anchor"), item.anchor)
        hyperlink.set(qn("w:history"), "1")

        r_text = OxmlElement("w:r")
        r_text.append(self._toc_run_properties(spec))
        t = OxmlElement("w:t")
        t.text = getattr(item, "title", str(item))
        r_text.append(t)
        hyperlink.append(r_text)

        paragraph._p.append(hyperlink)

        if is_last:
            r_end = OxmlElement("w:r")
            fld_end = OxmlElement("w:fldChar")
            fld_end.set(qn("w:fldCharType"), "end")
            r_end.append(fld_end)
            paragraph._p.append(r_end)

        return hyperlink

    @staticmethod
    def _normalize_toc_text(text: str) -> str:
        folded = unicodedata.normalize("NFKD", text.casefold())
        folded = "".join(char for char in folded if not unicodedata.combining(char))
        return re.sub(r"\s+", " ", folded).strip()

    @staticmethod
    def _pdf_page_texts(pdf_path: Path) -> List[str]:
        reader = pypdf.PdfReader(str(pdf_path))
        return [page.extract_text() or "" for page in reader.pages]

    def _find_toc_page(self, item: Any, pages: List[str], start: int) -> Optional[int]:
        """First page after the TOC/lists where the heading or caption is visible."""
        title = self._normalize_toc_text(getattr(item, "title", str(item)))
        bare = self._normalize_toc_text(re.sub(r"^\d+(?:\.\d+)*\.?\s+", "", title))
        label = self._normalize_toc_text(getattr(item, "label", ""))
        for index in range(start, len(pages)):
            lines = [self._normalize_toc_text(line) for line in pages[index].splitlines()]
            if any(line.startswith(title) for line in lines):
                return index + 1
            if bare and len(bare) >= 4 and any(line.startswith(bare) for line in lines):
                return index + 1
            if label and any(line.startswith(label) for line in lines):
                return index + 1
        for index in range(start, len(pages)):
            text = self._normalize_toc_text(pages[index])
            if title in text:
                return index + 1
            if bare and len(bare) >= 4 and bare in text:
                return index + 1
            if label and label in text:
                return index + 1
        return None

    def _first_body_page(self, pages: List[str], entries: List[Tuple[Any, Any, Any]], is_es: bool) -> int:
        """Index of the page after the table of contents and the lists of figures and tables."""
        titles = (
            ("Índice", "Índice de figuras", "Índice de tablas")
            if is_es
            else ("Table of Contents", "List of Figures", "List of Tables")
        )
        headings = {self._normalize_toc_text(title) for title in titles}
        page_lines = [{self._normalize_toc_text(line) for line in text.splitlines()} for text in pages]
        front = [
            index
            for index, text in enumerate(pages)
            if page_lines[index] & headings or len(re.findall(r"\.{4,}", text)) >= 3
        ]
        start = max(front) + 1 if front else 1
        # A list longer than a page goes on without its title: the body begins where the first
        # heading of the table of contents is printed again.
        first = next((item for _, item, _ in entries if hasattr(item, "level")), None)
        if first is not None:
            title = self._normalize_toc_text(first.title)
            for index in range(start, len(pages)):
                if any(line.startswith(title) for line in page_lines[index]):
                    return index
        return start

    @staticmethod
    def _toc_tab_position_twips(doc) -> int:
        try:
            section = doc.sections[0]
            width = section.page_width - section.left_margin - section.right_margin
            return int(width // 635)
        except (AttributeError, TypeError):
            return 9000

    def _fill_proposal_toc_pages(
        self,
        doc,
        builder: _DocxBuilder,
        entries: List[Tuple[Any, Any, Any]],
        date: datetime,
        ir: DocumentIR,
    ) -> List[str]:
        """Measure heading pages with LibreOffice and write them into the cached TOC."""
        soffice = shutil.which("soffice")
        if soffice is None:
            return ["LibreOffice ('soffice') is not installed; TOC page numbers were left blank."]

        try:
            with tempfile.TemporaryDirectory(prefix="docforge-toc-") as tmp:
                workdir = Path(tmp)
                temp_docx = workdir / "toc.docx"
                _save_deterministic(doc, temp_docx, date)
                subprocess.run(
                    [
                        soffice,
                        f"-env:UserInstallation={(workdir / 'profile').as_uri()}",
                        "--headless",
                        "--convert-to",
                        "pdf",
                        "--outdir",
                        str(workdir),
                        str(temp_docx),
                    ],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    check=True,
                    timeout=_TOC_SOFFICE_TIMEOUT,
                )
                converted = workdir / "toc.pdf"
                if not converted.is_file():
                    raise RuntimeError("LibreOffice produced no PDF")
                pages = self._pdf_page_texts(converted)
        except (OSError, subprocess.SubprocessError, RuntimeError, pypdf.errors.PyPdfError) as error:
            return [
                f"Could not compute TOC page numbers: {error}. "
                "The TOC field will fill them in Word."
            ]

        start = self._first_body_page(pages, entries, is_spanish(ir.frontmatter))

        page_map: Dict[str, int] = {}
        missing: List[str] = []
        for _, item, _ in entries:
            page = self._find_toc_page(item, pages, start)
            if page is None:
                missing.append(item.title)
            else:
                page_map[item.anchor] = page

        if missing:
            return [
                "Could not locate TOC page(s) for: " + ", ".join(missing) + ". "
                "Page numbers were left blank."
            ]

        tab_position = self._toc_tab_position_twips(doc)
        for paragraph, item, hyperlink in entries:
            page = page_map[item.anchor]
            paragraph.paragraph_format.tab_stops.add_tab_stop(
                Twips(tab_position), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS
            )
            r_tab = OxmlElement("w:r")
            r_tab.append(OxmlElement("w:tab"))
            hyperlink.append(r_tab)

            r_page = OxmlElement("w:r")
            r_page.append(self._toc_run_properties(builder.styles["body"]))
            text = OxmlElement("w:t")
            text.text = str(page)
            r_page.append(text)
            hyperlink.append(r_page)

        if self.toc_instruction is not None:
            depth = getattr(ir.frontmatter, "toc_depth", None) or profile_for(ir).toc_depth or 3
            self.toc_instruction.text = f' TOC \\o "1-{depth}" \\h \\z \\u '
        return []

