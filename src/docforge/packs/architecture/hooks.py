"""Hooks of the architecture pack (pack API 1, docs/packs/pack-api.md)."""

from __future__ import annotations

import importlib
import inspect
import re
from pathlib import Path
from typing import Optional, Set


def data_columns(doc_type: str) -> Optional[frozenset]:
    """The names the type's own module reads, or None for a type without one.

    Every word of ``docforge.packs.architecture.<type>``, code and the column
    lists in its messages: broader than the columns alone, so it never calls a
    real column unknown, and still catches a misspelt or invented one.
    """
    try:
        module = importlib.import_module(f"docforge.packs.architecture.{doc_type.replace('-', '_')}")
    except ImportError:
        return None
    return frozenset(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", inspect.getsource(module)))


def known_record_ids(doc_type: str, root: Optional[Path], base: Optional[Path]) -> Set[int]:
    """The ADR numbers the project knows: workspace/adr/, base/adr/ and the examples."""
    if doc_type != "adr":
        return set()
    from docforge.packs.architecture.adr_registry import get_known_adr_ids

    return get_known_adr_ids(root, base)


def review_depth(doc_type: str, markdown: str) -> list:
    """``(rule, message)`` pairs: what a review board would still ask of the draft."""
    from docforge.packs.architecture.depth import review

    return review(doc_type, markdown)
