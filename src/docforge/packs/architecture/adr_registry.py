"""Where the architecture pack finds ADRs, shared by the checks of every doc type."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional, Set

import yaml


def get_known_adr_ids(root: Optional[Path], draft_dir: Optional[Path] = None) -> Set[int]:
    """Collect all defined ADR IDs from workspace/adr/, draft_dir/adr/, and examples/architecture/adr/."""
    candidates = []
    if root is not None:
        candidates.append(root / "workspace" / "adr")
        candidates.append(root / "examples" / "architecture" / "adr")
    if draft_dir is not None:
        candidates.append(draft_dir / "adr")
        candidates.append(draft_dir.parent / "adr")

    known: Set[int] = set()
    for base in candidates:
        if base.is_dir():
            for item in base.iterdir():
                if item.is_dir():
                    m = re.match(r"^(\d+)", item.name)
                    if m:
                        known.add(int(m.group(1)))
                    draft = item / "draft.md"
                    if draft.is_file():
                        try:
                            match = re.match(r"^---\s*\n(.*?)\n---\s*\n", draft.read_text(encoding="utf-8"), re.DOTALL)
                            if match:
                                data = yaml.safe_load(match.group(1)) or {}
                                if isinstance(data, dict) and "adr_id" in data:
                                    known.add(int(data["adr_id"]))
                        except Exception:
                            pass
    return known


def next_adr_id(root: Path) -> int:
    """Find the next available ADR integer ID by inspecting workspace/adr/."""
    from docforge.scaffold import next_document_number

    return next_document_number(root, "adr", "adr_id")
