"""The icon catalogue: packs as data, cache lookup and icon validation.

DocForge ships no vendor icon file. Each pack is an index that names the file a
service lives in inside the vendor's own archive; ``docforge icons sync`` puts
the files the user asked for in their cache, where the renderers read them.
``generic`` is the exception: DocForge's own simple icons are committed under
``packs/generic/svg`` because they were drawn for this project.

Nothing here touches the network or draws anything. Rendering icons is phase
10d; this module answers "which icon is this, and do we have it?".
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple
from xml.etree import ElementTree

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from docforge.diagrams.icon_ids import ICON_ID_PATTERN

PACKS_DIR = Path(__file__).resolve().parent / "packs"
"""Where the committed pack data lives; tests point this at a temporary tree."""

COMMITTED_PACK = "generic"
"""The pack whose icons ship with DocForge and never need a sync."""

_ICON_ID = re.compile(ICON_ID_PATTERN)
_NATURAL = re.compile(r"(\d+)")

DEFAULT_ICON_SIZE = 24.0

# How the error message names a pack when the id belongs to another one.
_PACK_LABELS = {
    "azure": "Azure",
    "aws": "AWS",
    "gcp": "Google Cloud",
    "k8s": "Kubernetes",
    "generic": "DocForge",
}


def icon_file_stem(file: str) -> str:
    """The vendor file name as a lower-case, dashed alternative id.

    ``10023-icon-service-Kubernetes-Services.svg`` becomes
    ``kubernetes-services``, ``Arch_Amazon-Elastic-Kubernetes-Service_64.svg``
    becomes ``amazon-elastic-kubernetes-service`` and ``svg/user.svg`` becomes
    ``user``. Authors may write this instead of the DocForge id.
    """
    stem = Path(file).stem
    stem = re.sub(r"^\d+-icon-service-", "", stem)
    stem = re.sub(r"^Arch_", "", stem)
    stem = re.sub(r"_(16|32|48|64|128)$", "", stem)
    return re.sub(r"[^a-z0-9]+", "-", stem.casefold()).strip("-")


@dataclass(frozen=True)
class IconProblem:
    """One icon problem, in the same shape as the API's ``Problem`` envelope."""

    code: str
    message: str
    severity: str = "error"


class IndexEntry(BaseModel):
    """One icon in a pack's index: id, title and where the file lives."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(..., pattern=ICON_ID_PATTERN)
    file: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    aliases: Tuple[str, ...] = ()
    category: Optional[str] = None
    technologies: Tuple[str, ...] = ()
    drawio: Optional[str] = Field(None, min_length=1)

    @field_validator("aliases", "technologies", mode="before")
    @classmethod
    def _sequence(cls, value):
        return tuple(value or ())

    @property
    def pack(self) -> str:
        return self.id.split("/", 1)[0]

    @property
    def name(self) -> str:
        return self.id.split("/", 1)[1]

    @property
    def stem(self) -> str:
        """The vendor file name as an alternative, dashed id."""
        return icon_file_stem(self.file)


class _IndexFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pack: str = Field(..., min_length=1)
    release: str = Field(..., min_length=1)
    icons: List[IndexEntry] = Field(..., min_length=1)


@dataclass(frozen=True)
class GroupConvention:
    """One vendor group frame: its border colour, dash and the icons it covers.

    The colours come from the vendor's published group-icon documentation and
    are data, never artwork: no vendor icon file is stored here.
    """

    kind: str
    stroke: str
    dash: bool = False
    icons: Tuple[str, ...] = ()


@dataclass(frozen=True)
class PackInfo:
    """What ``pack.yaml`` declares about one pack."""

    name: str
    title: str
    release: str
    source_url: str
    archive: str = "zip"
    archive_layout: str = ""
    terms: str = ""
    committed: bool = False
    groups: Tuple[GroupConvention, ...] = ()


@dataclass(frozen=True)
class ResolvedIcon:
    """An icon whose bytes are available now, ready for a renderer to draw."""

    id: str
    title: str
    pack: str
    release: str
    svg: bytes
    png: Optional[bytes]
    width: float
    height: float
    sha256: str


@dataclass(frozen=True)
class SyncResult:
    """What ``docforge icons sync`` did, or why it did nothing."""

    pack: str
    release: str
    changed: bool
    icon_count: int
    png_count: int
    cache_root: Path
    manifest_path: Optional[Path] = None
    warnings: Tuple[str, ...] = ()
    terms: str = ""
    committed: bool = False


def cache_root() -> Path:
    """The icon cache: ``$DOCFORGE_ICON_DIR``, else XDG, else ``~/.cache``."""
    explicit = os.environ.get("DOCFORGE_ICON_DIR")
    if explicit:
        return Path(explicit).expanduser()
    xdg = os.environ.get("XDG_CACHE_HOME")
    if xdg:
        return Path(xdg).expanduser() / "docforge" / "icons"
    return Path.home() / ".cache" / "docforge" / "icons"


def pack_paths(packs_dir: Optional[Path] = None) -> Path:
    return Path(packs_dir) if packs_dir is not None else PACKS_DIR


def available_packs(packs_dir: Optional[Path] = None) -> List[str]:
    """Every committed pack, in a stable order."""
    root = pack_paths(packs_dir)
    if not root.is_dir():
        return []
    return sorted(
        path.parent.name for path in root.glob("*/pack.yaml") if path.is_file()
    )


@lru_cache(maxsize=64)
def _load_pack_cached(root: str, name: str) -> Optional[PackInfo]:
    path = Path(root) / name / "pack.yaml"
    if not path.is_file():
        return None
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as error:
        raise ValueError(f"{path}: {error}") from error
    if not isinstance(data, dict):
        raise ValueError(f"{path}: a pack must be a YAML mapping")
    known = {
        "name",
        "title",
        "release",
        "source_url",
        "archive",
        "archive_layout",
        "terms",
        "committed",
        "groups",
    }
    unknown = sorted(set(data) - known)
    if unknown:
        raise ValueError(f"{path}: unknown field '{unknown[0]}'")
    for required in ("name", "title", "release"):
        if not isinstance(data.get(required), str) or not data[required].strip():
            raise ValueError(f"{path}: field '{required}' is required")
    if data["name"] != name:
        raise ValueError(f"{path}: name '{data['name']}' does not match the folder")
    groups: List[GroupConvention] = []
    raw_groups = data.get("groups") or {}
    if not isinstance(raw_groups, dict):
        raise ValueError(f"{path}: 'groups' must be a mapping of kind to convention")
    for kind, spec in raw_groups.items():
        if not isinstance(kind, str) or not kind.strip():
            raise ValueError(f"{path}: group kind must be a non-empty name")
        if not isinstance(spec, dict):
            raise ValueError(f"{path}: group '{kind}' must be a mapping")
        unknown_group = sorted(set(spec) - {"stroke", "dash", "icons"})
        if unknown_group:
            raise ValueError(
                f"{path}: group '{kind}' has unknown field '{unknown_group[0]}'"
            )
        stroke = spec.get("stroke")
        if not isinstance(stroke, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", stroke):
            raise ValueError(f"{path}: group '{kind}' needs a '#RRGGBB' stroke")
        dash = spec.get("dash", False)
        if not isinstance(dash, bool):
            raise ValueError(f"{path}: group '{kind}' dash must be true or false")
        icons = spec.get("icons") or []
        if not isinstance(icons, list) or not all(
            isinstance(item, str) and item for item in icons
        ):
            raise ValueError(f"{path}: group '{kind}' icons must be a list of names")
        groups.append(
            GroupConvention(
                kind=kind,
                stroke=stroke,
                dash=dash,
                icons=tuple(icons),
            )
        )
    return PackInfo(
        name=name,
        title=data["title"],
        release=data["release"],
        source_url=data.get("source_url") or "",
        archive=data.get("archive") or "zip",
        archive_layout=data.get("archive_layout") or "",
        terms=data.get("terms") or "",
        committed=bool(data.get("committed", False)),
        groups=tuple(groups),
    )


def load_pack(name: str, packs_dir: Optional[Path] = None) -> Optional[PackInfo]:
    """The declaration of one pack, or None when no such pack ships."""
    return _load_pack_cached(str(pack_paths(packs_dir)), name)


@lru_cache(maxsize=64)
def _load_index_cached(root: str, name: str) -> Tuple[str, Tuple[IndexEntry, ...]]:
    path = Path(root) / name / "index.yaml"
    if not path.is_file():
        raise ValueError(f"{path}: index is missing")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as error:
        raise ValueError(f"{path}: {error}") from error
    try:
        parsed = _IndexFile.model_validate(data)
    except ValidationError as error:
        details = "; ".join(
            f"{'.'.join(str(part) for part in item['loc'])}: {item['msg']}"
            for item in error.errors()
        )
        raise ValueError(f"{path}: {details}") from error
    if parsed.pack != name:
        raise ValueError(f"{path}: pack '{parsed.pack}' does not match the folder")
    seen = set()
    seen_drawio = set()
    for entry in parsed.icons:
        if entry.pack != name:
            raise ValueError(f"{path}: icon '{entry.id}' is not in pack '{name}'")
        if entry.id in seen:
            raise ValueError(f"{path}: duplicate icon id '{entry.id}'")
        seen.add(entry.id)
        if entry.drawio:
            if entry.drawio in seen_drawio:
                raise ValueError(f"{path}: duplicate drawio shape '{entry.drawio}'")
            seen_drawio.add(entry.drawio)
    return parsed.release, tuple(parsed.icons)


def load_index(name: str, packs_dir: Optional[Path] = None) -> Tuple[IndexEntry, ...]:
    """Every indexed icon of one pack, in index order."""
    info = load_pack(name, packs_dir)
    if info is None:
        raise ValueError(f"unknown icon pack '{name}'")
    release, entries = _load_index_cached(str(pack_paths(packs_dir)), name)
    if release != info.release:
        raise ValueError(
            f"pack '{name}': index.yaml says release '{release}' but pack.yaml "
            f"says '{info.release}'"
        )
    return entries


def clear_caches() -> None:
    """Forget loaded pack data; used by tests that swap the packs directory."""
    _load_pack_cached.cache_clear()
    _load_index_cached.cache_clear()


def normalise(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def entry_for_name(
    pack: str, name: str, packs_dir: Optional[Path] = None
) -> Optional[IndexEntry]:
    """The index entry whose id, alias or vendor file stem is ``name``.

    An alias and the vendor file name in lower case with dashes both resolve to
    the canonical DocForge id; the diagram keeps what the author wrote.
    """
    if load_pack(pack, packs_dir) is None:
        return None
    wanted = normalise(name)
    entries = load_index(pack, packs_dir)
    for entry in entries:
        if normalise(entry.name) == wanted:
            return entry
    for entry in entries:
        if any(normalise(alias) == wanted for alias in entry.aliases):
            return entry
    for entry in entries:
        if normalise(entry.stem) == wanted:
            return entry
    return None


def index_entry(icon_id: str, packs_dir: Optional[Path] = None) -> Optional[IndexEntry]:
    if not isinstance(icon_id, str) or not _ICON_ID.fullmatch(icon_id):
        return None
    pack, name = icon_id.split("/", 1)
    return entry_for_name(pack, name, packs_dir)


def drawio_shape_for_icon(
    icon_id: Optional[str], packs_dir: Optional[Path] = None
) -> Optional[str]:
    """The draw.io shape name (such as ``mxgraph.azure.aks``) for an icon, if indexed."""
    if not icon_id:
        return None
    entry = index_entry(icon_id, packs_dir)
    return entry.drawio if entry is not None else None


def drawio_signature(style: Optional[str]) -> Optional[str]:
    """What identifies a draw.io product shape in a style string."""
    fields = {}
    for part in (style or "").split(";"):
        key, _, value = part.partition("=")
        fields[key.strip()] = value.strip()
    if fields.get("image", "").startswith("img/lib/"):
        return "image=" + fields["image"]
    if fields.get("resIcon"):
        return "resIcon=" + fields["resIcon"]
    if fields.get("shape", "").startswith("mxgraph.") and fields["shape"] != "mxgraph.aws4.resourceIcon":
        return "shape=" + fields["shape"]
    return None


def icon_for_drawio_shape(
    shape: str, packs_dir: Optional[Path] = None
) -> Optional[IndexEntry]:
    """The indexed icon entry whose ``drawio`` style matches a draw.io style.

    ``shape`` may be a whole cell style from a ``.drawio`` file: it matches on
    the product it draws (the Azure image path, or the AWS ``resIcon``), not on
    colours or label settings.
    """
    wanted = drawio_signature(shape)
    if not wanted:
        return None
    for pack in available_packs(packs_dir):
        try:
            entries = load_index(pack, packs_dir)
        except ValueError:
            continue
        for entry in entries:
            if entry.drawio and drawio_signature(entry.drawio) == wanted:
                return entry
    return None


def group_convention_for(
    icon_id: Optional[str], packs_dir: Optional[Path] = None
) -> Optional[Tuple[GroupConvention, str]]:
    """The vendor group convention an icon id names, with its canonical name.

    The id may be an alias or the vendor file name; the returned name is the
    canonical one, so the caller can match it against the group's icon list.
    A pack that is not synced still answers, because the convention is data in
    ``pack.yaml`` and never needs the artwork.
    """
    entry = index_entry(icon_id or "", packs_dir)
    if entry is None:
        return None
    info = load_pack(entry.pack, packs_dir)
    if info is None:
        return None
    names = {entry.name, entry.stem, *(alias for alias in entry.aliases)}
    normalised = {normalise(name) for name in names}
    for group in info.groups:
        if normalised & {normalise(name) for name in group.icons}:
            return group, entry.name
    return None


def _suggestions(pack: str, name: str, packs_dir: Optional[Path] = None) -> List[str]:
    """Up to three full icon ids closest to ``name``, closest first.

    Every indexed name, alias and vendor file stem is a candidate, but the
    suggestion is always the canonical ``<pack>/<name>`` id an author can paste.
    """
    import difflib

    try:
        entries = load_index(pack, packs_dir)
    except ValueError:
        return []
    candidates: Dict[str, List[IndexEntry]] = {}
    for entry in entries:
        for candidate in (entry.name, *entry.aliases, entry.stem):
            candidates.setdefault(normalise(candidate), []).append(entry)
    matches = difflib.get_close_matches(
        normalise(name), list(candidates), n=12, cutoff=0.45
    )
    found: List[str] = []
    for match in matches:
        for entry in candidates[match]:
            if entry.id not in found:
                found.append(entry.id)
            if len(found) == 3:
                return found
    return found


def _cross_pack_note(
    pack: str, name: str, packs_dir: Optional[Path] = None
) -> str:
    """Say when an exact name or alias belongs to a different pack."""
    wanted = normalise(name)
    hits: List[str] = []
    for other in available_packs(packs_dir):
        if other == pack:
            continue
        try:
            entries = load_index(other, packs_dir)
        except ValueError:
            continue
        for entry in entries:
            names = {
                normalise(candidate)
                for candidate in (entry.name, *entry.aliases, entry.stem)
            }
            if wanted in names:
                hits.append(entry.id)
                break
    if not hits:
        return ""
    if len(hits) == 1:
        owner = hits[0].split("/", 1)[0]
        label = _PACK_LABELS.get(owner, owner.capitalize())
        return f"; '{name}' is a {label} icon: {hits[0]}"
    return f"; '{name}' is also an icon in {', '.join(hits)}"


def _suggestion_text(pack: str, name: str, packs_dir: Optional[Path] = None) -> str:
    found = _suggestions(pack, name, packs_dir)
    if not found:
        return ""
    quoted = ", ".join(f"'{candidate}'" for candidate in found)
    return f"; did you mean {quoted}?"


def _listing(pack: str, packs_dir: Optional[Path] = None) -> str:
    names = ", ".join(available_packs(packs_dir)) or "(none)"
    return f"known icon packs: {names}"


def _natural_key(value: str):
    return tuple(
        int(part) if part.isdigit() else part.casefold()
        for part in _NATURAL.split(value)
    )


def synced_releases(pack: str, root: Optional[Path] = None) -> List[str]:
    """Releases of one pack that have a manifest in the cache, oldest name first."""
    directory = Path(root) if root is not None else cache_root()
    pack_dir = directory / pack
    if not pack_dir.is_dir():
        return []
    releases = [
        path.name
        for path in pack_dir.iterdir()
        if path.is_dir() and (path / "manifest.json").is_file()
    ]
    return sorted(releases, key=_natural_key)


def release_manifest(
    pack: str, release: str, root: Optional[Path] = None
) -> Optional[dict]:
    directory = Path(root) if root is not None else cache_root()
    path = directory / pack / release / "manifest.json"
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _release_for(
    pack: str, pins: Optional[Dict[str, str]], root: Optional[Path] = None
) -> Optional[str]:
    """The release a request resolves to, or None when it is not available."""
    pinned = (pins or {}).get(pack)
    if pinned is not None:
        return pinned if pinned in synced_releases(pack, root) else None
    releases = synced_releases(pack, root)
    return releases[-1] if releases else None


def icon_size_from_svg(data: bytes) -> Tuple[float, float]:
    """The intrinsic width and height from the SVG's viewBox, else its attributes."""
    try:
        root = ElementTree.fromstring(data)
    except ElementTree.ParseError:
        return DEFAULT_ICON_SIZE, DEFAULT_ICON_SIZE
    tag = root.tag.rsplit("}", 1)[-1]
    if tag != "svg":
        return DEFAULT_ICON_SIZE, DEFAULT_ICON_SIZE
    view_box = root.get("viewBox") or root.get("viewbox")
    if view_box:
        parts = re.split(r"[\s,]+", view_box.strip())
        if len(parts) == 4:
            try:
                width = abs(float(parts[2]))
                height = abs(float(parts[3]))
                if width > 0 and height > 0:
                    return width, height
            except ValueError:
                pass
    sizes = []
    for attribute in ("width", "height"):
        raw = root.get(attribute) or ""
        match = re.match(r"\s*([0-9]*\.?[0-9]+)", raw)
        sizes.append(float(match.group(1)) if match else DEFAULT_ICON_SIZE)
    width, height = sizes
    return (width, height) if width > 0 and height > 0 else (DEFAULT_ICON_SIZE, DEFAULT_ICON_SIZE)


def icon_files(
    icon_id: str,
    pins: Optional[Dict[str, str]] = None,
    *,
    root: Optional[Path] = None,
    packs_dir: Optional[Path] = None,
) -> Optional[Tuple[Path, Optional[Path], str]]:
    """The SVG path, the PNG path (if any) and the release that owns them."""
    entry = index_entry(icon_id, packs_dir)
    if entry is None:
        return None
    info = load_pack(entry.pack, packs_dir)
    if info is None:
        return None
    if info.committed:
        svg_path = pack_paths(packs_dir) / info.name / entry.file
        if not svg_path.is_file():
            return None
        png_path = svg_path.with_name(f"{entry.name}@2x.png")
        return svg_path, (png_path if png_path.is_file() else None), info.release
    release = _release_for(entry.pack, pins, root)
    if release is None:
        return None
    directory = (Path(root) if root is not None else cache_root()) / entry.pack / release
    svg_path = directory / f"{entry.name}.svg"
    if not svg_path.is_file():
        return None
    png_path = directory / f"{entry.name}@2x.png"
    return svg_path, (png_path if png_path.is_file() else None), release


def resolve_icon(
    icon_id: str,
    pins: Optional[Dict[str, str]] = None,
    *,
    root: Optional[Path] = None,
    packs_dir: Optional[Path] = None,
) -> Optional[ResolvedIcon]:
    """The icon's bytes and metadata, or None when it is unknown or not synced.

    ``root`` overrides the cache directory (tests); ``packs_dir`` overrides the
    committed pack data. Never touches the network.
    """
    entry = index_entry(icon_id, packs_dir)
    if entry is None:
        return None
    files = icon_files(icon_id, pins, root=root, packs_dir=packs_dir)
    if files is None:
        return None
    svg_path, png_path, release = files
    svg = svg_path.read_bytes()
    png = png_path.read_bytes() if png_path is not None else None

    width, height = icon_size_from_svg(svg)
    return ResolvedIcon(
        id=entry.id,
        title=entry.title,
        pack=entry.pack,
        release=release,
        svg=svg,
        png=png,
        width=width,
        height=height,
        sha256=hashlib.sha256(svg).hexdigest(),
    )


def icon_problems(
    icon_id: str,
    pins: Optional[Dict[str, str]] = None,
    *,
    root: Optional[Path] = None,
    packs_dir: Optional[Path] = None,
) -> List[IconProblem]:
    """What is wrong with one icon reference.

    An unknown pack or name is an error (with up to three suggestions); a known
    icon whose pack, or pinned release, is not synced is a warning and the
    diagram draws without it.
    """
    if not isinstance(icon_id, str) or not _ICON_ID.fullmatch(icon_id):
        return [
            IconProblem(
                "diagram_icon_invalid",
                f"icon '{icon_id}' must be written as <pack>/<name> in lower case, "
                "for example 'azure/kubernetes-services'",
            )
        ]

    pack, name = icon_id.split("/", 1)
    info = load_pack(pack, packs_dir)
    if info is None:
        return [
            IconProblem(
                "diagram_icon_unknown",
                f"unknown icon pack '{pack}'; {_listing(pack, packs_dir)}",
            )
        ]
    entry = entry_for_name(pack, name, packs_dir)
    if entry is None:
        return [
            IconProblem(
                "diagram_icon_unknown",
                f"unknown icon '{icon_id}'{_suggestion_text(pack, name, packs_dir)}"
                f"{_cross_pack_note(pack, name, packs_dir)}",
            )
        ]

    if info.committed:
        return []

    pinned = (pins or {}).get(pack)
    releases = synced_releases(pack, root)
    if pinned is not None and pinned not in releases:
        return [
            IconProblem(
                "diagram_icon_not_synced",
                f"icon '{entry.id}' pins release '{pinned}', which is not synced; "
                f"run `docforge icons sync {pack} --release {pinned}`",
                "warning",
            )
        ]
    if pinned is None and not releases:
        return [
            IconProblem(
                "diagram_icon_not_synced",
                f"icon pack {pack} is not installed; run `docforge icons sync {pack}`",
                "warning",
            )
        ]
    return []


def diagram_icon_problems(
    diagram, *, root: Optional[Path] = None, packs_dir: Optional[Path] = None
) -> List[IconProblem]:
    """Every icon problem of one parsed diagram, elements first."""
    pins = getattr(diagram, "icons", None) or {}
    owners: Iterable[object] = (
        list(getattr(diagram, "elements", ()))
        + list(getattr(diagram, "boundaries", ()))
        + list(getattr(diagram, "nodes", ()))
    )
    problems: List[IconProblem] = []
    for owner in owners:
        icon_id = getattr(owner, "icon", None)
        if icon_id and icon_id != "none":
            problems.extend(
                icon_problems(icon_id, pins, root=root, packs_dir=packs_dir)
            )
    return problems


def find_icons(
    text: str, pack: Optional[str] = None, packs_dir: Optional[Path] = None
) -> List[IndexEntry]:
    """Icons whose id, title, aliases, category or technologies match ``text``.

    Themes (phase 10d) use this to map a ``technology:`` value to an icon.
    """
    query = normalise(text.strip())
    if not query:
        return []
    packs = [pack] if pack else available_packs(packs_dir)
    scored: List[Tuple[int, str, IndexEntry]] = []
    for name in packs:
        try:
            entries = load_index(name, packs_dir)
        except ValueError:
            continue
        for entry in entries:
            score = _match_score(entry, query)
            if score:
                scored.append((score, entry.id, entry))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [entry for _, _, entry in scored]


def _match_score(entry: IndexEntry, query: str) -> int:
    name = normalise(entry.name)
    title = normalise(entry.title)
    if query == name:
        return 100
    if query == normalise(entry.id):
        return 100
    aliases = [normalise(alias) for alias in (*entry.aliases, entry.stem)]
    if query in aliases:
        return 90
    if query == title:
        return 85
    if title.startswith(query) or name.startswith(query):
        return 70
    if any(alias.startswith(query) for alias in aliases):
        return 65
    haystacks = [name, title, *aliases, *[normalise(t) for t in entry.technologies]]
    if entry.category:
        haystacks.append(normalise(entry.category))
    if any(query in value for value in haystacks):
        return 50
    return 0


def pack_rows(
    packs_dir: Optional[Path] = None, root: Optional[Path] = None
) -> List[dict]:
    """One row per pack for ``docforge icons status``."""
    rows = []
    for name in available_packs(packs_dir):
        info = load_pack(name, packs_dir)
        if info is None:
            continue
        releases = synced_releases(name, root)
        rows.append(
            {
                "name": name,
                "title": info.title,
                "release": info.release,
                "source_url": info.source_url,
                "committed": info.committed,
                "icon_count": len(load_index(name, packs_dir)),
                "releases": releases,
                "terms_accepted": info.committed or terms_accepted(name, root),
            }
        )
    return rows


def terms_path(pack: str, root: Optional[Path] = None) -> Path:
    directory = Path(root) if root is not None else cache_root()
    return directory / pack / "terms.json"


def terms_accepted(pack: str, root: Optional[Path] = None) -> bool:
    path = terms_path(pack, root)
    if not path.is_file():
        return False
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return False
    return bool(data.get("accepted"))


def record_terms(pack: str, source_url: str, root: Optional[Path] = None) -> Path:
    from datetime import datetime, timezone

    path = terms_path(pack, root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.safe_dump(
            {
                "pack": pack,
                "accepted": True,
                "source_url": source_url,
                "accepted_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    return path


def source_document(pack: str, packs_dir: Optional[Path] = None) -> Optional[Path]:
    path = pack_paths(packs_dir) / pack / "SOURCE.md"
    return path if path.is_file() else None


def icons_used(
    markdown: str,
    *,
    root: Optional[Path] = None,
    packs_dir: Optional[Path] = None,
    icon_theme=None,
) -> List[ResolvedIcon]:
    """Every icon a Markdown body's diagrams resolve, deduplicated by id.

    Used by the release manifest. A diagram that does not parse contributes
    nothing: the build reports its syntax error elsewhere. An ``icon_theme``
    default is applied to a diagram that does not name its own.
    """
    from docforge.diagrams.icons.theme import resolve_diagram_icons
    from docforge.diagrams.model import DiagramError, find_diagram_blocks, parse_diagram

    resolved: Dict[str, ResolvedIcon] = {}
    for block in find_diagram_blocks(markdown):
        try:
            diagram = parse_diagram(block.source)
        except DiagramError:
            continue
        if icon_theme and not getattr(diagram, "icon_theme", None):
            diagram = diagram.model_copy(update={"icon_theme": icon_theme})
        for icon in resolve_diagram_icons(
            diagram, root=root, packs_dir=packs_dir
        ).order:
            resolved.setdefault(icon.id, icon)
    return [resolved[key] for key in sorted(resolved)]


__all__ = [
    "COMMITTED_PACK",
    "DEFAULT_ICON_SIZE",
    "ICON_ID_PATTERN",
    "IndexEntry",
    "IconProblem",
    "PACKS_DIR",
    "PackInfo",
    "ResolvedIcon",
    "SyncResult",
    "available_packs",
    "cache_root",
    "clear_caches",
    "diagram_icon_problems",
    "entry_for_name",
    "find_icons",
    "icon_file_stem",
    "icon_files",
    "icon_problems",
    "icon_size_from_svg",
    "icons_used",
    "index_entry",
    "load_index",
    "load_pack",
    "pack_rows",
    "record_terms",
    "release_manifest",
    "resolve_icon",
    "source_document",
    "synced_releases",
    "terms_accepted",
    "terms_path",
]
