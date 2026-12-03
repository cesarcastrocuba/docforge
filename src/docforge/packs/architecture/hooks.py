"""Hooks of the architecture pack (pack API 1, docs/pack-api.md)."""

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
