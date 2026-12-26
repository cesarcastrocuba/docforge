"""Workbooks with live formulas, written from plain data (DOC-DEC-003)."""

from __future__ import annotations

import io
import shutil
import subprocess
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from docforge.workbook import (
    Formula,
    Highlight,
    Look,
    Number,
    Sheet,
    SheetLink,
    Text,
    Workbook,
    cell_name,
    sheet_names,
    workbook_bytes,
)

openpyxl = pytest.importorskip("openpyxl")
pytest.importorskip("xlsxwriter")

AT = datetime(2026, 12, 26, 12, tzinfo=timezone.utc)
HEAD = Look(bold=True, fill="#E7E6E6", border="#D0D0D0")
GIVEN = Look(fill="#FFF2CC", border="#D0D0D0", number="#,##0.00")
GOOD = Look(color="#006100", fill="#C6EFCE")

SUMMARY = Sheet(
    "Summary",
    rows=[
        [Text("Costs", Look(bold=True, size=14))],
        [],
        [SheetLink("Year 1", "Year 1"), Formula("='Year 1'!$B$4", 30.0), Formula('=IF(B3=30,"OK","NO")', "OK")],
    ],
    highlights=[Highlight(2, 2, 2, "OK", GOOD)],
)
YEAR = Sheet(
    "Year 1",
    rows=[
        [Text("Item", HEAD), Text("Cost", HEAD)],
        [Text("=1+1"), Number(10, GIVEN)],
        [None, Number(20, GIVEN)],
        [Text("Total"), Formula("=first+B3", 30.0, GIVEN)],
    ],
    widths=(20, 12),
    names={"first": "B2"},
    header_row=0,
)
BOOK = Workbook((SUMMARY, YEAR), AT)


def opened(content: bytes, values: bool = False):
    return openpyxl.load_workbook(io.BytesIO(content), data_only=values)


def test_the_same_workbook_gives_the_same_bytes():
    assert workbook_bytes(BOOK) == workbook_bytes(BOOK)
    madrid = AT.astimezone(timezone(timedelta(hours=1)))
    assert workbook_bytes(replace(BOOK, created=madrid)) == workbook_bytes(BOOK)


def test_a_formula_is_live_and_keeps_its_result():
    content = workbook_bytes(BOOK)
    assert opened(content)["Year 1"]["B4"].value == "=first+B3"
    assert opened(content, values=True)["Year 1"]["B4"].value == 30
    assert opened(content, values=True)["Summary"]["C3"].value == "OK"
    assert opened(content)["Year 1"].defined_names["first"].attr_text == "'Year 1'!$B$2"


def test_a_text_is_never_a_formula():
    cell = opened(workbook_bytes(BOOK))["Year 1"]["A2"]
    assert (cell.value, cell.data_type) == ("=1+1", "s")


def test_looks_widths_link_and_page():
    book = opened(workbook_bytes(BOOK))
    year, summary = book["Year 1"], book["Summary"]
    assert year["A1"].font.b and year["A1"].fill.fgColor.rgb == "FFE7E6E6"
    assert year["B2"].number_format == "#,##0.00" and year["B2"].border.top.style == "thin"
    assert not year["A2"].font.b
    assert year.column_dimensions["A"].width == pytest.approx(20, abs=1)
    assert (year.freeze_panes, year.print_title_rows) == ("A2", "$1:$1")
    assert year.page_setup.orientation == "landscape"
    assert (summary.freeze_panes, summary.print_title_rows) == (None, None)
    assert summary["A3"].hyperlink.location == "'Year 1'!A1"
    (rule,) = [r for found in summary.conditional_formatting for r in found.rules]
    assert (rule.formula, rule.dxf.font.color.rgb) == (['"OK"'], "FF006100")


def test_names_of_cells():
    assert [cell_name(0, n) for n in (0, 25, 26, 701, 702)] == ["A1", "Z1", "AA1", "ZZ1", "AAA1"]
    assert cell_name(4, 2, absolute=True) == "$C$5"


def test_names_of_sheets_are_valid_and_not_repeated():
    long = "Bending: strong axis / combination 12 [psi]"
    names = sheet_names([long, long.upper(), "'", "Costs"])
    assert names[0] == "Bending  strong axis   combinat"
    assert names[1].endswith(" 2") and names[2:] == ["Sheet", "Costs"]
    assert all(len(name) <= 31 for name in names)
    assert sheet_names(names) == names


@pytest.mark.parametrize(
    "sheets",
    [
        [],
        [Sheet("a/b", [])],
        [Sheet("Costs", []), Sheet("costs", [])],
        [Sheet("Costs", [[Number(float("nan"))]])],
        [Sheet("Costs", [[Number(float("inf"))]])],
        [Sheet("Costs", [[Text("x" * 32768)]])],
        [Sheet("Costs", [], names={"total": "7C"})],
        [Sheet("Costs", [], names={"not a name": "C7"})],
    ],
)
@pytest.mark.filterwarnings("ignore:.*")
def test_what_excel_cannot_hold_is_refused(sheets):
    with pytest.raises(ValueError):
        workbook_bytes(Workbook(sheets, AT))


@pytest.mark.skipif(shutil.which("soffice") is None, reason="LibreOffice is not installed")
def test_libreoffice_calculates_the_same(tmp_path):
    """Saved without the results, so only the formulas can give them again."""
    content = workbook_bytes(BOOK)
    opened(content).save(tmp_path / "book.xlsx")
    done = subprocess.run(
        ["soffice", f"-env:UserInstallation={(tmp_path / 'profile').as_uri()}", "--headless",
         "--convert-to", "xlsx:Calc MS Excel 2007 XML", "--outdir", str(tmp_path / "again"),
         str(tmp_path / "book.xlsx")],
        check=True, capture_output=True, text=True, timeout=180,
    )
    written = tmp_path / "again" / "book.xlsx"
    # Without Calc, LibreOffice writes nothing and still ends well.
    assert written.is_file(), f"Is LibreOffice Calc installed? {done.stdout}{done.stderr}"
    again = openpyxl.load_workbook(written, data_only=True)
    assert again["Year 1"]["B4"].value == 30
    assert (again["Summary"]["B3"].value, again["Summary"]["C3"].value) == (30, "OK")
