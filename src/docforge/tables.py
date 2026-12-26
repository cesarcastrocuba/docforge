"""Column widths and page breaks of printed tables, shared by the PDF and Word renderers.

A table whose text fits on one line per cell needs no help. When the text has to wrap, the
browser rules WeasyPrint follows and Word's equal columns both give a column of ratings the same
room as a column of sentences. Here every column gets at least its longest word, and the rest of
the width goes where the text is, so that the rows come out as low as they can.
"""

from __future__ import annotations

import re
from typing import Any, List, Optional, Sequence

from lxml import html as lxml_html

# Widths are counted in average characters of the table's own type, this share of its size each.
CHARACTER_WIDTH = 0.5375
# The largest type of a table with many columns, in points.
DENSE_TYPE = 8.0
# How wide a letter is against that average, from the widths of Inter.
_LETTER_WIDTHS = {
    letter: width
    for letters, width in (
        ("ijlI .,:;'!|", 0.52), ("tfr()[]/\\", 0.69), ("1-_{}", 0.84), ("sckxvyzeJL7?*", 1.04),
        ("ABDEFKPRSTVXYZ$#&+=<>~", 1.24), ("CGHNOQU", 1.39), ("w", 1.52), ("mMW%@", 1.75),
    )
    for letter in letters
}
_OTHER_LETTER = 1.13
# Room left beside the longest word of a column, so that rounding never breaks it.
WORD_SLACK = 0.5
CELL_PADDING = 14.0
DENSE_PADDING = 8.0
# From this many columns on, the padding between columns takes too much of the page.
DENSE_COLUMNS = 7
# A longer word (a path, an address) may be broken instead of widening its column.
LONGEST_WORD = 22.0
# A name in code of more letters than this may continue on the next line after one of its parts.
LONGEST_CODE = 16
# Word cannot do that, so there a column is widened for a whole name, up to this limit.
LONGEST_NAME = 38.0
# Every letter of code has the same width, and its box has a margin. Headers are bold.
CODE_LETTER = 1.08
WORD_CODE_LETTER = 1.12  # Word sets code in the size of the text
CODE_SLACK = 1.6
HEADER_FACTOR = 1.12
# Above this many lines a table may be split between two rows instead of moving to a new page.
SPLIT_LINES = 24
# A table of this many columns is turned to a landscape page when its longest words leave less
# than this share of the portrait width free for wrapped text. A short table stays in place as long
# as its longest words fit, because a turned page would leave two pages half empty.
LANDSCAPE_COLUMNS = 8
LANDSCAPE_FREE = 0.25
# A short table whose longest words are a little too wide is set in this share of the type size.
SMALL_TYPE = 0.92
# An identifier such as T-01 or 2026-11-20 stays on one line.
IDENTIFIER_LENGTH = 10

TABLE_CLASS = "df-table"
DENSE_CLASS = "df-dense"
SPLIT_CLASS = "df-split"
CODE_PART_CLASS = "df-code-part"

# Placed after a template's own rules. The table of contents and the lists of figures and tables
# follow each other, and only the body starts a new page.
PRINT_TABLES_CSS = f"""
.table-of-contents, .list-of-figures, .list-of-tables {{ break-after: auto; page-break-after: auto; }}
.list-of-figures li, .list-of-tables li {{ break-inside: avoid; }}
.table-of-contents ~ .content-body, .list-of-figures ~ .content-body,
.list-of-tables ~ .content-body {{ break-before: page; page-break-before: always; }}
.list-of-figures, .list-of-tables {{ break-inside: avoid; page-break-inside: avoid; }}
table {{ break-inside: avoid; page-break-inside: avoid; }}
tr {{ break-inside: avoid; page-break-inside: avoid; }}
table caption {{ break-before: avoid; page-break-before: avoid; }}
table.{TABLE_CLASS} {{ table-layout: fixed; }}
.{CODE_PART_CLASS} {{ display: inline-block; }}
table.{TABLE_CLASS} th, table.{TABLE_CLASS} td {{ overflow-wrap: anywhere; }}
table.{DENSE_CLASS} th, table.{DENSE_CLASS} td {{ padding-left: 4pt; padding-right: 4pt; }}
table.{DENSE_CLASS} th, table.{DENSE_CLASS} td {{ font-size: inherit; }}
.landscape-block table, table.{SPLIT_CLASS} {{ break-inside: auto; page-break-inside: auto; }}
"""

_WORD_BREAK = re.compile(r"[\-–—/]+")
# A name in code, such as ordering.attempts.review_threshold, breaks after one of its parts.
_CODE_BREAK = re.compile(r"(?<=[._(/:,\-])(?=\w)|(?<=[a-z0-9])(?=[A-Z])")


def _advance(text: str, code: bool = False) -> float:
    if code:
        return len(text) * CODE_LETTER
    return sum(_LETTER_WIDTHS.get(letter, _OTHER_LETTER) for letter in text)


def _unbroken(text: str, code: bool = False) -> List[str]:
    """The pieces of a text that must not be split over two lines."""
    pieces: List[str] = []
    for word in text.split():
        if code and len(word) > LONGEST_CODE:
            pieces += _CODE_BREAK.split(word)
            continue
        pieces += [word] if len(word) <= IDENTIFIER_LENGTH else _WORD_BREAK.split(word)
    return pieces


class _Cell:
    """What a cell needs: the width of its whole text and of its longest word."""

    __slots__ = ("length", "word")

    def __init__(self, node: Any, header: bool, whole_names: bool) -> None:
        factor = HEADER_FACTOR if header else 1.0
        length = word = 0.0
        for text in node.xpath(".//text()"):
            holder = text.getparent()
            if text.is_tail:
                holder = holder.getparent()
            in_code = False
            while holder is not None and holder is not node:
                in_code = in_code or holder.tag == "code"
                holder = holder.getparent()
            slack = CODE_SLACK if in_code and not whole_names else WORD_SLACK
            length += (_advance(text.strip("\n"), in_code) + (slack if in_code else 0)) * factor
            pieces = text.split() if in_code and whole_names else _unbroken(text, in_code)
            limit = LONGEST_NAME if in_code and whole_names else LONGEST_WORD
            wider = WORD_CODE_LETTER / CODE_LETTER if in_code and whole_names else 1.0
            widths = [_advance(part, in_code) * wider + slack for part in pieces]
            word = max([word, *(min(width * factor, limit) for width in widths)])
        self.word = word
        self.length = max(length, self.word)


def _let_code_break(table: Any) -> None:
    """Set a long name in code as parts that stay whole and may go on separate lines."""
    for code in table.iter("code"):
        words = (code.text or "").split(" ")
        if len(code) or all(len(word) <= LONGEST_CODE for word in words):
            continue
        code.text = None
        for index, word in enumerate(words):
            pieces = _CODE_BREAK.split(word) if len(word) > LONGEST_CODE else [word]
            for piece in pieces:
                part = lxml_html.Element("span", {"class": CODE_PART_CLASS})
                part.text = piece
                code.append(part)
            if index < len(words) - 1:
                code[-1].tail = " "


def table_rows(table: Any) -> Optional[List[List[Any]]]:
    """The cells of an HTML table, or None when it has merged or missing cells."""
    rows = [[cell for cell in row if cell.tag in ("th", "td")] for row in table.iter("tr")]
    rows = [row for row in rows if row]
    if not rows or len(rows[0]) < 2 or any(len(row) != len(rows[0]) for row in rows):
        return None
    if table.xpath(".//*[@colspan or @rowspan]") or table.xpath(".//td//table"):
        return None
    return rows


def _measure(rows: Sequence[Sequence[Any]], whole_names: bool = False) -> List[List[_Cell]]:
    return [[_Cell(cell, cell.tag == "th", whole_names) for cell in row] for row in rows]


def _type(columns: int, size: float) -> float:
    return min(size, DENSE_TYPE) if columns >= DENSE_COLUMNS else size


def _capacity(columns: int, width: float, size: float) -> float:
    """Characters that fit on one line of a table, for a type of ``size`` points."""
    padding = DENSE_PADDING if columns >= DENSE_COLUMNS else CELL_PADDING
    character = _type(columns, size) * CHARACTER_WIDTH
    return max((width - columns * padding) / character, columns * 3.0)


def _characters(cells: Sequence[Sequence[_Cell]], capacity: float) -> List[float]:
    """Characters per line for each column, adding up to ``capacity``."""
    columns = range(len(cells[0]))
    natural = [max(max(row[c].length for row in cells), 3.0) for c in columns]
    least = [max(max(row[c].word for row in cells), 3.0) for c in columns]
    if sum(least) >= capacity:
        return [value * capacity / sum(least) for value in least]
    if sum(natural) <= capacity:
        return [value * capacity / sum(natural) for value in natural]
    # The height of a row is that of its fullest cell. Making the sum of (length / width) ** 4
    # small comes close to that and has a direct answer: a width grows with the fifth root.
    pull = [sum(max(row[c].length, 1.0) ** 4 for row in cells) ** 0.2 for c in columns]
    fixed: dict[int, float] = {}
    while len(fixed) < len(natural):
        free = [c for c in columns if c not in fixed]
        room = capacity - sum(fixed.values())
        total = sum(pull[c] for c in free)
        share = {c: room * pull[c] / total for c in free}
        low = {c: least[c] for c in free if share[c] < least[c]}
        high = {c: natural[c] for c in free if share[c] > natural[c]}
        # Settle the side that is further off first; the other one is looked at again.
        short = sum(least[c] - share[c] for c in low)
        spare = sum(share[c] - natural[c] for c in high)
        if not low and not high:
            fixed.update(share)
        elif short >= spare:
            fixed.update(low)
        else:
            fixed.update(high)
    return [fixed[c] for c in columns]


def column_shares(
    table: Any, width: float, size: float = DENSE_TYPE, whole_names: bool = False
) -> Optional[List[float]]:
    """The share of the width each column of an HTML table gets, or None to leave it alone.

    ``width`` is the width of the text on the page and ``size`` that of the table's type, in points.
    With ``whole_names``, a long name in code gets a column wide enough for all of it.
    """
    rows = table_rows(table)
    if rows is None:
        return None
    count = len(rows[0])
    padding = DENSE_PADDING if count >= DENSE_COLUMNS else CELL_PADDING
    points = [
        characters * _type(count, size) * CHARACTER_WIDTH + padding
        for characters in _characters(
            _measure(rows, whole_names), _capacity(count, width, size)
        )
    ]
    return [value / sum(points) for value in points]


def _lines(cells: Sequence[Sequence[_Cell]], characters: Sequence[float]) -> int:
    return sum(
        max(int(-(-cell.length // room)) or 1 for cell, room in zip(row, characters, strict=True))
        for row in cells
    )


def _longest_words(cells: Sequence[Sequence[_Cell]]) -> float:
    return sum(max(row[c].word for row in cells) for c in range(len(cells[0])))


def _short(cells: Sequence[Sequence[_Cell]], capacity: float) -> bool:
    """A table that stays on its portrait page, in smaller type if its words need it."""
    fits = _longest_words(cells) <= capacity / SMALL_TYPE
    return fits and _lines(cells, _characters(cells, capacity)) <= SPLIT_LINES


def type_size(table: Any, width: float, size: float, whole_names: bool = False) -> float:
    """The type size of a table: smaller with many columns, so that no word is broken."""
    rows = table_rows(table)
    if rows is None:
        return size
    dense = len(rows[0]) >= DENSE_COLUMNS
    if not dense and not whole_names:
        return size
    cells, capacity = _measure(rows, whole_names), _capacity(len(rows[0]), width, size)
    fits = _short(cells, capacity) if dense else _longest_words(cells) <= capacity / SMALL_TYPE
    small = fits and _longest_words(cells) > capacity
    return _type(len(rows[0]), size) * (SMALL_TYPE if small else 1.0)


def turn_wide_tables(root: Any, width: float, size: float = DENSE_TYPE) -> None:
    """Move each table that is too wide for ``width`` into a landscape block with its heading."""
    from docforge.renderers.base import LANDSCAPE_BLOCK_CLASS, landscape_lead_nodes

    for table in list(root.iterchildren("table")):
        rows = table_rows(table)
        if rows is None or len(rows[0]) < LANDSCAPE_COLUMNS:
            continue
        cells = _measure(rows)
        count = len(rows[0])
        capacity = _capacity(count, width, size)
        words = _longest_words(cells)
        text = sum(max(row[c].length for row in cells) for c in range(count))
        if text <= capacity or capacity - words >= capacity * LANDSCAPE_FREE:
            continue
        if _short(cells, capacity):
            continue
        leads = landscape_lead_nodes(table)
        wrapper = lxml_html.Element("div", {"class": LANDSCAPE_BLOCK_CLASS})
        (leads[0] if leads else table).addprevious(wrapper)
        for node in [*leads, table]:
            wrapper.append(node)


def lay_out_tables(
    body_html: str,
    width: float,
    landscape_width: Optional[float] = None,
    size: float = DENSE_TYPE,
) -> str:
    """Give every table of a printed body its column widths, and let long ones be split.

    With ``landscape_width``, the width of the text on a turned page, a table that is too wide
    for the portrait page gets a landscape page. ``size`` is the type size of the tables in points.
    """
    from docforge.renderers.base import LANDSCAPE_BLOCK_CLASS, restore_svg_attributes

    if "<table" not in body_html:
        return body_html
    root = lxml_html.fragment_fromstring(body_html, create_parent="div")
    if landscape_width is not None:
        turn_wide_tables(root, width, size)
    for table in root.iter("table"):
        rows = table_rows(table)
        if rows is None:
            continue
        cells = _measure(rows)
        count = len(rows[0])
        block = table.getparent().get("class") or ""
        turned = landscape_width is not None and LANDSCAPE_BLOCK_CLASS in block.split()
        available = landscape_width if turned and landscape_width else width
        capacity = _capacity(count, available, size)
        classes = (table.get("class") or "").split()
        characters = _characters(cells, capacity)
        # Short tables keep the browser's own widths, which suit them.
        if sum(max(row[c].length for row in cells) for c in range(count)) > capacity:
            shares = column_shares(table, available, size) or []
            group = lxml_html.Element("colgroup")
            for share in shares:
                group.append(lxml_html.Element("col", style=f"width: {share * 100:.2f}%"))
            caption = table.find("caption")
            table.insert(0 if caption is None else table.index(caption) + 1, group)
            classes.append(TABLE_CLASS)
            _let_code_break(table)
            if count >= DENSE_COLUMNS:
                classes.append(DENSE_CLASS)
                table.set("style", f"font-size: {type_size(table, available, size):.2f}pt")
        if _lines(cells, characters) > SPLIT_LINES:
            classes.append(SPLIT_CLASS)
        if classes:
            table.set("class", " ".join(classes))
    pieces = [lxml_html.tostring(child, encoding="unicode") for child in root]
    return restore_svg_attributes((root.text or "") + "".join(pieces))
