"""Compare the hand-written domain profile with the sources ingested from raw files."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional, Tuple

import yaml

from docforge.models.document import IngestManifest

PROFILE_NAME = "profile.md"
FRONTMATTER_PATTERN = re.compile(r"^\ufeff?---\s*\n(.*?)\n---\s*(?:\n|$)", re.DOTALL)


class ProfileError(ValueError):
    """The profile cannot be compared; the message is meant for the end user."""


@dataclass(frozen=True)
class ProfileDrift:
    """Differences between profile.md and the current ingestion manifest."""

    profile_path: Path
    changed: Tuple[str, ...] = ()
    new: Tuple[str, ...] = ()
    disappeared: Tuple[str, ...] = ()
    error: Optional[str] = None

    @property
    def has_drift(self) -> bool:
        return bool(self.changed or self.new or self.disappeared)


def _read_profile_sources(profile_path: Path) -> Dict[str, str]:
    try:
        text = profile_path.read_text(encoding="utf-8")
    except OSError as error:
        raise ProfileError(f"cannot read the file: {error}") from error

    match = FRONTMATTER_PATTERN.match(text)
    if match is None:
        raise ProfileError("missing YAML frontmatter")

    try:
        data = yaml.safe_load(match.group(1))
    except yaml.YAMLError as error:
        raise ProfileError(f"invalid YAML frontmatter: {error}") from error

    if not isinstance(data, dict):
        raise ProfileError("frontmatter must be a YAML mapping")
    sources = data.get("sources")
    if not isinstance(sources, dict):
        raise ProfileError("frontmatter must contain a 'sources' mapping")

    parsed: Dict[str, str] = {}
    for relative_path, sha256 in sources.items():
        if not isinstance(relative_path, str) or not relative_path.strip():
            raise ProfileError("'sources' keys must be relative paths")
        if not isinstance(sha256, str) or not sha256.strip():
            raise ProfileError(f"'sources.{relative_path}' must be a sha256 string")
        parsed[relative_path] = sha256.strip().lower()
    return parsed


def detect_profile_drift(
    domain: str,
    base_dir: Path,
    manifest: IngestManifest,
) -> Optional[ProfileDrift]:
    """Return the profile drift, or None when the domain has no profile.md."""
    profile_path = Path(base_dir) / "resources" / domain / PROFILE_NAME
    if not profile_path.is_file():
        return None

    try:
        profile_sources = _read_profile_sources(profile_path)
    except ProfileError as error:
        return ProfileDrift(profile_path=profile_path, error=str(error))

    current = {source.relative_path: source.sha256.lower() for source in manifest.sources}
    shared = current.keys() & profile_sources.keys()
    changed = tuple(sorted(path for path in shared if current[path] != profile_sources[path]))
    new = tuple(sorted(current.keys() - profile_sources.keys()))
    disappeared = tuple(sorted(profile_sources.keys() - current.keys()))
    return ProfileDrift(
        profile_path=profile_path,
        changed=changed,
        new=new,
        disappeared=disappeared,
    )
