"""Icon themes and icon URLs: pick the icon an element should draw.

Phase 10d draws icons; this module is the part that decides *which* icon an
element, boundary or deployment node uses:

* an explicit ``icon:`` always wins, and ``icon: none`` opts one element out;
* otherwise an ``icon_theme`` (one pack, or a list in priority order) maps a
  ``technology:`` string through the pack index's ``technologies`` and
  ``aliases``;
* a D2 ``icon:`` URL is matched by its file name against the same indexes.

Nothing here reads a vendor archive or touches the network: ``resolve_icon``
answers with the bytes already in the user's cache, and returns ``None`` when a
pack is not synced.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple
from urllib.parse import unquote, urlparse

from docforge.diagrams.icons.catalog import (
    IndexEntry,
    ResolvedIcon,
    available_packs,
    icon_file_stem,
    load_index,
    resolve_icon,
)

# ``icon: none`` is the documented opt-out; every other value is a pack id.
ICON_OPT_OUT = "none"

# The order packs are searched when a theme is a single string.
DEFAULT_THEME_ORDER: Tuple[str, ...] = ("azure", "aws", "gcp", "k8s", "generic")


@dataclass(frozen=True)
class DiagramIcons:
    """The resolved icons of one diagram, by owner id and in first-use order."""

    elements: Dict[str, ResolvedIcon] = field(default_factory=dict)
    frames: Dict[str, ResolvedIcon] = field(default_factory=dict)
    order: Tuple[ResolvedIcon, ...] = ()
    warnings: Tuple[str, ...] = ()


def icon_theme_list(value) -> List[str]:
    """Normalise ``icon_theme`` to a priority list of pack names."""
    if value is None:
        return []
    if isinstance(value, str):
        return [value] if value.strip() else []
    if isinstance(value, (list, tuple)):
        return [str(item) for item in value if str(item).strip()]
    return []


def _normalise(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def _entries(pack: str, packs_dir: Optional[Path]) -> Sequence[IndexEntry]:
    try:
        return load_index(pack, packs_dir)
    except ValueError:
        return ()


def theme_match(
    technology: Optional[str],
    theme: Iterable[str],
    *,
    packs_dir: Optional[Path] = None,
) -> Optional[str]:
    """The icon id a ``technology:`` string maps to, or None.

    The whole string is matched against every entry's ``technologies`` and
    ``aliases`` first. Failing that, the longest alias contained in the string
    wins, so ``Azure Kubernetes Service`` maps to the ``aks`` entry while a
    generic ``Kubernetes`` technology keeps its own icon.
    """
    wanted = _normalise(technology or "").strip()
    if not wanted:
        return None
    for pack in theme:
        entries = _entries(pack, packs_dir)
        if not entries:
            continue
        for entry in entries:
            names = list(entry.technologies) + list(entry.aliases)
            if any(_normalise(name).strip() == wanted for name in names):
                return entry.id
        best: Optional[Tuple[int, int, str]] = None
        for position, entry in enumerate(entries):
            for alias in entry.aliases:
                needle = _normalise(alias).strip()
                if len(needle) < 2 or needle not in wanted:
                    continue
                candidate = (len(needle), -position, entry.id)
                if best is None or candidate > best:
                    best = candidate
        if best is not None:
            return best[2]
    return None


def _resolve(icon_id: str, pins: Dict[str, str], root, packs_dir) -> Optional[ResolvedIcon]:
    try:
        return resolve_icon(icon_id, pins, root=root, packs_dir=packs_dir)
    except ValueError:
        # A malformed committed pack is reported by validation, not by drawing.
        return None


def resolve_diagram_icons(
    diagram,
    *,
    root: Optional[Path] = None,
    packs_dir: Optional[Path] = None,
) -> DiagramIcons:
    """Every icon the diagram resolves, in the order it first uses them."""
    pins = dict(getattr(diagram, "icons", None) or {})
    theme = icon_theme_list(getattr(diagram, "icon_theme", None))

    elements: Dict[str, ResolvedIcon] = {}
    frames: Dict[str, ResolvedIcon] = {}
    order: List[ResolvedIcon] = []
    seen: Dict[str, int] = {}

    def remember(icon: ResolvedIcon) -> None:
        if icon.id not in seen:
            seen[icon.id] = len(order)
            order.append(icon)

    for element in getattr(diagram, "elements", ()):
        icon_id = getattr(element, "icon", None)
        if icon_id == ICON_OPT_OUT:
            continue
        if not icon_id and theme and getattr(element, "technology", None):
            icon_id = theme_match(element.technology, theme, packs_dir=packs_dir)
        if not icon_id:
            continue
        icon = _resolve(icon_id, pins, root, packs_dir)
        if icon is not None:
            elements[element.id] = icon
            remember(icon)

    owners: List[object] = list(getattr(diagram, "boundaries", ())) + list(
        getattr(diagram, "nodes", ())
    )
    for owner in owners:
        icon_id = getattr(owner, "icon", None)
        if not icon_id or icon_id == ICON_OPT_OUT:
            continue
        icon = _resolve(icon_id, pins, root, packs_dir)
        if icon is not None:
            frames[owner.id] = icon
            remember(icon)

    warnings: List[str] = []
    for icon in order:
        if icon.png is None:
            warnings.append(
                f"icon '{icon.id}' has no PNG fallback; Word and PowerPoint "
                "will not draw it"
            )
    return DiagramIcons(
        elements=elements,
        frames=frames,
        order=tuple(order),
        warnings=tuple(warnings),
    )


def _index_stem(entry: IndexEntry) -> str:
    return _normalise(entry.stem)


def icon_url_id(url: str, *, packs_dir: Optional[Path] = None) -> Optional[str]:
    """Map a D2 ``icon:`` URL to a pack id by its file name, or None.

    Common icon CDNs are recognised by shape, not by host: the last path
    segment is stripped of its extension and vendor prefixes and compared with
    each index's canonical name, aliases and vendor file stem. Nothing is
    downloaded.
    """
    if not isinstance(url, str) or not url.strip():
        return None
    parsed = urlparse(url.strip())
    path = unquote(parsed.path if parsed.scheme or parsed.netloc else url.strip())
    name = path.rstrip("/").rsplit("/", 1)[-1]
    if not name:
        return None
    stem = _normalise(icon_file_stem(name))
    if not stem:
        return None
    for pack in available_packs(packs_dir):
        entries = _entries(pack, packs_dir)
        for entry in entries:
            candidates = {
                _normalise(entry.name),
                _index_stem(entry),
                *(_normalise(alias) for alias in entry.aliases),
            }
            if stem in candidates:
                return entry.id
    return None


def freeze_diagram_icons(diagram, icon_theme=None):
    """Return a copy whose elements carry the icon each one resolved to.

    Used by ``docforge diagram --print-layout`` so an author can paste the
    canonical ids into the YAML and stop depending on the theme.
    """
    if icon_theme and not getattr(diagram, "icon_theme", None):
        diagram = diagram.model_copy(update={"icon_theme": icon_theme})
    resolution = resolve_diagram_icons(diagram)
    if not resolution.elements and not resolution.frames:
        return diagram
    elements = [
        element.model_copy(update={"icon": resolution.elements[element.id].id})
        if element.id in resolution.elements
        else element
        for element in diagram.elements
    ]
    updates = {"elements": elements}
    if hasattr(diagram, "boundaries"):
        updates["boundaries"] = [
            boundary.model_copy(update={"icon": resolution.frames[boundary.id].id})
            if boundary.id in resolution.frames
            else boundary
            for boundary in diagram.boundaries
        ]
    if hasattr(diagram, "nodes"):
        updates["nodes"] = [
            node.model_copy(update={"icon": resolution.frames[node.id].id})
            if node.id in resolution.frames
            else node
            for node in diagram.nodes
        ]
    return diagram.model_copy(update=updates)
