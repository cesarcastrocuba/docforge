"""The page components of the DocForge site's docs pages (the common template of the forge sites).

Above the body, a metadata line: when the page last changed (the last commit of its source) and
how long it takes to read, with *Copy page* and *View as Markdown*. Below it, *Edit this page*,
*View source* and *Report an issue*. Every value is read from the repository at build time.
"""

from __future__ import annotations

import re
import subprocess
from html import escape
from pathlib import Path
from typing import Optional
from urllib.parse import quote

from docforge.design.portal import sites

WORDS_PER_MINUTE = 200
OWNER_REPO = "cesarcastrocuba/docforge"
RAW = f"https://raw.githubusercontent.com/{OWNER_REPO}/main/"


def last_changed(repo: Path, path: str) -> Optional[str]:
    """The date of the last commit that changed ``path`` (YYYY-MM-DD); None outside Git."""
    try:
        result = subprocess.run(["git", "-C", str(repo), "log", "-1", "--format=%cs", "--", path],
                                capture_output=True, text=True, check=False, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    date = result.stdout.strip()
    return date if re.fullmatch(r"\d{4}-\d{2}-\d{2}", date) else None


def reading_minutes(markdown: str) -> int:
    """Minutes to read the page's prose, code blocks left out, at 200 words a minute."""
    prose = re.sub(r"```.*?```", "", markdown, flags=re.S)
    words = len(re.findall(r"[A-Za-z0-9][\w'-]*", prose))
    return max(1, round(words / WORDS_PER_MINUTE))


# One small script per page: Copy page fetches the page's Markdown and copies it.
COPY_SCRIPT = (
    "<script>document.querySelectorAll('.df-copy-page').forEach(b=>b.addEventListener('click',async()=>{"
    "const label=b.textContent;try{const r=await fetch(b.dataset.src);"
    "await navigator.clipboard.writeText(await r.text());b.textContent='Copied'}"
    "catch(e){b.textContent='Copy failed'}setTimeout(()=>{b.textContent=label},2000)}))</script>"
)


def page_meta(source: str, markdown: str, updated: Optional[str]) -> str:
    """The metadata line under a docs page's title. ``source`` is the path in the repository."""
    raw = RAW + source
    parts = []
    if updated:
        parts.append(f'<span><i class="bi bi-calendar3" aria-hidden="true"></i> Updated {escape(updated)}</span>')
    parts.append(f'<span><i class="bi bi-clock" aria-hidden="true"></i> {reading_minutes(markdown)} min read</span>')
    parts.append(f'<button type="button" class="df-copy-page" data-src="{escape(raw)}">'
                 '<i class="bi bi-clipboard" aria-hidden="true"></i> Copy page</button>')
    parts.append(f'<a href="{escape(raw)}"><i class="bi bi-markdown" aria-hidden="true"></i> View as Markdown</a>')
    return f'<div class="df-pagemeta">{"".join(parts)}</div>{COPY_SCRIPT}'


def page_tools(source: str, title: str) -> str:
    """Edit, view and report links at the end of a docs page."""
    repository = sites()["docforge"]["repository"].rstrip("/")
    issue = f"{repository}/issues/new?title={quote('Docs: ' + title)}"
    links = [
        (f"{repository}/edit/main/{source}", "pencil-square", "Edit this page"),
        (f"{repository}/blob/main/{source}", "file-earmark-code", "View source"),
        (issue, "exclamation-circle", "Report an issue"),
    ]
    items = "".join(f'<a href="{escape(href)}"><i class="bi bi-{icon}" aria-hidden="true"></i> {label}</a>'
                    for href, icon, label in links)
    return f'<div class="df-pagetools">{items}</div>'
