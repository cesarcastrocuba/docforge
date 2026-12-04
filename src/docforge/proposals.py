"""Utilities for commercial proposals: section numbering, TOC generation, and secure fetching."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Sequence, Tuple
from urllib.parse import unquote, urlparse

from lxml import html as lxml_html

HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}


@dataclass(frozen=True)
class TocItem:
    level: int
    title: str
    anchor: str


def process_proposal_headings(html_str: str, number: bool = True) -> Tuple[str, List[TocItem]]:
    """Number HTML headings (1., 1.1., etc.) and collect TOC items with anchors."""
    if not html_str.strip():
        return html_str, []

    root = lxml_html.fragment_fromstring(html_str, create_parent="div")
    headings = [el for el in root.iter() if el.tag in HEADING_TAGS]
    if not headings:
        return html_str, []

    min_level = min(int(h.tag[1]) for h in headings)
    counters = [0] * 6
    toc_items: List[TocItem] = []

    for h in headings:
        level = int(h.tag[1]) - min_level + 1
        level = max(1, min(level, 6))
        counters[level - 1] += 1
        for j in range(level, 6):
            counters[j] = 0

        num_prefix = ".".join(str(counters[i]) for i in range(level)) + "."
        anchor = "sec_" + "_".join(str(counters[i]) for i in range(level))
        h.set("id", anchor)

        raw_text = (h.text or "").strip()
        # If the heading does not already start with numbers, prepend generated number
        if number and not re.match(r"^\d+(\.\d+)*\.?\s+", raw_text):
            if h.text:
                h.text = f"{num_prefix} {h.text.lstrip()}"
            else:
                h.text = f"{num_prefix} "

        full_title = h.text_content().strip()
        toc_items.append(TocItem(level=level, title=full_title, anchor=anchor))

    from docforge.renderers.base import restore_svg_attributes

    result_html = restore_svg_attributes(
        "".join(lxml_html.tostring(child, encoding="unicode") for child in root)
    )
    return result_html, toc_items


def parse_currency_amount(text: str) -> Optional[float]:
    """Parse a number in European (1.200,50) or English (1,200.50) format with optional currency."""
    text = text.strip()
    match = re.search(r"[\d.,]+", text)
    if not match:
        return None
    num_str = match.group(0).strip(".,")
    if not num_str:
        return None

    if "." in num_str and "," in num_str:
        if num_str.rfind(",") > num_str.rfind("."):
            # European format: 1.200,50
            clean = num_str.replace(".", "").replace(",", ".")
        else:
            # English format: 1,200.50
            clean = num_str.replace(",", "")
    elif "," in num_str:
        parts = num_str.split(",")
        if len(parts) == 2 and len(parts[1]) in (1, 2):
            # Decimal comma: 1200,50
            clean = num_str.replace(",", ".")
        elif len(parts[-1]) == 3:
            # Thousands separator comma: 1,200
            clean = num_str.replace(",", "")
        else:
            clean = num_str.replace(",", ".")
    elif "." in num_str:
        parts = num_str.split(".")
        if len(parts) == 2 and len(parts[1]) in (1, 2):
            # Decimal dot: 1200.50
            clean = num_str
        elif len(parts[-1]) == 3 and len(parts) > 1:
            # Thousands separator dot: 1.200
            clean = num_str.replace(".", "")
        else:
            clean = num_str
    else:
        clean = num_str

    try:
        return float(clean)
    except ValueError:
        return None


def get_restricted_url_fetcher_cls():
    """Lazily import WeasyPrint and return the RestrictedURLFetcher class."""
    from weasyprint.urls import FatalURLFetchingError, URLFetcher

    class RestrictedURLFetcher(URLFetcher):
        """Restricted WeasyPrint URL fetcher blocking network access and files outside project."""

        def __init__(self, allowed_roots: Sequence[Path], **kwargs) -> None:
            super().__init__(allowed_protocols=("file", "data"), **kwargs)
            from docforge.design import FONTS_DIRECTORY

            # The bundled document fonts ship with DocForge, outside any project.
            self.allowed_roots = [Path(r).resolve() for r in allowed_roots] + [FONTS_DIRECTORY.resolve()]

        def fetch(self, url: str, headers: Optional[dict] = None):
            parsed = urlparse(url)
            if parsed.scheme in ("http", "https", "ftp") or url.startswith("//"):
                raise FatalURLFetchingError(f"Network access forbidden: {url}")
            if parsed.scheme == "file" or not parsed.scheme:
                file_path = Path(unquote(parsed.path)).resolve()
                if not any(file_path == root or root in file_path.parents for root in self.allowed_roots):
                    raise FatalURLFetchingError(f"Access to path outside project forbidden: {file_path}")
            return super().fetch(url, headers)

    return RestrictedURLFetcher
