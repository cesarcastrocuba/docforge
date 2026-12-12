"""The ``.initiative-state.json`` record of draft hashes and assumption statuses."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from docforge.ingest.extractors import compute_file_sha256


def load_state(path: Path) -> dict[str, Any]:
    """Read the state file, treating a missing or corrupt one as empty."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def write_state(path: Path, data: dict[str, Any]) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return path


def member_hashes(
    members: list[Any], previous: dict[str, Any]
) -> tuple[dict[str, dict[str, str]], list[str]]:
    """Hashes for every member now, plus the paths whose draft changed.

    ``changed_on`` is kept from the previous record unless the hash changed, so a
    later ``bump`` can tell when a member draft last moved.
    """
    previous_members: Any = previous.get("members") if isinstance(previous.get("members"), dict) else {}
    record: dict[str, dict[str, str]] = {}
    changed: list[str] = []
    for member in members:
        if member.draft is None or not member.draft.is_file():
            continue
        digest = compute_file_sha256(member.draft)
        old = previous_members.get(member.path)
        old_digest = old.get("sha256") if isinstance(old, dict) else None
        if old_digest != digest:
            changed.append(member.path)
            record[member.path] = {
                "sha256": digest,
                "changed_on": "",
            }
        else:
            record[member.path] = {
                "sha256": digest,
                "changed_on": str(old.get("changed_on", "")),
            }
    return record, changed


def assumption_statuses(assumptions: list[Any]) -> dict[str, str]:
    return {item.id: item.status for item in assumptions}
