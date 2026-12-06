"""The web look of the three DocForge sites, taken from ``handbook-toolkit``.

DocForge does not keep a copy of the Handbook look. Each site stages the
toolkit's own generators, exactly as the Handbook Hub does
(``handbook_toolkit.portal_quarto.stage_theme``): the Bootstrap defaults
(``design.book_scss``), the token preamble, the book layout, the reading
controls, the portal layout, the web fonts and the reading scripts. After
Quarto renders, :func:`apply_chrome` writes the toolkit's site chrome into the
pages: table scrollers, the enhanced sidebar, phone bars and the offline search
index.

Only what the Handbook has no equivalent for stays in DocForge, in
``docforge.css``: the site switcher, the package colours, DocForge's caution
callout and the DocForge-only components (sample and type cards).

Toolkit modules this uses, so the shared web layer is known (plan decision 2):
``design`` (``book_scss``, ``book_theme_css``, ``book_layout_css``,
``reading_css``, ``portal_layout_css``, ``font_assets``, ``font_licenses``,
``theme_transition_js``, ``page_transition_js``, ``table_scrollers_js``,
``load_tokens``), ``site_chrome`` (``apply_book_site``, ``apply_portal_chrome``)
and ``reading_site.mark_table_scrollers``, plus the packaged
``render_data/html/search-palette.js``, ``reading-nav.js`` and
``render_data/portal/metadata.html``.
"""

from __future__ import annotations

import os
import re
from html import escape, unescape
from importlib.resources import files
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from handbook_toolkit import design as toolkit
from handbook_toolkit import site_chrome
from handbook_toolkit.reading_site import mark_table_scrollers

EXTENSION_CSS = Path(__file__).with_name("handbook") / "docforge.css"
TOOLKIT_STYLES = (
    ("html/design-tokens.css", toolkit.book_theme_css),
    ("html/handbook.css", toolkit.book_layout_css),
    ("html/reading.css", toolkit.reading_css),
    ("html/portal.css", toolkit.portal_layout_css),
)
# The reading scripts, in the order the Handbook Hub includes them.
TOOLKIT_SCRIPTS = (
    ("handbook-table-scrollers", lambda: toolkit.table_scrollers_js()),
    ("handbook-search-palette", lambda: _resource("render_data/html/search-palette.js")),
    ("handbook-theme-transition", lambda: toolkit.theme_transition_js()),
    ("handbook-page-transition", lambda: toolkit.page_transition_js()),
    ("handbook-reading-nav", lambda: _resource("render_data/html/reading-nav.js")),
)
SCHEMES = ("light", "dark")
EXTENSION = "html/docforge.css"


def _resource(relative: str) -> str:
    return files("handbook_toolkit").joinpath(relative).read_text(encoding="utf-8")


def toolkit_version() -> str:
    try:
        from importlib.metadata import version

        return version("handbook-toolkit")
    except Exception:  # noqa: BLE001 - a source tree without metadata
        return "unknown"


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

    for relative, generate in TOOLKIT_STYLES:
        write(relative, generate())
    write(EXTENSION, extension_css())
    for scheme in SCHEMES:
        write(f"handbook-{scheme}.scss", toolkit.book_scss(scheme))
    # design-tokens.css names the fonts as ../fonts/<family>/<file>.
    for relative, data in {**toolkit.font_assets(), **toolkit.font_licenses()}.items():
        write(f"fonts/{relative}", data)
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
    canvas = toolkit.load_tokens()["color"]["canvas"]
    metadata = (
        _resource("render_data/portal/metadata.html")
        .replace("{{light-canvas}}", canvas["light"])
        .replace("{{dark-canvas}}", canvas["dark"])
    )
    return {
        "theme": {scheme: ["cosmo", f"{theme_dir}/handbook-{scheme}.scss"] for scheme in SCHEMES},
        "css": [f"{theme_dir}/{relative}" for relative, _ in TOOLKIT_STYLES] + [f"{theme_dir}/{EXTENSION}"],
        "respect-user-color-scheme": True,
        "include-in-header": [
            {"text": metadata},
            {"text": f'<script>document.documentElement.dataset.dfSite = "{current}";</script>'},
        ],
        "include-after-body": [
            {"text": f'<script id="{script_id}">{source()}</script>'} for script_id, source in TOOLKIT_SCRIPTS
        ],
    }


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
    if 'id="quarto-sidebar"' in html and 'class="sidebar-menu-container"' in html:
        html = pack_marks(site_chrome.apply_book_chrome(html))
    else:
        home = _home_href(html) or "index.html"
        html = site_chrome.apply_portal_chrome(html, current=None, groups=(), order=(), site=links)
        html = html.replace(_EMPTY_GUIDES, "", 1)
        # The portal bar names the Hub and links its index; here it is this site's home.
        html = html.replace('href="index.html" title="Handbook Hub">Handbook Hub</a>',
                            f'href="{home}" title="{escape(title)}">{escape(title)}</a>', 1)
    html = _SITE_LINKS.sub(lambda m: site_chrome.site_links(links, title), html, count=1)
    return _plain_switcher(_source_icon(_one_title(html)))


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
