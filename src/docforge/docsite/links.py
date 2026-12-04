"""Links on the DocForge site: docs pages stay relative, other repository files go to GitHub."""

from __future__ import annotations

import posixpath
import re
from typing import Callable, Optional

from docforge.design.portal import sites

LINK = re.compile(r"(?<!!)\[([^\]\n]*)\]\(([^)\s]+)\)")


def github_url(path: str) -> str:
    """The file's URL on GitHub's ``main`` branch."""
    base = sites()["docforge"]["repository"].rstrip("/")
    kind = "tree" if path.endswith("/") or "." not in posixpath.basename(path) else "blob"
    return f"{base}/{kind}/main/{path.strip('/')}"


def rewrite(text: str, page: str, published: Callable[[str], Optional[str]]) -> str:
    """Rewrite the relative links of the docs page ``page`` (a path under docs/).

    ``published(docs_path)`` returns the site path a docs page is published at,
    or None when it is not published. A link into the repository outside docs/
    becomes its GitHub URL; a link to an unpublished docs page does too.
    """

    def fix(match: re.Match) -> str:
        label, href = match.group(1), match.group(2)
        if re.match(r"^[a-z][a-z0-9+.-]*:", href) or href.startswith("#"):
            return match.group(0)
        target, _, anchor = href.partition("#")
        resolved = posixpath.normpath(posixpath.join("docs", posixpath.dirname(page), target))
        if resolved.startswith("docs/"):
            site = published(resolved[len("docs/"):])
            if site is not None:
                here = posixpath.dirname(published(page) or page)
                new = posixpath.relpath(site, here or ".")
                return f"[{label}]({new}{'#' + anchor if anchor else ''})"
        if resolved.startswith(".."):
            return match.group(0)
        return f"[{label}]({github_url(resolved)}{'#' + anchor if anchor else ''})"

    out, fence = [], False
    for line in text.splitlines(keepends=True):
        if line.lstrip().startswith(("```", "~~~")):
            fence = not fence
        out.append(line if fence else LINK.sub(fix, line))
    return "".join(out)
