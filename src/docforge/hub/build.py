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
    - "catalog/catalog.json"

website:
  title: "DocForge hub"
  page-navigation: true
  search: true
  navbar:
    left:
      - href: site/index.qmd
        text: Home
      - href: site/types/index.qmd
        text: Document types
      - href: site/gallery/index.qmd
        text: Diagram gallery
      - href: site/guidance.qmd
        text: Guidance
  page-footer:
    left: "{footer}"
    right: "Pages MIT · example documents under each repository's licence"

format:
  html:
    theme:
      light: [cosmo, site/_theme/light.scss]
      dark: [darkly, site/_theme/dark.scss]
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


def _home(catalog: Dict[str, Any], reference: Dict[str, Any]) -> str:
    families = reference["families"]
    counts: Dict[str, int] = {}
    for item in reference["types"].values():
        counts[item["family"]] = counts.get(item["family"], 0) + 1
    family_rows = "\n".join(
        f"| {families.get(name, name)} | {count} |" for name, count in sorted(counts.items())
    )
    repositories = catalog.get("repositories", [])
    if repositories:
        rows = "\n".join(
            f"| [{_cell(entry['title'])}]({entry['site_url']}) | {_cell(families.get(entry['family'], entry['family']))} "
            f"| {_cell(entry['summary'])} | {len(entry['cases'])} "
            f"| [{entry['release']['version']}]({entry['release']['url']}) |"
            for entry in repositories
        )
        listing = (
            "| Repository | Family | Summary | Cases | Release |\n| --- | --- | --- | ---: | --- |\n" + rows
        )
    else:
        listing = "_No example repository has been released yet._"
    return (
        _header("DocForge hub", aliases=[ROOT_ALIAS])
        + "DocForge builds Word, PDF and slide documents from Markdown, with the checks each "
        "document type needs: architecture records, reviews and plans, CVs and cover letters, "
        "proposals and decks. This hub lists the example repositories built with it and "
        "describes every document type it makes.\n\n"
        + "## Document families\n\n| Family | Types |\n| --- | ---: |\n"
        + family_rows
        + "\n\nSee [every document type](types/index.qmd), the [diagram gallery](gallery/index.qmd) "
        "and the [guidance the checks follow](guidance.qmd).\n\n"
        + "## Example repositories\n\n"
        + listing
        + "\n"
    )


def _types_index(reference: Dict[str, Any]) -> str:
    families = reference["families"]
    parts = [_header("Document types")]
    for family in families:
        members = [(name, item) for name, item in reference["types"].items() if item["family"] == family]
        if not members:
            continue
        rows = "\n".join(
            f"| [{_cell(item['title'])}]({name}.qmd) | `{name}` | {_cell(', '.join(s['name'] for s in item['standards']))} |"
            for name, item in members
        )
        parts.append(f"## {families[family]}\n\n| Type | Name | Follows |\n| --- | --- | --- |\n{rows}\n\n")
    return "".join(parts)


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


def _gallery(folder: Path) -> str:
    from docforge.diagrams.layout import build_scene
    from docforge.diagrams.model import parse_diagram
    from docforge.diagrams.svg import scene_to_svg

    cards = yaml.safe_load(GALLERY_FILE.read_text(encoding="utf-8"))["cards"]
    parts = [_header("Diagram gallery"), "Each card shows one diagram feature: the YAML you write in a draft, and the drawing DocForge makes from it.\n\n"]
    for card in cards:
        diagram = parse_diagram(card["source"])
        (folder / f"{card['id']}.svg").write_text(scene_to_svg(build_scene(diagram)), encoding="utf-8")
        alt = (getattr(diagram, "alt", None) or card["title"]).replace('"', "'")
        parts.append(
            f"## {card['title']}\n\n{card['feature']}\n\n"
            f"![]({card['id']}.svg){{fig-alt=\"{alt}\"}}\n\n"
            f"```yaml\n{card['source'].rstrip()}\n```\n\n"
        )
    return "".join(parts)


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
