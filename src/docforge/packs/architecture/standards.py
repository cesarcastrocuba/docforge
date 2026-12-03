"""``<!-- standards -->``: the sentence that says what a document type follows."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

STANDARDS_MARKER = "<!-- standards -->"


def _link(standard) -> str:
    return f"[{standard.name}]({standard.url})" if standard.url else standard.name


def _series(names, spanish: bool) -> str:
    if len(names) == 1:
        return names[0]
    joiner = " y " if spanish else " and "
    return ", ".join(names[:-1]) + joiner + names[-1]


def standards_sentence(standards, spanish: bool) -> str:
    """One paragraph naming the standards, and that following them is not a certification."""
    if not standards:
        return ""
    names = _series([_link(item) for item in standards], spanish)
    if spanish:
        return (
            f"Este documento sigue {names}. Se alinea con su estructura y su vocabulario; "
            "no es una certificación de conformidad."
        )
    return (
        f"This document follows {names}. It is aligned with their structure and vocabulary; "
        "it is not a certification of conformance."
    )


def expand_standards(
    *, markdown: str, frontmatter: Any, draft_path: Path, root: Optional[Path] = None
) -> str:
    """Replace ``<!-- standards -->`` with the standards the document's profile declares."""
    if STANDARDS_MARKER not in markdown:
        return markdown
    from docforge.profiles import ProfileError, get_profile

    try:
        profile = get_profile(getattr(frontmatter, "doc_type", ""), root)
    except ProfileError:
        return markdown.replace(STANDARDS_MARKER, "")
    spanish = str(getattr(frontmatter, "language", "") or "").lower().startswith("es")
    return markdown.replace(STANDARDS_MARKER, standards_sentence(profile.standards, spanish))
