"""The shape of an icon id: ``<pack>/<name>``.

Kept in its own module so the diagram model, the icon catalogue and the
validation helpers can share one definition without importing each other.
"""

from __future__ import annotations

ICON_ID_PATTERN = r"^[a-z0-9-]+/[a-z0-9-]+$"
"""Lower-case pack and name, each ``[a-z0-9-]``, joined by one slash."""

ICON_FIELD_PATTERN = r"^(?:none|[a-z0-9-]+/[a-z0-9-]+)$"
"""An icon field: an id, or ``none`` to opt one element out of a theme."""
