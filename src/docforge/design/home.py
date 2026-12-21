"""The home pages of the DocForge sites, on the Handbook Hub's pattern.

The common template's parts (the Library card, the home hero, doors, feature cards) come from
DesignForge (``designforge.quartosite``, ``DF-DEC-014``); the older Hub-style hero, paths and
cover cards stay here for the case sites, which keep the look they were published with.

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
from designforge.quartosite import (  # noqa: F401 - the template's parts, used by DocForge's pages
    COVER_HUES,
    Cover,
    Door,
    cover_hue,
    doors,
    feature_cards,
    shelf_card,
    site_hero,
)
from designforge.quartosite import hero_covers as _shelf
from designforge.sitechrome import icon


def _cover_style(colour: Optional[str]) -> str:
    # --cover names the colour for the hover ring, so it follows the cover's hue, not the site accent.
    return f' style="--cover: {_text(colour)}; background: {_text(colour)}"' if colour else ""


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
    covers_html = _shelf(covers)
    return (
        '<section class="home-hero" aria-labelledby="home-title"><div class="hero-copy">'
        f'<p class="hero-eyebrow">{_text(eyebrow)}</p>'
        f'<h1 id="home-title" class="hero-title">{_text(title)} <span>{_text(accent)}</span></h1>'
        f'<p class="hero-lede">{_text(lede)}</p>'
        f'<p class="hero-actions">{buttons}</p>'
        f'<ul class="hero-facts" aria-label="At a glance">{facts_html}</ul></div>'
        f'<div class="hero-shelf" aria-hidden="true">{covers_html}</div></section>'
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


def html(block: str) -> str:
    """A raw HTML block for a Quarto page."""
    return "\n```{=html}\n" + block + "\n```\n"


def page(parts: List[str]) -> str:
    return "\n".join(part for part in parts if part)
