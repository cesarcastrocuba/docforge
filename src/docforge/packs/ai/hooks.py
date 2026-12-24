"""Hooks of the AI pack (pack API 1, docs/packs/pack-api.md)."""

from __future__ import annotations

import importlib
import inspect
import re
from typing import Optional

MODULES = {"ai-impact-assessment": "impact_assessment", "agent-mandate": "agent_mandate"}


def data_columns(doc_type: str) -> Optional[frozenset]:
    """The names the type's own module reads, or None for a type without one.

    Every word of the type's module: broader than the columns alone, so it never calls a real
    column unknown, and still catches a misspelt or invented one.
    """
    name = MODULES.get(doc_type)
    if name is None:
        return None
    module = importlib.import_module(f"docforge.packs.ai.{name}")
    return frozenset(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", inspect.getsource(module)))


def review_depth(doc_type: str, markdown: str) -> list:
    """``(rule, message)`` pairs: what an AI governance board would still ask of the draft."""
    from docforge.packs.ai.depth import review

    return review(doc_type, markdown)
