"""Shared helpers for the architecture types that generate tables from data rows.

The types added in Platform P (``domain-model``, ``quality-scenarios``,
``gap-analysis``, ``value-stream``, ``arch-work``, ``tech-standards`` and
``business-case``) read rows from the data files their frontmatter declares,
replace a marker such as ``<!-- context-catalog -->`` with Markdown tables and
validate the rows. These helpers keep that plumbing in one place so each type
module holds only its standard's vocabulary, its tables and its checks.

Older types keep their own copies of similar helpers: moving them here would
change nothing in their output, but it is not needed for this wave.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime
from pathlib import Path
from typing import (
    Any,
    Callable,
    Dict,
    Iterable,
    List,
    Mapping,
    Optional,
    Sequence,
    Tuple,
)

ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

Rows = List[Dict[str, Any]]


def text(value: Any) -> str:
    """A cell as stripped text; ``None`` is the empty string."""
    return "" if value is None else str(value).strip()


def spanish(language: Any) -> bool:
    return text(language).lower().startswith("es")


def lang(frontmatter: Any) -> str:
    """The draft language as ``es`` or ``en``."""
    return "es" if spanish(getattr(frontmatter, "language", "")) else "en"


def pick(language: str, en: str, es: str) -> str:
    return es if spanish(language) else en


def key(value: Any) -> str:
    """Case-, accent- and separator-insensitive key for ids and vocabulary."""
    decomposed = unicodedata.normalize("NFKD", text(value))
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    return re.sub(r"[\s_]+", "-", plain.casefold().strip())


def items(value: Any) -> Tuple[str, ...]:
    """A list cell: a YAML list, or text separated by commas or semicolons."""
    if isinstance(value, (list, tuple)):
        parts = [text(item) for item in value]
    else:
        parts = re.split(r"[,;]", text(value))
    return tuple(part for part in (item.strip() for item in parts) if part and part != "-")


def boolean(value: Any) -> Optional[bool]:
    """``yes``/``no`` style cells; ``None`` when the cell is empty or unreadable."""
    if isinstance(value, bool):
        return value
    word = key(value)
    if word in ("yes", "y", "true", "1", "si", "x"):
        return True
    if word in ("no", "n", "false", "0"):
        return False
    return None


def decimal(value: Any) -> Optional[float]:
    """A number from a cell, accepting a decimal comma; ``None`` when not a number."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    cleaned = text(value).replace(" ", "").replace("\u00a0", "")
    if not cleaned:
        return None
    if "," in cleaned and "." in cleaned:
        # The separator that comes last is the decimal one.
        if cleaned.rfind(",") > cleaned.rfind("."):
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")
    else:
        cleaned = cleaned.replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return None


def iso_date(value: Any) -> Optional[str]:
    """An ISO date from a date object or text, or ``None`` when it cannot be read."""
    if value is None:
        return None
    if isinstance(value, datetime):
        value = value.date()
    shown = value.isoformat() if isinstance(value, date) else text(value)
    if not shown or not ISO_DATE.match(shown):
        return None
    try:
        return date.fromisoformat(shown).isoformat()
    except ValueError:
        return None


def date_field(value: Any) -> Optional[str]:
    """Pydantic helper: a frontmatter date as ISO text, raising on bad input."""
    if value is None:
        return None
    if isinstance(value, datetime):
        value = value.date()
    shown = value.isoformat() if isinstance(value, date) else text(value)
    if not shown:
        return None
    parsed = iso_date(shown)
    if parsed is None:
        raise ValueError(f"'{shown}' is not a date in the form YYYY-MM-DD")
    return parsed


def escape(value: Any) -> str:
    return text(value).replace("|", "\\|").replace("\n", " ")


def table(
    headers: Sequence[str],
    rows: Sequence[Sequence[str]],
    caption: str,
    caption_id: str,
    aligns: Optional[Sequence[str]] = None,
    blank: str = "—",
) -> str:
    """A pipe table with a numbered caption; empty cells show ``blank`` (a dash)."""
    separator = {"left": ":---", "right": "---:", "center": ":---:"}
    aligns = list(aligns or ["left"] * len(headers))
    lines = [
        "| " + " | ".join(escape(header) for header in headers) + " |",
        "| " + " | ".join(separator[align] for align in aligns) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(escape(cell) or blank for cell in row) + " |")
    lines.append("")
    lines.append(f": {caption} {{#{caption_id}}}")
    return "\n".join(lines)


def declared(frontmatter: Any, name: str) -> bool:
    data = getattr(frontmatter, "data", None) or {}
    return isinstance(data, Mapping) and bool(data.get(name))


def load_rows(
    frontmatter: Any, draft_path: Optional[Path], root: Optional[Path], name: str
) -> Optional[Rows]:
    """The rows of one declared data file, or ``None`` when it is not declared.

    Raises ``DataError`` when the file is missing or is not a list of rows.
    """
    from docforge.data import DataError, load_data

    data = getattr(frontmatter, "data", None) or {}
    relative = data.get(name) if isinstance(data, Mapping) else None
    if not relative:
        return None
    if draft_path is None:
        raise DataError("data_missing", f"'{name}' needs the draft path")
    rows = load_data(Path(draft_path), {name: relative}, root)[name]
    if not isinstance(rows, list) or not all(isinstance(row, Mapping) for row in rows):
        raise DataError("data_type", f"data '{name}' must be a list of rows")
    return [dict(row) for row in rows]


class Reporter:
    """Appends validation issues and keeps ``is_valid`` in step with errors."""

    def __init__(self, report: Any) -> None:
        self.report = report

    def __call__(self, level: str, rule: str, message: str) -> None:
        from docforge.models.document import ValidationIssue

        self.report.issues.append(ValidationIssue(level=level, rule=rule, message=message))
        if level == "error":
            self.report.is_valid = False

    def error(self, rule: str, message: str) -> None:
        self(level="error", rule=rule, message=message)

    def warning(self, rule: str, message: str) -> None:
        self(level="warning", rule=rule, message=message)


def duplicates(values: Iterable[str]) -> List[str]:
    """Values that appear more than once, compared case-insensitively, in first-seen order."""
    seen: Dict[str, int] = {}
    shown: Dict[str, str] = {}
    for value in values:
        folded = key(value)
        if not folded:
            continue
        seen[folded] = seen.get(folded, 0) + 1
        shown.setdefault(folded, value)
    return [shown[folded] for folded, count in seen.items() if count > 1]


def expand_markers(
    *,
    markdown: str,
    frontmatter: Any,
    draft_path: Path,
    root: Optional[Path],
    doc_type: str,
    markers: Sequence[str],
    build: Callable[[Dict[str, Optional[Rows]], str], Dict[str, str]],
    sources: Sequence[str],
) -> str:
    """Replace a type's markers with the tables ``build`` returns.

    ``sources`` names the data files to load; ``build`` receives them (``None`` when
    a file is not declared) and the language, and returns Markdown per marker. A
    data error becomes a ``PackError`` so the build stops with the file and reason.
    """
    if getattr(frontmatter, "doc_type", "") != doc_type:
        return markdown
    if not any(marker in markdown for marker in markers):
        return markdown
    from docforge.data import DataError
    from docforge.packs import PackError

    try:
        loaded = {name: load_rows(frontmatter, draft_path, root, name) for name in sources}
    except DataError as error:
        raise PackError(str(error)) from error
    generated = build(loaded, lang(frontmatter))
    for marker in markers:
        if marker in generated:
            markdown = markdown.replace(marker, generated[marker])
    return markdown


def note(language: str, en: str, es: str) -> str:
    """An italic placeholder shown where a generated table has no rows yet."""
    return f"_{pick(language, en, es)}_"
