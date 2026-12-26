# Workbooks

A program that calculates something often has to give it as an Excel workbook too: every step a live
formula, so that a reader can check it or try another value. `docforge.workbook` writes that file
from plain data. It is a Python API and needs the `xlsx` extra; a draft does not build to Excel.

```python
from datetime import datetime, timezone

from docforge.workbook import (
    Formula, Highlight, Look, Number, Sheet, SheetLink, Text, Workbook, workbook_bytes,
)

HEAD = Look(bold=True, fill="#E7E6E6", border="#D0D0D0")
GIVEN = Look(fill="#FFF2CC", border="#D0D0D0", number="#,##0.00")
GOOD = Look(color="#006100", fill="#C6EFCE")

costs = Sheet(
    "Costs",
    rows=[
        [Text("Item", HEAD), Text("Cost", HEAD)],
        [Text("Licences"), Number(1200, GIVEN)],
        [Text("Training"), Number(800, GIVEN)],
        [Text("Total"), Formula("=licences+B3", 2000)],
    ],
    widths=(24, 14),
    names={"licences": "B2"},
    header_row=0,
)
summary = Sheet(
    "Summary",
    rows=[[
        SheetLink("Costs", "Costs"),
        Formula("=Costs!B4", 2000),
        Formula('=IF(B1<=2500,"OK","OVER")', "OK"),
    ]],
    highlights=[Highlight(2, 0, 0, "OK", GOOD)],
)
content = workbook_bytes(Workbook((summary, costs), datetime.now(timezone.utc)))
```

- **A formula keeps its result.** The caller gives the value it calculated, so a preview or a phone,
  which calculate nothing, show it; Excel and LibreOffice calculate it again on opening. DocForge
  does not check that the two agree.
- **A text is a text.** What somebody typed never becomes a formula, whatever it starts with.
- **The caller writes every word**, in its language, and chooses the number formats.
- **The same workbook gives the same bytes**: the only date is `created`.
- `header_row` stays in sight and is printed on every page; a sheet prints one page wide.
- `sheet_names(titles)` makes names Excel takes (31 characters, none of its signs, not repeated),
  and `cell_name(row, column)` names a cell. A number that is not finite, a repeated sheet or a text
  too long for a cell is refused.

To read numbers from a workbook into a document, see
[Data-bound documents](data-bound-documents.md).
