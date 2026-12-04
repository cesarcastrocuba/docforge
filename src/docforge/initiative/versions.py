"""Semantic versions and the frontmatter edit a bump performs."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

from docforge.initiative.models import Initiative, InitiativeError, Member

_VERSION = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
_FRONTMATTER = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)

# How far a member has moved through its own lifecycle. Names differ per type:
# a decision record is proposed or accepted where a design is draft or approved.
_STATUS_RANK = {
    "draft": 0,
    "proposed": 0,
    "review": 1,
    "agreed": 1,
    "approved": 2,
    "accepted": 2,
    "signed": 3,
    "closed": 3,
}


def parse_version(value: str) -> tuple[int, int, int]:
    match = _VERSION.match(str(value).strip())
    if match is None:
        raise InitiativeError(
            "initiative_version_invalid",
            f"'{value}' is not a version of the form MAJOR.MINOR.PATCH",
        )
    return tuple(int(part) for part in match.groups())  # type: ignore[return-value]


def bump_version(current: str, part: str) -> str:
    major, minor, patch = parse_version(current)
    if part == "major":
        return f"{major + 1}.0.0"
    if part == "minor":
        return f"{major}.{minor + 1}.0"
    if part == "patch":
        return f"{major}.{minor}.{patch + 1}"
    raise InitiativeError(
        "initiative_bump_option", "Choose exactly one of --major, --minor or --patch."
    )


def status_rank(value: Optional[str]) -> Optional[int]:
    if value is None:
        return None
    return _STATUS_RANK.get(str(value).strip().lower())


def member_accepts_version(member: Member, root: Path) -> bool:
    """Whether the member's doc type declares a frontmatter ``version`` field."""
    if member.doc_type is None:
        return False
    from docforge.packs import frontmatter_field_names

    try:
        return "version" in frontmatter_field_names(member.doc_type, root)
    except Exception:  # A project profile without a pack still may accept it.
        raw = member.ir.raw_frontmatter if member.ir is not None else {}
        return isinstance(raw, dict) and "version" in raw


def set_frontmatter_version(text: str, version: str) -> str:
    """Set the top-level ``version`` key, preserving the rest of the frontmatter."""
    match = _FRONTMATTER.match(text)
    if match is None:
        return text
    block = match.group(1)
    lines = block.split("\n")
    for index, line in enumerate(lines):
        key = re.match(r"^(version\s*:\s*)(.*)$", line)
        if key is None:
            continue
        current = key.group(2).strip()
        quote = '"' if current.startswith('"') else "'" if current.startswith("'") else ""
        lines[index] = f"{key.group(1)}{quote}{version}{quote}"
        new_block = "\n".join(lines)
        return text[: match.start(1)] + new_block + text[match.end(1) :]
    insert_at = len(lines)
    for index, line in enumerate(lines):
        if re.match(r"^doc_type\s*:", line):
            insert_at = index + 1
            break
    lines.insert(insert_at, f'version: "{version}"')
    new_block = "\n".join(lines)
    return text[: match.start(1)] + new_block + text[match.end(1) :]


def apply_version(initiative: Initiative, member: Member, version: str) -> bool:
    """Write the package version into a member that has the field. Returns True if edited."""
    if member.draft is None or not member_accepts_version(member, initiative.root):
        return False
    original = member.draft.read_text(encoding="utf-8")
    updated = set_frontmatter_version(original, version)
    if updated == original:
        return False
    member.draft.write_text(updated, encoding="utf-8")
    return True
