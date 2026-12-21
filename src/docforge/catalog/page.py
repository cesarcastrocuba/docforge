"""The DocForge site's Examples page, from the catalog of example repositories.

``catalog/catalog.json`` in the DocForge repository lists every released
example repository (``docforge catalog add``). The page groups them by the
pack their documents belong to and names each site after it, "Architecture
examples", so a reader knows which documents a site shows. The build makes no
network request.
"""

from __future__ import annotations

import re
from html import escape
from importlib.metadata import PackageNotFoundError, version
from typing import Any, Dict

import yaml

CATALOG = "catalog/catalog.json"
DESCRIPTION = "Worked cases built with DocForge, one site per pack: each case's documents as web pages and downloads."


def docforge_version() -> str:
    try:
        return version("docforge")
    except PackageNotFoundError:
        return "unknown"


def _esc(text: Any) -> str:
    return escape(str(text or ""), quote=True)


def _licence(text: str) -> str:
    return {"CC-BY-SA-4.0": "CC BY-SA 4.0", "MIT": "MIT"}.get(text, text)


def _packs_by_family() -> Dict[str, Any]:
    """The pack behind each repository family."""
    from docforge.packs import load_packs

    return {pack.family.id: pack for pack in load_packs() if pack.family is not None}


def site_label(pack_title: str) -> str:
    """What an example site is called on the DocForge sites: its pack, then "examples"."""
    return f"{pack_title} examples"


def _cover_title(title: str) -> str:
    """The short name on a small cover: "DocForge enterprise architecture examples" is
    "Enterprise architecture"."""
    short = re.sub(r"^DocForge\s+|\s+examples$", "", str(title), flags=re.I).strip() or str(title)
    return short[:1].upper() + short[1:]


def _card(entry: Dict[str, Any], pack, index: int, depth: str) -> str:
    """An example site as a compact card ("ficha"), as the platform's Library and the pack cards:
    a small cover, chips, title, one line and the links (owner review, 2026-12-20). The cases and
    their document types are on the site itself."""
    from docforge.design.home import cover_card, cover_hue

    release = entry["release"]
    count = sum(len(case.get("documents", [])) for case in entry["cases"])
    cases = len(entry["cases"])
    chips = [release["version"], f"{cases} {'case' if cases == 1 else 'cases'}",
             f"{count} {'document' if count == 1 else 'documents'}", _licence(entry.get("licence", ""))]
    links = [f'<a href="{_esc(entry["site_url"])}">Open the site</a>']
    if entry.get("download"):
        links.append(f'<a href="{_esc(entry["download"])}">Download (zip)</a>')
    links.append(f'<a href="{_esc(entry["repository"])}">GitHub</a>')
    # Inside the card, not beside the section title (owner review, round 3).
    links.append(f'<a href="{depth}packs/{_esc(pack.name)}/index.html">The {_esc(pack.display_title)} pack</a>')
    body = (
        f'<div class="df-chips">{"".join(f"<span>{_esc(c)}</span>" for c in chips if c)}</div>'
        f'<h3><a href="{_esc(entry["site_url"])}">{_esc(entry["title"])}</a></h3>'
        f"<p>{_esc(entry['summary'])}</p>"
        f'<div class="df-links">{"".join(links)}</div>'
    )
    return cover_card(
        href=entry["site_url"], kicker="Examples", title=_cover_title(entry["title"]),
        foot=release["version"], body=body, colour=cover_hue(index), classes=f"df-pack-{pack.name} df-ficha",
    )


def examples_page(catalog: Dict[str, Any], depth: str = "") -> str:
    """The Examples page: one section per pack that has an example site."""
    from docforge.packs import load_packs

    repositories = catalog.get("repositories", [])
    packs = _packs_by_family()
    present = [family for family in packs if any(e["family"] == family for e in repositories)]
    parts = [
        "Worked cases live in their own repositories, one per pack, each with its own site: every "
        "document of a case reads as a web page, and its Word, PDF and PowerPoint files are downloads. "
        "Each document type shows its sample on its own page; see [Document types](types/index.qmd)."
    ]
    for family in present:
        pack = packs[family]
        members = [e for e in repositories if e["family"] == family]
        cards = "".join(_card(e, pack, repositories.index(e), depth) for e in members)
        parts.append(f"## {site_label(pack.display_title)} {{#{_esc(pack.name)}}}\n\n"
                     f"```{{=html}}\n<div class=\"df-cards df-cards-3\">{cards}</div>\n```")
    if not repositories:
        parts.append("No example site has been released yet.")
    without = [p.display_title for p in load_packs() if not (p.family and p.family.id in present)]
    if without:
        names = ", ".join(without[:-1]) + (" and " + without[-1] if len(without) > 1 else without[0])
        parts.append(f"## Other packs {{#other}}\n\n{names}: no example site yet. Their samples, one per "
                     "document type, are on each pack's page.")
    parts.append(
        "## Add an example site {#add}\n\nCreate a repository for one pack, release it, then list the "
        "release in DocForge's catalog:\n\n```bash\ndocforge init-repo my-examples --pack architecture\n"
        "docforge catalog add catalog-entry.json --repository … --site-url … --version v1.0.0\n```\n\n"
        "See [Example sites](guides/example-sites.md)."
    )
    header = yaml.safe_dump({"title": "Examples", "description": DESCRIPTION}, sort_keys=False, allow_unicode=True)
    return "---\n" + header + "---\n\n" + "\n\n".join(parts) + "\n"
