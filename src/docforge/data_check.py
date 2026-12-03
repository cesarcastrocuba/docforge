"""``docforge data check <folder>``: what each declared data file maps to (R11).

For every name under ``data:`` it reports the file, the sheet of a workbook,
the rows and the columns, before any build. A column that the document type
never reads, and that the draft does not use in a table, chart or expression,
is an error that names it; so is every data error the type's own checks raise
(a missing column, a value that is not a number), which ``validate`` already
reports with the column's name.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

def known_columns(doc_type: str) -> Optional[frozenset]:
    """The names the type's own module reads, or None for a type without one.

    Every word of ``docforge.packs.architecture.<type>``, code and the column
    lists in its messages: broader than the columns alone, so it never calls a
    real column unknown, and still catches a misspelt or invented one.
    """
    import importlib
    import inspect
    import re

    try:
        module = importlib.import_module(f"docforge.packs.architecture.{doc_type.replace('-', '_')}")
    except ImportError:
        return None
    return frozenset(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", inspect.getsource(module)))


def check(draft: Path, root: Optional[Path]) -> Dict[str, Any]:
    """The mapping of every declared data file and the problems found in it."""
    from docforge.data import DataError, data_mapping, declaration_lines, load_file, resolve_path, split_sheet
    from docforge.renderers.base import parse_draft_markdown

    ir = parse_draft_markdown(draft, root=root)
    doc_type = getattr(ir.frontmatter, "doc_type", None) or ""
    known = known_columns(doc_type) if doc_type else None
    body = ir.markdown_content or ""
    lines = declaration_lines(draft)
    entries: List[Dict[str, Any]] = []
    problems: List[Dict[str, Any]] = []
    for name, relative in data_mapping(ir.frontmatter).items():
        file, sheet = split_sheet(relative)
        entry: Dict[str, Any] = {"name": name, "file": file, "sheet": sheet, "rows": None, "columns": []}
        entries.append(entry)
        line = lines.get(name)
        try:
            path = resolve_path(draft, file, root, line)
            if not path.is_file():
                raise DataError("data_missing", "data file does not exist", line, path)
            data = load_file(path, line, sheet)
        except DataError as error:
            problems.append({"code": error.code, "message": f"data '{name}': {error.message}", "line": error.line})
            continue
        if isinstance(data, list) and all(isinstance(row, dict) for row in data):
            entry["rows"] = len(data)
            columns: List[str] = []
            for row in data:
                columns.extend(column for column in row if column not in columns)
            entry["columns"] = columns
            if known is not None:
                for column in columns:
                    if column in known or column in body:
                        continue
                    problems.append({
                        "code": "data_column",
                        "message": (
                            f"data '{name}': column '{column}' is not one the {doc_type} reads, "
                            "and the draft does not use it"
                        ),
                        "line": line,
                    })
    return {"doc_type": doc_type, "data": entries, "problems": problems}
