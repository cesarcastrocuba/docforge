"""The web look of the three DocForge sites: DesignForge's Handbook theme and site chrome.

DocForge does not keep a copy of the Handbook look. Each site stages DesignForge's
generators (``designforge.design``), exactly as the Handbook Hub does: the
Bootstrap defaults (``book_scss``), the token preamble, the book layout, the
reading controls, the portal layout, the web fonts and the reading scripts.
After Quarto renders, :func:`apply_chrome` writes DesignForge's site chrome
into the pages: table scrollers, the enhanced sidebar, phone bars and the
offline search index.

Only what the Handbook has no equivalent for stays in DocForge, in
``docforge.css``: the site switcher, the package colours, DocForge's caution
callout and the DocForge-only components (sample and type cards).

What this uses, so the shared web layer is known (plan decision 2):
DesignForge ``design`` (``book_scss``, ``book_theme_css``, ``book_layout_css``,
``reading_css``, ``portal_layout_css``, ``font_assets``, ``font_licenses``,
``theme_transition_js``, ``page_transition_js``, ``table_scrollers_js``,
``load_tokens``) and its packaged ``html/search-palette.js`` and
``reading-nav.js``, ``portal/metadata.html`` and ``sitechrome`` (``apply_book_site``,
``apply_portal_chrome``, ``mark_table_scrollers``, ``icon``, ``source_item``; ``DF-DEC-002``).
"""

from __future__ import annotations

import os
import re
from html import escape, unescape
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from designforge import quarto
from designforge import sitechrome as site_chrome
from designforge.sitechrome import mark_table_scrollers

EXTENSION_CSS = Path(__file__).with_name("handbook") / "docforge.css"
# The stylesheets and reading scripts, in the order the Handbook Hub includes them.
TOOLKIT_STYLES = ("design-tokens.css", "handbook.css", "reading.css", "portal.css")
# DesignForge's shared site components (DF-DEC-005): the DocForge site, and the case sites for
# their home's hero and doors (their case pages keep the look they were published with).
COMPONENTS = "components.css"
TOOLKIT_SCRIPTS = (
    "handbook-table-scrollers",
    "handbook-search-palette",
    "handbook-theme-transition",
    "handbook-page-transition",
    "handbook-reading-nav",
)
SCHEMES = quarto.SCHEMES
EXTENSION = "html/docforge.css"


def extension_css() -> str:
    """DocForge's own layer: the caution callout, package colours and DocForge components."""
    from docforge.design.handbook import callout_tokens, pack_colour_css

    caution = callout_tokens()["caution"]
    accent, tint = caution["accent"], caution["tint"]
    schemes = (
        f":root {{ --callout-caution-accent: {accent['light']}; --callout-caution-tint: {tint['light']}; }}\n"
        f"body.quarto-dark {{ --callout-caution-accent: {accent['dark']}; --callout-caution-tint: {tint['dark']}; }}\n"
        "@media (prefers-color-scheme: dark) { body:not(.quarto-light) { "
        f"--callout-caution-accent: {accent['dark']}; --callout-caution-tint: {tint['dark']}; }} }}\n"
    )
    return schemes + EXTENSION_CSS.read_text(encoding="utf-8") + pack_colour_css()


def write_theme(project: Path, theme_dir: str) -> List[Path]:
    """Write the toolkit theme, DocForge's layer, fonts and images under ``project/theme_dir``."""
    from docforge.design.portal import SOCIAL

    root = Path(project) / theme_dir
    (root / "html").mkdir(parents=True, exist_ok=True)
    written: List[Path] = []

    def write(relative: str, data) -> None:
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(data, bytes):
            target.write_bytes(data)
        else:
            target.write_text(data, encoding="utf-8")
        written.append(target)

    written.extend(quarto.write_theme(root, styles=(*TOOLKIT_STYLES, COMPONENTS)))
    write(EXTENSION, extension_css())
    # DocForge's favicon and the social images (1200x630) the metadata names.
    for image in sorted(SOCIAL.iterdir()):
        if image.suffix in {".svg", ".png"}:
            write(image.name, image.read_bytes())
    return written


def theme_format(theme_dir: str, current: str) -> Dict[str, Any]:
    """The ``format.html`` keys that load the theme :func:`write_theme` writes.

    ``current`` (``docforge``, ``hub`` or ``examples``) marks the page with its
    site, so the switcher raises it. Paths are relative to the project root.
    """
    return quarto.html_format(
        theme_dir,
        styles=(*TOOLKIT_STYLES, COMPONENTS) if current in {"docforge", "examples"} else TOOLKIT_STYLES,
        extra_css=[f"{theme_dir}/{EXTENSION}"],
        scripts=TOOLKIT_SCRIPTS,
        header=[f'<script>document.documentElement.dataset.dfSite = "{current}";</script>'],
    )


def theme_resources(theme_dir: str) -> List[str]:
    """Files Quarto must copy that no page names directly: the fonts and social images."""
    return [f"{theme_dir}/fonts/**", f"{theme_dir}/og-*.png"]


# ----------------------------------------------------------------- after render

_SITE_LINKS = re.compile(r'<div class="handbook-site-links">.*?</ul></div>', re.S)
_EMPTY_GUIDES = '<p class="handbook-guide-heading">Guides</p>'
_NAV_LIST = re.compile(r'<ul class="navbar-nav[^"]*"')
_NAV_ANCHOR = re.compile(r'<a class="nav-link[^"]*" href="([^"]+)"[^>]*>(.*?)</a>', re.S)
_SWITCHER_ICON = re.compile(r'<i class="bi [^"]*" aria-hidden="true"></i>(?=<span class="menu-text">)')


def _site_title(html: str) -> str:
    match = re.search(r'<span class="navbar-title">(.*?)</span>', html, re.S)
    return site_chrome.plain_text(match.group(1)) if match else "DocForge"


def _home_href(html: str) -> Optional[str]:
    match = re.search(r'<a class="navbar-brand" href="([^"]+)"', html)
    return match.group(1) if match else None


def _lists(html: str) -> List[Tuple[int, int, bool]]:
    """Every navbar list as (start, end, is_switcher); the switcher is Quarto's left list."""
    spans = []
    for match in _NAV_LIST.finditer(html):
        end = site_chrome._balanced(html, match.start(), "ul")  # noqa: SLF001 - toolkit helper
        if end > 0:
            spans.append((match.start(), end, "me-auto" in match.group(0)))
    return spans


def drawer_links(html: str) -> List[Tuple[str, str]]:
    """The navbar's links for the phone drawer: the site's own pages first, then the switcher.

    The toolkit reads only the first navbar list, which on a DocForge site is
    the switcher; the site's own items are in the second.
    """
    own: List[Tuple[str, str]] = []
    others: List[Tuple[str, str]] = []
    for start, end, switcher in _lists(html):
        for href, body in _NAV_ANCHOR.findall(html[start:end]):
            body = re.sub(r'<span class="(?:visually-hidden|star-count)"[^>]*>.*?</span>', "", body, flags=re.S)
            text = site_chrome.plain_text(body)
            if text and href != "#":
                (others if switcher else own).append((text, unescape(href)))
    return own + others


_MENU = re.compile(r'<a class="nav-link dropdown-toggle"[^>]*>.*?<span class="menu-text">(.*?)</span>\s*</a>\s*'
                   r'<ul class="dropdown-menu[^"]*"[^>]*>(.*?)</ul>', re.S)
_MENU_ITEM = re.compile(r'<a class="dropdown-item" href="([^"]+)"[^>]*>.*?<span class="dropdown-text">(.*?)</span>', re.S)
_PLAIN = re.compile(r'<a class="nav-link(?! dropdown-toggle)[^"]*" href="([^"]+)"[^>]*>(.*?)</a>', re.S)

Drawer = List[Tuple[str, List[Tuple[str, str]]]]


def drawer_entries(html: str) -> Drawer:
    """The navbar's entries in its order, for the phone drawer: a drop-down menu is (label, its
    links); a plain link (Examples, Source) is ("", [that link]). The drawer then reads as the
    desktop bar does (owner review, 2026-12-20)."""
    found: List[Tuple[int, str, List[Tuple[str, str]]]] = []
    for start, end, switcher in _lists(html):
        if switcher:
            continue
        segment = html[start:end]
        menus = list(_MENU.finditer(segment))
        for match in menus:
            label = site_chrome.plain_text(match.group(1))
            # A menu's headings (Get started > First steps) become groups of their own.
            parts = re.split(r'<li class="dropdown-header">(.*?)</li>', match.group(2), flags=re.S)
            for index in range(0, len(parts), 2):
                items = [(site_chrome.plain_text(t), unescape(h)) for h, t in _MENU_ITEM.findall(parts[index])]
                heading = site_chrome.plain_text(parts[index - 1]) if index else ""
                if items:
                    name = f"{label} · {heading}" if heading else label
                    found.append((start + match.start() + index, name, items))
        for match in _PLAIN.finditer(segment):
            if any(m.start() <= match.start() < m.end() for m in menus):
                continue
            body = re.sub(r'<span class="(?:visually-hidden|star-count)"[^>]*>.*?</span>', "", match.group(2), flags=re.S)
            text = site_chrome.plain_text(body)
            if text and match.group(1) != "#":
                found.append((start + match.start(), "", [(text, unescape(match.group(1)))]))
    return [(label, items) for _, label, items in sorted(found, key=lambda f: f[0])]


def drawer_menus(html: str) -> Drawer:
    """The navbar's drop-down menus only, each with its links."""
    return [entry for entry in drawer_entries(html) if entry[0]]


def _blocks(entries: Drawer) -> str:
    """The drawer's groups in order. A menu that opens on a heading (Project > Status) still gets
    its name once, above its first sub-group."""
    html, previous = [], ""
    for label, items in entries:
        menu, _, heading = label.partition(" · ")
        block = _block(label, items)
        if heading and menu != previous:
            block = block.replace("df-drawer-sub", "df-drawer-sub df-drawer-first", 1)
            block = block.replace('<p class="handbook-site-links-label">',
                                  f'<p class="handbook-site-links-label df-drawer-menu">{escape(menu)}</p>'
                                  '<p class="handbook-site-links-label">', 1)
        html.append(block)
        previous = menu
    return "".join(html)


def _block(label: str, items: List[Tuple[str, str]]) -> str:
    """One group of the drawer; a plain link has no label and keeps its icon (Source: GitHub). A
    menu's heading group ("Get started · First steps") is a sub-group under the menu's name, which
    is written once (owner review, 2026-12-21)."""
    menu, _, heading = label.partition(" · ")
    if heading:
        block = site_chrome.site_links(items, heading, icons=False)
        return block.replace('<div class="handbook-site-links">', '<div class="handbook-site-links df-drawer-sub">', 1)
    if label:
        return site_chrome.site_links(items, label, icons=False)
    return site_chrome.site_links(items, "").replace('<p class="handbook-site-links-label"></p>', "", 1)


def _is_source(entry: Tuple[str, List[Tuple[str, str]]]) -> bool:
    return not entry[0] and entry[1][0][1].startswith("https://github.com/")


def _plain_switcher(html: str) -> str:
    """The toolkit gives known words an icon (Hub gets a house); the switcher stays text only."""
    for start, end, switcher in _lists(html):
        if switcher:
            return html[:start] + _SWITCHER_ICON.sub("", html[start:end]) + html[end:]
    return html


_MARK = re.compile(
    r'<span class="handbook-nav-mark" style="--handbook-nav-mark: [^"]*" aria-hidden="true"></span>'
    r'(<span class="menu-text" id="[^"]*">)(.*?)(</span>)', re.S)


def pack_marks(html: str) -> str:
    """A sidebar section named after a package takes the package's colour, not the toolkit's cycle."""
    from docforge.packs import load_packs

    colours = {p.display_title: p.site.colour for p in load_packs() if p.site and p.site.colour}

    def recolour(match: re.Match) -> str:
        colour = colours.get(site_chrome.plain_text(match.group(2)))
        if not colour:
            return match.group(0)
        return (f'<span class="handbook-nav-mark" style="--handbook-nav-mark: {colour}" aria-hidden="true"></span>'
                + match.group(1) + match.group(2) + match.group(3))

    html = _MARK.sub(recolour, html)

    # A package nested under "Packages" has no toolkit mark: it gets one in its colour.
    def mark(match: re.Match) -> str:
        colour = colours.get(site_chrome.plain_text(match.group(3)))
        if not colour:
            return match.group(0)
        return (match.group(1) + f'<span class="handbook-nav-mark" style="--handbook-nav-mark: {colour}" aria-hidden="true"></span>'
                + match.group(2) + match.group(3) + match.group(4))

    return _NESTED.sub(mark, html)


_NESTED = re.compile(r'(<button type="button" class="sidebar-item-text sidebar-item-toggle[^"]*"[^>]*>\s*)'
                     r'(<span class="menu-text" id="[^"]*">)([^<]*)(</span>)')


def chrome_page(html: str) -> str:
    """The toolkit chrome for one rendered page; idempotent, unknown pages unchanged.

    A page with Quarto's sidebar gets the book chrome (marks, counts, read
    dots, phone bars with Back and Next). A page without one, such as a home,
    gets the portal chrome: navbar icons, the phone bar and a drawer. Either way
    the drawer lists every navbar link under the site's name.
    """
    if site_chrome.CHROME_MARKER in html:
        return html
    title = _site_title(html)
    links = drawer_links(html)
    entries = drawer_entries(html)
    # The site's own entries in the bar's order, then the source and the other sites.
    tail = [e for e in entries if _is_source(e) or e[0] == site_chrome.FAMILY_MENU]
    own = [e for e in entries if e not in tail]
    switcher = any(is_switcher for _, _, is_switcher in _lists(html))
    if 'id="quarto-sidebar"' in html and 'class="sidebar-menu-container"' in html:
        html = pack_marks(site_chrome.apply_book_chrome(html))
        # The sidebar lists the site's own sections, so the drawer opens on them; the bar's other
        # links (Source; a case site's links to DocForge) and the Forges follow under them. A link
        # the sidebar already has (Examples) is not repeated (owner review, 2026-12-20).
        listed = set(re.findall(r'<a href="([^"]+)" class="sidebar-(?:item-text sidebar-)?link', html))
        kept = [link for link in links if link[1] not in listed]
        family = [e for e in tail if e[0] == site_chrome.FAMILY_MENU]
        bottom = (site_chrome.site_links(kept, title) if kept else "") + _blocks(family)
        html = _SITE_LINKS.sub("", html, count=1)
        start = html.find('<nav id="quarto-sidebar"')
        end = site_chrome._balanced(html, start, "nav") if start >= 0 else -1  # noqa: SLF001 - toolkit helper
        if end > 0:
            close = html.rfind("</nav>", start, end)
            html = html[:close] + bottom + html[close:]
        return _plain_switcher(_source_icon(_one_title(_site_hero(html))))
    else:
        home = _home_href(html) or "index.html"
        html = site_chrome.apply_portal_chrome(html, current=None, groups=(), order=(), site=links)
        html = html.replace(_EMPTY_GUIDES, "", 1)
        # The portal bar names the Hub and links its index; here it is this site's home.
        html = html.replace('href="index.html" title="Handbook Hub">Handbook Hub</a>',
                            f'href="{home}" title="{escape(title)}">{escape(title)}</a>', 1)
    html = _SITE_LINKS.sub(lambda m: _blocks(own + tail) if entries and not switcher
                           else site_chrome.site_links(links, title), html, count=1)
    return _plain_switcher(_source_icon(_one_title(_site_hero(html))))


_DOCFORGE_SITE = 'dataset.dfSite = "docforge"'


def _site_hero(html: str) -> str:
    """On the DocForge site, a page's title block becomes DesignForge's full-width hero.

    The home draws its own hero and a sample page its own head; the case sites and the hub keep
    their published look.
    """
    # A sample page opens with its own head and breadcrumb (``df-doc-head``).
    if _DOCFORGE_SITE not in html or 'class="df-doc-head' in html:
        return html
    home = _home_href(html) or "index.html"
    match = re.search(r'<h1 class="title[^"]*">(.*?)</h1>', html, re.S)
    title = site_chrome.plain_text(match.group(1)) if match else ""
    html = site_chrome.quarto_hero(html, crumbs=[("Home", home), (title, None)] if title else [("Home", home)])
    # A page's description is its first paragraph; the hero now shows it, so the body drops the copy.
    lead = re.search(r'<p class="site-hero-lead">(.*?)</p>', html, re.S)
    body = html.find('id="quarto-document-content"')
    if lead and body >= 0:
        first = re.compile(r"\s*<p>(.*?)</p>\n?", re.S)
        start = html.find(">", body) + 1
        match = first.match(html, start)
        if match and site_chrome.plain_text(match.group(1)) == site_chrome.plain_text(lead.group(1)):
            html = html[:match.start()] + "\n" + html[match.end():]
    return html


_TITLE_BLOCK_H1 = re.compile(r'(<header id="title-block-header"[^>]*>.*?)<h1 class="title[^"]*">.*?</h1>', re.S)


def _one_title(html: str) -> str:
    """A page that draws its own title (a case hero) keeps one h1.

    With ``title-block-style: none`` Quarto still writes the title block for the
    breadcrumbs, with an empty-height ``h1``; screen readers and search engines
    would read the title twice.
    """
    if 'class="df-case-title"' not in html:
        return html
    return _TITLE_BLOCK_H1.sub(r"\1", html, count=1)


_SOURCE_TEXT = '<span class="menu-text"><span class="source-link">'


def _source_icon(html: str) -> str:
    """The GitHub mark before the navbar's Source link, as the Handbooks Hub draws it.

    The toolkit's ``navbar_icons`` decorates only the first navbar list, which on
    DocForge's sites is the site switcher; the Source link sits in the second.
    """
    if _SOURCE_TEXT not in html or 'bi-github" aria-hidden="true"></i><span class="menu-text"><span class="source-link"' in html:
        return html
    return html.replace(_SOURCE_TEXT, '<i class="bi bi-github" aria-hidden="true"></i>' + _SOURCE_TEXT, 1)


def apply_chrome(site: Path) -> int:
    """Apply the toolkit chrome to every page of a rendered site; returns pages changed."""
    site = Path(site)
    mark_table_scrollers(site)
    # As site_chrome.apply_book_site: Quarto's runtime as a classic script for pages opened
    # from disk, and the search index as a script the search palette can load there.
    runtime = site / "site_libs" / "quarto-html"
    offline = runtime / site_chrome.OFFLINE_RUNTIME
    if (runtime / "quarto.js").is_file() and not offline.exists():
        bundle = site_chrome.offline_runtime(runtime)
        if bundle is not None:
            offline.write_text(bundle, encoding="utf-8")
    if (site / "search.json").is_file():
        (site / "search-index.js").write_text(
            site_chrome.search_index_script((site / "search.json").read_text(encoding="utf-8")), encoding="utf-8"
        )
    changed = 0
    for path in sorted(site.rglob("*.html")):
        if "site_libs" in path.parts:
            continue
        html = path.read_text(encoding="utf-8")
        updated = chrome_page(html)
        if updated != html:
            path.write_text(updated, encoding="utf-8")
            changed += 1
    return changed


def post_render_dir() -> Optional[Path]:
    """The output folder Quarto names to a post-render command, if any."""
    value = os.environ.get("QUARTO_PROJECT_OUTPUT_DIR")
    return Path(value) if value else None
