"""Hooks of the proposal pack (pack API 1, docs/packs/pack-api.md)."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Dict, Optional


def scaffold_defaults(
    doc_type: str, slug: str, company: Optional[str], role: Optional[str], language: str
) -> Dict[str, Any]:
    """The title and frontmatter a new proposal starts with."""
    from docforge.scaffold import is_spanish

    title = (
        f"Propuesta Técnica y Económica: {company or 'Cliente'}"
        if is_spanish(language)
        else f"Technical and Commercial Proposal: {company or 'Client'}"
    )
    today = date.today()
    return {
        "title": title,
        "frontmatter": {
            "client": company or "Cliente",
            "reference": f"PROP-{slug.upper()}-001",
            "date": today.isoformat(),
            "valid_until": (today + timedelta(days=30)).isoformat(),
        },
    }
