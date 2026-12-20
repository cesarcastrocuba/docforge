"""The chrome every DocForge site shares: navbar, sidebar, footer.

The DocForge site, the hub and each example site write their ``_quarto.yml``
through :func:`quarto_config`, so the three cannot drift apart. The look itself
is the Handbook's, staged from ``designforge`` (``docforge.design.web``);
after Quarto renders, ``docforge site chrome`` writes DesignForge's site chrome.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from html import escape
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml
from coreforge.site import robots_txt
from designforge import sitechrome as site_chrome

SOCIAL = Path(__file__).with_name("social")
IMAGE_SIZE = (1200, 630)
SITE_KEYS = ("docforge", "examples")
FONT_LINKS = (
    '<a href="https://github.com/rsms/inter/blob/master/LICENSE.txt">Inter OFL</a>, '
    '<a href="https://github.com/JetBrains/JetBrainsMono/blob/master/OFL.txt">JetBrains Mono OFL</a>'
)


@lru_cache(maxsize=1)
def sites() -> Dict[str, Any]:
    """DocForge's site and the example (case) sites, from CoreForge's packaged registry.

    The registry lists every repository once (``coreforge.repos.packaged_registry``); a case site
    carries its ``pack`` and ``read_branch`` there, so DocForge keeps no list of addresses.
    """
    from coreforge.repos import packaged_registry

    registry = packaged_registry()

    def entry(name: str) -> Dict[str, str]:
        repo = registry.get(name)
        found = {"name": repo.name, "title": repo.title, "url": str(repo.site),
                 "repository": registry.repository(repo.name)}
        for key in ("pack", "read_branch"):
            value = getattr(repo, key)
            if value:
                found[key] = value
        return found

    examples = [entry(repo.name) for repo in registry.repos if repo.kind == "cases" and repo.active and repo.site]
    return {"docforge": entry("docforge"), "examples": examples}


def example_sites(pack: Optional[str] = None) -> List[Dict[str, str]]:
    """The example sites, optionally only those of one package."""
    return [entry for entry in sites()["examples"] if pack is None or entry.get("pack") == pack]


def type_page(doc_type: str) -> str:
    """The type's page on the DocForge site, relative to its root: ``packs/<pack>/types/<type>.html``."""
    from docforge.packs import load_packs

    pack = next((p.name for p in load_packs() if doc_type in p.doc_types), "generic")
    return f"packs/{pack}/types/{doc_type}.html"


def type_url(doc_type: str) -> str:
    """The type's page on the published DocForge site."""
    return f"{sites()['docforge']['url'].rstrip('/')}/{type_page(doc_type)}"


def example_label(entry: Dict[str, str]) -> str:
    """An example site's name in the footer and on the Examples page.

    Its package, then "examples"; its own title when another site shares the package.
    """
    from docforge.packs import load_packs

    shared = sum(1 for other in sites()["examples"] if other.get("pack") == entry.get("pack")) > 1
    if shared and entry.get("title"):
        # Several sites of one package would all read "Architecture examples".
        return entry["title"]
    titles = {p.name: p.display_title for p in load_packs()}
    return f"{titles.get(entry.get('pack', ''), entry.get('title', 'Example'))} examples"


def project_menu(repository: str) -> Dict[str, Any]:
    """The Project menu of the common top bar: releases, contributing and security."""
    base = repository.rstrip("/")
    return {
        "text": "Project",
        "icon": "journal-text",
        "menu": [
            {"text": "Releases", "href": f"{base}/releases", "icon": "tag"},
            {"text": "Contributing", "href": "contributing.md", "icon": "people"},
            {"text": "Security", "href": f"{base}/blob/main/SECURITY.md", "icon": "shield-check"},
        ],
    }


def site_links(current: str) -> List[Dict[str, Any]]:
    """The navbar's links to the other DocForge sites, drawn on the right with the site's own items.

    DocForge's own site has the common top bar (Forge Platform ``PLAT-DEC-012``, DesignForge
    ``DF-DEC-009``): a Project menu and the Forges menu, every site of the family. An example site
    keeps its own look: it links DocForge, that Examples page and the Forge Platform home
    (``PLAT-DEC-006``), so a reader can reach the tool and the other example sites without a site
    switcher (owner review, 2026-12-09).
    """
    title, href = site_chrome.PLATFORM_LINK
    platform = {"text": title, "href": href, "icon": "signpost-split"}
    if current == "docforge":
        return [project_menu(sites()["docforge"]["repository"]), site_chrome.family_menu()]
    url = sites()["docforge"]["url"].rstrip("/")
    return [
        {"text": "More examples", "href": f"{url}/examples.html", "icon": "collection"},
        {"text": "DocForge", "href": f"{url}/", "icon": "hammer"},
        platform,
    ]


@dataclass
class Footer:
    """The two centred footer lines of the Handbook portal."""

    about: str
    facts: List[str] = field(default_factory=list)
    repository: str = ""

    def html(self, current: str) -> str:
        data = sites()
        links = list(self.facts)
        links.append(f"Fonts: {FONT_LINKS}")
        if self.repository:
            links.append(f'<a href="{escape(self.repository)}">Source</a>')
            links.append(f'<a href="{escape(self.repository)}/issues">Report an issue</a>')
        if current != "docforge":
            links.append(f'<a href="{escape(data["docforge"]["url"])}">DocForge</a>')
        if current != "examples":
            links += [f'<a href="{escape(e["url"])}">{escape(example_label(e))}</a>' for e in data["examples"]]
        # The bold first line is the forges' common footer lead (DesignForge DF-DEC-003); DocForge's
        # own site ends with the family line (DF-DEC-009).
        family = site_chrome.family_footer(data["docforge"]["url"]) if current == "docforge" else ""
        return f'<strong class="footer-lead">{escape(self.about)}</strong><br>' + " · ".join(links) + family


def licence_fact(repo: Path, label: str = "Licence") -> Optional[str]:
    """``"Licence: MIT"`` (or CC BY-SA) read from the repository's licence file; None without one."""
    for name in ("LICENSE", "LICENSE.md", "LICENCE"):
        path = Path(repo) / name
        if path.is_file():
            head = path.read_text(encoding="utf-8", errors="replace")[:400]
            if "MIT License" in head:
                return f"{label}: MIT"
            if "Attribution-ShareAlike 4.0" in head:
                return f"{label}: CC BY-SA 4.0"
            return f"{label}: see {name}"
    return None


def write_root_files(folder: Path, site_url: str, llms: str) -> List[Path]:
    """``robots.txt`` and ``llms.txt`` at the project root; ``quarto_config`` lists them as resources."""
    folder = Path(folder)
    robots, guide = folder / "robots.txt", folder / "llms.txt"
    robots.write_text(robots_txt(site_url), encoding="utf-8")
    guide.write_text(llms, encoding="utf-8")
    return [robots, guide]


def quarto_config(
    *,
    current: str,
    title: str,
    render: List[str],
    resources: List[str],
    nav: List[Dict[str, Any]],
    footer: Footer,
    repository: str = "",
    sidebar: Optional[Any] = None,
    theme_dir: str = "site/_theme",
    extra_format: Optional[Dict[str, Any]] = None,
    site_url: str = "",
    description: str = "",
) -> str:
    """A whole ``_quarto.yml`` for one of the three sites.

    ``current`` is ``docforge`` or ``examples``: an example site gets links to
    DocForge (:func:`site_links`), and the footer leaves the current site out.
    ``nav`` are the site's own items, drawn right-aligned with their icons,
    before the source link. The brand on the left is the site's title.
    """
    if current not in SITE_KEYS:
        raise ValueError(f"unknown site {current!r}")
    right = list(nav) + site_links(current)
    if repository:
        # The Handbooks Hub's own repository link: "Source" with the GitHub mark, aligned by the
        # toolkit's .source-link rules. No star count: a site build stays offline.
        from designforge.sitechrome import source_item

        right.append(source_item(repository))
    website: Dict[str, Any] = {
        "title": title,
        "page-navigation": True,
        "search": {"location": "navbar", "type": "overlay"},
        "navbar": {"right": right, **({"pinned": True} if current == "docforge" else {})},
        "page-footer": {"center": footer.html(current)},
        "favicon": f"{theme_dir}/favicon.svg",
    }
    # Search engines and link previews: canonical URLs and the sitemap need site-url.
    if site_url:
        website["site-url"] = site_url
    if description:
        website["description"] = description
    image = f"{theme_dir}/og-{current}.png"
    alt = f"{title}: {description}" if description else title
    website["open-graph"] = {
        "image": image,
        "image-alt": alt,
        "image-width": IMAGE_SIZE[0],
        "image-height": IMAGE_SIZE[1],
        "site-name": title,
    }
    website["twitter-card"] = {"card-style": "summary_large_image", "image": image, "image-alt": alt}
    if sidebar is not None:
        website["sidebar"] = sidebar
    from docforge.design.web import theme_format, theme_resources

    html: Dict[str, Any] = theme_format(theme_dir, current)
    html.update(
        {
            "toc": True,
            "canonical-url": bool(site_url),
            "code-overflow": "scroll",
            "fig-cap-location": "bottom",
            "tbl-cap-location": "bottom",
            # Quarto's default mermaid theme follows the Bootstrap colours: dark boxes with blue text.
            "mermaid": {"theme": "neutral"},
        }
    )
    html.update(extra_format or {})
    config: dict[str, Any] = {
        "project": {
            "type": "website",
            "output-dir": "_site",
            "render": render,
            "resources": [*theme_resources(theme_dir), "robots.txt", "llms.txt", *resources],
            # The toolkit's site chrome, written into the rendered pages (docforge site chrome).
            "post-render": ["docforge site chrome"],
        },
        "website": website,
        "format": {"html": html},
    }
    if description:
        # Project metadata: every page without its own description gets the site's.
        config["description"] = description
    return yaml.safe_dump(config, sort_keys=False, allow_unicode=True, width=120)
