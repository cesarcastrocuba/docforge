"""Word, HTML and PowerPoint sources for ``docforge import`` (platform N R8).

- Word: the ``ingest`` extractor's structure (headings by outline level, lists,
  tables) plus images, links, bold and italic. Tracked changes are read as
  accepted (insertions kept, deletions dropped); they and the comments are
  counted in a note, never carried into the draft.
- HTML: the main content (``<main>``, else ``<article>``, else the body),
  without navigation, scripts and styles. Images are copied only from the
  page's own folder; nothing is fetched over the network.
- PowerPoint: a deck draft, one slide per section, with its title, bullets,
  tables, pictures and speaker notes as ``Note:``; the layout comment is
  guessed from the slide layout's name.
"""

from __future__ import annotations

import re
from html import unescape
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from typing import Dict, List, Optional, Tuple

from docforge.importing import FILES_DIR, Converted, unique

SUFFIXES: Dict[str, str] = {".docx": "word", ".html": "html", ".htm": "html", ".pptx": "powerpoint"}
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"


def convert(source: Path) -> Converted:
    suffix = source.suffix.lower()
    if suffix == ".docx":
        return convert_docx(source)
    if suffix in (".html", ".htm"):
        return convert_html(source)
    return convert_pptx(source)


# Word


def _on(element, name: str) -> bool:
    found = element.find(f"{W}{name}") if element is not None else None
    if found is None:
        return False
    return found.get(f"{W}val", "true") not in ("0", "false", "none")


def _wrap(text: str, bold: bool, italic: bool) -> str:
    if not text.strip():
        return text
    lead = text[: len(text) - len(text.lstrip())]
    trail = text[len(text.rstrip()):]
    core = text.strip()
    if bold and italic:
        core = f"***{core}***"
    elif bold:
        core = f"**{core}**"
    elif italic:
        core = f"*{core}*"
    return lead + core + trail


class _Word:
    def __init__(self, document, converted: Converted):
        self.document = document
        self.converted = converted
        self.taken: set = set()
        self.insertions = 0
        self.deletions = 0

    def image(self, rid: str) -> str:
        part = self.document.part.related_parts.get(rid)
        if part is None:
            return ""
        name = unique(PurePosixPath(str(part.partname)).name, self.taken)
        self.converted.images.append((name, part.blob))
        return f"![]({FILES_DIR}/{name})"

    def runs(self, element) -> List[Tuple[str, bool, bool]]:
        """``(text, bold, italic)`` pieces of a paragraph or of part of one."""
        pieces: List[Tuple[str, bool, bool]] = []
        for child in element:
            tag = child.tag
            if tag == f"{W}r":
                properties = child.find(f"{W}rPr")
                bold, italic = _on(properties, "b"), _on(properties, "i")
                for item in child:
                    if item.tag == f"{W}t":
                        pieces.append((item.text or "", bold, italic))
                    elif item.tag in (f"{W}tab", f"{W}br", f"{W}cr"):
                        pieces.append((" ", False, False))
                    elif item.tag == f"{W}drawing" or item.tag.endswith("}pict"):
                        for blip in item.iter(f"{A}blip"):
                            reference = self.image(blip.get(f"{R}embed", ""))
                            if reference:
                                pieces.append((reference, False, False))
            elif tag == f"{W}hyperlink":
                inner = self.join(self.runs(child))
                target = None
                rid = child.get(f"{R}id")
                if rid and rid in self.document.part.rels:
                    target = self.document.part.rels[rid].target_ref
                pieces.append((f"[{inner}]({target})" if target and inner else inner, False, False))
            elif tag == f"{W}ins":
                self.insertions += 1
                pieces.extend(self.runs(child))
            elif tag in (f"{W}del", f"{W}moveFrom"):
                self.deletions += 1
            elif tag in (f"{W}smartTag", f"{W}sdt", f"{W}sdtContent", f"{W}fldSimple", f"{W}moveTo"):
                pieces.extend(self.runs(child))
        return pieces

    @staticmethod
    def join(pieces: List[Tuple[str, bool, bool]]) -> str:
        merged: List[List] = []
        for text, bold, italic in pieces:
            if merged and merged[-1][1] == bold and merged[-1][2] == italic:
                merged[-1][0] += text
            else:
                merged.append([text, bold, italic])
        return re.sub(r"[ \t]+", " ", "".join(_wrap(t, b, i) for t, b, i in merged)).strip()


def convert_docx(source: Path) -> Converted:
    from docx import Document
    from docx.table import Table

    from docforge.ingest.extractors import (
        is_list_paragraph,
        iter_block_items,
        markdown_table,
        paragraph_heading_level,
    )

    document = Document(str(source))
    converted = Converted(body="")
    word = _Word(document, converted)
    blocks: List[str] = []
    items: List[str] = []
    title = (document.core_properties.title or "").strip() or None

    def flush() -> None:
        if items:
            blocks.append("\n".join(items))
            items.clear()

    for block in iter_block_items(document):
        if isinstance(block, Table):
            flush()
            table = markdown_table(block)
            if table:
                blocks.append(table)
            continue
        text = word.join(word.runs(block._p))
        if not text:
            continue
        style = (block.style.name if block.style is not None else "") or ""
        if style.strip().lower() == "title":
            title = title or text.replace("*", "")
            continue
        level = paragraph_heading_level(block)
        if level:
            flush()
            blocks.append(f"{'#' * level} {text.replace('*', '')}")
        elif is_list_paragraph(block):
            marker = "1." if "number" in style.lower() else "-"
            items.append(f"{marker} {text}")
        else:
            flush()
            blocks.append(text)
    flush()
    converted.body = "\n\n".join(blocks).strip() + "\n"
    converted.title = title
    comments = 0
    for part in document.part.package.iter_parts():
        if str(part.partname).endswith("/comments.xml"):
            comments += len(re.findall(rb"<w:comment\b", part.blob))
    if word.insertions or word.deletions:
        converted.notes.append((
            "import_tracked_changes",
            f"{word.insertions} insertion(s) kept and {word.deletions} deletion(s) dropped, as if accepted",
        ))
    if comments:
        converted.notes.append(("import_comments", f"{comments} comment(s) dropped"))
    return converted


# HTML


_BLOCKS = {"p", "div", "section", "article", "main", "header", "footer", "figure", "figcaption", "aside"}
_DROPPED = {"script", "style", "nav", "noscript", "template", "svg", "form", "button", "iframe"}


class _HtmlToMarkdown(HTMLParser):
    def __init__(self, source: Path, converted: Converted):
        super().__init__(convert_charrefs=True)
        self.source = source
        self.converted = converted
        self.taken: set = set()
        self.out: List[str] = []
        self.line: List[str] = []
        self.skip = 0
        self.lists: List[Tuple[str, int]] = []
        self.pre = False
        self.table: Optional[List[List[str]]] = None
        self.cell: Optional[List[str]] = None
        self.link: Optional[str] = None
        self.heading: Optional[int] = None
        self.quote = 0
        self.dropped: set = set()

    def text(self, value: str) -> None:
        (self.cell if self.cell is not None else self.line).append(value)

    def end_line(self) -> None:
        text = "".join(self.line)
        self.line = []
        if not self.pre:
            marker = re.match(r"^( *)(?:\d+\.|-) ", text)
            text = (marker.group(1) if marker else "") + re.sub(r"\s+", " ", text).strip()
        if not text:
            return
        if self.heading:
            text = "#" * self.heading + " " + text.replace("*", "")
        self.out.append("> " * self.quote + text)

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag in _DROPPED:
            self.dropped.add(tag)
            self.skip += 1
            return
        if self.skip:
            return
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.end_line()
            self.out.append("")
            self.heading = int(tag[1])
        elif tag in _BLOCKS:
            self.end_line()
            self.out.append("")
        elif tag == "br":
            self.text("\n" if self.pre else " ")
        elif tag in ("ul", "ol"):
            self.end_line()
            self.lists.append((tag, 0))
        elif tag == "li":
            self.end_line()
            kind, count = self.lists[-1] if self.lists else ("ul", 0)
            if self.lists:
                self.lists[-1] = (kind, count + 1)
            indent = "  " * max(0, len(self.lists) - 1)
            self.line.append(f"{indent}{count + 1}. " if kind == "ol" else f"{indent}- ")
        elif tag == "pre":
            self.end_line()
            self.out.extend(["", "```"])
            self.pre = True
        elif tag == "code" and not self.pre:
            self.text("`")
        elif tag in ("strong", "b"):
            self.text("**")
        elif tag in ("em", "i"):
            self.text("*")
        elif tag == "a":
            self.link = attributes.get("href")
            self.text("[")
        elif tag == "blockquote":
            self.end_line()
            self.quote += 1
        elif tag == "table":
            self.end_line()
            self.table = []
        elif tag == "tr" and self.table is not None:
            self.table.append([])
        elif tag in ("td", "th") and self.table is not None:
            self.cell = []
        elif tag == "img":
            self.text(self.image(attributes.get("src") or "", attributes.get("alt") or ""))
        elif tag == "hr":
            self.end_line()

    def handle_endtag(self, tag):
        if tag in _DROPPED:
            self.skip = max(0, self.skip - 1)
            return
        if self.skip:
            return
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.end_line()
            self.out.append("")
            self.heading = None
        elif tag in _BLOCKS or tag == "li":
            self.end_line()
            if tag != "li":
                self.out.append("")
        elif tag in ("ul", "ol"):
            self.end_line()
            if self.lists:
                self.lists.pop()
            if not self.lists:
                self.out.append("")
        elif tag == "pre":
            self.out.extend("".join(self.line).strip("\n").split("\n"))
            self.line = []
            self.out.extend(["```", ""])
            self.pre = False
        elif tag == "code" and not self.pre:
            self.text("`")
        elif tag in ("strong", "b"):
            self.text("**")
        elif tag in ("em", "i"):
            self.text("*")
        elif tag == "a":
            self.text(f"]({self.link})" if self.link else "]")
            self.link = None
        elif tag == "blockquote":
            self.end_line()
            self.quote = max(0, self.quote - 1)
            self.out.append("")
        elif tag in ("td", "th") and self.table is not None and self.cell is not None:
            if not self.table:
                self.table.append([])
            self.table[-1].append(re.sub(r"\s+", " ", "".join(self.cell)).strip())
            self.cell = None
        elif tag == "table" and self.table is not None:
            from docforge.ingest.extractors import format_markdown_table

            rows = [row for row in self.table if row]
            self.table = None
            if rows:
                self.out.extend(["", format_markdown_table(rows), ""])

    def handle_data(self, data):
        if self.skip:
            return
        self.text(data if self.pre else data.replace("\n", " "))

    def image(self, src: str, alt: str) -> str:
        if src.startswith("data:"):
            self.converted.notes.append(("import_remote_image", "an inline data: image was left out"))
            return ""
        if not src or re.match(r"^[a-z][a-z0-9+.-]*:", src) or src.startswith("//"):
            self.converted.notes.append(("import_remote_image", f"image '{src}' is not downloaded"))
            return f"![{alt}]({src})"
        folder = self.source.parent.resolve()
        path = (folder / unescape(src)).resolve()
        if not path.is_relative_to(folder) or not path.is_file():
            self.converted.notes.append(("import_missing_image", f"image '{src}' is not in the page's folder"))
            return f"![{alt}]({src})"
        name = unique(path.name, self.taken)
        self.converted.images.append((name, path.read_bytes()))
        return f"![{alt}]({FILES_DIR}/{name})"


def _main_content(text: str) -> str:
    for tag in ("main", "article"):
        match = re.search(rf"<{tag}\b[^>]*>(.*)</{tag}\s*>", text, re.S | re.I)
        if match:
            return match.group(1)
    match = re.search(r"<body\b[^>]*>(.*)</body\s*>", text, re.S | re.I)
    return match.group(1) if match else text


def convert_html(source: Path) -> Converted:
    text = source.read_text(encoding="utf-8", errors="replace")
    converted = Converted(body="")
    head = re.search(r"<title[^>]*>(.*?)</title>", text, re.S | re.I)
    parser = _HtmlToMarkdown(source, converted)
    parser.feed(_main_content(text))
    parser.close()
    parser.end_line()
    body = re.sub(r"\n{3,}", "\n\n", "\n".join(parser.out)).strip() + "\n"
    converted.body = body
    first = re.search(r"^# (.+)$", body, re.M)
    converted.title = (unescape(head.group(1)).strip() if head else None) or (first.group(1) if first else None)
    if parser.dropped:
        converted.notes.append(("import_dropped", "dropped " + ", ".join(f"<{t}>" for t in sorted(parser.dropped))))
    return converted


# PowerPoint


def _layout(name: str, index: int) -> str:
    lowered = (name or "").lower()
    if "section" in lowered:
        return "section"
    if "two" in lowered or "comparison" in lowered:
        return "two-column"
    if "picture" in lowered or "image" in lowered:
        return "image"
    if any(word in lowered for word in ("closing", "end", "thank")):
        return "closing"
    if "title" in lowered and "content" not in lowered and "only" not in lowered:
        return "title" if index == 1 else "section"
    return "content"


def convert_pptx(source: Path) -> Converted:
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    from docforge.ingest.extractors import (
        CELL_WHITESPACE_RE,
        format_markdown_table,
        iter_pptx_shapes,
        pptx_text_frame_markdown,
    )

    deck = Presentation(str(source))
    converted = Converted(body="")
    taken: set = set()
    slides: List[str] = []
    for index, slide in enumerate(deck.slides, start=1):
        title_shape = slide.shapes.title
        title = ""
        if title_shape is not None and title_shape.has_text_frame:
            title = CELL_WHITESPACE_RE.sub(" ", title_shape.text_frame.text.replace("\x0b", " ")).strip()
        if index == 1 and title:
            converted.title = title
        parts = [f"<!-- layout: {_layout(slide.slide_layout.name, index)} -->"]
        if title:
            parts.append(f"# {title}")
        items: List[Tuple[int, int, int, str]] = []
        for order, (top, left, shape) in enumerate(iter_pptx_shapes(slide.shapes)):
            if title_shape is not None and shape._element is title_shape._element:
                continue
            block = ""
            if getattr(shape, "has_table", False):
                block = format_markdown_table([[cell.text for cell in row.cells] for row in shape.table.rows])
            elif getattr(shape, "shape_type", None) == MSO_SHAPE_TYPE.PICTURE:
                # TODO(R13): a DocForge-built diagram here could come back as YAML.
                image = shape.image
                name = unique(f"slide-{index}.{image.ext}", taken)
                converted.images.append((name, image.blob))
                block = f"![{shape.name}]({FILES_DIR}/{name})"
            elif getattr(shape, "has_text_frame", False):
                block = pptx_text_frame_markdown(shape.text_frame, shape)
            if block:
                items.append((int(round(top / 76200.0)), int(round(left)), order, block))
        items.sort()
        parts.extend(item[3] for item in items)
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame is not None:
            notes = pptx_text_frame_markdown(slide.notes_slide.notes_text_frame)
            if notes:
                parts.append("Note:\n" + notes)
        slides.append("\n\n".join(parts))
    converted.body = "\n\n---\n\n".join(slides).strip() + "\n"
    return converted
