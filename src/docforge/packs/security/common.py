"""Helpers the security pack's types share.

The table, data and reporting plumbing is the architecture pack's ``tabular`` module, which the
security pack reuses rather than copies; this module adds vocabularies with labels in English
and Spanish, and date-times.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Mapping, Optional, Sequence, Tuple

from docforge.packs.architecture import tabular as t
from docforge.packs.architecture.cover import CoverField, CoverMetaMixin  # noqa: F401  (re-exported)

Labels = Mapping[str, Tuple[str, str]]


def normalize(value: Any, labels: Labels, aliases: Optional[Mapping[str, str]] = None) -> Optional[str]:
    """The vocabulary key of a cell, accepting the key, an alias or either label; ``None`` if unknown."""
    word = t.key(value)
    if not word:
        return None
    if word in labels:
        return word
    if aliases and word in aliases:
        return aliases[word]
    for name, (english, spanish_label) in labels.items():
        if word in (t.key(english), t.key(spanish_label)):
            return name
    return None


def label(labels: Labels, name: Optional[str], raw: Any, language: str) -> str:
    """The label of a vocabulary key in the draft language, or the raw cell when unknown."""
    if name and name in labels:
        english, spanish_label = labels[name]
        return t.pick(language, english, spanish_label)
    return t.text(raw)


def choices(labels: Labels) -> str:
    return ", ".join(labels)


def moment(value: Any) -> Optional[datetime]:
    """A date-time from YAML or text (``2026-03-14T02:10Z``, ``2026-03-14 02:10``), in UTC when zoned."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, date):
        parsed = datetime(value.year, value.month, value.day)
    else:
        shown = t.text(value).replace(" ", "T")
        if shown.endswith("Z"):
            shown = shown[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(shown)
        except ValueError:
            return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


def shown_moment(value: Optional[datetime]) -> str:
    return value.strftime("%Y-%m-%d %H:%M") if value else ""


def add_month(value: datetime) -> datetime:
    """The same day and time one calendar month later (the last day when the month is shorter)."""
    year, month = (value.year + 1, 1) if value.month == 12 else (value.year, value.month + 1)
    for day in (value.day, 30, 29, 28):
        try:
            return value.replace(year=year, month=month, day=day)
        except ValueError:
            continue
    return value + timedelta(days=30)


def ids_report(say: t.Reporter, rows: Sequence[Dict[str, Any]], rule: str, noun: str, column: str = "id") -> None:
    """Every row has an id, and no id repeats."""
    for row in rows:
        if not t.text(row.get(column)):
            say.error(f"{rule}_id_missing", f"A {noun} has no {column}: {dict(row)}")
    for identifier in t.duplicates(t.text(row.get(column)) for row in rows):
        say.error(f"{rule}_duplicate", f"{noun.capitalize()} '{identifier}' is declared more than once")


def load(ir: Any, root: Any, say: t.Reporter, name: str, rule: str):
    """The rows of ``data.<name>``, ``[]`` when it is not declared, ``None`` after reporting a data error."""
    from docforge.data import DataError

    try:
        return t.load_rows(ir.frontmatter, ir.source_file, root, name) or []
    except DataError as error:
        say.error(f"{rule}_data", str(error))
        return None
