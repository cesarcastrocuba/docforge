"""``docforge site coverage``: what the example repository shows (platform O D2).

Every document type, diagram type, diagram style and icon pack should have at
least one example. ``coverage.yaml`` at the repository root may list items
that a later batch of cases will cover::

    pending:
      document_types: [tco, bcdr]
      icon_packs: [aws]

A missing item fails the check unless it is pending; a pending item that is
already covered fails too, so the list never goes stale.

A repository whose ``catalog-entry.json`` names a family is held to that family
only: the document types of its packs, the generic diagram types and those of
DiagramForge's pack of the same name (``PLAT-DEC-009``). Cloud styles and icon
packs draw deployment diagrams, so they are expected only where those are.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import yaml

from docforge.site.build import discover, front_matter, type_order

STYLES = ("classic", "outline", "cloud")
GROUPS = ("document_types", "diagram_types", "styles", "icon_packs")
_FENCE = re.compile(r"^```diagram[^\n]*\n(.*?)^```", re.MULTILINE | re.DOTALL)
_ICON = re.compile(r"\bicon:\s*['\"]?([a-z0-9]+)/")


def diagram_packs_of(family: str) -> Tuple[str, ...]:
    """The DiagramForge packs a document family draws: ``generic``, then those its pack declares.

    A pack's ``family.diagram_packs`` names them; without it, the diagram pack named like the
    family (``PLAT-DEC-009``, ``PLAT-DEC-014``).
    """
    from docforge.packs import load_packs

    for pack in load_packs():
        spec = pack.family
        if spec is not None and family in (spec.id, pack.name) and spec.diagram_packs:
            return ("generic", *spec.diagram_packs)
    return ("generic", family)


def _diagram_types(family: Optional[str] = None) -> List[str]:
    from diagramforge.extended5 import EXTENDED_TYPES
    from diagramforge.model import DIAGRAM_TYPES
    from diagramforge.packs import PACKS

    every = [*DIAGRAM_TYPES, *sorted(EXTENDED_TYPES)]
    packs = {pack.name: pack.types for pack in PACKS}
    if family is None or family not in packs:
        return [*every, "infra-model"]
    wanted = {kind for name in diagram_packs_of(family) for kind in packs.get(name, ())}
    kinds = [kind for kind in every if kind in wanted]
    # An infrastructure model is drawn as deployment views.
    return [*kinds, "infra-model"] if "deployment" in kinds else kinds


def _icon_packs() -> List[str]:
    from diagramforge.icons.catalog import available_packs

    return [pack for pack in available_packs() if pack != "generic"]


def family_of_repo(repo: Path) -> Optional[str]:
    """The family the repository's ``catalog-entry.json`` names, or None."""
    entry = Path(repo) / "catalog-entry.json"
    if not entry.is_file():
        return None
    try:
        family = json.loads(entry.read_text(encoding="utf-8")).get("family")
    except (ValueError, AttributeError):
        return None
    return str(family) if family else None


def _document_types(family: Optional[str]) -> List[str]:
    from docforge.packs import load_packs

    if family is None:
        return type_order()
    order: List[str] = []
    for pack in sorted(load_packs(), key=lambda pack: pack.name):
        if pack.family is not None and pack.family.id == family:
            order.extend(item for item in pack.site_order if item not in order)
    return order or type_order()


def expected(family: Optional[str] = None) -> Dict[str, List[str]]:
    """What an example repository should show; ``family`` narrows it to that family."""
    diagrams = _diagram_types(family)
    deployment = family is None or "deployment" in diagrams
    return {
        "document_types": _document_types(family),
        "diagram_types": diagrams,
        "styles": list(STYLES) if deployment else [style for style in STYLES if style != "cloud"],
        "icon_packs": _icon_packs() if deployment else [],
    }


@dataclass
class Coverage:
    found: Dict[str, Dict[str, Set[str]]] = field(default_factory=dict)  # group -> item -> where
    missing: Dict[str, List[str]] = field(default_factory=dict)
    pending: Dict[str, List[str]] = field(default_factory=dict)
    stale: Dict[str, List[str]] = field(default_factory=dict)  # pending but covered
    family: Optional[str] = None  # the catalog-entry family the repository is held to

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
    result = Coverage(found=scan(repo), family=family_of_repo(repo))
    declared: dict = {}
    config = repo / "coverage.yaml"
    if config.is_file():
        declared = (yaml.safe_load(config.read_text(encoding="utf-8")) or {}).get("pending") or {}
    for group, items in expected(result.family).items():
        have = result.found.get(group, {})
        pending = [str(item) for item in declared.get(group) or []]
        result.pending[group] = [item for item in pending if item not in have]
        result.stale[group] = [item for item in pending if item in have]
        result.missing[group] = [item for item in items if item not in have and item not in pending]
    return result


def report(result: Coverage) -> str:
    lines = []
    for group, items in expected(result.family).items():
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
