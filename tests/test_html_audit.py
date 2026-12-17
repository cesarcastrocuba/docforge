"""The HTML structure and search metadata checks of a rendered site (owner review, 2026-12-06)."""

from docforge.design.html_audit import audit_page, audit_site
from docforge.renderers.text_exports import page_headings

HEAD = ('<head><title>T</title><meta name="description" content="A page.">'
        '<link rel="canonical" href="https://x/a.html"><meta property="og:title" content="T"></head>')


def _page(main: str, lang: str = "en", head: str = HEAD) -> str:
    return (f'<!DOCTYPE html><html lang="{lang}">{head}<body><nav><h2>Menu</h2></nav>'
            f'<main id="quarto-document-content"><header id="title-block-header">'
            f'<h1 class="title">T</h1><p class="subtitle lead">Sub</p></header>{main}</main></body></html>')


def test_a_sound_page_has_no_problems():
    assert audit_page(_page("<h2>A</h2><h3>B</h3><h2>C</h2><img src='a.png' alt='A'>")) == []


def test_a_second_h1_and_a_skipped_level_are_found():
    problems = audit_page(_page("<h1>Section</h1><h3>Deep</h3>"), "p.html")
    assert "p.html: 2 h1 headings (one, the page title)" in problems
    assert any("h3 'Deep' follows h1" in p for p in problems)


def test_metadata_lang_and_alt_are_required():
    problems = audit_page(_page("<img src='a.png'>", lang="", head="<head><title>T</title></head>"))
    assert set(problems) == {"<html> has no lang", "no meta description", "no canonical URL",
                             "no og:title", "image a.png has no alt"}
    assert "no canonical URL" not in audit_page(_page("", head="<head><title>T</title></head>"), canonical=False)


def test_a_long_description_is_reported():
    head = HEAD.replace("A page.", "x" * 161)
    assert audit_page(_page("", head=head)) == ["meta description is 161 characters (at most 160)"]


def test_redirects_downloads_and_tab_labels_are_skipped(tmp_path):
    (tmp_path / "old.html").write_text('<html><head><title>Redirect</title><script>var redirects = {"":"a.html"};'
                                       "</script></head><body></body></html>")
    (tmp_path / "site" / "downloads").mkdir(parents=True)
    (tmp_path / "site" / "downloads" / "deck.html").write_text("<html><body><h1>A</h1><h1>B</h1></body></html>")
    (tmp_path / "a.html").write_text(_page('<h2>A</h2><h6 class="visually-hidden">Tab</h6>'))
    # DesignForge's viewer, a component the site embeds (DF-DEC-008).
    (tmp_path / "samples" / "quiz" / "viewer").mkdir(parents=True)
    (tmp_path / "samples" / "quiz" / "viewer" / "index.html").write_text("<html><body><h1>A</h1><h3>B</h3></body></html>")
    (tmp_path / "samples" / "quiz" / "viewer" / "viewer.json").write_text("{}")
    assert audit_site(tmp_path) == []
    # A page in a folder named viewer, without the viewer's manifest, is still checked.
    (tmp_path / "samples" / "quiz" / "viewer" / "viewer.json").unlink()
    assert audit_site(tmp_path)


def test_page_headings_keep_one_h1():
    body = "# Intro\n\nText.\n\n## Goals\n\n```md\n# not a heading\n```\n\n# Scope\n"
    assert page_headings(body) == "## Intro\n\nText.\n\n### Goals\n\n```md\n# not a heading\n```\n\n## Scope\n"
    assert page_headings("## Already\n\n### Fine\n") == "## Already\n\n### Fine\n"


def test_the_shared_hero_carries_the_page_title():
    """DesignForge's full-width hero (DF-DEC-005) sits above Quarto's columns and holds the h1."""
    from docforge.design.html_audit import audit_page

    page = (
        '<html lang="en"><head><title>Guide</title><meta name="description" content="A guide.">'
        '<link rel="canonical" href="https://x/guide.html"><meta property="og:title" content="Guide"></head>'
        '<body><section class="site-hero"><div class="site-hero-in"><h1 class="title">Guide</h1></div></section>'
        '<main id="quarto-document-content"><h2>Part</h2></main></body></html>'
    )
    assert audit_page(page, "guide.html") == []
