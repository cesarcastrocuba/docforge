"""Callouts: the six boxed notes a draft can hold, in every output format.

A callout is a blockquote whose first line is a GitHub alert marker, with an
optional title after it::

    > [!WARNING]
    > The job had no time limit, so nobody was alerted.

    > [!TIP] Faster builds
    > Build one folder at a time while you write.

The kinds are the Handbook's note, tip, important, warning and review, plus
DocForge's caution (``docforge.design.handbook.CALLOUT_KINDS``). A blockquote
without a marker stays a plain quote.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from docforge.design.handbook import CALLOUT_KINDS

TITLES = {
    "note": "Note",
    "tip": "Tip",
    "important": "Important",
    "warning": "Warning",
    "caution": "Caution",
    "review": "Review",
}

# The marker as written in Markdown, at the start of a blockquote's first line.
MARKER = re.compile(r"^\s*\[!(?P<kind>[A-Za-z]+)\][ \t]*(?P<title>[^\n]*?)\s*$")


@dataclass(frozen=True)
class Callout:
    kind: str
    title: str
    custom_title: bool


def parse_marker(first_line: str) -> Optional[Callout]:
    """The callout a blockquote's first line opens, or ``None`` for a plain quote.

    ``first_line`` is the line's text without the ``>`` prefix. An unknown kind
    (``[!DANGER]``) is not a callout; ``docforge validate`` reports it.
    """
    match = MARKER.match(first_line)
    if not match:
        return None
    kind = match.group("kind").lower()
    if kind not in CALLOUT_KINDS:
        return None
    title = match.group("title").strip()
    return Callout(kind, title or TITLES[kind], bool(title))


def unknown_marker(first_line: str) -> Optional[str]:
    """The kind named by a marker that is not a callout kind, for a validation message."""
    match = MARKER.match(first_line)
    if match and match.group("kind").lower() not in CALLOUT_KINDS:
        return match.group("kind")
    return None

