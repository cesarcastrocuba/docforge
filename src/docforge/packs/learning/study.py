"""The study data a learning document is made from (HandbookForge ``handbookforge.study/1``).

A book's edition is read once by ``handbookforge study`` into ``study.json``: each chapter's
numbered sections and its standard callouts (When to Use This Chapter, Key Takeaway, Common
Pitfall, Decision & Trade-off, Review Checklist), word for word, and the glossary with each term
assigned to its chapters. The learning pack's types read that file through the frontmatter field
``study`` and quote it; they never write new content, so the same edition always gives the same
cards, questions and reports, with no AI.
"""

from __future__ import annotations

import hashlib
import json
import random
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

SCHEMA = "handbookforge.study/1"


class StudyError(ValueError):
    """The study file is missing, unreadable or not ``handbookforge.study/1``."""


def study_path(frontmatter: Any, draft_path: Optional[Path], root: Optional[Path]) -> Optional[Path]:
    """Where ``study`` points: beside the draft first, then from the project root."""
    value = getattr(frontmatter, "study", None)
    if not value:
        return None
    candidates = []
    if draft_path is not None:
        candidates.append(Path(draft_path).parent / str(value))
    if root is not None:
        candidates.append(Path(root) / str(value))
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return candidates[0] if candidates else Path(str(value))


def load_study(frontmatter: Any, draft_path: Optional[Path], root: Optional[Path]) -> Dict[str, Any]:
    path = study_path(frontmatter, draft_path, root)
    if path is None:
        raise StudyError("No study: name the book's study.json (written by `handbookforge study`) in the frontmatter")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise StudyError(f"study file {path} does not exist; run `handbookforge study` in the book") from error
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise StudyError(f"study file {path} cannot be read: {error}") from error
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise StudyError(f"study file {path} is not {SCHEMA}")
    if not isinstance(data.get("chapters"), list):
        raise StudyError(f"study file {path} has no chapters")
    return data


def chapters(data: Dict[str, Any], wanted: Optional[Sequence[int]]) -> List[Dict[str, Any]]:
    """The chapters the document covers: those named in ``chapters``, else all, in book order."""
    found = [c for c in data.get("chapters", []) if isinstance(c, dict)]
    if not wanted:
        return found
    numbers = set(int(n) for n in wanted)
    return [c for c in found if c.get("number") in numbers]


def missing_chapters(data: Dict[str, Any], wanted: Optional[Sequence[int]]) -> List[int]:
    present = {c.get("number") for c in data.get("chapters", []) if isinstance(c, dict)}
    return [int(n) for n in (wanted or []) if int(n) not in present]


def section_link(chapter: Dict[str, Any], where: Optional[Dict[str, Any]], book_url: Optional[str]) -> Optional[str]:
    """The web address of a section in the book's site, when the book's address is known.

    A Quarto book publishes ``manuscript/chapters/ch06-x.qmd`` as ``chapters/ch06-x.html``.
    """
    if not book_url:
        return None
    page = str(chapter.get("file", ""))
    if page.startswith("manuscript/"):
        page = page[len("manuscript/"):]
    if page.endswith(".qmd"):
        page = page[:-4] + ".html"
    anchor = (where or {}).get("id") or chapter.get("id")
    base = book_url.rstrip("/") + "/" + page
    return f"{base}#{anchor}" if anchor else base


def cite(chapter: Dict[str, Any], where: Optional[Dict[str, Any]], book_url: Optional[str]) -> str:
    """``6.2.2`` as a Markdown link to the book when its address is known, else plain text."""
    number = str((where or {}).get("section") or chapter.get("number", ""))
    link = section_link(chapter, where, book_url)
    return f"[{number}]({link})" if link else number


def term_where(chapter: Dict[str, Any], term: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The chapter section a glossary term points to, as a ``where`` with the section's anchor."""
    prefix = f"{chapter.get('number')}."
    wanted = [s for s in term.get("sections", []) if str(s).startswith(prefix)]
    if not wanted:
        return None
    anchors = [s for s in chapter.get("sections", []) if isinstance(s, dict)]
    found = None
    for section in anchors:
        if section.get("id"):
            found = section.get("id")
        if section.get("section") == wanted[0]:
            break
    out: Dict[str, Any] = {"section": wanted[0]}
    if found:
        out["id"] = found
    return out


def last_sentence(text: str) -> str:
    """The last sentence of a paragraph: in a pitfall callout, the remedy."""
    import re

    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+(?=[A-Z\"“(])", text.strip()) if p.strip()]
    return parts[-1] if parts else text.strip()


def rng(seed: int, *parts: Any) -> random.Random:
    """A random generator fixed by the seed and the item, so a build is repeatable."""
    digest = hashlib.sha256(":".join([str(seed), *map(str, parts)]).encode("utf-8")).hexdigest()
    return random.Random(int(digest[:16], 16))
