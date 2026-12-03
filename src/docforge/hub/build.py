"""Write the hub's Quarto website from the catalog (R8, R10).

``docforge hub build <hub>`` reads ``catalog/catalog.json`` and writes the
pages under ``site/`` of the hub repository; ``quarto render`` then makes the
website. The build makes no network request, and the same catalog and the same
DocForge give the same files.
"""

from __future__ import annotations

import json
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any, Dict, List

import yaml

from docforge.hub.catalog import CatalogError, check_catalog, load_catalog
from docforge.hub.reference import load_reference

SITE = "site"
GALLERY_FILE = Path(__file__).with_name("gallery.yaml")
# Quarto writes this redirect at the website root, so the bare site URL opens the
# home page; without it Quarto points the root at whichever page it found last.
ROOT_ALIAS = "../index.html"

QUARTO = """project:
  type: website
  output-dir: _site
  render:
    - "site/**/*.qmd"
  resources:
    - "site/gallery/*.svg"
    - "site/_theme/fonts/*"
    - "catalog/catalog.json"

website:
  title: "DocForge hub"
  page-navigation: true
  search: true
  navbar:
    left:
      - href: site/index.qmd
        text: Examples
        icon: folder2-open
      - href: site/types/index.qmd
        text: Document types
        icon: file-earmark-text
      - href: site/gallery/index.qmd
        text: Diagrams
        icon: diagram-3
      - href: site/guidance.qmd
        text: Guidance
        icon: book
  page-footer:
    left: "{footer}"
    right: "Pages MIT · example documents under each repository's licence"

format:
  html:
    theme:
      light: [cosmo, site/_theme/light.scss]
      dark: [darkly, site/_theme/dark.scss]
    css: site/_theme/portal.css
    toc: true
    code-overflow: wrap
"""


def docforge_version() -> str:
    try:
        return version("docforge")
    except PackageNotFoundError:
        return "unknown"


def _header(title: str, **extra: Any) -> str:
    data = {"title": title, **extra}
    return "---\n" + yaml.safe_dump(data, sort_keys=False, allow_unicode=True) + "---\n\n"


def _cell(text: Any) -> str:
    return str(text or "").replace("|", "\\|").replace("\n", " ")


def _examples_by_type(catalog: Dict[str, Any]) -> Dict[str, List[str]]:
    found: Dict[str, List[str]] = {}
    for entry in catalog.get("repositories", []):
        base = entry["site_url"].rstrip("/")
        for case in entry["cases"]:
            for document in case["documents"]:
                found.setdefault(document["type"], []).append(
                    f"[{document['title']}]({base}/site/{case['slug']}/{document['slug']}.html) "
                    f"({case['title']}, {entry['title']})"
                )
    return found


def _esc(text: Any) -> str:
    from html import escape

    return escape(str(text or ""), quote=True)


def _inline_code(text: Any) -> str:
    """Escape text for HTML and turn Markdown `code` spans into <code>."""
    import re

    return re.sub(r"`([^`]+)`", r"<code>\1</code>", _esc(text))


def _cover(kicker: str, title: str, foot: str, index: int = 1, href: str = "") -> str:
    tag = f'a href="{_esc(href)}"' if href else "div"
    end = "a" if href else "div"
    style = f' style="background: var(--df-cover-{(index - 1) % 6 + 1})"'
    return (
        f'<{tag} class="df-cover"{style}><span>{_esc(kicker)}</span><b>{_esc(title)}</b>'
        f'<span class="df-mono">{_esc(foot)}</span></{end}>'
    )


def _home(catalog: Dict[str, Any], reference: Dict[str, Any]) -> str:
    families = reference["families"]
    types = reference["types"]
    repositories = catalog.get("repositories", [])
    cases = [case for entry in repositories for case in entry["cases"]]
    documents = [document for case in cases for document in case.get("documents", [])]
    shelf_documents = documents[:3] if len(documents) >= 3 else []
    shelf = "".join(
        _cover(types.get(d["type"], {}).get("title", d["type"]), d["title"], d["type"], i)
        for i, d in enumerate(shelf_documents, 1)
    )
    stats = [(len(types), "document types"), (len(cases), "worked cases"), (len(documents), "example documents")]
    stats_html = "".join(f"<div><b>{value}</b><span>{label}</span></div>" for value, label in stats)
    present = sorted({entry["family"] for entry in repositories})
    chips = ['<button type="button" aria-pressed="true" data-family="">All families</button>'] + [
        f'<button type="button" aria-pressed="false" data-family="{_esc(name)}">{_esc(families.get(name, name))}</button>'
        for name in present
    ]
    cards = []
    for index, entry in enumerate(repositories, 1):
        count = sum(len(case.get("documents", [])) for case in entry["cases"])
        release = entry["release"]
        download = f'<a href="{_esc(entry["download"])}">Download all (zip)</a>' if entry.get("download") else ""
        cards.append(
            f'<article class="df-card" data-family="{_esc(entry["family"])}">'
            + _cover(families.get(entry["family"], entry["family"]), entry["title"], release["version"], index, entry["site_url"])
            + f'<div><h3><a href="{_esc(entry["site_url"])}">{_esc(entry["title"])}</a></h3>'
            f'<div class="df-meta">{_esc(release["version"])} · {_esc(release.get("published_at", ""))} · DocForge {_esc(entry.get("docforge", ""))}</div>'
            f'<p>{_esc(entry["summary"])}</p>'
            f'<div class="df-tags"><span class="df-tag">{len(entry["cases"])} cases</span><span class="df-tag">{count} documents</span></div>'
            f'<div class="df-links"><a class="btn btn-primary" href="{_esc(entry["site_url"])}">Open site</a>'
            + download + f'<a href="{_esc(entry["repository"])}">GitHub</a>'
            f'<a href="{_esc(release["url"])}">Release notes</a></div></div></article>'
        )
    if not cards:
        cards.append('<div class="df-empty">No example repository has been released yet.</div>')
    missing = [families[name] for name in families if name not in present]
    if repositories and missing:
        cards.append(
            f'<div class="df-empty"><b>{_esc(", ".join(missing))}</b><br>No public example yet. '
            "A family appears here when its first repository releases.</div>"
        )
    filter_js = (
        "<script>document.querySelectorAll('.df-chips button').forEach(b=>b.addEventListener('click',()=>{"
        "document.querySelectorAll('.df-chips button').forEach(o=>o.setAttribute('aria-pressed',String(o===b)));"
        "const f=b.dataset.family;document.querySelectorAll('.df-card').forEach(c=>{c.hidden=!!f&&c.dataset.family!==f;});}));</script>"
    )
    html = (
        '<section class="df-hero"><div>'
        '<p class="df-kicker">Markdown in · checked documents out</p>'
        '<h1>Architecture documents<br><span class="df-accent">that pass review first time.</span></h1>'
        '<p class="df-lead">DocForge builds architecture records, reviews, plans, CVs, proposals and decks '
        "from Markdown into Word, PDF and PowerPoint, and checks each one against the standard its type follows.</p>"
        '<div class="df-actions"><a class="btn btn-primary" href="#examples">Browse the examples</a>'
        f'<a class="btn btn-outline-primary" href="types/index.html">See all {len(types)} document types</a></div>'
        f'<div class="df-stats">{stats_html}</div></div>'
        f'<div class="df-shelf" aria-hidden="true">{shelf}</div></section>'
        '<nav class="df-band" aria-label="Start here">'
        '<a href="#examples"><b>Read an example →</b><span>Open a worked case in the browser or download every document.</span></a>'
        '<a href="types/index.html"><b>Pick a document type →</b><span>What each type answers, the standard it follows and what it checks.</span></a>'
        '<a href="gallery/index.html"><b>Draw a diagram →</b><span>C4, flows, plans and cloud diagrams from a few lines of YAML.</span></a></nav>'
        f'<h2 id="examples">Example repositories</h2><div class="df-chips" role="group" aria-label="Filter by family">{"".join(chips)}</div>'
        f'<div class="df-cards">{"".join(cards)}</div>'
        '<h2>From draft to release</h2><ol class="df-steps">'
        "<li><code>docforge new</code><b>Scaffold</b><span>The type's sections, its data file and [TODO] markers.</span></li>"
        "<li><code>docforge build</code><b>Build</b><span>Word, PDF, HTML and diagrams from one Markdown file.</span></li>"
        "<li><code>docforge validate</code><b>Check</b><span>The standard and the type's own rules, before anyone reads it.</span></li>"
        "<li><code>docforge publish</code><b>Release</b><span>Versioned files with a manifest and checksums.</span></li></ol>"
        + filter_js
    )
    return _header("DocForge hub", aliases=[ROOT_ALIAS], toc=False, **{"page-layout": "full", "body-classes": "df-portal"}) + "```{=html}\n" + html + "\n```\n"


def _types_index(reference: Dict[str, Any]) -> str:
    families = reference["families"]
    types = reference["types"]
    counts: Dict[str, int] = {}
    for item in types.values():
        counts[item["family"]] = counts.get(item["family"], 0) + 1
    chips = [f'<button type="button" aria-pressed="true" data-family="">All {len(types)}</button>'] + [
        f'<button type="button" aria-pressed="false" data-family="{_esc(name)}">{_esc(title)} {counts[name]}</button>'
        for name, title in families.items()
        if counts.get(name)
    ]
    parts = [
        '<p class="df-kicker">Catalog</p>',
        '<p class="df-lead">What each type answers, the standard it follows and the checks it runs. '
        "Open one for its sections, checks and examples.</p>",
        '<label class="df-search"><i class="bi bi-search" aria-hidden="true"></i>'
        '<span class="visually-hidden">Search document types</span>'
        '<input type="search" id="df-type-search" placeholder="Search: decision, cost, risk…"></label>',
        f'<div class="df-chips" role="group" aria-label="Filter by family">{"".join(chips)}</div>',
    ]
    for family, title in families.items():
        members = [(name, item) for name, item in types.items() if item["family"] == family]
        if not members:
            continue
        tiles = "".join(
            f'<a class="df-type" href="{_esc(name)}.html" data-family="{_esc(family)}" '
            f'data-text="{_esc((name + " " + item["title"] + " " + item["purpose"]).lower())}">'
            f'<span class="df-tag">{_esc(name)}</span><b>{_esc(item["title"])}</b>'
            f'<span class="df-purpose">{_inline_code(item["purpose"])}</span>'
            f'<span class="df-follows">{"".join("<span>" + _esc(std["name"]) + "</span>" for std in item["standards"])}</span></a>'
            for name, item in members
        )
        parts.append(f'<h2 data-family-heading="{_esc(family)}">{_esc(title)} <small class="text-muted">{len(members)}</small></h2><div class="df-grid">{tiles}</div>')
    parts.append(
        "<script>(()=>{const q=document.getElementById('df-type-search');let fam='';"
        "const apply=()=>{const t=q.value.trim().toLowerCase();document.querySelectorAll('.df-type').forEach(c=>{"
        "c.hidden=(fam&&c.dataset.family!==fam)||(t&&!c.dataset.text.includes(t));});"
        "document.querySelectorAll('[data-family-heading]').forEach(h=>{const g=h.nextElementSibling;"
        "const any=[...g.children].some(c=>!c.hidden);h.hidden=!any;g.hidden=!any;});};"
        "q.addEventListener('input',apply);document.querySelectorAll('.df-chips button').forEach(b=>b.addEventListener('click',()=>{"
        "document.querySelectorAll('.df-chips button').forEach(o=>o.setAttribute('aria-pressed',String(o===b)));fam=b.dataset.family;apply();}));})();</script>"
    )
    return _header("Document types", toc=False, **{"page-layout": "full"}) + "```{=html}\n" + "".join(parts) + "\n```\n"


def _type_page(name: str, item: Dict[str, Any], examples: List[str]) -> str:
    parts = [_header(item["title"], subtitle=f"`{name}`"), item["purpose"] + "\n\n"]
    from docforge.packs import families

    family = families().get(item["family"])
    command = f"docforge new <slug> --type {name}" if family is not None and family.new_command else None
    if command:
        parts.append(f"Start one with `{command}`.\n\n")
    if item["standards"]:
        names = [f"[{s['name']}]({s['url']})" if s.get("url") else s["name"] for s in item["standards"]]
        parts.append(
            "## Standards\n\nThe type follows "
            + ", ".join(names)
            + ". It is aligned with their structure and vocabulary; it is not a certification of conformance.\n\n"
        )
    if item["sections"]:
        rows = "\n".join(
            f"| {_cell(section['title'])} | {'yes' if section['required'] else 'no'} |" for section in item["sections"]
        )
        parts.append(f"## Sections\n\n| Section | Required |\n| --- | --- |\n{rows}\n\n")
    if item["checks"]:
        rows = "\n".join(
            f"| `{check['code']}` | {check['level']} | {_cell(check['when'])} |" for check in item["checks"]
        )
        parts.append(f"## Checks\n\n| Rule | Level | When |\n| --- | --- | --- |\n{rows}\n\n")
    parts.append(
        "## Examples\n\n"
        + ("\n".join(f"- {line}" for line in examples) if examples else "_No released example yet._")
        + "\n"
    )
    return "".join(parts)


GALLERY_FAMILIES = {
    "c4-context": "C4", "c4-container": "C4", "deployment": "C4",
    "sequence": "Flow", "dataflow": "Flow", "swimlane": "Flow",
    "capability-map": "Planning", "units": "Charts", "contrast": "Accessibility",
}


def _gallery(folder: Path) -> str:
    from docforge.diagrams.layout import build_scene
    from docforge.diagrams.model import parse_diagram
    from docforge.diagrams.svg import scene_to_svg

    cards = yaml.safe_load(GALLERY_FILE.read_text(encoding="utf-8"))["cards"]
    tiles, details, seen = [], [], []
    for card in cards:
        diagram = parse_diagram(card["source"])
        (folder / f"{card['id']}.svg").write_text(scene_to_svg(build_scene(diagram)), encoding="utf-8")
        alt = (getattr(diagram, "alt", None) or card["title"]).replace('"', "'")
        family = card.get("family") or GALLERY_FAMILIES.get(card["id"], "Other")
        if family not in seen:
            seen.append(family)
        tiles.append(
            f'<a class="df-tile" href="#{_esc(card["id"])}" data-family="{_esc(family)}">'
            f'<div class="df-thumb"><img src="{_esc(card["id"])}.svg" alt="" loading="lazy"></div>'
            f'<div class="df-name">{_esc(card["title"])} <span class="df-tag">{_esc(family)}</span></div></a>'
        )
        details.append(
            f"## {card['title']} {{#{card['id']}}}\n\n{card['feature']}\n\n"
            f":::: {{.df-split}}\n::: {{}}\n![]({card['id']}.svg){{fig-alt=\"{alt}\"}}\n:::\n"
            f"::: {{}}\n```yaml\n{card['source'].rstrip()}\n```\n:::\n::::\n\n"
        )
    chips = ['<button type="button" aria-pressed="true" data-family="">All</button>'] + [
        f'<button type="button" aria-pressed="false" data-family="{_esc(name)}">{_esc(name)}</button>' for name in seen
    ]
    script = (
        "<script>document.querySelectorAll('.df-chips button').forEach(b=>b.addEventListener('click',()=>{"
        "document.querySelectorAll('.df-chips button').forEach(o=>o.setAttribute('aria-pressed',String(o===b)));"
        "const f=b.dataset.family;document.querySelectorAll('.df-tile').forEach(t=>{t.hidden=!!f&&t.dataset.family!==f;});}));</script>"
    )
    overview = (
        '<p class="df-kicker">Diagrams as code</p>'
        '<p class="df-lead">Write a few lines of YAML in a draft; DocForge draws the diagram the same way in Word, '
        "PDF, slides and HTML, with a legend, a caption and alt text. Cloud diagrams use the vendors' official icons.</p>"
        f'<div class="df-chips" role="group" aria-label="Filter diagrams">{"".join(chips)}</div>'
        f'<div class="df-grid">{"".join(tiles)}</div>{script}'
    )
    return _header("Diagram gallery") + "```{=html}\n" + overview + "\n```\n\n" + "".join(details)


def _guidance(reference: Dict[str, Any]) -> str:
    guidance = reference.get("guidance", {})
    parts = [
        _header("Guidance"),
        "DocForge's checks follow published guidance. Each document type names the standards it "
        "follows on its [type page](types/index.qmd); this page covers the diagrams.\n\n",
        "## Vendor diagram guidance\n\n" + guidance.get("vendor", "") + "\n\n",
    ]
    terms = guidance.get("icon_terms", [])
    if terms:
        parts.append(
            "## Vendor icon terms\n\nDocForge ships no vendor icon. `docforge icons sync <pack>` "
            "downloads a pack into the user's cache after the user accepts its terms. "
            "These are the terms DocForge quotes for each pack.\n\n"
        )
        for item in terms:
            source = f" ([source]({item['source']}))" if item.get("source") else ""
            parts.append(f"### {item['title']}{source}\n\n{item['terms']}\n\n")
    return "".join(parts)


def hub_build(hub: Path, log=print) -> Dict[str, int]:
    """Write ``_quarto.yml`` and every page; refuse a catalog that fails its checks."""
    hub = Path(hub)
    catalog_path = hub / "catalog" / "catalog.json"
    reference = load_reference()
    problems = check_catalog(catalog_path, known_types=set(reference["types"]))
    if problems:
        raise CatalogError("\n".join(problems))
    catalog = load_catalog(catalog_path)
    site = hub / SITE
    (site / "types").mkdir(parents=True, exist_ok=True)
    (site / "gallery").mkdir(parents=True, exist_ok=True)
    footer = f"Built with DocForge {docforge_version()} · catalog of {catalog['updated']}"
    from docforge.design.handbook import write_quarto_theme

    write_quarto_theme(site / "_theme")
    pages = {
        hub / "_quarto.yml": QUARTO.format(footer=footer),
        site / "index.qmd": _home(catalog, reference),
        site / "types" / "index.qmd": _types_index(reference),
        site / "guidance.qmd": _guidance(reference),
        site / "gallery" / "index.qmd": _gallery(site / "gallery"),
    }
    examples = _examples_by_type(catalog)
    for name, item in reference["types"].items():
        pages[site / "types" / f"{name}.qmd"] = _type_page(name, item, examples.get(name, []))
    for path, text in pages.items():
        path.write_text(text, encoding="utf-8")
    log(f"Wrote {len(pages)} files for {len(catalog['repositories'])} repositories ({footer}).")
    return {"pages": len(pages), "repositories": len(catalog["repositories"])}


def catalog_json(path: Path) -> str:
    return json.dumps(load_catalog(path), indent=2)
