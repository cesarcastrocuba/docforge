"""Deterministic document text extractors for PDF, DOCX, TXT, and Markdown."""

from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple, Union

import pypdf
from docx import Document
from docx.document import Document as DocxDocument
from docx.table import Table
from docx.text.paragraph import Paragraph
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE, PP_PLACEHOLDER
from pptx.oxml.ns import qn

from docforge.plugins import entry_points_for

EXTRACTOR_GROUP = "docforge.extractors"
SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".doc", ".pptx", ".txt", ".md", ".markdown"}

_TRAILING_WHITESPACE_RE = re.compile(r"[ \t]+\n")
_MULTIPLE_BLANK_LINES_RE = re.compile(r"\n{3,}")
_HEADING_STYLE_RE = re.compile(r"heading[\s_-]*([1-6])$")
CELL_WHITESPACE_RE = re.compile(r"\s+")


def compute_file_sha256(file_path: Path) -> str:
    """Compute deterministic SHA-256 hash of a file."""
    digest = hashlib.sha256()
    with open(file_path, "rb") as file_handle:
        while chunk := file_handle.read(65536):
            digest.update(chunk)
    return digest.hexdigest()


def _clean_extracted_text(text: str) -> str:
    """Normalize line endings, remove control artifacts, and collapse blank runs."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\x00", "")
    # Form feeds represent page breaks; keep the separation before collapsing.
    text = text.replace("\x0c", "\n\n")
    text = _TRAILING_WHITESPACE_RE.sub("\n", text)
    text = _MULTIPLE_BLANK_LINES_RE.sub("\n\n", text)
    return text.strip()


_MAX_TABLE_CELL_CHARS = 40


def _check_tesseract(ocr_lang: str) -> None:
    tesseract = shutil.which("tesseract")
    if not tesseract:
        raise RuntimeError(
            "Tesseract OCR is not installed. Install 'tesseract-ocr' or run without --ocr."
        )
    try:
        res = subprocess.run(
            [tesseract, "--list-langs"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
            text=True,
            timeout=10,
        )
    except Exception as exc:
        raise RuntimeError(f"Failed to query Tesseract languages: {exc}") from exc

    available_langs = set()
    for line in res.stdout.splitlines():
        line = line.strip()
        if line and not line.startswith("List of available languages"):
            available_langs.add(line)

    requested_langs = [lang.strip() for lang in ocr_lang.split("+") if lang.strip()]
    for lang in requested_langs:
        if lang not in available_langs:
            avail_str = ", ".join(sorted(available_langs)) or "none"
            raise RuntimeError(
                f"Tesseract language '{lang}' is not installed. Available languages: {avail_str}."
            )

    pdftoppm = shutil.which("pdftoppm")
    if not pdftoppm:
        raise RuntimeError(
            "pdftoppm is not installed. Install 'poppler-utils' for OCR rasterization."
        )


def _ocr_page(pdf_path: Path, page_num: int, ocr_lang: str) -> str:
    pdftoppm = shutil.which("pdftoppm")
    if not pdftoppm:
        raise RuntimeError(
            "pdftoppm is not installed. Install 'poppler-utils' for OCR rasterization."
        )
    try:
        return _run_ocr_page(pdftoppm, pdf_path, page_num, ocr_lang)
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError(f"OCR failed on page {page_num} of {pdf_path}: {exc}") from exc


def _run_ocr_page(pdftoppm: str, pdf_path: Path, page_num: int, ocr_lang: str) -> str:
    with tempfile.TemporaryDirectory() as tmpdir:
        prefix = Path(tmpdir) / f"page_{page_num}"
        subprocess.run(
            [
                pdftoppm,
                "-png",
                "-r",
                "300",
                "-f",
                str(page_num),
                "-l",
                str(page_num),
                str(pdf_path),
                str(prefix),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
            timeout=60,
        )
        png_files = sorted(Path(tmpdir).glob(f"page_{page_num}*.png"))
        if not png_files:
            return ""
        tess_res = subprocess.run(
            ["tesseract", str(png_files[0]), "stdout", "-l", ocr_lang],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
            timeout=60,
        )
        return _clean_extracted_text(
            tess_res.stdout.decode("utf-8", errors="replace")
        )


def _extract_structured_from_pdf(
    pdf_path: Path,
    ocr: bool = False,
    ocr_lang: str = "spa+eng",
) -> str:
    pdftohtml = shutil.which("pdftohtml")
    if not pdftohtml:
        raise RuntimeError(
            "pdftohtml is not installed. Install 'poppler-utils' or run without --structured."
        )

    try:
        res = subprocess.run(
            [pdftohtml, "-xml", "-i", "-stdout", str(pdf_path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
            timeout=120,
        )
        xml_content = res.stdout.decode("utf-8", errors="replace")
        root = ET.fromstring(xml_content)
    except ET.ParseError:
        # The layout could not be read: plain text is better than guessing.
        return extract_text_from_pdf(pdf_path, ocr=ocr, ocr_lang=ocr_lang)
    except Exception as exc:
        raise RuntimeError(
            f"Failed to extract XML structure from PDF {pdf_path}: {exc}"
        ) from exc

    font_sizes = {
        fs.get("id"): float(fs.get("size", "0")) for fs in root.iter("fontspec")
    }

    sizes_counter: Counter[float] = Counter()
    for page in root.iter("page"):
        for text in page.iter("text"):
            txt = "".join(text.itertext()).strip()
            if txt:
                sizes_counter[font_sizes.get(text.get("font"), 0.0)] += 1

    body_size = sizes_counter.most_common(1)[0][0] if sizes_counter else 10.0
    larger_sizes = sorted(
        [s for s in sizes_counter if s >= body_size * 1.15 and s - body_size >= 1.5],
        reverse=True,
    )
    heading_levels = {s: idx + 1 for idx, s in enumerate(larger_sizes[:6])}

    def align_cols(
        r1: List[Tuple[float, float, float, str]],
        r2: List[Tuple[float, float, float, str]],
        tol: float = 20.0,
    ) -> bool:
        if len(r1) != len(r2) or len(r1) < 2:
            return False
        # Two columns of running text also align, but their cells are long.
        cells = r1 + r2
        if sum(len(cell[3]) for cell in cells) / len(cells) > _MAX_TABLE_CELL_CHARS:
            return False
        return all(abs(e1[1] - e2[1]) <= tol for e1, e2 in zip(r1, r2, strict=False))

    blocks: List[str] = []

    for page_idx, page in enumerate(root.iter("page"), start=1):
        elements: List[Tuple[float, float, float, str]] = []
        for text in page.iter("text"):
            txt = "".join(text.itertext()).strip()
            if not txt:
                continue
            top = float(text.get("top", "0"))
            left = float(text.get("left", "0"))
            font_id = text.get("font")
            size = font_sizes.get(font_id, 0.0)
            elements.append((top, left, size, txt))

        if not elements:
            if ocr:
                ocr_text = _ocr_page(pdf_path, page_idx, ocr_lang)
                if ocr_text:
                    blocks.append(ocr_text)
            continue

        elements.sort(key=lambda e: (e[0], e[1]))
        lines: List[List[Tuple[float, float, float, str]]] = []
        curr_line: List[Tuple[float, float, float, str]] = []
        curr_top: Optional[float] = None
        for elem in elements:
            if curr_top is None or abs(elem[0] - curr_top) <= 3.0:
                curr_line.append(elem)
                curr_top = elem[0]
            else:
                lines.append(sorted(curr_line, key=lambda e: e[1]))
                curr_line = [elem]
                curr_top = elem[0]
        if curr_line:
            lines.append(sorted(curr_line, key=lambda e: e[1]))

        i = 0
        joinable = False
        while i < len(lines):
            line = lines[i]
            # Table check
            if i + 1 < len(lines) and align_cols(line, lines[i + 1]):
                table_rows = [line, lines[i + 1]]
                i += 2
                while i < len(lines) and align_cols(table_rows[0], lines[i]):
                    table_rows.append(lines[i])
                    i += 1

                col_count = len(table_rows[0])
                headers = [r[3].replace("|", "\\|") for r in table_rows[0]]
                sep = ["---"] * col_count
                tbl_lines = [
                    "| " + " | ".join(headers) + " |",
                    "| " + " | ".join(sep) + " |",
                ]
                for r in table_rows[1:]:
                    cells = [item[3].replace("|", "\\|") for item in r]
                    tbl_lines.append("| " + " | ".join(cells) + " |")
                blocks.append("\n".join(tbl_lines))
                joinable = False
                continue

            # Heading check
            line_size = max(item[2] for item in line)
            if line_size in heading_levels:
                lvl = heading_levels[line_size]
                txt = " ".join(item[3] for item in line)
                hashes = "#" * lvl
                blocks.append(f"{hashes} {txt}")
                joinable = False
                i += 1
                continue

            # Plain text: consecutive lines form one paragraph unless a wider gap separates them.
            txt = " ".join(item[3] for item in line)
            previous_top = lines[i - 1][0][0] if i else None
            gap = line[0][0] - previous_top if previous_top is not None else None
            max_gap = max(item[2] for item in line) * 1.8
            if joinable and gap is not None and gap <= max_gap:
                blocks[-1] += f"\n{txt}"
            else:
                blocks.append(txt)
            joinable = True
            i += 1

    return _clean_extracted_text("\n\n".join(blocks))


def extract_text_from_pdf(
    pdf_path: Path,
    ocr: bool = False,
    ocr_lang: str = "spa+eng",
    structured: bool = False,
) -> str:
    """Extract text from PDF using pdftotext, pypdf, optional OCR, and structured extraction."""
    if not ocr and not structured:
        pdftotext = shutil.which("pdftotext")
        if pdftotext:
            try:
                result = subprocess.run(
                    [pdftotext, "-layout", "-enc", "UTF-8", str(pdf_path), "-"],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    check=True,
                    timeout=120,
                )
                cleaned_text = _clean_extracted_text(
                    result.stdout.decode("utf-8", errors="replace")
                )
                if cleaned_text:
                    return cleaned_text
            except (OSError, subprocess.SubprocessError):
                pass  # Fall back to pypdf below.

        try:
            reader = pypdf.PdfReader(str(pdf_path))
            page_texts = [page.extract_text() or "" for page in reader.pages]
            return _clean_extracted_text("\n\n".join(page_texts))
        except Exception as exc:
            raise RuntimeError(
                f"Failed to extract text from PDF {pdf_path}: {exc}"
            ) from exc

    if ocr:
        _check_tesseract(ocr_lang)

    if structured:
        return _extract_structured_from_pdf(pdf_path, ocr=ocr, ocr_lang=ocr_lang)

    try:
        reader = pypdf.PdfReader(str(pdf_path))
        num_pages = len(reader.pages)
    except Exception as exc:
        raise RuntimeError(f"Failed to open PDF {pdf_path}: {exc}") from exc

    pdftotext = shutil.which("pdftotext")
    extracted_pages: List[str] = []

    for page_idx in range(1, num_pages + 1):
        page_text = ""
        if pdftotext:
            try:
                result = subprocess.run(
                    [
                        pdftotext,
                        "-f",
                        str(page_idx),
                        "-l",
                        str(page_idx),
                        "-layout",
                        "-enc",
                        "UTF-8",
                        str(pdf_path),
                        "-",
                    ],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    check=True,
                    timeout=60,
                )
                page_text = _clean_extracted_text(
                    result.stdout.decode("utf-8", errors="replace")
                )
            except (OSError, subprocess.SubprocessError):
                pass
        if not page_text and page_idx <= len(reader.pages):
            page_text = _clean_extracted_text(
                reader.pages[page_idx - 1].extract_text() or ""
            )

        if page_text:
            extracted_pages.append(page_text)
        else:
            ocr_text = _ocr_page(pdf_path, page_idx, ocr_lang)
            extracted_pages.append(ocr_text)

    return _clean_extracted_text("\n\n".join(extracted_pages))


def iter_block_items(
    document: DocxDocument,
) -> Iterator[Union[Paragraph, Table]]:
    """Yield paragraphs and tables in document order without rebuilding the tree."""
    paragraph_map = {paragraph._p: paragraph for paragraph in document.paragraphs}
    table_map = {table._tbl: table for table in document.tables}

    for element in document.element.body.iterchildren():
        paragraph = paragraph_map.get(element)
        if paragraph is not None:
            yield paragraph
            continue

        table = table_map.get(element)
        if table is not None:
            yield table


def paragraph_heading_level(paragraph: Paragraph) -> int:
    """Return a Markdown heading level (1-6) for a Word heading style, else 0."""
    style = paragraph.style
    if style is None:
        return 0

    style_name = (style.name or "").strip().lower()
    style_id = (style.style_id or "").strip().lower()

    if style_name == "title" or style_id == "title":
        return 1

    for candidate in (style_name, style_id):
        match = _HEADING_STYLE_RE.match(candidate)
        if match:
            return int(match.group(1))

    return 0


def is_list_paragraph(paragraph: Paragraph) -> bool:
    """Detect bullet/numbered list paragraphs from style or numbering metadata."""
    style = paragraph.style
    if style is not None:
        style_name = (style.name or "").strip().lower()
        style_id = (style.style_id or "").strip().lower()
        if "list" in style_name or "bullet" in style_name:
            return True
        if style_id.startswith("list"):
            return True

    paragraph_properties = paragraph._p.pPr
    return (
        paragraph_properties is not None
        and paragraph_properties.numPr is not None
    )


def format_markdown_table(raw_rows: list[list[str]]) -> str:
    """Format rows of cell strings into a GitHub-flavored Markdown table."""
    rows: list[list[str]] = []
    for raw_row in raw_rows:
        cells = [
            CELL_WHITESPACE_RE.sub(" ", cell).strip().replace("|", r"\|")
            for cell in raw_row
        ]
        if any(cells):
            rows.append(cells)

    if not rows:
        return ""

    width = max(len(row) for row in rows)
    rows = [row + [""] * (width - len(row)) for row in rows]

    lines = [
        "| " + " | ".join(rows[0]) + " |",
        "| " + " | ".join("---" for _ in range(width)) + " |",
    ]
    lines.extend("| " + " | ".join(row) + " |" for row in rows[1:])
    return "\n".join(lines)


def markdown_table(table: Table) -> str:
    """Convert a Word table into a GitHub-flavored Markdown table."""
    return format_markdown_table([[cell.text for cell in row.cells] for row in table.rows])


def extract_text_from_docx(docx_path: Path) -> str:
    """Convert a .docx file into structured Markdown (headings, lists, tables)."""
    try:
        document = Document(str(docx_path))
    except Exception as exc:
        raise RuntimeError(f"Failed to open DOCX {docx_path}: {exc}") from exc

    blocks: list[str] = []
    list_items: list[str] = []

    def flush_list() -> None:
        if list_items:
            blocks.append("\n".join(list_items))
            list_items.clear()

    for block in iter_block_items(document):
        if isinstance(block, Table):
            flush_list()
            table_markdown = markdown_table(block)
            if table_markdown:
                blocks.append(table_markdown)
            continue

        text = block.text.strip()
        if not text:
            continue

        heading_level = paragraph_heading_level(block)
        if heading_level:
            flush_list()
            blocks.append(f"{'#' * heading_level} {text}")
        elif is_list_paragraph(block):
            list_items.append(f"- {text}")
        else:
            flush_list()
            blocks.append(text)

    flush_list()

    # Also extract unique floating textbox paragraphs (e.g. sidebar CVs using w:txbxContent)
    seen_tb_lines: set[str] = set()
    tb_lines: list[str] = []
    for txbx in document.element.body.iter():
        if txbx.tag.endswith("}txbxContent"):
            for p_elem in txbx.iter():
                if p_elem.tag.endswith("}p"):
                    p_text = "".join(
                        t.text for t in p_elem.iter() if t.tag.endswith("}t") and t.text
                    ).strip()
                    if p_text and p_text not in seen_tb_lines:
                        seen_tb_lines.add(p_text)
                        tb_lines.append(p_text)

    if tb_lines:
        blocks.insert(0, "\n".join(tb_lines))

    return "\n\n".join(blocks).strip()


def _extract_text_from_legacy_doc(doc_path: Path) -> str:
    """Extract a legacy .doc file using antiword/catdoc when available."""
    # Some .doc files are actually zipped .docx files; try the native reader first.
    try:
        return extract_text_from_docx(doc_path)
    except RuntimeError:
        pass

    for tool in ("antiword", "catdoc"):
        binary = shutil.which(tool)
        if not binary:
            continue
        try:
            result = subprocess.run(
                [binary, str(doc_path)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=True,
                timeout=120,
            )
            return _clean_extracted_text(
                result.stdout.decode("utf-8", errors="replace")
            )
        except (OSError, subprocess.SubprocessError):
            continue

    raise RuntimeError(
        f"Failed to extract text from legacy .doc file {doc_path}. "
        "Install 'antiword' or 'catdoc', or convert the file to .docx/PDF first."
    )


def extract_text_from_txt(txt_path: Path) -> str:
    """Read plain text/Markdown with UTF-8 BOM and Latin-1 fallbacks."""
    raw_bytes = txt_path.read_bytes()

    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            text = raw_bytes.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:  # pragma: no cover - latin-1 decodes every byte sequence
        raise RuntimeError(
            f"Could not decode text file {txt_path} using UTF-8 or Latin-1."
        )

    return _clean_extracted_text(text)


def _pptx_child_transform(
    group_shape: Any,
    parent_transform: Tuple[float, float, float, float, float, float],
) -> Tuple[float, float, float, float, float, float]:
    """Compose a group shape's child-to-slide coordinate transform."""
    p_ox, p_oy, p_sx, p_sy, p_cx, p_cy = parent_transform
    grp_pr = group_shape._element.find(qn("p:grpSpPr"))
    xfrm = grp_pr.find(qn("a:xfrm")) if grp_pr is not None else None
    if xfrm is None:
        return parent_transform
    off = xfrm.find(qn("a:off"))
    ext = xfrm.find(qn("a:ext"))
    ch_off = xfrm.find(qn("a:chOff"))
    ch_ext = xfrm.find(qn("a:chExt"))
    if off is None or ext is None or ch_off is None or ch_ext is None:
        return parent_transform
    try:
        gx, gy = float(off.get("x", "0")), float(off.get("y", "0"))
        gcx, gcy = float(ext.get("cx", "0")), float(ext.get("cy", "0"))
        chx, chy = float(ch_off.get("x", "0")), float(ch_off.get("y", "0"))
        chcx, chcy = float(ch_ext.get("cx", "0")), float(ch_ext.get("cy", "0"))
    except (TypeError, ValueError):
        return parent_transform
    if gcx <= 0 or gcy <= 0 or chcx <= 0 or chcy <= 0:
        return parent_transform
    slide_gx = p_ox + (gx - p_cx) * p_sx
    slide_gy = p_oy + (gy - p_cy) * p_sy
    return (
        slide_gx,
        slide_gy,
        p_sx * (gcx / chcx),
        p_sy * (gcy / chcy),
        chx,
        chy,
    )


def iter_pptx_shapes(
    shapes: Any,
    transform: Tuple[float, float, float, float, float, float] = (0.0, 0.0, 1.0, 1.0, 0.0, 0.0),
) -> Iterator[Tuple[float, float, Any]]:
    """Yield (slide_top_emu, slide_left_emu, shape) recursively through group shapes."""
    ox, oy, sx, sy, chx, chy = transform
    for shape in shapes:
        if getattr(shape, "shape_type", None) == MSO_SHAPE_TYPE.GROUP or hasattr(shape, "shapes"):
            child_tf = _pptx_child_transform(shape, transform)
            yield from iter_pptx_shapes(shape.shapes, child_tf)
            continue
        raw_left = float(getattr(shape, "left", 0) or 0)
        raw_top = float(getattr(shape, "top", 0) or 0)
        slide_left = ox + (raw_left - chx) * sx
        slide_top = oy + (raw_top - chy) * sy
        yield slide_top, slide_left, shape


def _pptx_paragraph_is_bullet(paragraph: Any, shape: Any) -> bool:
    """Whether a PowerPoint paragraph inherits or sets a bullet."""
    properties = paragraph._p.pPr
    if properties is not None:
        if properties.find(qn("a:buNone")) is not None:
            return False
        if properties.find(qn("a:buChar")) is not None:
            return True
        if properties.find(qn("a:buAutoNum")) is not None:
            return True
    if shape is not None and getattr(shape, "is_placeholder", False):
        try:
            placeholder_type = shape.placeholder_format.type
        except (AttributeError, ValueError):
            return False
        if placeholder_type in (PP_PLACEHOLDER.BODY, PP_PLACEHOLDER.OBJECT):
            return True
    return False


def _escape_markdown_line(line: str) -> str:
    """Keep an extracted line from reading as a Markdown heading or rule."""
    if line.startswith("#"):
        return f"\\{line}"
    if re.fullmatch(r"[-=_*]{3,}", line.strip()):
        return f"\\{line}"
    return line


def pptx_text_frame_markdown(text_frame: Any, shape: Any = None) -> str:
    """Extract clean lines from a PowerPoint text frame, keeping bullet levels."""
    lines: list[str] = []
    for paragraph in text_frame.paragraphs:
        raw = (paragraph.text or "").replace("\x0b", "\n").replace("\r\n", "\n").replace("\r", "\n")
        bullet = _pptx_paragraph_is_bullet(paragraph, shape)
        level = max(0, int(paragraph.level or 0))
        prefix = f"{'  ' * level}- " if bullet else ""
        for subline in raw.split("\n"):
            cleaned = subline.strip()
            if cleaned:
                lines.append(prefix + _escape_markdown_line(cleaned))
    return "\n".join(lines)


def extract_text_from_pptx(pptx_path: Path) -> str:
    """Convert a .pptx presentation into deterministic per-slide Markdown.

    Text frames keep their bullet levels as list indentation, and a line that
    would read as a Markdown heading or rule is escaped. Tables become Markdown
    tables and speaker notes go under ``Notes:``. Charts and pictures are
    skipped: they carry no extracted text.
    """
    try:
        prs = Presentation(str(pptx_path))
    except Exception as exc:
        raise RuntimeError(f"Failed to open PPTX {pptx_path}: {exc}") from exc

    slide_sections: list[str] = []
    row_band_emu = 76200.0  # 6 pt tolerance so side-by-side shapes sort left-to-right

    for slide_idx, slide in enumerate(prs.slides, start=1):
        title_shape = slide.shapes.title
        title_text = ""
        if title_shape is not None and getattr(title_shape, "has_text_frame", False):
            title_text = CELL_WHITESPACE_RE.sub(
                " ", title_shape.text_frame.text.replace("\x0b", " ")
            ).strip()
        if not title_text:
            for ph in slide.placeholders:
                if ph.placeholder_format.type in (PP_PLACEHOLDER.TITLE, PP_PLACEHOLDER.CENTER_TITLE):
                    candidate = CELL_WHITESPACE_RE.sub(
                        " ", ph.text_frame.text.replace("\x0b", " ")
                    ).strip()
                    if candidate:
                        title_shape = ph
                        title_text = candidate
                        break

        skip_elem = title_shape._element if (title_shape is not None and title_text) else None
        heading = f"## Slide {slide_idx}: {title_text}" if title_text else f"## Slide {slide_idx}"

        ordered_items: list[Tuple[int, int, int, str]] = []
        for seq_idx, (top_emu, left_emu, shape) in enumerate(iter_pptx_shapes(slide.shapes)):
            if skip_elem is not None and shape._element is skip_elem:
                continue
            block_md = ""
            if getattr(shape, "has_table", False):
                block_md = format_markdown_table(
                    [[cell.text for cell in row.cells] for row in shape.table.rows]
                )
            elif getattr(shape, "has_text_frame", False):
                block_md = pptx_text_frame_markdown(shape.text_frame, shape)
            if block_md:
                ordered_items.append(
                    (int(round(top_emu / row_band_emu)), int(round(left_emu)), seq_idx, block_md)
                )

        ordered_items.sort(key=lambda item: (item[0], item[1], item[2]))

        parts: list[str] = [heading]
        parts.extend(item[3] for item in ordered_items)

        if slide.has_notes_slide:
            notes_tf = slide.notes_slide.notes_text_frame
            if notes_tf is not None:
                notes_text = pptx_text_frame_markdown(notes_tf)
                if notes_text:
                    parts.append(f"Notes:\n{notes_text}")

        slide_sections.append("\n\n".join(parts))

    return _clean_extracted_text("\n\n".join(slide_sections))


BUILTIN_EXTRACTORS = {
    ".pdf": extract_text_from_pdf,
    ".docx": extract_text_from_docx,
    ".doc": _extract_text_from_legacy_doc,
    ".pptx": extract_text_from_pptx,
    ".txt": extract_text_from_txt,
    ".md": extract_text_from_txt,
    ".markdown": extract_text_from_txt,
}


class ExtractorRegistry:
    """Suffix-based extractor registry, with installed entry-point plugins."""

    def __init__(self, load_plugins: bool = True):
        self._extractors: dict[str, Any] = dict(BUILTIN_EXTRACTORS)
        self._builtins = set(BUILTIN_EXTRACTORS)
        self.warnings: List[str] = []
        self.plugins: List[Dict[str, Any]] = []
        if load_plugins:
            self._load_plugins()

    def _load_plugins(self) -> None:
        for entry_point in entry_points_for(EXTRACTOR_GROUP):
            name = getattr(entry_point, "name", repr(entry_point))
            try:
                loaded = entry_point.load()
                if isinstance(loaded, type):
                    extractor = loaded()
                elif callable(loaded) and not hasattr(loaded, "extensions"):
                    extractor = loaded()
                else:
                    extractor = loaded
                extensions = getattr(extractor, "extensions", None)
                extract = getattr(extractor, "extract", None)
                if not extensions or not callable(extract):
                    raise TypeError("the plugin does not provide extensions and extract()")

                added: List[str] = []
                for extension in extensions:
                    suffix = str(extension).lower()
                    if not suffix.startswith("."):
                        suffix = f".{suffix}"
                    if suffix in self._builtins:
                        self.warnings.append(
                            f"Extractor plugin '{name}' collides with built-in extension "
                            f"'{suffix}'; keeping the built-in."
                        )
                        continue
                    if suffix in self._extractors:
                        self.warnings.append(
                            f"Extractor plugin '{name}' collides with extension '{suffix}'; "
                            "keeping the first extractor."
                        )
                        continue
                    self._extractors[suffix] = extract
                    added.append(suffix)
                if added:
                    self.plugins.append(
                        {
                            "name": name,
                            "extensions": sorted(added),
                            "entry_point": getattr(entry_point, "value", ""),
                        }
                    )
            except Exception as error:  # noqa: BLE001 - a plugin must never break the CLI
                self.warnings.append(f"Extractor plugin '{name}' failed to load: {error}")

    def extract(self, file_path: Path, **kwargs: Any) -> str:
        suffix = file_path.suffix.lower()
        extractor = self._extractors.get(suffix)
        if extractor is None:
            available = ", ".join(sorted(self._extractors))
            raise ValueError(
                f"Unsupported file format: {suffix or '(none)'} ({file_path}). "
                f"Supported formats: {available}"
            )
        # OCR and structure are options of the built-in PDF extractor only.
        if kwargs and suffix == ".pdf":
            return extractor(file_path, **kwargs)
        return extractor(file_path)

    def supported_extensions(self) -> set[str]:
        return set(self._extractors)


def supported_extensions() -> set[str]:
    """Every suffix the current installation can ingest, including plugins."""
    return ExtractorRegistry().supported_extensions()


def extract_to_markdown(
    file_path: Path,
    registry: Optional[ExtractorRegistry] = None,
    **kwargs: Any,
) -> str:
    """Dispatch a supported source document to the matching extractor."""
    return (registry or ExtractorRegistry()).extract(file_path, **kwargs)
