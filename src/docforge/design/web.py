"""The web look of the DocForge sites: the common template of the forge sites, plus DocForge's layer.

The template lives in DesignForge (``designforge.quartosite``, ``DF-DEC-014``): the Handbook
stylesheets, the site components and ``quartosite.css``, the chrome written after render (book and
portal chrome, the phone drawer that repeats the top bar) and the page parts. DocForge keeps only
what is its own, in ``docforge.css``: the caution callout, the package colours, the DocForge
components (sample, type, phase and case cards) and, here, the package colours of the sidebar
(:func:`pack_marks`), the hero of its docs pages and the single title of a case page.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from designforge import quarto, quartosite
from designforge import sitechrome as site_chrome
from designforge.quartosite import (  # noqa: F401 - the drawer, re-exported for DocForge's callers
    _source_icon,
    drawer_block,
    drawer_blocks,
    drawer_entries,
    drawer_links,
)

EXTENSION_CSS = Path(__file__).with_name("handbook") / "docforge.css"
# The Handbook Hub's own stylesheets, for the hub's switcher pages (no template components).
TOOLKIT_STYLES = ("design-tokens.css", "handbook.css", "reading.css", "portal.css")
SCRIPTS = quartosite.SCRIPTS
SCHEMES = quarto.SCHEMES
LAYER = "docforge.css"
EXTENSION = f"html/{LAYER}"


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
    """Write the template's theme, DocForge's layer, favicon and social images under ``project/theme_dir``."""
    from docforge.design.portal import SOCIAL

    images = [image for image in sorted(SOCIAL.iterdir()) if image.suffix in {".svg", ".png"}]
    return quartosite.write_theme(Path(project) / theme_dir, layer=extension_css(), layer_name=LAYER, images=images)


def theme_format(theme_dir: str, current: str) -> Dict[str, Any]:
    """The ``format.html`` keys that load the theme :func:`write_theme` writes.

    ``current`` (``docforge``, ``hub`` or ``examples``) marks the page with its site. Paths are
    relative to the project root.
    """
    header = [f'<script>document.documentElement.dataset.dfSite = "{current}";</script>']
    styles = quartosite.STYLES if current in {"docforge", "examples"} else TOOLKIT_STYLES
    return quartosite.theme_format(theme_dir, layer_name=LAYER, styles=styles, header=header)


def theme_resources(theme_dir: str) -> List[str]:
    """Files Quarto must copy that no page names directly: the fonts and social images."""
    return quartosite.theme_resources(theme_dir)


# ----------------------------------------------------------------- after render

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


_DOCFORGE_SITE = 'dataset.dfSite = "docforge"'


def _docforge_hero(html: str) -> bool:
    """On the DocForge site a docs page's title becomes the hero; the home draws its own, a sample
    page has its own head (``df-doc-head``), and the case sites and the hub keep their look."""
    return _DOCFORGE_SITE in html and 'class="df-doc-head' not in html


def _site_hero(html: str) -> str:
    """A docs page of the DocForge site with the template's hero; any other page unchanged."""
    return quartosite.page_hero(html) if _docforge_hero(html) else html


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


def chrome_page(html: str) -> str:
    """The template's chrome for one rendered page, with DocForge's package colours, the hero of
    its docs pages and the single title of a case page; idempotent."""
    return quartosite.chrome_page(html, marks=pack_marks, hero=_docforge_hero, finish=_one_title)


def drawer_menus(html: str) -> quartosite.Drawer:
    """The navbar's drop-down menus only, each with its links."""
    return [entry for entry in drawer_entries(html) if entry[0]]


def apply_chrome(site: Path) -> int:
    """Apply the template's chrome to every page of a rendered site; returns pages changed."""
    return quartosite.apply_chrome(site, marks=pack_marks, hero=_docforge_hero, finish=_one_title)


def post_render_dir() -> Optional[Path]:
    """The output folder Quarto names to a post-render command, if any."""
    value = os.environ.get("QUARTO_PROJECT_OUTPUT_DIR")
    return Path(value) if value else None
