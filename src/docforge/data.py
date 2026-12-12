"""Data-bound drafts: variables, tables and charts from local data files.

The module is deliberately independent of the renderers. It loads the files
declared in ``frontmatter.data``, expands ``{{ ... }}`` expressions with a
sandboxed Jinja environment, and turns ``<!-- table: ... -->`` and
``<!-- chart: ... data=... -->`` comments into ordinary Markdown before any
renderer sees the draft.
"""

from __future__ import annotations

import csv
import io
import json
import re
from datetime import date, datetime, time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import yaml
from jinja2 import StrictUndefined, TemplateSyntaxError, UndefinedError
from jinja2.sandbox import SandboxedEnvironment, SecurityError

from docforge.models.document import ValidationIssue

_DATA_EXTENSIONS = {".csv", ".yaml", ".yml", ".json", ".xlsx", ".xlsm"}
_SHEET_EXTENSIONS = {".xlsx", ".xlsm"}
_TABLE_COMMENT = re.compile(r"<!--\s*table:\s*([A-Za-z0-9_.-]+)(.*?)-->", re.DOTALL)
_CHART_COMMENT = re.compile(r"<!--\s*chart:\s*([A-Za-z0-9_-]+)(.*?)-->", re.DOTALL)
_ATTRIBUTE = re.compile(r"([A-Za-z_]\w*)\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s]+))")
_VARIABLE = re.compile(r"\{\{(.*?)\}\}", re.DOTALL)
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
_NUMBER = re.compile(r"[+-]?\d+(?:[.,]\d+)*")
_CURRENCY_SYMBOLS = {"EUR": "€", "USD": "$", "GBP": "£", "JPY": "¥"}


class DataError(ValueError):
    """A data file or a data expression cannot be used; the message is user-facing."""

    def __init__(
        self,
        code: str,
        message: str,
        line: Optional[int] = None,
        data_file: Optional[Path] = None,
    ):
        self.code = code
        self.message = message
        self.line = line
        self.data_file = data_file
        super().__init__(self._format())

    def _format(self) -> str:
        location = []
        if self.line is not None:
            location.append(f"line {self.line}")
        if self.data_file is not None:
            location.append(str(self.data_file))
        prefix = f"{self.code}: "
        if location:
            return prefix + ", ".join(location) + f": {self.message}"
        return prefix + self.message

    def __str__(self) -> str:
        return self._format()

    def at(self, line: Optional[int], data_file: Optional[Path] = None) -> "DataError":
        """Attach a location when a filter or loader did not know it."""
        if self.line is None:
            self.line = line
        if self.data_file is None:
            self.data_file = data_file
        return self


def declaration_lines(draft_path: Path) -> Dict[str, int]:
    """Line of each frontmatter ``name: file`` declaration, for data errors."""
    try:
        text = Path(draft_path).read_text(encoding="utf-8")
    except OSError:
        return {}
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.DOTALL)
    if match is None:
        return {}
    lines = match.group(1).splitlines()
    found: Dict[str, int] = {}
    for index, line in enumerate(lines, start=2):
        item = re.match(r"^\s*([A-Za-z0-9_.-]+)\s*:\s*\S", line)
        if item:
            found[item.group(1)] = index
    return found


def _body_line_offset(draft_path: Path) -> int:
    """Draft lines before a body that starts immediately after the frontmatter."""
    try:
        text = Path(draft_path).read_text(encoding="utf-8")
    except OSError:
        return 0
    match = re.match(r"^---\s*\n.*?\n---\s*\n", text, re.DOTALL)
    return text[: match.end()].count("\n") if match else 0


def _project_root(draft_path: Path, root: Optional[Path]) -> Path:
    draft_dir = Path(draft_path).resolve().parent
    # The caller's root comes from the current directory; it only bounds the
    # data when the draft lives inside it. A draft elsewhere is bounded by its
    # own project, or by its own folder when it is not in a project.
    if root is not None and draft_dir.is_relative_to(Path(root).resolve()):
        return Path(root).resolve()
    from docforge.project import find_project_root

    return Path(find_project_root(draft_dir) or draft_dir).resolve()


def resolve_path(
    draft_path: Path, relative: str, root: Optional[Path], line: Optional[int]
) -> Path:
    candidate = Path(relative)
    if candidate.is_absolute():
        raise DataError(
            "data_missing",
            f"data path '{relative}' must be relative to the draft",
            line,
            candidate,
        )
    path = (Path(draft_path).parent / candidate).resolve()
    project = _project_root(draft_path, root)
    if not path.is_relative_to(project):
        raise DataError(
            "data_missing",
            f"data path '{relative}' leaves the project root {project}",
            line,
            path,
        )
    return path


def data_mapping(frontmatter: Any) -> Dict[str, str]:
    if isinstance(frontmatter, Mapping):
        raw = frontmatter.get("data", frontmatter)
    else:
        raw = getattr(frontmatter, "data", {})
    if not isinstance(raw, Mapping):
        return {}
    return {str(name): str(path) for name, path in raw.items()}


def split_sheet(relative: str) -> Tuple[str, Optional[str]]:
    """``costs.xlsx#Year 1`` is the file ``costs.xlsx`` and its sheet ``Year 1``."""
    file, sep, sheet = str(relative).partition("#")
    return file, (sheet.strip() or None) if sep else None


def data_files(draft_path: Path, frontmatter: Any) -> List[Path]:
    """Every data file declared by the draft, resolved and de-duplicated."""
    declarations = data_mapping(frontmatter)
    lines = declaration_lines(draft_path)
    paths = [
        resolve_path(draft_path, split_sheet(relative)[0], None, lines.get(name))
        for name, relative in declarations.items()
    ]
    return sorted(set(paths))


def load_file(path: Path, line: Optional[int], sheet: Optional[str] = None) -> Any:
    suffix = path.suffix.lower()
    if suffix not in _DATA_EXTENSIONS:
        raise DataError(
            "data_parse",
            f"unsupported data format '{suffix or '(none)'}'; use CSV, XLSX, YAML or JSON",
            line,
            path,
        )
    if sheet is not None and suffix not in _SHEET_EXTENSIONS:
        raise DataError("data_parse", f"only a workbook has sheets; drop '#{sheet}'", line, path)
    try:
        if suffix in _SHEET_EXTENSIONS:
            return load_xlsx(path, sheet, line)
        if suffix == ".csv":
            return _load_csv(path, line)
        text = path.read_text(encoding="utf-8-sig")
        if suffix == ".json":
            return json.loads(text)
        return yaml.safe_load(text)
    except DataError:
        raise
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, yaml.YAMLError, csv.Error) as error:
        raise DataError("data_parse", f"cannot parse the file: {error}", line, path) from error


def _load_csv(path: Path, line: Optional[int]) -> List[Dict[str, str]]:
    text = path.read_text(encoding="utf-8-sig")
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;")
    except csv.Error:
        dialect = csv.excel
    rows = list(csv.reader(io.StringIO(text), dialect))
    if not rows:
        raise DataError("data_parse", "CSV file has no header row", line, path)
    header = [cell.strip() for cell in rows[0]]
    if not header or any(not cell for cell in header):
        raise DataError("data_parse", "CSV header row has an empty column name", line, path)
    if len(set(header)) != len(header):
        raise DataError("data_parse", "CSV header row has duplicate column names", line, path)
    result: List[Dict[str, str]] = []
    for row in rows[1:]:
        if not any(cell.strip() for cell in row):
            continue
        values = list(row) + [""] * max(0, len(header) - len(row))
        result.append({column: values[index] for index, column in enumerate(header)})
    return result


def _cell(value: Any) -> Any:
    """A cell as written: text stripped, whole dates as ISO dates, numbers untouched."""
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat() if value.time() == time(0) else value.isoformat()
    if isinstance(value, (date, time)):
        return value.isoformat()
    if isinstance(value, str):
        return value.strip()
    return value


def load_xlsx(path: Path, sheet: Optional[str], line: Optional[int]) -> List[Dict[str, Any]]:
    """Rows of one sheet; a formula is read as the value saved with it."""
    try:
        import openpyxl
    except ImportError as error:
        raise DataError(
            "data_parse",
            "reading .xlsx needs openpyxl: install DocForge with the 'xlsx' extra",
            line,
            path,
        ) from error
    try:
        values = openpyxl.load_workbook(path, read_only=True, data_only=True)
        formulas = openpyxl.load_workbook(path, read_only=True, data_only=False)
    except Exception as error:  # openpyxl raises several types for a bad file
        raise DataError("data_parse", f"cannot open the workbook: {error}", line, path) from error
    try:
        names = values.sheetnames
        chosen = sheet if sheet is not None else names[0]
        if chosen not in names:
            raise DataError(
                "data_parse", f"no sheet '{chosen}'; the workbook has: {', '.join(names)}", line, path
            )
        rows = list(values[chosen].iter_rows(values_only=True))
        written = list(formulas[chosen].iter_rows(values_only=True))
    finally:
        values.close()
        formulas.close()
    if not rows:
        raise DataError("data_parse", f"sheet '{chosen}' has no header row", line, path)
    header = [str(cell).strip() if cell is not None else "" for cell in rows[0]]
    while header and not header[-1]:
        header.pop()
    if not header or any(not cell for cell in header):
        raise DataError("data_parse", f"sheet '{chosen}' header row has an empty column name", line, path)
    if len(set(header)) != len(header):
        raise DataError("data_parse", f"sheet '{chosen}' header row has duplicate column names", line, path)
    result: List[Dict[str, Any]] = []
    for number, row in enumerate(rows[1:], start=2):
        cells = list(row[: len(header)]) + [None] * max(0, len(header) - len(row))
        if all(cell is None or (isinstance(cell, str) and not cell.strip()) for cell in cells):
            continue
        source = written[number - 1] if number - 1 < len(written) else ()
        for index, cell in enumerate(cells):
            formula = source[index] if index < len(source) else None
            if cell is None and isinstance(formula, str) and formula.startswith("="):
                from openpyxl.utils import get_column_letter

                raise DataError(
                    "data_parse",
                    f"cell {get_column_letter(index + 1)}{number} of sheet '{chosen}' holds a "
                    "formula with no saved value; open and save the workbook so it is computed",
                    line,
                    path,
                )
        result.append({column: _cell(cells[index]) for index, column in enumerate(header)})
    return result


def load_data(draft_path: Path, frontmatter: Any, root: Optional[Path] = None) -> Dict[str, Any]:
    """Load every declared data file, keyed by its frontmatter name."""
    declarations = data_mapping(frontmatter)
    lines = declaration_lines(draft_path)
    loaded: Dict[str, Any] = {}
    for name, relative in declarations.items():
        file, sheet = split_sheet(relative)
        path = resolve_path(draft_path, file, root, lines.get(name))
        if not path.is_file():
            raise DataError("data_missing", "data file does not exist", lines.get(name), path)
        loaded[name] = load_file(path, lines.get(name), sheet)
    return loaded


def _normalize_number(token: str) -> str:
    separators = re.findall(r"[.,]", token)
    if separators:
        groups = re.split(r"[.,]", token)
        if all(len(group) == 3 for group in groups[1:]) and len(groups[0]) <= 3 and groups[0] != "0":
            token = "".join(groups)
        else:
            token = "".join(groups[:-1]) + "." + groups[-1]
    if "." in token:
        return token.rstrip("0").rstrip(".") or "0"
    return token.lstrip("0") or "0"


def _to_number(value: Any) -> Optional[float]:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    text = re.sub(r"[^\d.,+\-]", "", text)
    match = _NUMBER.search(text)
    if match is None:
        return None
    try:
        return float(_normalize_number(match.group(0)))
    except ValueError:
        return None


def _format_number(value: Any, decimals: int, language: str) -> str:
    number = _to_number(value)
    if number is None:
        raise DataError("data_type", f"cannot format non-numeric value '{value}'")
    text = f"{number:,.{max(0, int(decimals))}f}"
    if (language or "").lower().startswith("es"):
        text = text.replace(",", "\0").replace(".", ",").replace("\0", ".")
    return text


def _money(value: Any, currency: str, language: str) -> str:
    code = str(currency or "EUR").upper()
    number = _format_number(value, 2, language)
    symbol = _CURRENCY_SYMBOLS.get(code)
    if (language or "").lower().startswith("es"):
        return f"{number} {symbol or code}"
    return f"{symbol}{number}" if symbol else f"{number} {code}"


def _percent(value: Any, decimals: int, language: str) -> str:
    return f"{_format_number(value, decimals, language)}%"


def _date(value: Any, fmt: str) -> str:
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, date):
        parsed = datetime.combine(value, time.min)
    else:
        try:
            parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError as error:
            raise DataError("data_type", f"cannot parse date '{value}'") from error
    return parsed.strftime(fmt or "%Y-%m-%d")


def _rows(value: Any) -> List[Dict[str, Any]]:
    if not isinstance(value, list) or not all(isinstance(row, dict) for row in value):
        raise DataError("data_type", "this filter needs a list of key/value rows")
    return value


def _column(rows: Sequence[Mapping[str, Any]], column: str) -> List[Any]:
    if rows and column not in rows[0]:
        raise DataError("data_column", f"unknown column '{column}'")
    return [row.get(column, "") for row in rows]


def _sum(value: Any, column: str) -> float:
    rows = _rows(value)
    numbers = []
    for item in _column(rows, column):
        number = _to_number(item)
        if number is None:
            raise DataError("data_type", f"column '{column}' contains non-numeric value '{item}'")
        numbers.append(number)
    return sum(numbers)


def _minimum(value: Any, column: str) -> float:
    rows = _rows(value)
    numbers = []
    for item in _column(rows, column):
        number = _to_number(item)
        if number is None:
            raise DataError("data_type", f"column '{column}' contains non-numeric value '{item}'")
        numbers.append(number)
    if not numbers:
        raise DataError("data_type", f"column '{column}' has no values")
    return min(numbers)


def _maximum(value: Any, column: str) -> float:
    rows = _rows(value)
    numbers = []
    for item in _column(rows, column):
        number = _to_number(item)
        if number is None:
            raise DataError("data_type", f"column '{column}' contains non-numeric value '{item}'")
        numbers.append(number)
    if not numbers:
        raise DataError("data_type", f"column '{column}' has no values")
    return max(numbers)


def _where(value: Any, column: str, wanted: Any) -> List[Dict[str, Any]]:
    rows = _rows(value)
    _column(rows, column)
    wanted_text = str(wanted)
    return [row for row in rows if str(row.get(column, "")) == wanted_text]


def _first(value: Any) -> Any:
    if isinstance(value, list):
        if not value:
            raise DataError("data_type", "first needs a non-empty list")
        return value[0]
    if isinstance(value, Mapping):
        if not value:
            raise DataError("data_type", "first needs a non-empty mapping")
        return next(iter(value.values()))
    raise DataError("data_type", "first needs a list or mapping")


def _count(value: Any) -> int:
    try:
        return len(value)
    except TypeError as error:
        raise DataError("data_type", "count needs a list, mapping or string") from error


def number(value: Any, decimals: int = 0, language: str = "en") -> str:
    """Format a number with the data-binding locale rules (``,`` or ``.``)."""
    return _format_number(value, int(decimals), language)


def money(value: Any, currency: str = "EUR", language: str = "en") -> str:
    """Format an amount with the ISO 4217 code and the locale symbol."""
    return _money(value, str(currency), language)


def percent(value: Any, decimals: int = 0, language: str = "en") -> str:
    """Format a percentage with the data-binding locale rules."""
    return _percent(value, int(decimals), language)


def _filters(language: str) -> Dict[str, Any]:
    return {
        "number": lambda value, decimals=0: number(value, int(decimals), language),
        "money": lambda value, currency="EUR": money(value, str(currency), language),
        "percent": lambda value, decimals=0: percent(value, int(decimals), language),
        "date": lambda value, format="%Y-%m-%d": _date(value, str(format)),
        "sum": _sum,
        "count": _count,
        "min": _minimum,
        "max": _maximum,
        "where": _where,
        "first": _first,
    }


def _merge_ranges(ranges: Iterable[Tuple[int, int]]) -> List[Tuple[int, int]]:
    merged: List[Tuple[int, int]] = []
    for start, end in sorted(ranges):
        if end <= start:
            continue
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def _fenced_ranges(markdown: str) -> List[Tuple[int, int]]:
    ranges: List[Tuple[int, int]] = []
    offset = 0
    fence: Optional[str] = None
    start = 0
    for line in markdown.splitlines(keepends=True):
        if fence is None:
            match = _FENCE.match(line)
            if match:
                fence = match.group(1)[0]
                start = offset
        elif re.match(rf"^\s*{re.escape(fence)}{{3,}}\s*$", line):
            ranges.append((start, offset + len(line)))
            fence = None
        offset += len(line)
    if fence is not None:
        ranges.append((start, len(markdown)))
    return ranges


def _protected_ranges(markdown: str) -> List[Tuple[int, int]]:
    ranges = _fenced_ranges(markdown)
    ranges.extend(
        match.span()
        for match in re.finditer(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", markdown, re.DOTALL)
    )
    ranges.extend(match.span() for match in _TABLE_COMMENT.finditer(markdown))
    ranges.extend(match.span() for match in _CHART_COMMENT.finditer(markdown))
    ranges.extend(match.span() for match in re.finditer(r"\{#[A-Za-z0-9_\-:]+\}", markdown))
    try:
        from diagramforge import find_diagram_blocks

        ranges.extend((block.start, block.end) for block in find_diagram_blocks(markdown))
    except Exception:  # pragma: no cover - diagrams are optional for data-only drafts
        pass
    return _merge_ranges(ranges)


def _inside(position: int, ranges: Sequence[Tuple[int, int]]) -> bool:
    return any(start <= position < end for start, end in ranges)


def _line_at(markdown: str, position: int, line_offset: int) -> int:
    return markdown.count("\n", 0, position) + 1 + line_offset


def _unprotected_matches(markdown: str, ranges: Sequence[Tuple[int, int]], pattern: re.Pattern[str]):
    for match in pattern.finditer(markdown):
        if not _inside(match.start(), ranges):
            yield match


def _mask(markdown: str, ranges: Sequence[Tuple[int, int]]) -> Tuple[str, Dict[str, str]]:
    pieces: List[str] = []
    tokens: Dict[str, str] = {}
    cursor = 0
    for index, (start, end) in enumerate(ranges):
        token = f"@@DOCFORGE_DATA_{index}@@"
        while token in markdown:
            token += "_"
        pieces.append(markdown[cursor:start])
        pieces.append(token)
        tokens[token] = markdown[start:end]
        cursor = end
    pieces.append(markdown[cursor:])
    return "".join(pieces), tokens


def _restore(text: str, tokens: Mapping[str, str]) -> str:
    for token, original in tokens.items():
        text = text.replace(token, original)
    return text


def _first_identifier(expression: str) -> Optional[str]:
    match = re.search(r"[A-Za-z_]\w*", expression)
    return match.group(0) if match else None


def _render_variables(
    markdown: str,
    data: Dict[str, Any],
    paths: Dict[str, Path],
    language: str,
    line_offset: int,
) -> str:
    ranges = _protected_ranges(markdown)
    statement = next(_unprotected_matches(markdown, ranges, re.compile(r"\{%")), None)
    if statement is not None:
        raise DataError(
            "data_statement",
            "Jinja statements are not allowed; use variables and filters only",
            _line_at(markdown, statement.start(), line_offset),
        )

    masked, tokens = _mask(markdown, ranges)
    environment = SandboxedEnvironment(undefined=StrictUndefined, autoescape=False)
    environment.filters.update(_filters(language))
    expressions = list(_unprotected_matches(markdown, ranges, _VARIABLE))

    try:
        rendered = environment.from_string(masked).render(**data)
    except UndefinedError as error:
        message = str(error)
        attribute = re.search(r"has no attribute '([^']+)'", message)
        name_match = re.search(r"'([^']+)'", message)
        name = attribute.group(1) if attribute else (name_match.group(1) if name_match else message)
        expression = next(
            (match for match in expressions if name in match.group(1)),
            expressions[0] if expressions else None,
        )
        line = _line_at(markdown, expression.start(), line_offset) if expression else None
        identifier = _first_identifier(expression.group(1)) if expression else None
        raise DataError(
            "data_undefined",
            f"unknown name or key '{name}'",
            line,
            paths.get(identifier or ""),
        ) from error
    except TemplateSyntaxError as error:
        expression = expressions[0] if expressions else None
        line = _line_at(markdown, expression.start(), line_offset) if expression else error.lineno
        raise DataError("data_parse", f"invalid expression: {error.message}", line) from error
    except SecurityError as error:
        expression = expressions[0] if expressions else None
        line = _line_at(markdown, expression.start(), line_offset) if expression else None
        raise DataError("data_undefined", str(error), line) from error
    except DataError as error:
        expression = expressions[0] if expressions else None
        line = _line_at(markdown, expression.start(), line_offset) if expression else None
        identifier = _first_identifier(expression.group(1)) if expression else None
        raise error.at(line, paths.get(identifier or "")) from error
    except (TypeError, ValueError) as error:
        expression = expressions[0] if expressions else None
        line = _line_at(markdown, expression.start(), line_offset) if expression else None
        identifier = _first_identifier(expression.group(1)) if expression else None
        raise DataError("data_type", str(error), line, paths.get(identifier or "")) from error

    return _restore(rendered, tokens)


def _attributes(text: str) -> Dict[str, str]:
    return {
        match.group(1): (
            match.group(2)
            if match.group(2) is not None
            else match.group(3)
            if match.group(3) is not None
            else match.group(4)
        )
        for match in _ATTRIBUTE.finditer(text)
    }


def _split_list(text: Optional[str]) -> List[str]:
    return [item.strip() for item in (text or "").split(",") if item.strip()]


def _split_top_level(text: str) -> List[str]:
    items: List[str] = []
    depth = 0
    current = ""
    for char in text:
        if char == "(":
            depth += 1
        elif char == ")":
            depth = max(0, depth - 1)
        if char == "," and depth == 0:
            items.append(current)
            current = ""
        else:
            current += char
    if current.strip():
        items.append(current)
    return items


def _escape_cell(value: Any) -> str:
    return str(value).replace("\n", " ").replace("|", "\\|").strip()


def _apply_filter(
    name: str, value: Any, argument: Optional[str], language: str
) -> str:
    filters = _filters(language)
    if name not in filters:
        raise DataError("data_undefined", f"unknown filter '{name}'")
    try:
        if name in {"number", "percent"}:
            return str(filters[name](value, argument or 0))
        if name == "money":
            return str(filters[name](value, argument or "EUR"))
        if name == "date":
            return str(filters[name](value, argument or "%Y-%m-%d"))
    except (TypeError, ValueError) as error:
        raise DataError("data_type", f"cannot apply '{name}': {error}") from error
    raise DataError("data_undefined", f"unknown filter '{name}'")


def _parse_formats(text: Optional[str]) -> Dict[str, Tuple[str, Optional[str]]]:
    formats: Dict[str, Tuple[str, Optional[str]]] = {}
    for item in _split_top_level(text or ""):
        if ":" not in item:
            raise DataError("data_parse", f"invalid format entry '{item.strip()}'")
        column, expression = item.split(":", 1)
        match = re.fullmatch(r"([A-Za-z_]\w*)(?:\((.*)\))?", expression.strip())
        if match is None:
            raise DataError("data_parse", f"invalid format expression '{expression.strip()}'")
        formats[column.strip()] = (match.group(1), match.group(2))
    return formats


def _table_markdown(
    name: str,
    attributes: Mapping[str, str],
    data: Dict[str, Any],
    paths: Dict[str, Path],
    language: str,
    line: int,
) -> str:
    if name not in data:
        raise DataError("data_undefined", f"unknown data name '{name}'", line)
    rows = data[name]
    if not isinstance(rows, list) or not rows or not all(isinstance(row, dict) for row in rows):
        raise DataError("data_type", f"data '{name}' must be a non-empty list of rows", line, paths.get(name))
    all_columns = list(rows[0].keys())
    columns = _split_list(attributes.get("columns")) or all_columns
    for column in columns:
        if column not in all_columns:
            raise DataError("data_column", f"unknown column '{column}' in data '{name}'", line, paths.get(name))
    headers = _split_list(attributes.get("headers")) or columns
    if len(headers) != len(columns):
        raise DataError("data_parse", "headers must have one value per column", line, paths.get(name))
    aligns = _split_list(attributes.get("align")) or ["left"] * len(columns)
    while len(aligns) < len(columns):
        aligns.append("left")
    for align in aligns[: len(columns)]:
        if align not in {"left", "right", "center"}:
            raise DataError("data_parse", f"invalid alignment '{align}'", line, paths.get(name))
    formats = _parse_formats(attributes.get("format"))
    for column in formats:
        if column not in columns:
            raise DataError("data_column", f"unknown column '{column}' in data '{name}'", line, paths.get(name))
    total_column = attributes.get("total")
    if total_column and total_column not in columns:
        raise DataError("data_column", f"unknown total column '{total_column}'", line, paths.get(name))

    def formatted(column: str, value: Any) -> str:
        if column in formats:
            filter_name, argument = formats[column]
            try:
                return _apply_filter(filter_name, value, argument, language)
            except DataError as error:
                raise error.at(line, paths.get(name)) from error
        return str(value)

    body: List[List[str]] = []
    for row in rows:
        body.append([_escape_cell(formatted(column, row.get(column, ""))) for column in columns])

    if total_column:
        values = [row.get(total_column, "") for row in rows]
        total = 0.0
        for value in values:
            number = _to_number(value)
            if number is None:
                raise DataError(
                    "data_type",
                    f"total column '{total_column}' contains non-numeric value '{value}'",
                    line,
                    paths.get(name),
                )
            total += number
        total_text = (
            formatted(total_column, total)
            if total_column in formats
            else _format_number(total, 0, language)
        )
        total_row = [""] * len(columns)
        if columns[0] == total_column:
            total_row[0] = f"**{total_text}**"
        else:
            total_row[0] = "**Total**"
            total_row[columns.index(total_column)] = f"**{total_text}**"
        body.append(total_row)

    separator = []
    for align in aligns[: len(columns)]:
        separator.append({"left": ":---", "center": ":---:", "right": "---:"}[align])
    lines = [
        "| " + " | ".join(_escape_cell(header) for header in headers) + " |",
        "| " + " | ".join(separator) + " |",
    ]
    lines.extend("| " + " | ".join(row) + " |" for row in body)
    return "\n".join(lines)


def _chart_markdown(
    chart_type: str,
    attributes: Mapping[str, str],
    data: Dict[str, Any],
    paths: Dict[str, Path],
    line: int,
) -> Optional[str]:
    if "data" not in attributes:
        return None
    name = attributes["data"]
    x_column = attributes.get("x")
    y_columns = _split_list(attributes.get("y"))
    if not x_column or not y_columns:
        raise DataError("data_undefined", "a data chart needs x and y columns", line)
    if name not in data:
        raise DataError("data_undefined", f"unknown data name '{name}'", line)
    rows = data[name]
    if not isinstance(rows, list) or not rows or not all(isinstance(row, dict) for row in rows):
        raise DataError("data_type", f"data '{name}' must be a non-empty list of rows", line, paths.get(name))
    all_columns = list(rows[0].keys())
    for column in [x_column, *y_columns]:
        if column not in all_columns:
            raise DataError("data_column", f"unknown column '{column}' in data '{name}'", line, paths.get(name))

    header = [x_column, *y_columns]
    lines = [
        f"<!-- chart: {chart_type} -->",
        "| " + " | ".join(_escape_cell(column) for column in header) + " |",
        "| " + " | ".join("---" for _ in header) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(_escape_cell(row.get(column, "")) for column in header) + " |")
    return "\n".join(lines)


def _expand_tables_and_charts(
    markdown: str,
    data: Dict[str, Any],
    paths: Dict[str, Path],
    language: str,
    line_offset: int,
) -> str:
    output: List[str] = []
    fence: Optional[str] = None
    for index, line in enumerate(markdown.splitlines(keepends=True), start=1):
        stripped = line.strip()
        if fence is None:
            match = _FENCE.match(line)
            if match:
                fence = match.group(1)[0]
                output.append(line)
                continue
        elif re.match(rf"^\s*{re.escape(fence)}{{3,}}\s*$", line):
            fence = None
            output.append(line)
            continue
        if fence is not None:
            output.append(line)
            continue

        table = _TABLE_COMMENT.fullmatch(stripped)
        if table:
            rendered = _table_markdown(
                table.group(1), _attributes(table.group(2)), data, paths, language,
                index + line_offset,
            )
            output.append(rendered + ("\n" if line.endswith("\n") else ""))
            continue

        chart = _CHART_COMMENT.fullmatch(stripped)
        if chart:
            chart_text = _chart_markdown(
                chart.group(1).lower(), _attributes(chart.group(2)), data, paths,
                index + line_offset,
            )
            output.append((chart_text if chart_text is not None else line.rstrip("\n")) + ("\n" if line.endswith("\n") else ""))
            continue
        output.append(line)
    return "".join(output)


def expand_data(
    markdown: str,
    data_declarations: Any,
    language: str = "en",
    draft_path: Optional[Path] = None,
    root: Optional[Path] = None,
    line_offset: Optional[int] = None,
) -> str:
    """Expand variables, tables and charts; return the Markdown unchanged without data."""
    declarations = data_mapping(data_declarations)
    if not declarations:
        return markdown
    if draft_path is None:
        raise DataError("data_missing", "the draft path is required to load data")
    draft_path = Path(draft_path)
    if line_offset is None:
        try:
            full_text = draft_path.read_text(encoding="utf-8")
            position = full_text.find(markdown)
            line_offset = (
                full_text.count("\n", 0, position)
                if position >= 0
                else _body_line_offset(draft_path)
            )
        except OSError:
            line_offset = 0
    data = load_data(draft_path, declarations, root)
    paths = {
        name: resolve_path(draft_path, split_sheet(relative)[0], root, declaration_lines(draft_path).get(name))
        for name, relative in declarations.items()
    }
    rendered = _render_variables(markdown, data, paths, language, line_offset)
    return _expand_tables_and_charts(rendered, data, paths, language, line_offset)


def validate_data(
    markdown: str,
    data_declarations: Any,
    language: str,
    draft_path: Path,
    root: Optional[Path] = None,
    line_offset: Optional[int] = None,
) -> List[ValidationIssue]:
    """Return data issues instead of raising, for the validation report."""
    try:
        expand_data(markdown, data_declarations, language, draft_path, root, line_offset)
    except DataError as error:
        return [ValidationIssue(
            level="error",
            rule=error.code,
            message=str(error),
            details={
                "line": error.line,
                "data_file": str(error.data_file) if error.data_file is not None else None,
            },
        )]
    return []
