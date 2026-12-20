"""The page components of the docs pages: metadata line and edit links."""

from __future__ import annotations

from docforge.docsite import pagetools
from docforge.docsite.samples import REPO


def test_reading_time_counts_prose_not_code():
    prose = "word " * 400
    assert pagetools.reading_minutes(prose) == 2
    assert pagetools.reading_minutes(prose + "```\n" + "code " * 4000 + "\n```") == 2
    assert pagetools.reading_minutes("short") == 1


def test_the_metadata_line_links_the_pages_markdown():
    html = pagetools.page_meta("docs/glossary.md", "word " * 600, "2026-12-20")
    raw = "https://raw.githubusercontent.com/cesarcastrocuba/docforge/main/docs/glossary.md"
    assert "Updated 2026-12-20" in html and "3 min read" in html
    assert f'data-src="{raw}"' in html and f'href="{raw}"' in html and "addEventListener" in html
    assert "Updated" not in pagetools.page_meta("docs/glossary.md", "x", None)


def test_the_edit_links_point_at_the_source_on_github():
    html = pagetools.page_tools("docs/glossary.md", "Glossary & terms")
    assert 'href="https://github.com/cesarcastrocuba/docforge/edit/main/docs/glossary.md"' in html
    assert 'href="https://github.com/cesarcastrocuba/docforge/blob/main/docs/glossary.md"' in html
    assert "issues/new?title=Docs%3A%20Glossary%20%26%20terms" in html


def test_last_changed_reads_git():
    date = pagetools.last_changed(REPO, "pyproject.toml")
    assert date is None or len(date) == 10
    assert pagetools.last_changed(REPO, "no/such/file.md") is None
