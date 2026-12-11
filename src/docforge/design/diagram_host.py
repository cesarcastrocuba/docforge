"""DocForge as the host of DiagramForge.

DiagramForge (the diagram package that left DocForge, DG-DEC-001) imports no forge: it asks its
host for the design tokens and for honest PDF properties. ``pyproject.toml`` declares
:func:`host` as the ``diagramforge.host`` entry point, so DiagramForge finds it on first use and a
document's brand (``docforge.design.using_tokens``) reaches its diagrams.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from diagramforge.host import Host


def _finalize_pdf(path: Path, *, title: str, author: str, date: datetime) -> int:
    """No tool name and a fixed date in a diagram PDF, as in the document PDFs."""
    from docforge.renderers.package_meta import finalize_pdf

    return finalize_pdf(path, title=title, author=author, date=date)


def _current_tokens():
    from docforge.design import current_tokens

    return current_tokens()


def _load_tokens(path=None):
    from docforge.design import load_tokens

    return load_tokens(path)


def _builtin_data() -> dict:
    from docforge.design import builtin_data

    return builtin_data()


def _platform_data() -> dict:
    from docforge.design import platform_data

    return platform_data()


def host() -> Host:
    """DocForge's answers: its tokens (with the active brand) and its PDF properties."""
    return Host(
        current_tokens=_current_tokens,
        load_tokens=_load_tokens,
        builtin_data=_builtin_data,
        platform_data=_platform_data,
        finalize_pdf=_finalize_pdf,
    )
