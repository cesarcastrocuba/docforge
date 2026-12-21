"""The page parts of the DocForge site's docs pages, from the common template of the forge sites.

Above the body, the metadata line (when the page last changed, how long it takes to read, *Copy
page* and *View as Markdown*); below it, *Edit this page*, *View source* and *Report an issue*.
The markup is DesignForge's (``designforge.quartosite``, ``DF-DEC-014``); every value is read
from this repository at build time.
"""

from __future__ import annotations

from typing import Optional

from designforge.quartosite import last_changed, reading_minutes  # noqa: F401 - used by the site build
from designforge.quartosite import page_meta as _page_meta
from designforge.quartosite import page_tools as _page_tools

from docforge.design.portal import sites

OWNER_REPO = "cesarcastrocuba/docforge"
RAW = f"https://raw.githubusercontent.com/{OWNER_REPO}/main/"


def page_meta(source: str, markdown: str, updated: Optional[str]) -> str:
    """The metadata line under a docs page's title. ``source`` is the path in the repository."""
    return _page_meta(RAW + source, markdown, updated)


def page_tools(source: str, title: str) -> str:
    """Edit, view and report links at the end of a docs page."""
    return _page_tools(sites()["docforge"]["repository"], source, title)
