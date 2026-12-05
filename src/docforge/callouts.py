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



_FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
_QUOTE = re.compile(r"^\s{0,3}>\s?(?P<rest>.*)$")


def _rewrite(markdown_text: str, render) -> str:
    """Replace every marked blockquote outside code fences with ``render(callout, body_lines)``."""
    lines = markdown_text.split("\n")
    out: list[str] = []
    fence: Optional[str] = None
    index = 0
    while index < len(lines):
        line = lines[index]
        fenced = _FENCE.match(line)
        if fence is not None:
            if fenced and fenced.group(1)[0] == fence[0] and len(fenced.group(1)) >= len(fence):
                fence = None
            out.append(line)
            index += 1
            continue
        if fenced:
            fence = fenced.group(1)
            out.append(line)
            index += 1
            continue
        quote = _QUOTE.match(line)
        starts_block = index == 0 or not _QUOTE.match(lines[index - 1])
        callout = parse_marker(quote.group("rest")) if quote and starts_block else None
        if callout is None:
            out.append(line)
            index += 1
            continue
        body: list[str] = []
        index += 1
        while index < len(lines):
            inner = _QUOTE.match(lines[index])
            if not inner:
                break
            body.append(inner.group("rest"))
            index += 1
        out.extend(render(callout, body))
    return "\n".join(out)


def expand_callouts(markdown_text: str) -> str:
    """Turn each marked blockquote into a ``blockquote.callout`` the Markdown parser keeps.

    Python-Markdown merges a blockquote into the one before it when only a blank
    line separates them, so a callout is rewritten before parsing, as an HTML
    blockquote with ``markdown="1"`` (the ``extra`` extension parses its body).
    A plain quote, a quote with an unknown marker and anything inside a code
    fence are left alone. Each callout opens with ``<p class="callout-title">``.
    """
    from html import escape

    def render(callout: Callout, body: list[str]) -> list[str]:
        return [
            "",
            f'<blockquote class="callout callout-{callout.kind}" markdown="1">',
            f'<p class="callout-title">{escape(callout.title)}</p>',
            "",
            *body,
            "",
            "</blockquote>",
            # Without a node in between, Python-Markdown would pull a quote that
            # follows into this blockquote.
            "<!-- /callout -->",
            "",
        ]

    return _rewrite(markdown_text, render)


def to_quarto(markdown_text: str) -> str:
    """Write each callout as a Quarto callout block; review takes the Handbook's class."""

    def render(callout: Callout, body: list[str]) -> list[str]:
        classes = ".callout-note .review" if callout.kind == "review" else f".callout-{callout.kind}"
        title = callout.title.replace('"', "'")
        return ["", f'::: {{{classes} title="{title}"}}', *body, ":::", ""]

    return _rewrite(markdown_text, render)
