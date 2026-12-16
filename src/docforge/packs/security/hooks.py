"""Hooks of the security pack (pack API 1, docs/packs/pack-api.md)."""

from __future__ import annotations

import importlib
import inspect
import re
from typing import Optional


def data_columns(doc_type: str) -> Optional[frozenset]:
    """The names the type's own module reads, or None for a type without one.

    Every word of ``docforge.packs.security.<type>``: broader than the columns alone, so it never
    calls a real column unknown, and still catches a misspelt or invented one.
    """
    try:
        module = importlib.import_module(f"docforge.packs.security.{doc_type.replace('-', '_')}")
    except ImportError:
        return None
    return frozenset(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", inspect.getsource(module)))


def review_depth(doc_type: str, markdown: str) -> list:
    """``(rule, message)`` pairs: what a security review would still ask of the draft."""
    from docforge.packs.security.depth import review

    return review(doc_type, markdown)
