"""Hooks of the presentation pack (pack API 1, docs/packs/pack-api.md)."""

from __future__ import annotations

from pathlib import Path
from typing import List


def import_scaffold(doc_type: str, root: Path, slug: str, topic: str, language: str) -> List[Path]:
    """``docforge import`` starts a deck from the deck scaffold, with brief.md."""
    from docforge.packs.presentation.authoring import create_deck_scaffold

    return create_deck_scaffold(root, slug, topic=topic, lang=language)
