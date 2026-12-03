"""Locate the DocForge project root so commands work from any subdirectory."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

# Any of these entries marks a directory as the root of a DocForge project. Generic markers
# such as .git are left out, or any unrelated repository would count as a project.
PROJECT_MARKERS = (
    "templates",
    "workspace",
    "published",
    "resources",
    # An example repository made by ``docforge init-repo`` (platform O).
    "docforge.lock",
)


class ProjectNotFoundError(RuntimeError):
    """No enclosing directory looks like a DocForge project."""


def find_project_root(start: Optional[Path] = None) -> Optional[Path]:
    """Walk up from *start* (the current directory by default) looking for a project root."""
    current = Path(start) if start is not None else Path.cwd()
    current = current.resolve()
    if current.is_file():
        current = current.parent

    for candidate in (current, *current.parents):
        if any((candidate / marker).exists() for marker in PROJECT_MARKERS):
            return candidate
    return None


def require_project_root(start: Optional[Path] = None) -> Path:
    """Return the project root or raise a message meant for the end user."""
    root = find_project_root(start)
    if root is None:
        raise ProjectNotFoundError(
            "Could not locate a DocForge project. Run this command inside the project "
            "directory (the one containing workspace/, published/, resources/ or templates/)."
        )
    return root
