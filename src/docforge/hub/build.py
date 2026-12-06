"""Write the hub's Quarto website from the catalog (R8, R10).

``docforge hub build <hub>`` reads ``catalog/catalog.json`` and writes the
catalog page under ``site/`` of the hub repository; ``quarto render`` then makes
the website. The hub is only the catalog, grouped by package: document types,
diagrams and guidance live on the DocForge site. The build makes no network request, and the same catalog and the same
DocForge give the same files.
"""

from __future__ import annotations

import json
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any, Dict, Optional

import yaml

from docforge.hub.catalog import CatalogError, check_catalog, load_catalog
from docforge.hub.reference import load_reference
from docforge.design.portal import Footer, licence_fact, llms_txt, quarto_config, sites, write_root_files

SITE = "site"
# Quarto writes this redirect at the website root, so the bare site URL opens the
# home page; without it Quarto points the root at whichever page it found last.
# The catalog used to live at site/index.html; that address now redirects to the root.
ROOT_ALIAS = "site/index.html"

def docforge_version() -> str:
    try:
        return version("docforge")
    except PackageNotFoundError:
        return "unknown"


def _header(title: str, **extra: Any) -> str:
    data = {"title": title, **extra}
    return "---\n" + yaml.safe_dump(data, sort_keys=False, allow_unicode=True) + "---\n\n"


def _esc(text: Any) -> str:
    from html import escape

    return escape(str(text or ""), quote=True)


def _inline_code(text: Any) -> str:
    """Escape text for HTML and turn Markdown `code` spans into <code>."""
    import re

    return re.sub(r"`([^`]+)`", r"<code>\1</code>", _esc(text))




def _packs_by_family() -> Dict[str, Any]:
    """The pack behind each repository family: its name, display title and page."""
    from docforge.packs import load_packs

    return {pack.family.id: pack for pack in load_packs() if pack.family is not None}


def _licence(text: str) -> str:
    return {"CC-BY-SA-4.0": "CC BY-SA 4.0", "MIT": "MIT"}.get(text, text)


def _card(entry: Dict[str, Any], pack_name: str, family_title: str, index: int = 0,
          spine: Optional[str] = None) -> str:
    from docforge.design.home import cover_card, cover_hue

    release = entry["release"]
    count = sum(len(case.get("documents", [])) for case in entry["cases"])
    links = []
    if entry.get("download"):
        links.append(f'<a href="{_esc(entry["download"])}">Download all (zip)</a>')
    links.append(f'<a href="{_esc(entry["repository"])}">GitHub</a>')
    links.append(f'<a href="{_esc(release["url"])}">Release notes</a>')
    types = sorted({d["type"] for case in entry["cases"] for d in case.get("documents", [])})
    tags = "".join(f'<span class="df-tag">{_esc(t)}</span>' for t in types)
    text = " ".join([entry["title"], entry["summary"], *types]).lower()
    body = (
        f'<h3><a href="{_esc(entry["site_url"])}">{_esc(entry["title"])}</a></h3>'
        f'<div class="df-meta">{_esc(release["version"])} · {_esc(release.get("published_at", ""))} · '
        f'DocForge {_esc(entry.get("docforge", ""))} · {_esc(_licence(entry.get("licence", "")))}</div>'
        f"<p>{_esc(entry['summary'])}</p>"
        f'<div class="df-tags">{tags}</div>'
        f'<div class="df-links">{"".join(links)}<span class="df-meta">{len(entry["cases"])} cases · {count} documents</span></div>'
    )
    return cover_card(
        href=entry["site_url"], kicker=family_title, title=entry["title"], foot=release["version"], body=body,
        colour=cover_hue(index), spine=spine, classes=f"df-pack-{pack_name}",
        attrs=f' data-family="{_esc(entry["family"])}" data-text="{_esc(text)}"',
    )


# The Handbooks Hub shows its search box from this many entries (TOOLS_MIN_BOOKS).
try:
    from handbook_toolkit.portal_markup import TOOLS_MIN_BOOKS as SEARCH_MIN_REPOSITORIES
except ImportError:  # pragma: no cover - the toolkit is a dependency
    SEARCH_MIN_REPOSITORIES = 6


def _home(catalog: Dict[str, Any]) -> str:
    repositories = catalog.get("repositories", [])
    packs = _packs_by_family()
    docforge_url = sites()["docforge"]["url"].rstrip("/")
    documents = sum(len(c.get("documents", [])) for e in repositories for c in e["cases"])
    stats = [(len(repositories), "repositories" if len(repositories) != 1 else "repository"),
             (documents, "documents"), (docforge_version(), "DocForge")]
    stats_html = "".join(f"<div><b>{_esc(v)}</b><span>{_esc(label)}</span></div>" for v, label in stats)
    present = [family for family in packs if any(e["family"] == family for e in repositories)]
    chips = ['<button type="button" aria-pressed="true" data-family="">All packages</button>'] + [
        f'<button type="button" aria-pressed="false" data-family="{_esc(f)}">'
        f'{_esc(packs[f].display_title)} · {sum(1 for e in repositories if e["family"] == f)}</button>'
        for f in present
    ]
    sections = []
    for family in present:
        pack = packs[family]
        members = [e for e in repositories if e["family"] == family]
        spine = pack.site.colour if pack.site else None
        cards = "".join(_card(e, pack.name, pack.display_title, repositories.index(e), spine) for e in members)
        sections.append(
            f'<section class="df-pack-{_esc(pack.name)}" data-family-section="{_esc(family)}">'
            f'<div class="df-family"><h3 id="{_esc(family)}">{_esc(pack.display_title)}</h3>'
            f'<span class="df-count">{len(members)} {"repository" if len(members) == 1 else "repositories"}</span>'
            f'<a class="df-about" href="{_esc(docforge_url)}/packs/{_esc(pack.name)}/index.html">'
            f"What the {_esc(pack.display_title)} package does →</a></div>"
            f'<div class="df-cards">{cards}</div></section>'
        )
    if not repositories:
        sections.append('<div class="df-empty">No example repository has been released yet.</div>')
    from docforge.packs import load_packs

    without = [p.display_title for p in load_packs() if not (p.family and p.family.id in present)]
    note = ""
    if without:
        names = ", ".join(without[:-1]) + (" and " + without[-1] if len(without) > 1 else without[0])
        note = (
            f'\n\n::: {{.callout-note title="{names}"}}\n'
            "No worked-case repository yet. Their samples, one per document type, are on each "
            f"[package page of the DocForge site]({docforge_url}/concepts/packages.html).\n:::\n"
        )
    script = (
        "<script>(()=>{const q=document.getElementById('df-repo-search');let fam='';"
        "const apply=()=>{const t=((q&&q.value)||'').trim().toLowerCase();"
        "document.querySelectorAll('.df-card').forEach(c=>{c.hidden=(fam&&c.dataset.family!==fam)||(t&&!c.dataset.text.includes(t));});"
        "document.querySelectorAll('[data-family-section]').forEach(s=>{s.hidden=![...s.querySelectorAll('.df-card')].some(c=>!c.hidden);});};"
        "if(q)q.addEventListener('input',apply);document.querySelectorAll('.df-chips button').forEach(b=>b.addEventListener('click',()=>{"
        "document.querySelectorAll('.df-chips button').forEach(o=>o.setAttribute('aria-pressed',String(o===b)));fam=b.dataset.family;apply();}));})();</script>"
    )
    from docforge.design.home import Cover, Path as Route, features, front_matter, hero, paths

    from docforge.design.home import cover_hue

    covers = []
    for entry in repositories:
        pack = packs.get(entry["family"])
        spine = pack.site.colour if pack and pack.site else None
        family = pack.display_title if pack else entry["family"]
        covers.append(Cover(family, entry["title"], f"Release {entry['release']['version']}",
                            cover_hue(len(covers)), spine))
        # With few repositories, the first one's cases fill the shelf.
        for case in entry["cases"]:
            if len(repositories) + len(covers) > 3:
                break
            covers.append(Cover(family, case["title"], f"{len(case.get('documents', []))} documents",
                                cover_hue(len(covers)), spine))
    top = hero(
        eyebrow="Catalog · built with DocForge",
        title="Worked documents,",
        accent="released as repositories.",
        lede="Each repository owns its sources, its releases and its licence. The hub lists the latest "
        "release of each one, grouped by the DocForge package it uses.",
        actions=[("Browse the catalog", "#catalog"), ("Add a repository", "#add-a-repository")],
        facts=[(str(v), label) for v, label in stats],
        covers=covers[:3],
    )
    routes = paths([
        Route("#catalog", "Read", "Open a repository's site: every case and document as a web page", "read"),
        Route("#add-a-repository", "Publish one", "Create a repository, release it and add it here", "write"),
        Route(f"{docforge_url}/concepts/packages.html", "Pick a package", "What each DocForge package writes", "grid"),
    ])
    # As on the Handbooks Hub, a search box only once the catalog is long enough to need one.
    search = (
        '<label class="df-search"><i class="bi bi-search" aria-hidden="true"></i>'
        '<span class="visually-hidden">Search repositories</span>'
        '<input type="search" id="df-repo-search" placeholder="Search repositories"></label>'
        if len(repositories) >= SEARCH_MIN_REPOSITORIES else ""
    )
    toolbar = (
        '<div class="df-toolbar"><div class="df-chips" role="group" aria-label="Filter by package">'
        f'{"".join(chips)}</div>{search}</div>'
    )
    band = features("What a repository gives", [
        ("editions", "Every document as a page", "Each document reads on the site; Word, PDF and PowerPoint are downloads."),
        ("check", "Built and checked", "Every document is built and validated by the release workflow."),
        ("shield", "Verified releases", "A manifest and SHA-256 checksums for every file of a release."),
        ("door", "Open", "Documents under CC BY-SA 4.0, build files under MIT."),
    ])
    body = (
        "```{=html}\n" + top + routes + "\n```\n\n## Catalog {#catalog}\n\n```{=html}\n" + toolbar
        + "".join(sections) + script + "\n```" + note
    )
    add = (
        "\n\n## Add a repository {#add-a-repository}\n\nA repository joins the catalog once it publishes a release:\n\n"
        "```bash\ndocforge init-repo my-examples --pack architecture\n"
        "docforge hub add catalog-entry.json --repository … --site-url … --version v1.0.0\n```\n"
    )
    header = front_matter("DocForge Hub", HUB_DESCRIPTION, aliases=[ROOT_ALIAS])
    return header + body + add + "\n```{=html}\n" + band + "\n```\n"


def hub_config(hub: Path, catalog: Dict[str, Any]) -> str:
    """The hub's ``_quarto.yml``, through the shared portal template."""
    data = sites()
    docforge_url = data["docforge"]["url"].rstrip("/")
    facts = [f"Catalog of {catalog.get('updated', '')}", f"DocForge {docforge_version()}"]
    licence = licence_fact(hub, "Pages")
    if licence:
        facts.append(licence)
    facts.append("Each repository under its own licence")
    return quarto_config(
        current="hub",
        title="DocForge Hub",
        render=["index.qmd"],
        resources=["catalog/catalog.json"],
        nav=[
            {"text": "Catalog", "href": "index.qmd", "icon": "grid"},
            {"text": "Packages", "href": f"{docforge_url}/concepts/packages.html", "icon": "boxes"},
            {"text": "Document types", "href": f"{docforge_url}/types/index.html", "icon": "file-earmark-text"},
        ],
        footer=Footer("DocForge Hub: the catalog of repositories built with DocForge.", facts,
                      data["hub"]["repository"]),
        repository=data["hub"]["repository"],
        site_url=data["hub"]["url"],
        description=HUB_DESCRIPTION,
    )


HUB_DESCRIPTION = "The catalog of repositories built with DocForge, grouped by package, each with its latest release."


def hub_llms(catalog: Dict[str, Any]) -> str:
    """The hub's llms.txt: every listed repository's site and release."""
    links = [
        (
            entry["title"],
            entry["site_url"],
            f"{entry['summary']} Release {entry['release']['version']}, built with DocForge {entry.get('docforge', '')}.",
        )
        for entry in catalog.get("repositories", [])
    ]
    docforge = sites()["docforge"]
    return llms_txt(
        "DocForge Hub",
        HUB_DESCRIPTION,
        [("Repositories", links), ("Optional", [("DocForge", docforge["url"], "the tool, its packages and document types")])],
    )


def hub_build(hub: Path, log=print) -> Dict[str, int]:
    """Write ``_quarto.yml`` and the catalog page; refuse a catalog that fails its checks."""
    hub = Path(hub)
    catalog_path = hub / "catalog" / "catalog.json"
    reference = load_reference()
    problems = check_catalog(catalog_path, known_types=set(reference["types"]))
    if problems:
        raise CatalogError("\n".join(problems))
    catalog = load_catalog(catalog_path)
    site = hub / SITE
    site.mkdir(parents=True, exist_ok=True)
    from docforge.design.web import write_theme

    write_theme(hub, "site/_theme")
    pages = {hub / "_quarto.yml": hub_config(hub, catalog), hub / "index.qmd": _home(catalog)}
    write_root_files(hub, sites()["hub"]["url"], hub_llms(catalog))
    for path, text in pages.items():
        path.write_text(text, encoding="utf-8")
    log(f"Wrote the catalog of {len(catalog['repositories'])} repositories (DocForge {docforge_version()}).")
    return {"pages": len(pages), "repositories": len(catalog["repositories"])}


def catalog_json(path: Path) -> str:
    return json.dumps(load_catalog(path), indent=2)
