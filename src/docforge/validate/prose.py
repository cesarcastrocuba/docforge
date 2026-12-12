"""Read a Markdown draft as lines, sentences and words for the writing checks."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, List, Optional

from diagramforge.model import (
    diagram_visible_text,
    find_diagram_blocks,
    strip_diagram_blocks,
)

_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_URL = re.compile(r"(?:https?://|www\.)\S+|\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b|\blinkedin\.com/\S+", re.IGNORECASE)
_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_BULLET = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+(.*)$")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_CLAUSE_LABEL = re.compile(r":\s+")
_WORD_SPLIT = re.compile(r"[\s,;:()|\"\[\]{}/·•“”]+")
_COMPOUND_SPLIT = re.compile(r"[-‐‑–—]")
_POSSESSIVE = re.compile(r"['’]s$", re.IGNORECASE)



@dataclass(frozen=True)
class Line:
    """One logical block of the draft: a heading, a bullet, or a whole paragraph."""

    kind: str  # "h1", "h2", "h3" (also for deeper levels), "bullet", "text" or "tagline"
    text: str
    section: str  # the "## " heading this block sits under

    @property
    def is_entry(self) -> bool:
        """A job or education header, where every capitalized word is a proper name."""
        return self.kind == "h3" or (self.kind != "tagline" and " | " in self.text)


def clean_inline(text: str) -> str:
    """Remove links, addresses and emphasis markers, keeping the visible words."""
    text = _LINK.sub(r"\1", text)
    text = _URL.sub(" ", text)
    text = text.replace("*", "").replace("`", "")
    return re.sub(r"(?<!\w)_+|_+(?!\w)", "", text).strip()


def _expand_diagrams(markdown: str) -> str:
    """Replace diagram blocks with the text their readers see."""
    blocks = find_diagram_blocks(markdown)
    if not blocks:
        return markdown
    parts: List[str] = []
    cursor = 0
    for block in blocks:
        parts.append(markdown[cursor : block.start])
        texts = diagram_visible_text(block.source)
        parts.append("\n\n" + "\n\n".join(texts) + "\n\n")
        cursor = block.end
    parts.append(markdown[cursor:])
    return "".join(parts)


def iter_lines(markdown: str, include_diagram_text: bool = False) -> Iterator[Line]:
    """Yield the draft's blocks, joining hard-wrapped paragraph lines.

    Diagram YAML is not prose, so it is stripped before the writing checks run.
    The evidence check asks for ``include_diagram_text`` so a technology or
    description shown only in a diagram is still checked against the profile.
    """
    section = ""
    paragraph: List[str] = []
    markdown = _expand_diagrams(markdown) if include_diagram_text else strip_diagram_blocks(markdown)

    def flush() -> Iterator[Line]:
        if paragraph:
            yield Line("text", clean_inline(" ".join(paragraph)), section)
            paragraph.clear()

    for raw in _COMMENT.sub("", markdown).splitlines():
        heading = _HEADING.match(raw)
        bullet = _BULLET.match(raw)
        if not raw.strip():
            yield from flush()
        elif heading:
            yield from flush()
            level = len(heading.group(1))
            text = clean_inline(heading.group(2))
            if level == 2:
                section = text
            yield Line(f"h{min(level, 3)}", text, section)
        elif bullet:
            yield from flush()
            yield Line("bullet", clean_inline(bullet.group(1)), section)
        else:
            paragraph.append(raw.strip())
    yield from flush()


def sentences(text: str) -> List[str]:
    """Split a block into sentences."""
    return [part.strip() for part in _SENTENCE_END.split(text) if part.strip()]


def clauses(text: str) -> List[str]:
    """Split a block into sentences, also treating "Label: text" as a new start."""
    return [
        clause.strip()
        for sentence in sentences(text)
        for clause in _CLAUSE_LABEL.split(sentence)
        if clause.strip()
    ]


def words(text: str) -> List[str]:
    """Split into words, keeping names such as .NET, C#, CI, C4 and PayPal whole."""
    found: List[str] = []
    for chunk in _WORD_SPLIT.split(text):
        chunk = _POSSESSIVE.sub("", chunk.strip("!?'’.…"))
        for part in _COMPOUND_SPLIT.split(chunk):
            part = part.rstrip(".'’")
            if any(char.isalpha() for char in part):
                found.append(part)
    return found


def find_offer(draft_path: Path) -> Optional[Path]:
    """Locate the offer for a draft, next to it or in the application's other domain."""
    from docforge.packs import application_doc_types
    from docforge.project import find_project_root

    directory = draft_path.resolve().parent
    candidates = [directory / "offer.md"]
    domains = application_doc_types(find_project_root(directory))
    candidates += [
        directory.parent.parent / domain / directory.name / "offer.md"
        for domain in domains
    ]
    return next((path for path in candidates if path.is_file()), None)
