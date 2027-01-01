"""``docforge.lock``: the exact DocForge an example repository or the hub builds with.

It works like the handbooks' pinned toolkit: an exact version, and the full
commit SHA of the DocForge tag that carries it, with the tag named in a comment
for people. A tag can move and a branch always does; a SHA cannot. Upgrading is
a reviewed pull request made with ``docforge lock pin --tag vX.Y.Z``.
"""

from __future__ import annotations

import re
import subprocess
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Dict, List, Optional

LOCK_FILE = "docforge.lock"
_SHA = re.compile(r"^[0-9a-f]{40}$")
_TAG = re.compile(r"^v\d+\.\d+\.\d+$")
_VERSION = re.compile(r"^\d+\.\d+\.\d+$")


class LockError(ValueError):
    """A lock file that cannot be read or a tag that cannot be resolved."""


def installed_version() -> str:
    try:
        return version("docforge")
    except PackageNotFoundError:
        return "unknown"


def read_lock(path: Path) -> Dict[str, str]:
    values: Dict[str, str] = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def lock_text(version_: str, source: str, ref: str, tag: Optional[str] = None) -> str:
    pin = f"# DocForge tag {tag} at {ref}.\n" if tag and _SHA.match(ref) else ""
    return (
        "# The DocForge this repository builds with. Upgrading it is a reviewed pull request:\n"
        "# docforge lock pin --tag vX.Y.Z\n"
        + pin
        + f"version = {version_}\nsource = {source}\nref = {ref}\n"
    )


def lock_problems(repo: Path, installed: Optional[str] = None) -> List[str]:
    """Why the lock does not pin one exact DocForge, or does not match the installed one."""
    path = Path(repo) / LOCK_FILE
    if not path.is_file():
        return [f"{path} is missing; the repository must pin the DocForge it builds with"]
    values = read_lock(path)
    problems = [f"{path}: '{key}' is missing" for key in ("version", "source", "ref") if not values.get(key)]
    if problems:
        return problems
    if not _VERSION.match(values["version"]):
        problems.append(f"{path}: version '{values['version']}' must be exact, like 0.1.0; ranges are refused")
    ref = values["ref"]
    if not (_SHA.match(ref) or _TAG.match(ref)):
        problems.append(
            f"{path}: ref '{ref}' is a branch; pin the full commit SHA of a DocForge tag "
            "with `docforge lock pin --tag vX.Y.Z`"
        )
    elif _TAG.match(ref) and ref != f"v{values['version']}":
        problems.append(f"{path}: ref '{ref}' does not carry version {values['version']}")
    installed = installed or installed_version()
    if installed != values["version"]:
        problems.append(
            f"{path}: pins DocForge {values['version']}, but {installed} is installed; "
            "install the pinned one, or upgrade the lock in a pull request"
        )
    return problems


def resolve_tag(source: str, tag: str) -> str:
    """The commit SHA a tag points at, from ``git ls-remote``."""
    url = source[len("git+"):] if source.startswith("git+") else source
    try:
        output = subprocess.run(
            ["git", "ls-remote", url, f"refs/tags/{tag}", f"refs/tags/{tag}^{{}}"],
            check=True, capture_output=True, text=True, timeout=60,
        ).stdout
    except (OSError, subprocess.SubprocessError) as error:
        raise LockError(f"cannot read the tags of {url}: {error}") from error
    found = {name: sha for sha, name in (line.split("\t", 1) for line in output.splitlines() if "\t" in line)}
    sha = found.get(f"refs/tags/{tag}^{{}}") or found.get(f"refs/tags/{tag}")
    if not sha:
        raise LockError(f"{url} has no tag {tag}")
    return sha


def pin_lock(repo: Path, tag: str, source: Optional[str] = None, sha: Optional[str] = None) -> Path:
    """Rewrite the lock to the tag's version and full commit SHA."""
    if not _TAG.match(tag):
        raise LockError(f"tag '{tag}' must look like v0.1.0")
    path = Path(repo) / LOCK_FILE
    current = read_lock(path) if path.is_file() else {}
    source = source or current.get("source") or "git+https://github.com/cesarcastrocuba/docforge"
    sha = sha or resolve_tag(source, tag)
    if not _SHA.match(sha):
        raise LockError(f"'{sha}' is not a full commit SHA")
    path.write_text(lock_text(tag[1:], source, sha, tag), encoding="utf-8")
    pin_release_workflow(repo, sha, tag)
    return path


_ID_TOKEN = re.compile(r"^([ \t]+)id-token:\s*write[^\n]*", re.MULTILINE)
_RELEASE_USES = re.compile(r"(uses:\s*[\w.-]+/[\w.-]+/\.github/workflows/reusable-cases-release\.yml@)\S+(?:[ \t]+#[^\n]*)?")


def pin_release_workflow(repo: Path, sha: str, tag: str) -> Optional[Path]:
    """Point the release workflow's call of DocForge's reusable release at ``sha`` (``# tag``).

    The example repository's release runs DocForge's ``reusable-cases-release.yml`` pinned by the
    same commit as ``docforge.lock``; a repository without that call is left alone. A caller that
    grants ``id-token: write`` but not ``attestations: write`` gets the latter, which the release's
    origin seal needs.
    """
    path = Path(repo) / ".github" / "workflows" / "release.yml"
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8")
    updated = _RELEASE_USES.sub(lambda match: f"{match.group(1)}{sha} # {tag}", text)
    if updated != text and "attestations:" not in updated:
        # From 0.17.0 the reusable release seals every download (DOC-DEC-004); a called workflow
        # cannot hold a permission its caller does not grant, so the pin adds it.
        updated = _ID_TOKEN.sub(
            lambda match: f"{match.group(0)}\n{match.group(1)}attestations: write # store the origin seal of every download",
            updated, count=1)
    if updated == text:
        return None
    path.write_text(updated, encoding="utf-8")
    return path
