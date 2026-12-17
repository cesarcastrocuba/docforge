"""The study data a learning document is made from (HandbookForge ``handbookforge.study/1``).

A book's edition is read once by ``handbookforge study`` into ``study.json``: each chapter's
numbered sections and its standard callouts (When to Use This Chapter, Key Takeaway, Common
Pitfall, Decision & Trade-off, Review Checklist), word for word, and the glossary with each term
assigned to its chapters, plus each chapter's ready-made ``cards`` and ``questions``
(``handbookforge.practice``). The learning pack's types read that file through the frontmatter field
``study`` and quote it; they never write new content, so the same edition always gives the same
cards, questions and reports, with no AI.
"""

from __future__ import annotations

import json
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
