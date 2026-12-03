"""Shared test helpers.

Built-in templates live in the packs now. Tests that need the old single
``templates/`` tree call :func:`builtin_templates`, which assembles the same
layout in a temporary directory once per session.
"""

from __future__ import annotations

import atexit
import shutil
import tempfile
from pathlib import Path

from docforge.packs import SOURCE_BUILTIN, load_packs

_CACHED: Path | None = None


def builtin_templates() -> Path:
    """A directory with every built-in pack template, copied for test projects."""
    global _CACHED
    if _CACHED is not None:
        return _CACHED
    root = Path(tempfile.mkdtemp(prefix="docforge-templates-"))
    atexit.register(shutil.rmtree, root, True)
    for pack in load_packs():
        if pack.source != SOURCE_BUILTIN:
            continue
        for doc_type in pack.doc_types:
            source = pack.template_dir(doc_type)
            if source is not None:
                shutil.copytree(source, root / doc_type, dirs_exist_ok=True)
    _CACHED = root
    return root


def copy_builtin_templates(destination: Path) -> Path:
    """Copy the assembled template tree into a project folder."""
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    shutil.copytree(builtin_templates(), destination, dirs_exist_ok=True)
    return destination
