"""HTML structure and search-engine checks for a rendered DocForge site.

The three sites (DocForge, the hub, an example repository) share one page
structure, and this checks it on the rendered ``_site`` folder:

- the page names its language (``<html lang>``) and has a ``<title>``;
- the content has exactly one ``h1``, the page title in Quarto's title block,
  and its headings never skip a level (``h2`` then ``h4``);
- a subtitle, when there is one, is the title block's ``p.subtitle``, not a
  heading;
- the page has a meta description of at most 160 characters, a canonical URL
  and an Open Graph title (when the site has a ``site-url``);
- every image has an ``alt`` attribute.

Redirect pages (Quarto ``aliases``), the 404 page, the HTML downloads and DesignForge's viewer
(a folder with ``viewer.json``) are skipped.
"""

from __future__ import annotations

from pathlib import Path
from typing import List

from lxml import html as lxml_html

DESCRIPTION_MAX = 160
_HEADINGS = ("h1", "h2", "h3", "h4", "h5", "h6")


def _content(tree):
    """The page's own content: Quarto's ``main``, without the sidebar or navbar."""
    found = tree.xpath('//main[@id="quarto-document-content"]') or tree.xpath("//main")
    return found[0] if found else tree


def _visible_headings(main) -> List:
    out = []
    for element in main.iter(*_HEADINGS):
        # Tab labels and screen-reader-only headings are not part of the outline.
        hidden = element.xpath('ancestor-or-self::*[contains(concat(" ", @class, " "), " visually-hidden ")]')
        if not hidden:
            out.append(element)
    return out


def audit_page(text: str, name: str = "", canonical: bool = True) -> List[str]:
    """Problems in one rendered page; an empty list when it is sound."""
    tree = lxml_html.fromstring(text)
    # Quarto's alias pages redirect with a meta refresh or a short script.
    if tree.xpath('//meta[@http-equiv="refresh"]') or "var redirects = " in text:
        return []
    problems: List[str] = []

    def add(message: str) -> None:
        problems.append(f"{name}: {message}" if name else message)

    root = tree.getroottree().getroot()
    if not (root.get("lang") or "").strip():
        add("<html> has no lang")
    title = tree.xpath("//head/title")
    if not title or not (title[0].text_content() or "").strip():
        add("no <title>")
    description = tree.xpath('//head/meta[@name="description"]/@content')
    if not description or not description[0].strip():
        add("no meta description")
    elif len(description[0].strip()) > DESCRIPTION_MAX:
        add(f"meta description is {len(description[0].strip())} characters (at most {DESCRIPTION_MAX})")
    if canonical:
        if not tree.xpath('//head/link[@rel="canonical"]/@href'):
            add("no canonical URL")
        if not tree.xpath('//head/meta[@property="og:title"]/@content'):
            add("no og:title")

    main = _content(tree)
    # DesignForge's full-width hero (DF-DEC-005) carries the page title above Quarto's columns.
    hero = tree.xpath('//section[contains(concat(" ", @class, " "), " site-hero ")]')
    outside = hero and not hero[0].xpath('ancestor::*[@id="quarto-document-content"]')
    headings = (_visible_headings(hero[0]) if outside else []) + _visible_headings(main)
    ones = [h for h in headings if h.tag == "h1"]
    if len(ones) != 1:
        add(f"{len(ones)} h1 headings (one, the page title)")
    elif not ones[0].xpath('ancestor::*[@id="title-block-header"] | self::*[contains(@class, "title")]'
                           ' | ancestor::section[contains(concat(" ", @class, " "), " site-hero ")]'):
        add("the h1 is not the page title")
    previous = 1
    for heading in headings:
        level = int(heading.tag[1])
        if level > previous + 1:
            label = " ".join(heading.text_content().split())[:60]
            add(f"{heading.tag} '{label}' follows h{previous}: a level is skipped")
        previous = level
    for subtitle in main.xpath('.//*[@id="title-block-header"]//*[contains(@class, "subtitle")]'):
        if subtitle.tag in _HEADINGS:
            add("the subtitle is a heading, not a paragraph")
    for image in tree.xpath("//body//img[not(@alt)]"):
        add(f"image {image.get('src', '')[:60]} has no alt")
    return problems


def audit_site(site: Path, canonical: bool = True) -> List[str]:
    """Problems in every page of a rendered site folder."""
    problems: List[str] = []
    for path in sorted(Path(site).rglob("*.html")):
        relative = path.relative_to(site).as_posix()
        # Downloads are documents a reader saves, checked by ``docforge validate``, not site pages.
        if (relative == "404.html" or relative.startswith(("site_libs/", "search")) or "_files/" in relative
                or "/downloads/" in f"/{relative}"):
            continue
        # DesignForge's viewer (a deck, cards or a quiz beside ``viewer.json``) is a component the
        # site embeds and links, built and checked by DesignForge, not a page of the site's outline.
        if (path.parent / "viewer.json").is_file():
            continue
        problems.extend(audit_page(path.read_text(encoding="utf-8", errors="replace"), relative, canonical))
    return problems
