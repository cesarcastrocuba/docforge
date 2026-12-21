"""The home pages of the three sites, on the Handbook Hub's pattern.

The markup follows the Hub's home page (HandbookForge's portal ``index.qmd``)
and DesignForge's ``portal.css`` draws it: a hero with its copy on the left and
three fanned covers on the right, a strip of paths, and a band of features.
Only the content differs: sample, repository or case covers instead of books.
"""

from __future__ import annotations

from dataclasses import dataclass
from html import escape
from typing import Iterable, List, Optional, Sequence, Tuple

import yaml
from designforge.sitechrome import icon

# Covers differ by hue, so two cases or two repositories never look alike. Every hue keeps
# white text at a contrast of at least 4.5:1 (tests/test_portal.py checks it).
COVER_HUES = ("#1F5F8B", "#8A4B12", "#5B4A7A", "#2F6B3A", "#9B2C2C", "#0B5D5F", "#3D4F8F", "#7A3E65")


def cover_hue(index: int) -> str:
    """The hue of the cover at ``index`` (0-based), cycling through ``COVER_HUES``."""
    return COVER_HUES[index % len(COVER_HUES)]


@dataclass
class Cover:
    """One fanned cover: a kicker, a title, a foot line and its colour."""

    kicker: str
    title: str
    foot: str
    colour: Optional[str] = None


def _cover_style(colour: Optional[str]) -> str:
    # --cover names the colour for the hover ring, so it follows the cover's hue, not the site accent.
    return f' style="--cover: {_text(colour)}; background: {_text(colour)}"' if colour else ""


def shelf_card(*, href: str, kicker: str, title: str, heading: str, chips: Sequence[str], text: str,
               links: Sequence[tuple[str, str]], colour: Optional[str] = None, classes: str = "") -> str:
    """A card of the platform's Library (forge-platform ``library.html``): a book cover on the left
    (a small label, the name at its foot), then the chips, the title, one line and the links. The
    same card lists books, products, packs and example sites (owner review, 2026-12-21); cards sit
    in a ``site-shelf`` grid. The classes are generic, so the card can move to DesignForge (F2)."""
    chip_html = "".join(f'<span class="site-tag">{_text(c)}</span>' for c in chips if c)
    link_html = "".join(f'<a href="{_text(h)}">{_text(t)}</a>' for t, h in links)
    return (
        f'<article class="site-card site-book{" " + classes if classes else ""}">'
        f'<a class="site-book-cover" href="{_text(href)}"{_cover_style(colour)}>'
        f"<small>{_text(kicker)}</small><strong>{_text(title)}</strong></a>"
        f'<div class="site-book-body"><div class="site-chips">{chip_html}</div>'
        f'<h3><a href="{_text(href)}">{_text(heading)}</a></h3>'
        + (f"<p>{_text(text)}</p>" if text else "")
        + f'<div class="site-book-links">{link_html}</div></div></article>'
    )


def cover_card(*, href: str, kicker: str, title: str, foot: str, body: str, colour: Optional[str] = None,
               classes: str = "", attrs: str = "") -> str:
    """A card with a cover on the left, on the Handbook Hub's ``card.html`` pattern.

    The cover is a ``div`` inside a link, as the Hub draws it, so the page's link colour never
    reaches the cover's text. ``body`` is the HTML of the details column.
    """
    return (
        f'<article class="book df-card{" " + classes if classes else ""}"{attrs}>'
        f'<a class="cover-link" href="{_text(href)}" tabindex="-1" aria-hidden="true">'
        f'<div class="cover"{_cover_style(colour)}><span class="cover-kicker">{_text(kicker)}</span>'
        f'<span class="cover-title">{_text(title)}</span><span class="cover-foot">{_text(foot)}</span></div></a>'
        f'<div class="details">{body}</div></article>'
    )


@dataclass
class Path:
    """One entry of the paths strip under the hero."""

    href: str
    title: str
    text: str
    icon: str


def _text(value: str) -> str:
    # Newlines would end Pandoc's raw-HTML block; the HTML reader restores the entity.
    return escape(str(value), quote=True).replace("\n", "&#10;")


def front_matter(title: str, description: str = "", aliases: Sequence[str] = ()) -> str:
    """A home's YAML header: full width, no title block, no sidebar, the Hub's home class."""
    header: dict[str, object] = {"title": title}
    if description:
        header["description"] = description
    if aliases:
        header["aliases"] = list(aliases)
    header.update({"toc": False, "page-layout": "full", "sidebar": False,
                   "title-block-style": "none", "body-classes": "portal-home df-portal"})
    return "---\n" + yaml.safe_dump(header, sort_keys=False, allow_unicode=True) + "---\n\n"


def hero(*, eyebrow: str, title: str, accent: str, lede: str, actions: Sequence[Tuple[str, str]],
         facts: Sequence[Tuple[str, str]], covers: Sequence[Cover]) -> str:
    """The hero: copy, two buttons and three facts on the left; up to three covers on the right."""
    buttons = "".join(
        f'<a class="btn {"btn-primary" if index == 0 else "btn-outline-primary"}" href="{_text(href)}">{_text(text)}</a>'
        for index, (text, href) in enumerate(actions)
    )
    facts_html = "".join(f"<li><b>{_text(value)}</b>{_text(label)}</li>" for value, label in facts)
    shelf = _shelf(covers)
    return (
        '<section class="home-hero" aria-labelledby="home-title"><div class="hero-copy">'
        f'<p class="hero-eyebrow">{_text(eyebrow)}</p>'
        f'<h1 id="home-title" class="hero-title">{_text(title)} <span>{_text(accent)}</span></h1>'
        f'<p class="hero-lede">{_text(lede)}</p>'
        f'<p class="hero-actions">{buttons}</p>'
        f'<ul class="hero-facts" aria-label="At a glance">{facts_html}</ul></div>'
        f'<div class="hero-shelf" aria-hidden="true">{shelf}</div></section>'
    )


PATH_ICONS = {
    "read": '<path d="M3 5.5C5.5 4.5 8.5 4.5 12 6.5c3.5-2 6.5-2 9-1V19c-2.5-1-5.5-1-9 1-3.5-2-6.5-2-9-1z"/><path d="M12 6.5V20"/>',
    "write": '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="M13.5 6.5l4 4"/>',
    "help": '<path d="M20.5 12.5 12 21l-8.5-8.5A4.8 4.8 0 0 1 12 6a4.8 4.8 0 0 1 8.5 6.5z"/>',
    "grid": '<rect x="4" y="4" width="7" height="7" rx="1"/><rect x="13" y="4" width="7" height="7" rx="1"/>'
            '<rect x="4" y="13" width="7" height="7" rx="1"/><rect x="13" y="13" width="7" height="7" rx="1"/>',
    "download": '<path d="M12 4v11"/><path d="m7 10 5 5 5-5"/><path d="M5 20h14"/>',
    "list": '<path d="M9 6h11M9 12h11M9 18h11"/><path d="M4 6h.01M4 12h.01M4 18h.01"/>',
}


def paths(items: Iterable[Path], label: str = "Choose a path") -> str:
    """The strip of three or four paths under the hero, as the Hub draws it."""
    links = "".join(
        f'<a href="{_text(item.href)}"><svg class="path-icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
        f"{PATH_ICONS[item.icon]}</svg><span><b>{_text(item.title)}</b><small>{_text(item.text)}</small></span>"
        '<i aria-hidden="true">→</i></a>'
        for item in items
    )
    return f'<nav class="paths" aria-label="{_text(label)}">{links}</nav>'


def features(title: str, items: Sequence[Tuple[str, str, str]]) -> str:
    """The feature band: ``(toolkit icon, title, text)`` per feature."""
    cells = "".join(
        f'<li class="feature"><span class="feature-mark" aria-hidden="true">{icon(name)}</span>'
        f'<span class="feature-title">{_text(heading)}</span><span class="feature-text">{_text(text)}</span></li>'
        for name, heading, text in items
    )
    return (f'<h2 class="home-features-title">{_text(title)}</h2>'
            f'<ul class="feature-grid feature-band home-features" aria-label="{_text(title)}">{cells}</ul>')


def _shelf(covers: Sequence[Cover]) -> str:
    return "".join(
        f'<div class="shelf-book shelf-{index}"><div class="cover"'
        + _cover_style(cover.colour)
        + f'><span class="cover-kicker">{_text(cover.kicker)}</span>'
        f'<span class="cover-title">{_text(cover.title)}</span>'
        f'<span class="cover-foot">{_text(cover.foot)}</span></div></div>'
        for index, cover in enumerate(list(covers)[:3])
    )


def site_hero(*, pill: str, title: str, accent: str, lede: str, actions: Sequence[Tuple[str, str]],
              facts: Sequence[Tuple[str, str]], covers: Sequence[Cover]) -> str:
    """DesignForge's shared home hero (``site-hero``, ``DF-DEC-005``): copy on the band, covers right.

    The DocForge site and the case sites' homes use it; :func:`hero` stays for older callers.
    """
    buttons = "".join(
        f'<a class="site-btn{"" if index == 0 else " site-btn-ghost"}" href="{_text(href)}">{_text(text)}</a>'
        for index, (text, href) in enumerate(actions)
    )
    meta = "".join(f"<div><dt>{_text(label)}</dt><dd>{_text(value)}</dd></div>" for value, label in facts)
    return (
        '<section class="site-hero site-hero-home" aria-labelledby="home-title">'
        '<div class="site-hero-in site-hero-split"><div class="site-hero-text">'
        f'<span class="site-pill">{_text(pill)}</span>'
        f'<h1 id="home-title">{_text(title)} <span>{_text(accent)}</span></h1>'
        f"<p>{_text(lede)}</p>"
        f'<p class="site-actions">{buttons}</p>'
        f'<dl class="site-hero-meta" aria-label="At a glance">{meta}</dl></div>'
        f'<div class="hero-shelf" aria-hidden="true">{_shelf(covers)}</div></div></section>'
    )


@dataclass
class Door:
    """One door under the shared hero: who it is for, a title, a sentence and the link's words."""

    href: str
    who: str
    title: str
    text: str
    action: str
    icon: str


def doors(items: Sequence[Door], label: str = "Choose a path") -> str:
    """DesignForge's door cards under the hero; the middle one of an odd row is the dark card."""
    middle = len(items) // 2 if len(items) % 2 else -1
    cards = "".join(
        f'<a class="site-card site-door{" site-card-dark" if index == middle else ""}" href="{_text(item.href)}">'
        f'<span class="site-icon" aria-hidden="true">{icon(item.icon)}</span>'
        f'<span class="site-card-who">{_text(item.who)}</span><h2>{_text(item.title)}</h2>'
        f"<p>{_text(item.text)}</p>"
        f'<span class="site-card-foot">{_text(item.action)}<span aria-hidden="true">→</span></span></a>'
        for index, item in enumerate(items)
    )
    return f'<nav class="site-doors" aria-label="{_text(label)}">{cards}</nav>'


def feature_cards(eyebrow: str, title: str, items: Sequence[Tuple[str, str, str]]) -> str:
    """DesignForge's feature cards: ``(icon, title, text)`` per feature, under an eyebrow and a heading."""
    cells = "".join(
        f'<li class="site-card"><span class="site-icon" aria-hidden="true">{icon(name)}</span>'
        f"<h3>{_text(heading)}</h3><p>{_text(text)}</p></li>"
        for name, heading, text in items
    )
    return (f'<p class="site-eyebrow">{_text(eyebrow)}</p><h2>{_text(title)}</h2>'
            f'<ul class="site-cards home-features" aria-label="{_text(title)}">{cells}</ul>')


def html(block: str) -> str:
    """A raw HTML block for a Quarto page."""
    return "\n```{=html}\n" + block + "\n```\n"


def page(parts: List[str]) -> str:
    return "\n".join(part for part in parts if part)
