"""Small adapter over M1's clean-delivery API.

The initiative package only needs ``share_copy``. Importing it lazily keeps this
unit working on a branch where ``docforge.delivery`` does not exist yet.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Optional


class DeliveryUnavailable(RuntimeError):
    """The clean-delivery API is not installed on this branch."""


def is_available() -> bool:
    """Whether M1's ``docforge.delivery`` module can be imported here."""
    import importlib.util

    return importlib.util.find_spec("docforge.delivery") is not None


def share_copy(
    source: Path,
    output: Path,
    *,
    author: str,
    title: str,
    date: datetime,
    language: Optional[str] = None,
    keep_notes: bool = False,
) -> Any:
    """Call M1's ``share_copy`` and return its ``ShareReport``."""
    try:
        from docforge.delivery import share_copy as clean_copy
    except ImportError as error:
        raise DeliveryUnavailable(
            "Clean delivery is not available in this installation (docforge.delivery "
            "is missing). Update DocForge or publish without --share."
        ) from error
    return clean_copy(
        source,
        output,
        author=author,
        title=title,
        date=date,
        language=language,
        keep_notes=keep_notes,
    )
