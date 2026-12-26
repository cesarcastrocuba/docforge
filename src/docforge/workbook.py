"""Excel workbooks with live formulas, written from plain data.

A program describes its sheets row by row and gets the bytes of an ``.xlsx`` file. Each formula
is stored with the result the program calculated, so a preview or a phone, which calculate
nothing, still show it; Excel and LibreOffice calculate it again when they open the file.

What the caller writes as a text stays a text: only a ``Formula`` is a formula. The same workbook
gives the same bytes. Needs the ``xlsx`` extra (XlsxWriter).
"""

from __future__ import annotations

import io
import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Union

if TYPE_CHECKING:
    from xlsxwriter import Workbook as XlsxWorkbook
    from xlsxwriter.format import Format
    from xlsxwriter.worksheet import Worksheet

SHEET_NAME_LENGTH = 31
"""How long Excel lets the name of a sheet be."""
_NOT_IN_A_SHEET_NAME = re.compile(r"[\[\]:*?/\\']+")


@dataclass(frozen=True)
class Look:
    """How a cell looks. Colours are ``#RRGGBB``; ``None`` leaves the default."""

    bold: bool = False
    size: Optional[float] = None
    color: Optional[str] = None
    fill: Optional[str] = None
    underline: bool = False
    border: Optional[str] = None
    """The colour of a thin line around the cell."""
    wrap: bool = False
    """Continue a long text on the next line instead of over the next cell."""
    number: Optional[str] = None
    """An Excel number format, such as ``#,##0.00``."""

    def properties(self) -> Dict[str, Any]:
        """The look as the properties XlsxWriter takes."""
        found: Dict[str, Any] = {
            "bold": self.bold,
            "font_size": self.size,
            "font_color": self.color,
            "bg_color": self.fill,
            "underline": 1 if self.underline else None,
            "text_wrap": self.wrap,
            "num_format": self.number,
        }
        if self.border:
            found |= {"border": 1, "border_color": self.border, "valign": "top"}
        return {name: value for name, value in found.items() if value}


PLAIN = Look()


@dataclass(frozen=True)
class Text:
    """A text, also when it looks like a formula, a number or an address."""

    text: str
    look: Look = PLAIN


@dataclass(frozen=True)
class Number:
    """A finite number."""

    value: float
    look: Look = PLAIN


@dataclass(frozen=True)
class Formula:
    """A live formula in Excel's own (English) notation, with the result it gives."""

    formula: str
    result: Union[float, str]
    look: Look = PLAIN


@dataclass(frozen=True)
class SheetLink:
    """A text that opens another sheet of the same workbook."""

    text: str
    sheet: str
    look: Look = PLAIN


Cell = Union[Text, Number, Formula, SheetLink]


@dataclass(frozen=True)
class Highlight:
    """Give a look to the cells of a column that say exactly ``text``, also after a change."""

    column: int
    first_row: int
    last_row: int
    text: str
    look: Look


@dataclass(frozen=True)
class Sheet:
    """One sheet: its rows from the top, each a sequence of cells (``None`` is empty)."""

    name: str
    rows: Sequence[Sequence[Optional[Cell]]]
    widths: Sequence[float] = ()
    """The width of each column from the left, in characters."""
    names: Mapping[str, str] = field(default_factory=dict)
    """Names for cells of this sheet that its formulas may use: ``{"ratio": "C7"}``."""
    highlights: Sequence[Highlight] = ()
    header_row: Optional[int] = None
    """The row of the headings: it stays in sight and is printed on every page."""
    landscape: bool = True
    gridlines: bool = False


@dataclass(frozen=True)
class Workbook:
    """The sheets in order, and the moment written in its properties."""

    sheets: Sequence[Sheet]
    created: datetime


def cell_name(row: int, column: int, absolute: bool = False) -> str:
    """The name of a cell counted from 0: ``cell_name(4, 2)`` is ``C5``, or ``$C$5``."""
    letters, rest = "", column + 1
    while rest:
        rest, letter = divmod(rest - 1, 26)
        letters = chr(ord("A") + letter) + letters
    return f"${letters}${row + 1}" if absolute else f"{letters}{row + 1}"


def sheet_names(titles: Sequence[str]) -> List[str]:
    """A name Excel takes for a sheet of each title: short, without its signs and not repeated."""
    names: List[str] = []
    for title in titles:
        clean = _NOT_IN_A_SHEET_NAME.sub(" ", title).strip()
        name, count = clean[:SHEET_NAME_LENGTH].strip() or "Sheet", 1
        while name.lower() in {taken.lower() for taken in names}:
            count += 1
            end = f" {count}"
            name = clean[: SHEET_NAME_LENGTH - len(end)].strip() + end
        names.append(name)
    return names


def workbook_bytes(book: Workbook) -> bytes:
    """The ``.xlsx`` file of a workbook.

    Raises:
        ValueError: A sheet name is not valid or repeated, a number is not finite, or a text is
            longer than Excel keeps.
        RuntimeError: XlsxWriter is not installed.
    """
    try:
        import xlsxwriter
    except ImportError as error:
        raise RuntimeError(
            "writing .xlsx needs XlsxWriter: install DocForge with the 'xlsx' extra"
        ) from error
    names = [sheet.name for sheet in book.sheets]
    if not names or sheet_names(names) != names:
        raise ValueError("a workbook needs sheets with valid names: make them with sheet_names")
    created = book.created
    if created.tzinfo is not None:
        created = created.astimezone(timezone.utc).replace(tzinfo=None)
    content = io.BytesIO()
    file = xlsxwriter.Workbook(content, {"in_memory": True})
    file.set_properties({"created": created})
    file.set_calc_mode("auto")
    looks = _Looks(file)
    pages = [file.add_worksheet(name) for name in names]
    for sheet, page in zip(book.sheets, pages, strict=True):
        _set_up(page, sheet)
        for row, cells in enumerate(sheet.rows):
            for column, cell in enumerate(cells):
                if cell is not None:
                    _write(page, row, column, cell, looks)
        for name, at in sheet.names.items():
            if file.define_name(f"'{sheet.name}'!{name}", f"='{sheet.name}'!{_fixed(at)}"):
                raise ValueError(f"{name!r} cannot be the name of a cell")
        for item in sheet.highlights:
            said = item.text.replace('"', '""')
            rule = {"type": "cell", "criteria": "==", "value": f'"{said}"', "format": looks[item.look]}
            page.conditional_format(item.first_row, item.column, item.last_row, item.column, rule)
    file.close()
    return content.getvalue()


class _Looks:
    """One format of the file for each look, made the first time it is used."""

    def __init__(self, file: XlsxWorkbook) -> None:
        self._file = file
        self._formats: Dict[Look, Format] = {}

    def __getitem__(self, look: Look) -> Format:
        if look not in self._formats:
            self._formats[look] = self._file.add_format(look.properties())
        return self._formats[look]


def _fixed(cell: str) -> str:
    """``C7`` as ``$C$7``, so that the name means the same cell everywhere."""
    found = re.fullmatch(r"\$?([A-Z]{1,3})\$?([1-9][0-9]*)", cell)
    if found is None:
        raise ValueError(f"{cell!r} is not the name of a cell")
    return f"${found[1]}${found[2]}"


def _set_up(page: Worksheet, sheet: Sheet) -> None:
    for column, width in enumerate(sheet.widths):
        page.set_column(column, column, width)
    if sheet.landscape:
        page.set_landscape()
    page.fit_to_pages(1, 0)  # one page wide, as many as it needs down
    if not sheet.gridlines:
        page.hide_gridlines(2)
    if sheet.header_row is not None:
        page.freeze_panes(sheet.header_row + 1, 0)
        page.repeat_rows(sheet.header_row)


def _write(page: Worksheet, row: int, column: int, cell: Cell, looks: _Looks) -> None:
    look = None if cell.look == PLAIN else looks[cell.look]
    if isinstance(cell, Text):
        refused = page.write_string(row, column, cell.text, look)
    elif isinstance(cell, Number):
        if not math.isfinite(cell.value):
            raise ValueError(f"{cell_name(row, column)} is not a finite number: {cell.value}")
        refused = page.write_number(row, column, cell.value, look)
    elif isinstance(cell, Formula):
        refused = page.write_formula(row, column, cell.formula, look, cell.result)
    else:
        refused = page.write_url(row, column, f"internal:'{cell.sheet}'!A1", look, cell.text)
    if refused:
        raise ValueError(f"{cell_name(row, column)} holds more than a cell of Excel can")
