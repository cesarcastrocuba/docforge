"""Helpers the AI pack's types share, on top of the security pack's vocabulary helpers."""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, Iterable, List, Optional, Tuple

from docforge.packs.architecture import tabular as t


def ids_of(value: Any) -> Tuple[str, ...]:
    """The ids of a cell that lists some, separated by commas, semicolons or spaces."""
    return tuple(part for item in t.items(value) for part in item.split())


def unknown(wanted: Iterable[str], rows: Iterable[Dict[str, Any]]) -> List[str]:
    """The ids of ``wanted`` that no row declares."""
    known = {t.key(row.get("id")) for row in rows}
    return [identifier for identifier in wanted if t.key(identifier) not in known]


def months_between(start: Optional[str], end: Optional[str]) -> Optional[float]:
    """Months from one ISO date to another, or ``None`` when either is missing."""
    if not start or not end:
        return None
    return (date.fromisoformat(end) - date.fromisoformat(start)).days / 30.44


def check_validity(say: t.Reporter, frontmatter: Any, rule: str, noun: str, start: Optional[str]) -> None:
    """An approval has an end date, after its start and at most about a year later."""
    end = t.iso_date(getattr(frontmatter, "valid_until", None))
    if end is None:
        say.error(f"{rule}_validity_missing", f"No valid_until: {noun} without an end date is never questioned again")
        return
    months = months_between(start, end)
    if months is None:
        return
    if months <= 0:
        say.error(f"{rule}_validity_past", f"valid_until {end} is not after {start}")
    elif months > 12.5:
        say.warning(f"{rule}_validity_long", f"Valid for {months:.0f} months; review {noun} at least once a year")
