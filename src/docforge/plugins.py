"""Discover installed plugins through entry points; never load project-local code."""

from __future__ import annotations

import importlib.metadata as metadata
from typing import Any, List


def entry_points_for(group: str) -> List[Any]:
    """Return the entry points for one group, tolerating older and fake return shapes."""
    try:
        discovered = metadata.entry_points()
    except Exception:  # pragma: no cover - a broken environment must not break the CLI
        return []

    if hasattr(discovered, "select"):
        return list(discovered.select(group=group))
    if isinstance(discovered, dict):
        return list(discovered.get(group, []))

    items = list(discovered)
    grouped = [entry for entry in items if getattr(entry, "group", None) == group]
    return grouped or items
