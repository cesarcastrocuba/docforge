"""Search metadata Quarto leaves out of the DocForge sites, written after Quarto renders.

Quarto writes the title, ``meta name="description"``, the canonical link, the Open Graph title,
description, site name and image, and the Twitter Card from ``_quarto.yml``
(:func:`docforge.design.portal.quarto_config`). It does not write ``og:url``, ``og:type`` or
Schema.org JSON-LD, and its sitemap ``lastmod`` is the time of the render, not of the content.
:func:`apply_seo` completes both with CoreForge (``coreforge.site``, ``CF-DEC-005``), as the
Handbook Hub portal does:

- every page gets ``og:url``, ``og:type`` and JSON-LD: ``WebSite`` on the home page and a
  ``BreadcrumbList`` (site, page) elsewhere; nothing a page already has is replaced;
- each sitemap URL gets the date of the last commit that changed the files the page comes from.
  The site builder lists them in ``_lastmod.json`` at the project root (page path in the site to
  paths relative to the project, :func:`write_lastmod_sources`); a page it does not list gets no
  ``lastmod`` rather than the build time.

``docforge site chrome`` (the post-render step of every DocForge site) runs it.
"""

from __future__ import annotations

import json
import re
import subprocess
from html import unescape
from pathlib import Path
from typing import Callable, Dict, List, Mapping, Optional, Sequence

import yaml
from coreforge.site import (
    add_head_metadata,
    breadcrumb_ld,
    canonical_url,
    is_redirect,
    site_root,
    stamp_sitemap,
    website_ld,
)

LASTMOD_FILE = "_lastmod.json"
SKIPPED = ("site_libs/",)
NOT_FOUND = "404.html"
"""The page GitHub Pages serves for a missing address: no canonical URL, not in the sitemap."""
_TITLE = re.compile(r"<title>(.*?)</title>", re.IGNORECASE | re.DOTALL)


def write_lastmod_sources(project: Path, sources: Mapping[str, Sequence[str]]) -> Path:
    """Write ``_lastmod.json``: each page (``site/x.html``) and the files that date it."""

    target = Path(project) / LASTMOD_FILE
    data = {page: sorted(set(paths)) for page, paths in sorted(sources.items()) if paths}
    target.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return target


def _read_sources(project: Path) -> Dict[str, List[str]]:
    path = project / LASTMOD_FILE
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {str(page): [str(item) for item in paths] for page, paths in data.items()}


def git_lastmod(project: Path, sources: Mapping[str, Sequence[str]]) -> Callable[[str], Optional[str]]:
    """``lastmod`` for :func:`coreforge.site.stamp_sitemap`: the last commit date of a page's sources."""

    def lastmod(relative: str) -> Optional[str]:
        paths = sources.get(relative)
        if not paths:
            return None
        result = subprocess.run(
            ["git", "-C", str(project), "log", "-1", "--format=%cs", "--", *paths],
            capture_output=True,
            text=True,
            check=False,
        )
        return result.stdout.strip() or None

    return lastmod


def _page_title(markup: str, site_title: str) -> str:
    match = _TITLE.search(markup)
    title = unescape(re.sub(r"\s+", " ", match.group(1))).strip() if match else ""
    for separator in (" – ", " - ", " | "):
        suffix = separator + site_title
        if site_title and title.endswith(suffix):
            title = title[: -len(suffix)].strip()
    return title or site_title


def site_settings(project: Path) -> Dict[str, str]:
    """``site-url``, ``title`` and ``description`` of a Quarto website project."""

    config = yaml.safe_load((project / "_quarto.yml").read_text(encoding="utf-8")) or {}
    website = config.get("website") or {}
    return {
        "url": str(website.get("site-url") or ""),
        "title": str(website.get("title") or ""),
        "description": str(website.get("description") or config.get("description") or ""),
    }


def apply_seo(site: Path, project: Optional[Path] = None) -> int:
    """Add og:url/og:type and JSON-LD to every page and date the sitemap; return pages changed.

    ``project`` is the Quarto project folder (default: the rendered site's parent). A site
    without ``site-url`` has no canonical URLs and is left as it is.
    """

    site = Path(site)
    project = Path(project) if project is not None else site.parent
    if not (project / "_quarto.yml").is_file():
        return 0
    settings = site_settings(project)
    if not settings["url"]:
        return 0
    url, title = site_root(settings["url"]), settings["title"]
    changed = 0
    for path in sorted(site.rglob("*.html")):
        relative = path.relative_to(site).as_posix()
        if relative.startswith(SKIPPED) or relative == NOT_FOUND:
            continue
        markup = path.read_text(encoding="utf-8")
        page = canonical_url(markup)
        if page is None or is_redirect(markup):
            continue
        if relative == "index.html":
            json_ld = [website_ld(title, url, settings["description"])]
        else:
            json_ld = [breadcrumb_ld([(title, url), (_page_title(markup, title), page)])]
        updated = add_head_metadata(markup, canonical=page, json_ld=json_ld)
        if updated != markup:
            path.write_text(updated, encoding="utf-8")
            changed += 1
    if (site / "sitemap.xml").is_file():
        stamp_sitemap(
            site,
            site_url=url,
            lastmod=git_lastmod(project, _read_sources(project)),
            add_missing=False,
        )
        _drop_from_sitemap(site / "sitemap.xml", url + NOT_FOUND)
    return changed


def _drop_from_sitemap(path: Path, loc: str) -> None:
    """Remove one URL (the 404 page, which Quarto lists) from a sitemap; keep the file otherwise."""
    from xml.etree import ElementTree

    namespace = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
    tree = ElementTree.parse(path)
    root = tree.getroot()
    gone = [entry for entry in root.findall(f"{namespace}url") if entry.findtext(f"{namespace}loc") == loc]
    if not gone:
        return
    for entry in gone:
        root.remove(entry)
    ElementTree.register_namespace("", namespace[1:-1])
    ElementTree.indent(tree)
    tree.write(path, encoding="utf-8", xml_declaration=True)
