"""R11: data files from CSV and workbook sheets, and ``docforge data check``."""

from __future__ import annotations

import re
import zipfile
from datetime import date
from pathlib import Path

import pytest
from typer.testing import CliRunner

openpyxl = pytest.importorskip("openpyxl")

from docforge import api  # noqa: E402
from docforge.cli import app  # noqa: E402
from docforge.data import DataError, load_data  # noqa: E402

from test_architecture_tco import COSTS_HEADER, make_project, run_check  # noqa: E402

ROWS = [
    ["baseline", "Infrastructure", "Invented servers", 1, 1200, "capex"],
    ["baseline", "Operations", "Invented support", 2, 0.1, "opex"],
]


def write_workbook(path: Path, sheets: dict, formula_value=None) -> Path:
    """A workbook with one sheet per entry; ``formula_value`` saves a computed value."""
    book = openpyxl.Workbook()
    book.remove(book.active)
    for title, rows in sheets.items():
        sheet = book.create_sheet(title)
        for row in rows:
            sheet.append(row)
    path.parent.mkdir(parents=True, exist_ok=True)
    book.save(path)
    if formula_value is not None:
        # openpyxl writes no cached value; a spreadsheet application would.
        temp = path.with_suffix(".tmp")
        with zipfile.ZipFile(path) as source, zipfile.ZipFile(temp, "w") as target:
            for item in source.infolist():
                data = source.read(item.filename)
                if item.filename.startswith("xl/worksheets/"):
                    text = data.decode("utf-8")
                    text = re.sub(r"(<f>[^<]*</f>)(<v\s*/>|<v></v>)?", rf"\1<v>{formula_value}</v>", text)
                    data = text.encode("utf-8")
                target.writestr(item, data)
        temp.replace(path)
    return path


def tco_with_workbook(tmp_path: Path, sheets: dict, reference: str, formula_value=None):
    root, draft = make_project(tmp_path)
    write_workbook(draft.parent / "data" / "costs.xlsx", sheets, formula_value)
    text = draft.read_text(encoding="utf-8").replace(
        "scenarios:\n- baseline\n", f"scenarios:\n- baseline\ndata:\n  costs: '{reference}'\n"
    )
    draft.write_text(text, encoding="utf-8")
    return root, draft


def test_a_sheet_is_read_as_written(tmp_path: Path):
    rows = [COSTS_HEADER, *ROWS, ["baseline", "Operations", "Invented audit", 3, 50, date(2027, 3, 1)]]
    root, draft = tco_with_workbook(tmp_path, {"Summary": [["x"], [1]], "Year 1": rows}, "data/costs.xlsx#Year 1")
    loaded = load_data(draft, {"data": {"costs": "data/costs.xlsx#Year 1"}}, root)["costs"]
    assert [row["item"] for row in loaded] == ["Invented servers", "Invented support", "Invented audit"]
    assert loaded[0]["amount"] == 1200 and loaded[1]["amount"] == 0.1  # not rounded
    assert loaded[2]["kind"] == "2027-03-01"


def test_without_a_sheet_the_first_one_is_read(tmp_path: Path):
    root, draft = tco_with_workbook(tmp_path, {"Costs": [COSTS_HEADER, *ROWS]}, "data/costs.xlsx")
    assert len(load_data(draft, {"data": {"costs": "data/costs.xlsx"}}, root)["costs"]) == 2


def test_a_formula_is_read_as_its_saved_value(tmp_path: Path):
    rows = [COSTS_HEADER, ["baseline", "Infrastructure", "Invented servers", 1, "=1000+200", "capex"]]
    root, draft = tco_with_workbook(tmp_path, {"Costs": rows}, "data/costs.xlsx", formula_value=1200)
    (row,) = load_data(draft, {"data": {"costs": "data/costs.xlsx"}}, root)["costs"]
    assert row["amount"] == 1200


def test_a_formula_with_no_saved_value_names_its_cell(tmp_path: Path):
    rows = [COSTS_HEADER, ["baseline", "Infrastructure", "Invented servers", 1, "=1000+200", "capex"]]
    root, draft = tco_with_workbook(tmp_path, {"Costs": rows}, "data/costs.xlsx")
    with pytest.raises(DataError, match="cell E2"):
        load_data(draft, {"data": {"costs": "data/costs.xlsx"}}, root)


def test_an_unknown_sheet_lists_the_sheets(tmp_path: Path):
    root, draft = tco_with_workbook(tmp_path, {"Costs": [COSTS_HEADER, *ROWS]}, "data/costs.xlsx#Year 9")
    with pytest.raises(DataError, match="no sheet 'Year 9'; the workbook has: Costs"):
        load_data(draft, {"data": {"costs": "data/costs.xlsx#Year 9"}}, root)


def test_a_csv_has_no_sheets(tmp_path: Path):
    root, draft = make_project(tmp_path, costs=[[str(v) for v in ROWS[0]]])
    with pytest.raises(DataError, match="only a workbook has sheets"):
        load_data(draft, {"data": {"costs": "data/costs.csv#Year 1"}}, root)


def test_the_tco_reads_its_costs_from_a_sheet(tmp_path: Path):
    root, draft = tco_with_workbook(tmp_path, {"Year 1": [COSTS_HEADER, *ROWS]}, "data/costs.xlsx#Year 1")
    report = run_check(draft, root)
    assert not [issue for issue in report.issues if issue.rule.startswith("data_")]


def test_data_check_reports_the_mapping(tmp_path: Path):
    root, draft = tco_with_workbook(tmp_path, {"Year 1": [COSTS_HEADER, *ROWS]}, "data/costs.xlsx#Year 1")
    res = api.data_check(draft)
    assert res.ok, res.problems
    (entry,) = res.data["data"]
    assert (entry["file"], entry["sheet"], entry["rows"]) == ("data/costs.xlsx", "Year 1", 2)
    assert entry["columns"] == COSTS_HEADER


def test_data_check_names_a_column_the_type_does_not_read(tmp_path: Path):
    header = COSTS_HEADER + ["invented_colour"]
    rows = [header, [*ROWS[0], "blue"]]
    root, draft = tco_with_workbook(tmp_path, {"Year 1": rows}, "data/costs.xlsx#Year 1")
    res = api.data_check(draft)
    assert not res.ok
    assert any("invented_colour" in p.message and p.code == "data_column" for p in res.problems)
    cli = CliRunner().invoke(app, ["data", "check", str(draft)])
    assert cli.exit_code == 1 and "invented_colour" in cli.output
    # A column the draft shows in a table of its own is in use.
    draft.write_text(draft.read_text(encoding="utf-8") + "\n<!-- table: costs columns=item,invented_colour -->\n", encoding="utf-8")
    assert not [p for p in api.data_check(draft).problems if "invented_colour" in p.message]


def test_tech_eval_scores_come_from_a_sheet(tmp_path: Path):
    from docforge.packs.architecture.tech_eval import load_scores

    draft = tmp_path / "draft.md"
    draft.write_text("---\ntitle: x\n---\n", encoding="utf-8")
    write_workbook(
        tmp_path / "scores.xlsx",
        {"Notes": [["x"]], "Scores": [["criterion", "weight", "Option A"], ["Invented speed", 3, 4]]},
    )
    rows, error = load_scores(draft, "scores.xlsx#Scores", None)
    assert error is None
    assert rows == [{"criterion": "Invented speed", "weight": 3, "Option A": 4}]
    rows, error = load_scores(draft, "scores.xlsx#Missing", None)
    assert rows is None and "no sheet 'Missing'" in error
