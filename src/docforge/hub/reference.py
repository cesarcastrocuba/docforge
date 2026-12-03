"""What the hub's type pages say: purpose, sections, standards and checks (R8).

The text comes from DocForge's own documentation and profiles. ``docforge hub
reference --write`` extracts it into ``reference.json``, which ships with the
package; a test fails when the documentation changes and the file was not
regenerated, so the portal never drifts from the docs.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from docforge.profiles import load_profiles

REFERENCE_FILE = Path(__file__).with_name("reference.json")

FAMILIES = {
    "architecture": "Architecture",
    "career": "Career",
    "decks": "Presentations",
    "business": "Business",
}

# The types that have no page under docs/packs/ say what they are here.
PURPOSES = {
    "curriculum": "A CV tailored to one job offer, built from the ingested career record and checked for ATS parsing.",
    "cover_letter": "A cover letter for one offer, written from a real episode and the reason for that company.",
    "presentation": "A slide deck with one idea per slide, built to PPTX and PDF, with a condensed one-sheet variant.",
    "proposal": "A technical and commercial proposal for a client.",
}

_FAMILY_OF = {"curriculum": "career", "cover_letter": "career", "presentation": "decks", "proposal": "business"}
_SKIP = {"generic"}
_CODE = r"`([a-z][a-z0-9_]*)`"
_LEVEL = r"(error|warning|info)"
_TABLE_ROW = re.compile(r"^\|\s*" + _CODE + r"\s*\|\s*\**" + _LEVEL + r"\**\s*\|\s*(.+?)\s*\|\s*$", re.I)
_BULLET = re.compile(r"^[-*]\s+" + _CODE + r"\s*\(\**" + _LEVEL + r"\**\)\s*:?\s*(.+)$", re.I)


def _plain(text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    return re.sub(r"\s+", " ", text.replace("**", "")).strip()


def _first_paragraph(lines: List[str]) -> str:
    paragraph: List[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("#"):
            if paragraph:
                break
            continue
        if not stripped:
            if paragraph:
                break
            continue
        if stripped.startswith(("|", "```", "-", "*", "<")) and not paragraph:
            continue
        paragraph.append(stripped)
    return _plain(" ".join(paragraph))


def _checks(lines: List[str]) -> List[Dict[str, str]]:
    found: List[Dict[str, str]] = []
    seen = set()
    for line in lines:
        match = _TABLE_ROW.match(line.strip()) or _BULLET.match(line.strip())
        if match and match.group(1) not in seen:
            seen.add(match.group(1))
            found.append(
                {"code": match.group(1), "level": match.group(2).lower(), "when": _plain(match.group(3))}
            )
    return found


def _doc_lines(docs: Path, doc_type: str) -> Optional[List[str]]:
    page = docs / "packs" / f"architecture-{doc_type}.md"
    if page.is_file():
        return page.read_text(encoding="utf-8").splitlines()
    overview = docs / "packs" / "architecture.md"
    if not overview.is_file():
        return None
    lines = overview.read_text(encoding="utf-8").splitlines()
    start = next((i for i, line in enumerate(lines) if re.match(rf"^###\s.*\(`{re.escape(doc_type)}`\)", line)), None)
    if start is None:
        return None
    end = next((i for i in range(start + 1, len(lines)) if re.match(r"^#{2,3}\s", lines[i])), len(lines))
    return lines[start:end]


def build_reference(docs: Path) -> Dict[str, Any]:
    """Every documented type, read from ``docs/`` and the installed profiles."""
    profiles = load_profiles()
    types: Dict[str, Any] = {}
    for name in sorted(profiles):
        if name in _SKIP:
            continue
        profile = profiles[name]
        lines = _doc_lines(Path(docs), name)
        family = _FAMILY_OF.get(name, "architecture")
        purpose = PURPOSES.get(name) or (_first_paragraph(lines[1:]) if lines else "")
        types[name] = {
            "family": family,
            "title": (profile.display_title or {}).get("en") or name,
            "purpose": purpose,
            "sections": [
                {"title": section.title.get("en") or section.id, "required": section.required}
                for section in profile.sections
            ],
            "standards": [{"name": item.name, "url": item.url} for item in profile.standards],
            "checks": _checks(lines) if lines else [],
        }
    return {"families": FAMILIES, "types": types, "guidance": _guidance(Path(docs))}


def _section(text: str, heading: str) -> str:
    """One Markdown section, without its heading, up to the next heading of its level."""
    lines = text.splitlines()
    level = len(heading) - len(heading.lstrip("#"))
    start = next((i for i, line in enumerate(lines) if line.strip() == heading), None)
    if start is None:
        return ""
    body: List[str] = []
    fenced = False
    for line in lines[start + 1 :]:
        if line.startswith("```"):
            fenced = not fenced
        if not fenced and re.match(r"^#{1,%d}\s" % level, line):
            break
        body.append(line)
    return _local_links("\n".join(body).strip())


def _local_links(text: str) -> str:
    """Keep web links; a link into the DocForge repository becomes its text.

    The repository is private, so the public portal must not link into it.
    """
    return re.sub(r"\[([^\]]+)\]\((?!https?://)[^)]+\)", r"\1", text)


def _guidance(docs: Path) -> Dict[str, Any]:
    """The vendor diagram advice and, per icon pack, the terms DocForge quotes."""
    readme = docs.parent / "README.md"
    packs = Path(__file__).resolve().parents[1] / "diagrams" / "icons" / "packs"
    terms = []
    for source in sorted(packs.glob("*/SOURCE.md")):
        text = source.read_text(encoding="utf-8")
        quoted = _section(text, "## Terms quoted")
        if not quoted:
            continue
        title = next((line[2:].strip() for line in text.splitlines() if line.startswith("# ")), source.parent.name)
        link = re.search(r"\*\*Source\*\*:\s*<(https?://[^>]+)>", text)
        terms.append({"pack": source.parent.name, "title": title, "source": link.group(1) if link else None, "terms": quoted})
    return {
        "vendor": _section(readme.read_text(encoding="utf-8"), "### Vendor diagram guidance")
        if readme.is_file()
        else "",
        "icon_terms": terms,
    }


def load_reference() -> Dict[str, Any]:
    return json.loads(REFERENCE_FILE.read_text(encoding="utf-8"))


def write_reference(docs: Path) -> Path:
    REFERENCE_FILE.write_text(
        json.dumps(build_reference(docs), indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return REFERENCE_FILE
