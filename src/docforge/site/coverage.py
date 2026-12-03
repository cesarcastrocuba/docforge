"""``docforge site coverage``: what the example repository shows (platform O D2).

Every document type, diagram type, diagram style and icon pack should have at
least one example. ``coverage.yaml`` at the repository root may list items
that a later batch of cases will cover::

    pending:
      document_types: [tco, bcdr]
      icon_packs: [aws]

A missing item fails the check unless it is pending; a pending item that is
already covered fails too, so the list never goes stale.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Set

import yaml

from docforge.site.build import TYPE_ORDER, front_matter, discover

STYLES = ("classic", "outline", "cloud")
GROUPS = ("document_types", "diagram_types", "styles", "icon_packs")
_FENCE = re.compile(r"^```diagram[^\n]*\n(.*?)^```", re.MULTILINE | re.DOTALL)
_ICON = re.compile(r"\bicon:\s*['\"]?([a-z0-9]+)/")


def _diagram_types() -> List[str]:
    from docforge.diagrams.extended5 import EXTENDED_TYPES
    from docforge.diagrams.model import DIAGRAM_TYPES

    return [*DIAGRAM_TYPES, *sorted(EXTENDED_TYPES), "infra-model"]


def _icon_packs() -> List[str]:
    from docforge.diagrams.icons.catalog import available_packs

    return [pack for pack in available_packs() if pack != "generic"]


def expected() -> Dict[str, List[str]]:
    return {
        "document_types": list(TYPE_ORDER),
        "diagram_types": _diagram_types(),
        "styles": list(STYLES),
        "icon_packs": _icon_packs(),
    }


@dataclass
class Coverage:
    found: Dict[str, Dict[str, Set[str]]] = field(default_factory=dict)  # group -> item -> where
    missing: Dict[str, List[str]] = field(default_factory=dict)
    pending: Dict[str, List[str]] = field(default_factory=dict)
    stale: Dict[str, List[str]] = field(default_factory=dict)  # pending but covered

    @property
    def ok(self) -> bool:
        return not any(self.missing.values()) and not any(self.stale.values())


def _note(found, group: str, item: str, where: str) -> None:
    found.setdefault(group, {}).setdefault(item, set()).add(where)


def _models(folder: Path, source: str) -> List[str]:
    """Bodies of the model files a view names (`model: file.yaml`)."""
    bodies = []
    for name in re.findall(r"^model:\s*['\"]?([^'\"#\s]+\.ya?ml)", source, re.MULTILINE):
        path = (folder / name).resolve()
        if path.is_file():
            bodies.append(path.read_text(encoding="utf-8"))
    return bodies


def scan(repo: Path) -> Dict[str, Dict[str, Set[str]]]:
    found: Dict[str, Dict[str, Set[str]]] = {}
    for case in discover(repo):
        for document in case.documents:
            draft = document.folder / "draft.md"
            where = f"{case.slug}/{document.slug}"
            meta, body = front_matter(draft.read_text(encoding="utf-8"))
            _note(found, "document_types", document.doc_type, where)
            default_style = meta.get("diagram_style") or "classic"
            for match in _FENCE.finditer(body):
                source = match.group(1)
                try:
                    data = yaml.safe_load(source) or {}
                except yaml.YAMLError:
                    continue
                if not isinstance(data, dict):
                    continue
                kind = data.get("type")
                if kind:
                    _note(found, "diagram_types", str(kind), where)
                if data.get("model"):
                    _note(found, "diagram_types", "infra-model", where)
                if kind != "infra-model":
                    _note(found, "styles", str(data.get("style") or default_style), where)
                for text in [source, *_models(document.folder, source)]:
                    for pack in _ICON.findall(text):
                        _note(found, "icon_packs", pack, where)
    return found


def coverage(repo: Path) -> Coverage:
    repo = Path(repo)
    result = Coverage(found=scan(repo))
    declared = {}
    config = repo / "coverage.yaml"
    if config.is_file():
        declared = (yaml.safe_load(config.read_text(encoding="utf-8")) or {}).get("pending") or {}
    for group, items in expected().items():
        have = result.found.get(group, {})
        pending = [str(item) for item in declared.get(group) or []]
        result.pending[group] = [item for item in pending if item not in have]
        result.stale[group] = [item for item in pending if item in have]
        result.missing[group] = [item for item in items if item not in have and item not in pending]
    return result


def report(result: Coverage) -> str:
    lines = []
    for group, items in expected().items():
        have = result.found.get(group, {})
        lines.append(f"{group.replace('_', ' ').capitalize()}: {sum(1 for i in items if i in have)} of {len(items)}")
        for item in items:
            if item in have:
                lines.append(f"  ✓ {item}: {', '.join(sorted(have[item]))}")
            elif item in result.pending.get(group, []):
                lines.append(f"  … {item}: pending")
            else:
                lines.append(f"  ✗ {item}: no example")
        for item in result.stale.get(group, []):
            lines.append(f"  ! {item}: listed as pending in coverage.yaml but already covered")
    return "\n".join(lines)
