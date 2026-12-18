"""Processor for long documents: structure, captions, numbering, cross-references, and indexes."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml
from lxml import html as lxml_html

from docforge.longdoc.models import (
    CaptionItem,
    DocumentControlData,
    DocumentControlEntry,
    GlossaryTerm,
    HeadingItem,
    LongDocContext,
)
from docforge.models.document import DocumentFrontmatter, DocumentIR
from docforge.profiles import DocumentProfile
from docforge.renderers.base import restore_svg_attributes

HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
CROSSREF_PATTERN = re.compile(
    r"(?<![\[\w@])@((?:fig|tbl|sec|ann|eq|lst)-[A-Za-z0-9][A-Za-z0-9_-]*)"
)
EXPLICIT_ID_PATTERN = re.compile(r"\{#([A-Za-z0-9:_-]+)\}\s*$")
TABLE_CAPTION_LINE_PATTERN = re.compile(r"^(?::|Table:)\s+(.*\S)\s*$", re.IGNORECASE)
ANNEX_DIVIDER_PATTERN = re.compile(
    r"^(?:Anexos|Annexes|Appendices|Ap[eé]ndices)\b", re.IGNORECASE
)


def is_spanish_frontmatter(fm: DocumentFrontmatter) -> bool:
    lang = getattr(fm, "language", "") or "en"
    return lang.lower().startswith("es")


def parse_document_control(data: Optional[Dict[str, Any]]) -> Optional[DocumentControlData]:
    """Parse document_control dictionary from frontmatter into DocumentControlData."""
    if not data or not isinstance(data, dict):
        return None
    history_entries: List[DocumentControlEntry] = []
    for h in data.get("history", []):
        if isinstance(h, dict):
            history_entries.append(
                DocumentControlEntry(
                    version=str(h.get("version", "")),
                    date=str(h.get("date", "")),
                    author=str(h.get("author", "")),
                    changes=str(h.get("changes", "")),
                )
            )
    raw_reviewers = data.get("reviewers", [])
    reviewers = [str(r) for r in raw_reviewers] if isinstance(raw_reviewers, list) else []
    raw_approvers = data.get("approvers", [])
    approvers = [str(a) for a in raw_approvers] if isinstance(raw_approvers, list) else []
    return DocumentControlData(
        version=str(data.get("version", "")) if data.get("version") is not None else None,
        status=str(data.get("status", "")) if data.get("status") is not None else None,
        owner=str(data.get("owner", "")) if data.get("owner") is not None else None,
        reviewers=reviewers,
        approvers=approvers,
        history=history_entries,
    )


def load_glossary_terms(
    glossary_path_str: str | Path,
    draft_dir: Optional[Path] = None,
    root: Optional[Path] = None,
) -> List[GlossaryTerm]:
    """Load and sort glossary terms from a YAML file."""
    path = Path(glossary_path_str)
    candidate_paths: List[Path] = []
    if path.is_absolute():
        candidate_paths.append(path)
    else:
        if draft_dir:
            candidate_paths.append(draft_dir / path)
        if root:
            candidate_paths.append(root / path)
        candidate_paths.append(path)

    found_path: Optional[Path] = None
    for cand in candidate_paths:
        if cand.is_file():
            found_path = cand
            break

    if not found_path:
        return []

    try:
        content = found_path.read_text(encoding="utf-8")
        data = yaml.safe_load(content)
    except Exception:
        return []

    # The terms may also sit under a ``terms:`` or ``glossary:`` key.
    for key in ("terms", "glossary"):
        if isinstance(data, dict) and isinstance(data.get(key), (list, dict)):
            data = data[key]
            break

    terms: List[GlossaryTerm] = []
    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict) and "term" in item and "definition" in item:
                terms.append(GlossaryTerm(term=str(item["term"]), definition=str(item["definition"])))
    elif isinstance(data, dict):
        for k, v in data.items():
            if isinstance(v, dict) and "definition" in v:
                terms.append(GlossaryTerm(term=str(k), definition=str(v["definition"])))
            else:
                terms.append(GlossaryTerm(term=str(k), definition=str(v)))

    terms.sort(key=lambda t: t.term.casefold())
    return terms


def inject_glossary_markdown(
    markdown: str,
    terms: List[GlossaryTerm] | str | Path,
    is_es: bool,
    annexes_from: Optional[str] = None,
) -> str:
    """Inject a 2-column Markdown glossary table.

    The table goes at the end of the draft's own ``{#sec-glossary}`` section when it
    has one; otherwise it becomes a Glossary section before the annexes (or at the end).
    """
    if isinstance(terms, (str, Path)):
        terms = load_glossary_terms(terms)

    if not terms:
        return markdown

    title = "Glosario" if is_es else "Glossary"
    term_hdr = "Término" if is_es else "Term"
    def_hdr = "Definición" if is_es else "Definition"

    rows = [f"# {title} {{#sec-glossary}}\n", f"| {term_hdr} | {def_hdr} |", "|---|---|"]
    for t in terms:
        # Escape pipe characters in table cells
        term_clean = t.term.replace("|", "\\|")
        def_clean = t.definition.replace("|", "\\|")
        rows.append(f"| **{term_clean}** | {def_clean} |")
    glossary_md = "\n".join(rows) + "\n\n"
    lines = markdown.splitlines(keepends=True)

    # A draft that writes its own glossary section gets the table at the end of it.
    for i, line in enumerate(lines):
        if re.match(r"^#\s.*\{#sec-glossary\}\s*$", line.strip()):
            end = next((j for j in range(i + 1, len(lines)) if re.match(r"^#\s", lines[j])), len(lines))
            table_md = "\n".join(rows[1:]) + "\n\n"
            return "".join(lines[:end]).rstrip() + "\n\n" + table_md + "".join(lines[end:])

    # Find where annexes begin
    annex_idx = -1
    divider_re = re.compile(rf"^#\s+(?:{re.escape(annexes_from)})\b", re.I) if annexes_from else re.compile(r"^#\s+(?:Anexos|Annexes|Appendices|Ap[eé]ndices)\b", re.I)

    for i, line in enumerate(lines):
        if divider_re.match(line.strip()):
            annex_idx = i
            break

    if annex_idx >= 0:
        return "".join(lines[:annex_idx]) + glossary_md + "".join(lines[annex_idx:])
    return markdown.rstrip() + "\n\n" + glossary_md


def extract_table_captions_from_markdown(
    markdown: str,
) -> Tuple[str, Dict[int, Dict[str, str]]]:
    """Find table captions in Markdown (: Caption {#tbl-id}), remove them from the text,

    and map table index -> {id, caption_text}.
    """
    lines = markdown.splitlines()
    output_lines: List[str] = []
    table_captions: Dict[int, Dict[str, str]] = {}
    table_count = 0
    in_table = False

    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if stripped.startswith("|") and stripped.endswith("|"):
            in_table = True
            output_lines.append(line)
            i += 1
            continue

        if in_table:
            # We just exited or are at the line following a table.
            # Check if this line or the next non-empty line is a caption (: Caption)
            caption_match = TABLE_CAPTION_LINE_PATTERN.match(stripped)
            blank_followed_by_caption = False
            if not caption_match and not stripped and i + 1 < len(lines):
                next_stripped = lines[i + 1].strip()
                caption_match = TABLE_CAPTION_LINE_PATTERN.match(next_stripped)
                if caption_match:
                    blank_followed_by_caption = True

            if caption_match:
                raw_cap = caption_match.group(1).strip()
                id_match = EXPLICIT_ID_PATTERN.search(raw_cap)
                tbl_id = id_match.group(1) if id_match else None
                clean_cap = EXPLICIT_ID_PATTERN.sub("", raw_cap).strip()
                table_captions[table_count] = {
                    "id": tbl_id or "",
                    "caption": clean_cap,
                }
                table_count += 1
                in_table = False
                if blank_followed_by_caption:
                    i += 2  # Skip blank line and caption line
                else:
                    i += 1  # Skip caption line
                continue
            else:
                table_count += 1
                in_table = False

        output_lines.append(line)
        i += 1

    if in_table:
        table_count += 1

    return "\n".join(output_lines), table_captions


OWN_HEADINGS_CLASS = "df-own-headings"


def _keeps_own_headings(el: Any) -> bool:
    """True when the heading sits inside a block marked ``df-own-headings``."""
    parent = el.getparent()
    while parent is not None:
        if OWN_HEADINGS_CLASS in (parent.get("class") or "").split():
            return True
        parent = parent.getparent()
    return False


def process_longdoc_headings_and_captions(
    html_str: str,
    ir: DocumentIR,
    profile: DocumentProfile,
    table_captions: Optional[Dict[int, Dict[str, str]]] = None,
) -> Tuple[str, LongDocContext]:
    """Traverse HTML, process headings, annexes, figure and table captions,

    and collect TOC/LOF/LOT entries and cross-reference targets.
    """
    if not html_str.strip():
        return html_str, LongDocContext(has_features=False)

    fm = ir.frontmatter
    is_es = is_spanish_frontmatter(fm)
    section_numbering = profile.section_numbering or getattr(fm, "section_numbering", False)
    caption_numbering_mode = getattr(fm, "caption_numbering", None) or profile.caption_numbering or "document"
    annexes_from = getattr(fm, "annexes_from", None) or profile.annexes_from
    toc_depth = getattr(fm, "toc_depth", None) or profile.toc_depth or 3

    if table_captions is None:
        table_captions = {}

    root = lxml_html.fragment_fromstring(html_str, create_parent="div")

    # Clean up any numbered figure wrapped in a definition list (<dl><dt><figure>...</figure></dt><dd>...</dd></dl>)
    # to eliminate duplicate caption lines.
    for fig in root.xpath(".//figure"):
        fig_id = fig.get("id") or ""
        img = fig.find(".//img")
        if img is not None and not fig_id:
            fig_id = img.get("id") or ""
        if fig_id and fig_id.startswith("fig-"):
            dt = fig.getparent()
            if dt is not None and dt.tag == "dt":
                dl = dt.getparent()
                if dl is not None and dl.tag == "dl":
                    dl_parent = dl.getparent()
                    if dl_parent is not None:
                        dl_parent.replace(dl, fig)

    # State tracking
    in_annexes = False
    annex_letter_idx = 0  # 0 -> 'A', 1 -> 'B', etc.
    annex_letter = ""
    chapter_num = 0
    main_counters = [0] * 6
    annex_counters = [0] * 6

    # Figure and table counters
    doc_fig_count = 0
    doc_tbl_count = 0
    chapter_fig_count = 0
    chapter_tbl_count = 0
    annex_fig_count = 0
    annex_tbl_count = 0

    context = LongDocContext(has_features=True)
    context.document_control = parse_document_control(getattr(fm, "document_control", None))

    divider_re = (
        re.compile(rf"^(?:{re.escape(annexes_from)})\b", re.I)
        if annexes_from
        else ANNEX_DIVIDER_PATTERN
    )

    # First pass: identify headings, captions, and assign IDs and numbers
    # We walk in document order
    table_index = 0
    for el in root.iter():
        tag = el.tag

        # 1. Headings (not those of a block that keeps its own, such as a poster: they are
        # neither numbered nor listed in the table of contents)
        if tag in HEADING_TAGS and not _keeps_own_headings(el):
            level = int(tag[1])
            full_raw = el.text_content().strip()

            # Check explicit ID on heading: e.g. {#sec-id} or el.get('id')
            existing_id = el.get("id")
            id_match = EXPLICIT_ID_PATTERN.search(full_raw)
            explicit_id = existing_id or (id_match.group(1) if id_match else None)
            if id_match:
                # Remove {#sec-id} from heading text
                el_text = el.text or ""
                el.text = EXPLICIT_ID_PATTERN.sub("", el_text).rstrip()
                full_raw = EXPLICIT_ID_PATTERN.sub("", full_raw).strip()

            # Check if this heading starts Annexes
            clean_title = re.sub(r"^\d+(?:\.\d+)*\.?\s+", "", full_raw).strip()
            if level == 1 and (divider_re.match(clean_title) or divider_re.match(full_raw)):
                in_annexes = True
                anchor = explicit_id or "sec_annexes"
                el.set("id", anchor)
                heading_item = HeadingItem(
                    level=1,
                    title=clean_title,
                    number="",
                    anchor=anchor,
                    id=explicit_id,
                    is_annex=True,
                )
                if explicit_id:
                    context.headings_by_id[explicit_id] = heading_item
                if level <= toc_depth:
                    context.toc_items.append(heading_item)
                continue

            if in_annexes:
                if level == 1:
                    # New Annex (Annex A, Annex B...)
                    annex_letter = chr(ord("A") + annex_letter_idx)
                    annex_letter_idx += 1
                    annex_counters = [0] * 6
                    annex_fig_count = 0
                    annex_tbl_count = 0

                    annex_prefix = f"Anexo {annex_letter} —" if is_es else f"Annex {annex_letter} —"
                    # If heading doesn't already have Annex A, add it
                    if not re.match(r"^(?:Anexo|Annex)\s+[A-Z]\b", clean_title, re.I):
                        display_title = f"{annex_prefix} {clean_title}"
                    else:
                        display_title = clean_title

                    el.text = display_title
                    anchor = explicit_id or f"ann_{annex_letter.lower()}"
                    el.set("id", anchor)

                    heading_item = HeadingItem(
                        level=1,
                        title=display_title,
                        number=annex_letter,
                        anchor=anchor,
                        id=explicit_id,
                        is_annex=True,
                        annex_letter=annex_letter,
                    )
                    if explicit_id:
                        context.headings_by_id[explicit_id] = heading_item
                        context.annexes_by_id[explicit_id] = heading_item
                    context.annexes_by_id[f"ann-{annex_letter.lower()}"] = heading_item
                    if level <= toc_depth:
                        context.toc_items.append(heading_item)
                else:
                    # Subheading under Annex (A.1, A.1.1...)
                    sub_idx = level - 2
                    annex_counters[sub_idx] += 1
                    for j in range(sub_idx + 1, 6):
                        annex_counters[j] = 0
                    num_parts = [annex_letter] + [str(annex_counters[k]) for k in range(sub_idx + 1)]
                    num_prefix = ".".join(num_parts) + "."
                    anchor = explicit_id or f"sec_{'_'.join(num_parts)}"
                    el.set("id", anchor)

                    if not re.match(r"^[A-Z]\.\d+(\.\d+)*\.?\s+", clean_title):
                        display_title = f"{num_prefix} {clean_title}"
                    else:
                        display_title = clean_title
                    el.text = display_title

                    heading_item = HeadingItem(
                        level=level,
                        title=display_title,
                        number=num_prefix,
                        anchor=anchor,
                        id=explicit_id,
                        is_annex=True,
                        annex_letter=annex_letter,
                    )
                    if explicit_id:
                        context.headings_by_id[explicit_id] = heading_item
                    if level <= toc_depth:
                        context.toc_items.append(heading_item)
            else:
                # Main body heading
                if level == 1:
                    chapter_num += 1
                    chapter_fig_count = 0
                    chapter_tbl_count = 0

                main_counters[level - 1] += 1
                for j in range(level, 6):
                    main_counters[j] = 0

                num_prefix = ".".join(str(main_counters[k]) for k in range(level)) + "."
                anchor = explicit_id or f"sec_{'_'.join(str(main_counters[k]) for k in range(level))}"
                el.set("id", anchor)

                if section_numbering and not re.match(r"^\d+(\.\d+)*\.?\s+", clean_title):
                    display_title = f"{num_prefix} {clean_title}"
                else:
                    display_title = clean_title
                el.text = display_title

                heading_item = HeadingItem(
                    level=level,
                    title=display_title,
                    number=num_prefix if section_numbering else "",
                    anchor=anchor,
                    id=explicit_id,
                    is_annex=False,
                )
                if explicit_id:
                    context.headings_by_id[explicit_id] = heading_item
                if level <= toc_depth:
                    context.toc_items.append(heading_item)

        # 2. Figures & Diagrams
        elif tag == "figure":
            fig_id = el.get("id")
            figcaption = el.find("figcaption")
            caption_text = figcaption.text_content().strip() if figcaption is not None else ""

            # Check if image inside has id or if figure has id
            img = el.find(".//img")
            if img is not None and not fig_id:
                fig_id = img.get("id")

            if fig_id and fig_id.startswith("fig-"):
                # Compute figure number
                doc_fig_count += 1
                chapter_fig_count += 1
                if in_annexes:
                    annex_fig_count += 1
                    fig_num = f"{annex_letter}.{annex_fig_count}"
                elif caption_numbering_mode == "chapter":
                    ch = max(1, chapter_num)
                    fig_num = f"{ch}.{chapter_fig_count}"
                else:
                    fig_num = str(doc_fig_count)

                label = f"Figura {fig_num}" if is_es else f"Figure {fig_num}"
                clean_cap = re.sub(r"^(?:Figura|Figure)\s+[\dA-Z.]+(?::|\s*[-—])\s*", "", caption_text).strip()
                full_caption = f"{label}: {clean_cap}" if clean_cap else label

                if figcaption is not None:
                    figcaption.text = full_caption
                    if "id" in figcaption.attrib:
                        del figcaption.attrib["id"]
                else:
                    fc = lxml_html.Element("figcaption")
                    fc.text = full_caption
                    el.append(fc)

                if img is not None and "id" in img.attrib and img.attrib["id"] == fig_id:
                    del img.attrib["id"]

                el.set("id", fig_id)
                item = CaptionItem(
                    id=fig_id,
                    kind="fig",
                    num=fig_num,
                    label=label,
                    caption=clean_cap,
                    anchor=fig_id,
                )
                context.captions_by_id[fig_id] = item
                context.lof_items.append(item)

        elif tag == "p":
            # Check for standalone <img> with id starting with fig-
            imgs = el.xpath(".//img")
            if len(imgs) == 1 and not el.text_content().replace(imgs[0].get("alt") or "", "").strip():
                img = imgs[0]
                img_id = img.get("id")
                if img_id and img_id.startswith("fig-"):
                    doc_fig_count += 1
                    chapter_fig_count += 1
                    if in_annexes:
                        annex_fig_count += 1
                        fig_num = f"{annex_letter}.{annex_fig_count}"
                    elif caption_numbering_mode == "chapter":
                        ch = max(1, chapter_num)
                        fig_num = f"{ch}.{chapter_fig_count}"
                    else:
                        fig_num = str(doc_fig_count)

                    alt_text = img.get("alt") or ""
                    clean_cap = re.sub(r"^(?:Figura|Figure)\s+[\dA-Z.]+(?::|\s*[-—])\s*", "", alt_text).strip()
                    label = f"Figura {fig_num}" if is_es else f"Figure {fig_num}"
                    full_caption = f"{label}: {clean_cap}" if clean_cap else label

                    figure_el = lxml_html.Element("figure", attrib={"class": "figure", "id": img_id})
                    if "id" in img.attrib:
                        del img.attrib["id"]
                    figure_el.append(img)
                    fc = lxml_html.Element("figcaption")
                    fc.text = full_caption
                    figure_el.append(fc)

                    # Replace <p> with <figure>
                    parent = el.getparent()
                    if parent is not None:
                        idx = parent.index(el)
                        parent.insert(idx, figure_el)
                        parent.remove(el)

                    item = CaptionItem(
                        id=img_id,
                        kind="fig",
                        num=fig_num,
                        label=label,
                        caption=clean_cap,
                        anchor=img_id,
                    )
                    context.captions_by_id[img_id] = item
                    context.lof_items.append(item)

        # 3. Tables
        elif tag == "table":
            cap_data = table_captions.get(table_index)
            table_index += 1
            if cap_data:
                tbl_id = cap_data.get("id") or ""
                clean_cap = cap_data.get("caption") or ""
                doc_tbl_count += 1
                chapter_tbl_count += 1
                if in_annexes:
                    annex_tbl_count += 1
                    tbl_num = f"{annex_letter}.{annex_tbl_count}"
                elif caption_numbering_mode == "chapter":
                    ch = max(1, chapter_num)
                    tbl_num = f"{ch}.{chapter_tbl_count}"
                else:
                    tbl_num = str(doc_tbl_count)

                label = f"Tabla {tbl_num}" if is_es else f"Table {tbl_num}"
                clean_cap = re.sub(r"^(?:Tabla|Table)\s+[\dA-Z.]+(?::|\s*[-—])\s*", "", clean_cap).strip()
                full_caption = f"{label}: {clean_cap}" if clean_cap else label

                caption_el = lxml_html.Element("caption")
                caption_el.text = full_caption
                el.insert(0, caption_el)

                if tbl_id:
                    el.set("id", tbl_id)
                    item = CaptionItem(
                        id=tbl_id,
                        kind="tbl",
                        num=tbl_num,
                        label=label,
                        caption=clean_cap,
                        anchor=tbl_id,
                    )
                    context.captions_by_id[tbl_id] = item
                    context.lot_items.append(item)

    # Second pass: resolve cross-references in text nodes
    for text_node in list(root.xpath(".//text()")):
        parent = text_node.getparent()
        # A tail belongs to the element it follows ("<strong>x</strong> @fig-a"):
        # it is skipped only when the element holding it, not the one it
        # follows, is code.
        container = parent.getparent() if parent is not None and text_node.is_tail else parent
        if parent is None or container is None or container.tag in ("script", "style", "code", "pre"):
            continue

        raw = str(text_node)
        matches = list(CROSSREF_PATTERN.finditer(raw))
        if not matches:
            continue

        # Split and build replacement elements
        pieces: List[Any] = []
        cursor = 0
        for m in matches:
            start, end = m.span()
            if start > cursor:
                pieces.append(raw[cursor:start])
            ref_id = m.group(1)

            # Resolve reference text and target
            display_text, target_anchor = _format_xref(ref_id, context, is_es)
            if display_text and target_anchor:
                link_el = lxml_html.Element("a", href=f"#{target_anchor}", attrib={"class": "xref"})
                link_el.text = display_text
                pieces.append(link_el)
            else:
                pieces.append(m.group(0))
            cursor = end

        if cursor < len(raw):
            pieces.append(raw[cursor:])

        # Insert pieces back into DOM
        _replace_text_node(parent, text_node, pieces)

    result_html = restore_svg_attributes(
        "".join(lxml_html.tostring(child, encoding="unicode") for child in root)
    )
    return result_html, context


def _format_xref(
    ref_id: str, context: LongDocContext, is_es: bool
) -> Tuple[Optional[str], Optional[str]]:
    """Format the localized display label and target anchor for one cross-reference."""
    # 1. Captions (figures, tables, listings, equations)
    if ref_id in context.captions_by_id:
        item = context.captions_by_id[ref_id]
        if item.kind == "fig":
            text = f"Figura {item.num}" if is_es else f"Figure {item.num}"
            return text, item.anchor
        elif item.kind == "tbl":
            text = f"Tabla {item.num}" if is_es else f"Table {item.num}"
            return text, item.anchor
        elif item.kind == "eq":
            text = f"ecuación {item.num}" if is_es else f"equation {item.num}"
            return text, item.anchor
        elif item.kind == "lst":
            text = f"Listado {item.num}" if is_es else f"Listing {item.num}"
            return text, item.anchor

    # 2. Annexes
    if ref_id in context.annexes_by_id:
        ann = context.annexes_by_id[ref_id]
        letter = ann.annex_letter or "A"
        text = f"Anexo {letter}" if is_es else f"Annex {letter}"
        return text, ann.anchor

    # 3. Headings / Sections
    if ref_id in context.headings_by_id:
        h = context.headings_by_id[ref_id]
        if h.is_annex and h.level == 1:
            letter = h.annex_letter or "A"
            text = f"Anexo {letter}" if is_es else f"Annex {letter}"
            return text, h.anchor
        num = h.number.rstrip(".") if h.number else ""
        if num:
            text = f"Sección {num}" if is_es else f"Section {num}"
        else:
            text = f"Sección {h.title}" if is_es else f"Section {h.title}"
        return text, h.anchor

    return None, None


def _replace_text_node(parent: Any, text_node: Any, pieces: List[Any]) -> None:
    """Replace an lxml text node or tail with a mixture of strings and elements.

    ``parent`` is ``text_node.getparent()``: for a tail, that is the element the
    tail follows, and the new pieces go after it inside its own parent.
    """
    if getattr(text_node, "is_tail", False):
        child, parent = parent, parent.getparent()
        if parent is None:
            return
        child.tail = None
        first_str = ""
        while pieces and isinstance(pieces[0], str):
            first_str += pieces.pop(0)
        child.tail = first_str
        idx = parent.index(child) + 1
        for piece in pieces:
            if isinstance(piece, str):
                prev = parent[idx - 1]
                prev.tail = (prev.tail or "") + piece
            else:
                parent.insert(idx, piece)
                idx += 1
        return

    parent.text = None
    first_str = ""
    while pieces and isinstance(pieces[0], str):
        first_str += pieces.pop(0)
    parent.text = first_str

    # Remaining pieces inserted as children at the beginning
    insert_idx = 0
    for piece in pieces:
        if isinstance(piece, str):
            if insert_idx > 0:
                prev = parent[insert_idx - 1]
                prev.tail = (prev.tail or "") + piece
            else:
                parent.text = (parent.text or "") + piece
        else:
            parent.insert(insert_idx, piece)
            insert_idx += 1
