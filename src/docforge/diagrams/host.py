"""The only door from the diagram package into the rest of DocForge.

Every other module under ``docforge/diagrams/`` imports from ``docforge.diagrams``
only; what the package still needs from its host comes through here, so the
coupling is one short list (``tests/test_diagrams_boundary.py`` keeps it that way).
That list is what a future standalone diagram package must be given by its
caller: the design tokens (the active set, the built-in set, the platform layer)
and a way to give a PDF honest, reproducible properties.
"""

from __future__ import annotations

from datetime import datetime

from docforge.design import builtin_data, current_tokens, load_tokens, platform_data

__all__ = [
    "builtin_data",
    "current_tokens",
    "finalize_pdf",
    "load_tokens",
    "platform_data",
]


def finalize_pdf(path, *, title: str, author: str, date: datetime) -> int:
    """No tool name and a fixed date in a diagram PDF, as in the document PDFs."""
    from docforge.renderers.package_meta import finalize_pdf as finalize

    return finalize(path, title=title, author=author, date=date)
