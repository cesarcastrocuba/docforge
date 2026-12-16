"""The catalog of example repositories (R9): released repositories, validated by a schema."""

from __future__ import annotations

import copy
import json
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

import jsonschema

SCHEMA_VERSION = 1

_DOCUMENT = {
    "type": "object",
    "required": ["slug", "title", "type"],
    "properties": {
        "slug": {"type": "string", "minLength": 1},
        "title": {"type": "string", "minLength": 1},
        "type": {"type": "string", "minLength": 1},
        "figures": {"type": "integer", "minimum": 0},
    },
}

_CASE = {
    "type": "object",
    "required": ["slug", "title", "documents"],
    "properties": {
        "slug": {"type": "string", "pattern": "^[a-z0-9][a-z0-9-]*$"},
        "title": {"type": "string", "minLength": 1},
        "summary": {"type": "string"},
        "download": {"type": ["string", "null"]},
        "documents": {"type": "array", "items": _DOCUMENT},
    },
}

ENTRY_SCHEMA: Dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "DocForge example repository catalog entry",
    "type": "object",
    "required": ["name", "title", "family", "summary", "licence", "docforge", "cases", "repository", "site_url", "release"],
    "properties": {
        "name": {"type": "string", "pattern": "^[a-z0-9][a-z0-9-]*$"},
        "title": {"type": "string", "minLength": 1},
        # The enum is filled from the packs' families, see _schemas().
        "family": {"type": "string"},
        "summary": {"type": "string", "minLength": 1},
        "licence": {"type": "string", "minLength": 1},
        "docforge": {"type": "string", "minLength": 1},
        "repository": {"type": "string", "pattern": "^https://"},
        "site_url": {"type": "string", "pattern": "^https://"},
        "download": {"type": ["string", "null"]},
        "release": {
            "type": "object",
            "required": ["version", "url", "published_at"],
            "properties": {
                "version": {"type": "string", "pattern": "^v?[0-9]+\\.[0-9]+\\.[0-9]+"},
                "url": {"type": "string", "pattern": "^https://"},
                "published_at": {"type": "string", "format": "date"},
            },
        },
        "cases": {"type": "array", "items": _CASE, "minItems": 1},
    },
}

CATALOG_SCHEMA: Dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "DocForge examples catalog",
    "type": "object",
    "required": ["schema_version", "updated", "repositories"],
    "additionalProperties": False,
    "properties": {
        "schema_version": {"const": SCHEMA_VERSION},
        "updated": {"type": "string", "format": "date"},
        "repositories": {"type": "array", "items": ENTRY_SCHEMA},
    },
}


class CatalogError(ValueError):
    """A catalog or an entry that the catalog cannot accept."""


def empty_catalog() -> Dict[str, Any]:
    return {"schema_version": SCHEMA_VERSION, "updated": date.today().isoformat(), "repositories": []}


def load_catalog(path: Path) -> Dict[str, Any]:
    path = Path(path)
    if not path.is_file():
        return empty_catalog()
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise CatalogError(f"{path}: not JSON ({error})") from error


def repository_families() -> List[str]:
    """The families an example repository may belong to, as the packs declare them."""
    from docforge.packs import families

    return [family_id for family_id, spec in families().items() if spec.repositories]


def _schemas() -> tuple:
    """The entry and catalog schemas with the family enum of the installed packs."""
    entry = copy.deepcopy(ENTRY_SCHEMA)
    entry["properties"]["family"] = {"enum": repository_families()}
    catalog = copy.deepcopy(CATALOG_SCHEMA)
    catalog["properties"]["repositories"]["items"] = entry
    return entry, catalog


def _schema_problems(data: Any, schema: Dict[str, Any], where: str) -> List[str]:
    validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
    problems = []
    for error in sorted(validator.iter_errors(data), key=lambda item: list(item.absolute_path)):
        place = "/".join(str(part) for part in error.absolute_path) or "(top)"
        problems.append(f"{where}: {place}: {error.message}")
    return problems


def entry_problems(entry: Any, known_types: Optional[set] = None, where: str = "entry") -> List[str]:
    """Why an entry cannot be listed; empty when it is a released, valid entry."""
    problems = _schema_problems(entry, _schemas()[0], where)
    if problems or known_types is None:
        return problems
    for case in entry["cases"]:
        for document in case["documents"]:
            if document["type"] not in known_types:
                problems.append(
                    f"{where}: case '{case['slug']}' lists document type '{document['type']}', "
                    "which this DocForge does not know"
                )
    return problems


def check_catalog(path: Path, known_types: Optional[set] = None) -> List[str]:
    """Every problem in the catalog file; an empty list means the catalog may list it."""
    data = load_catalog(path)
    problems = _schema_problems(data, _schemas()[1], str(path))
    if problems:
        return problems
    names: Dict[str, int] = {}
    for index, entry in enumerate(data["repositories"]):
        names[entry["name"]] = names.get(entry["name"], 0) + 1
        problems.extend(entry_problems(entry, known_types, f"{path}: repositories/{index}"))
    problems.extend(f"{path}: repository '{name}' is listed {count} times" for name, count in names.items() if count > 1)
    return problems


def add_entry(
    catalog_path: Path,
    entry_path: Path,
    *,
    repository: Optional[str] = None,
    site_url: Optional[str] = None,
    version: Optional[str] = None,
    release_url: Optional[str] = None,
    published_at: Optional[str] = None,
    known_types: Optional[set] = None,
) -> Dict[str, Any]:
    """Add or replace one released repository's entry, then write the catalog.

    The options fill what the repository's own ``catalog-entry.json`` cannot know
    before its release: where it lives, its site and its release. An entry that
    still fails the schema is refused, so the portal never lists unreleased work.
    """
    try:
        entry = json.loads(Path(entry_path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise CatalogError(f"{entry_path}: cannot read the entry ({error})") from error
    if repository:
        entry["repository"] = repository
    if site_url:
        entry["site_url"] = site_url
    if version or release_url or published_at:
        release = dict(entry.get("release") or {})
        if version:
            release["version"] = version
        if release_url:
            release["url"] = release_url
        release["published_at"] = published_at or release.get("published_at") or date.today().isoformat()
        entry["release"] = release
    problems = entry_problems(entry, known_types, str(entry_path))
    if problems:
        raise CatalogError("\n".join(problems))
    catalog = load_catalog(catalog_path)
    catalog["repositories"] = [item for item in catalog.get("repositories", []) if item.get("name") != entry["name"]]
    catalog["repositories"].append(entry)
    catalog["repositories"].sort(key=lambda item: (item["family"], item["name"]))
    catalog["updated"] = date.today().isoformat()
    catalog.setdefault("schema_version", SCHEMA_VERSION)
    Path(catalog_path).parent.mkdir(parents=True, exist_ok=True)
    Path(catalog_path).write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return entry


HUB_CATALOG_URL = "https://raw.githubusercontent.com/cesarcastrocuba/handbooks-hub/main/catalog/catalog.json"


def _fetch_json(url: str) -> Dict[str, Any]:
    import urllib.request

    with urllib.request.urlopen(url, timeout=30) as response:  # noqa: S310 - fixed https URLs
        return json.loads(response.read().decode("utf-8"))


def sync_from_hub(
    catalog_path: Path,
    hub: Dict[str, Any],
    *,
    fetch=_fetch_json,
    known_types: Optional[set] = None,
) -> List[str]:
    """Rewrite the catalog from the hub's published case sites (hub ``HUB-DEC-068``).

    The hub's catalog (schema 1.4, ``case_sites``) is the one source of which case sites are
    published and at which release. Each listed site's entry is its release asset
    ``catalog-entry.json`` with the repository, site and release the hub names. A site whose
    asset cannot be read keeps its current entry, so one unreachable release never empties the
    Examples page. Returns one line per site, for the build log.
    """
    import tempfile

    current = {item.get("repository", "").rstrip("/"): item for item in load_catalog(catalog_path).get("repositories", [])}
    listed = [site for site in hub.get("case_sites", []) if site.get("status") == "published"]
    if not listed:
        return ["the hub lists no case site: the catalog is unchanged"]
    entries: List[Dict[str, Any]] = []
    lines: List[str] = []
    for site in listed:
        repository = str(site["repository"]).rstrip("/")
        release = site["latest_release"]
        url = f"{repository}/releases/download/{release['tag']}/catalog-entry.json"
        try:
            entry = fetch(url)
        except Exception as error:  # noqa: BLE001 - any failure falls back to the current entry
            kept = current.get(repository)
            lines.append(f"{site['slug']}: {url} not read ({error}); {'kept the current entry' if kept else 'left out'}")
            if kept:
                entries.append(kept)
            continue
        with tempfile.TemporaryDirectory() as folder:
            entry_file = Path(folder) / "catalog-entry.json"
            entry_file.write_text(json.dumps(entry), encoding="utf-8")
            scratch = Path(folder) / "catalog.json"
            try:
                added = add_entry(
                    scratch,
                    entry_file,
                    repository=repository,
                    site_url=str(site["site_url"]),
                    version=str(release["tag"]),
                    release_url=str(release["url"]),
                    published_at=str(release["published_at"]),
                    known_types=known_types,
                )
            except CatalogError as error:
                kept = current.get(repository)
                lines.append(f"{site['slug']}: refused ({error}); {'kept the current entry' if kept else 'left out'}")
                if kept:
                    entries.append(kept)
                continue
        entries.append(added)
        lines.append(f"{site['slug']}: {release['tag']}")
    catalog = load_catalog(catalog_path)
    catalog["repositories"] = sorted(entries, key=lambda item: (item["family"], item["name"]))
    catalog["updated"] = max((str(item["release"]["published_at"]) for item in entries), default=date.today().isoformat())
    catalog.setdefault("schema_version", SCHEMA_VERSION)
    Path(catalog_path).parent.mkdir(parents=True, exist_ok=True)
    Path(catalog_path).write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return lines
