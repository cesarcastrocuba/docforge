"""The chrome every DocForge site shares: navbar with the site switcher, sidebar, footer.

The DocForge site, the hub and each example site write their ``_quarto.yml``
through :func:`quarto_config`, so the three cannot drift apart. The look itself
is the Handbook's, staged from ``handbook-toolkit`` (``docforge.design.web``);
after Quarto renders, ``docforge site chrome`` writes the toolkit's site chrome.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from html import escape
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

SITES_FILE = Path(__file__).with_name("sites.yaml")
SOCIAL = Path(__file__).with_name("social")
IMAGE_SIZE = (1200, 630)
SITE_KEYS = ("docforge", "examples")
FONT_LINKS = (
    '<a href="https://github.com/rsms/inter/blob/master/LICENSE.txt">Inter OFL</a>, '
    '<a href="https://github.com/JetBrains/JetBrainsMono/blob/master/OFL.txt">JetBrains Mono OFL</a>'
)


@lru_cache(maxsize=1)
def sites() -> Dict[str, Any]:
    """The sites from ``sites.yaml``: DocForge and the example sites."""
    return yaml.safe_load(SITES_FILE.read_text(encoding="utf-8"))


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
    """An example site's name in the switcher and the footer.

    Its package, then "examples"; its own title when another site shares the package.
    """
    from docforge.packs import load_packs

    shared = sum(1 for other in sites()["examples"] if other.get("pack") == entry.get("pack")) > 1
    if shared and entry.get("title"):
        # Several sites of one package would all read "Architecture examples".
        return entry["title"]
    titles = {p.name: p.display_title for p in load_packs()}
    return f"{titles.get(entry.get('pack', ''), entry.get('title', 'Example'))} examples"


def _pack_label(pack: str) -> str:
    """A package's examples menu: "Architecture examples"."""
    from docforge.packs import load_packs

    titles = {p.name: p.display_title for p in load_packs()}
    return f"{titles.get(pack, 'Example')} examples"


def switcher() -> List[Dict[str, Any]]:
    """The navbar's left items: DocForge, then each example site named by its package.

    With more than two example sites they go under one "Examples" menu.
    """
    data = sites()
    examples = data["examples"]
    items: List[Dict[str, Any]] = [{"text": "DocForge", "href": data["docforge"]["url"]}]
    if len(examples) <= 2:
        items += [{"text": example_label(e), "href": e["url"]} for e in examples]
    else:
        packs = {e.get("pack") for e in examples}
        # Sites of one package share a menu named after it ("Architecture examples").
        title = _pack_label(next(iter(packs))) if len(packs) == 1 else "Examples"
        items.append({"text": title, "menu": [{"text": example_label(e), "href": e["url"]} for e in examples]})
    return items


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
        return f"{escape(self.about)}<br>" + " · ".join(links)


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


def robots_txt(site_url: str) -> str:
    """Allow every crawler and name the sitemap Quarto writes."""
    return f"User-agent: *\nAllow: /\nSitemap: {site_url.rstrip('/')}/sitemap.xml\n"


def llms_txt(title: str, summary: str, sections: List[tuple]) -> str:
    """An ``llms.txt`` (llmstxt.org): a title, a one-line summary and linked sections.

    ``sections`` is ``[(heading, [(text, url, note), ...]), ...]``.
    """
    parts = [f"# {title}\n\n> {summary.strip()}\n"]
    for heading, links in sections:
        if not links:
            continue
        lines = "\n".join(f"- [{text}]({url})" + (f": {note}" if note else "") for text, url, note in links)
        parts.append(f"## {heading}\n\n{lines}\n")
    return "\n".join(parts)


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

    ``current`` is ``docforge`` or ``examples``: it highlights the
    switcher and leaves that site out of the footer links. ``nav`` are the
    site's own items, drawn right-aligned with their icons, before the source
    link.
    """
    if current not in SITE_KEYS:
        raise ValueError(f"unknown site {current!r}")
    right = list(nav)
    if repository:
        # The Handbooks Hub's own repository link: "Source" with the GitHub mark, aligned by the
        # toolkit's .source-link rules. No star count: a site build stays offline.
        from handbook_toolkit.stars import source_item

        right.append(source_item(repository, repository.removeprefix("https://github.com/"), None))
    website: Dict[str, Any] = {
        "title": title,
        "page-navigation": True,
        "search": {"location": "navbar", "type": "overlay"},
        "navbar": {"left": switcher(), "right": right},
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
        }
    )
    html.update(extra_format or {})
    config = {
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
