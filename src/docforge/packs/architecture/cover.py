"""Type-specific cover fields for the Word cover of architecture documents.

The PDF cover comes from each type's HTML template. The Word cover is drawn by the
core renderer, which lists the ``cover_meta`` pairs of the frontmatter model.
"""

from __future__ import annotations

from typing import Any, Callable, ClassVar, Dict, Optional, Tuple

# (attribute, Spanish label, English label, optional formatter)
CoverField = Tuple[str, str, str, Optional[Callable[[Any], str]]]


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        return ", ".join(str(item).strip() for item in value if str(item).strip())
    return str(value).strip()


def numbered(prefix: str) -> Callable[[Any], str]:
    """Format an integer id as ``PREFIX-0001``."""

    def format_id(value: Any) -> str:
        try:
            return f"{prefix}-{int(value):04d}"
        except (TypeError, ValueError):
            return _text(value)

    return format_id


class CoverMetaMixin:
    """Gives a fields model a ``cover_meta`` property from its ``COVER_FIELDS``."""

    COVER_FIELDS: ClassVar[Tuple[CoverField, ...]] = ()

    @property
    def cover_meta(self) -> Dict[str, str]:
        spanish = str(getattr(self, "language", "") or "").lower().startswith("es")
        pairs: Dict[str, str] = {}
        for attribute, label_es, label_en, formatter in self.COVER_FIELDS:
            value = getattr(self, attribute, None)
            if value is None or value == "" or value == []:
                continue
            shown = formatter(value) if formatter else _text(value)
            if shown:
                pairs[label_es if spanish else label_en] = shown
        return pairs
