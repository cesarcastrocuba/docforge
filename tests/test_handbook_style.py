"""The platform's web style is the Handbook's, staged from the pinned designforge."""

from __future__ import annotations

from pathlib import Path

import yaml
from designforge import design as toolkit
from designforge import quarto

from docforge.design.handbook import contrast_problems, handbook_tokens
from docforge.design.web import (
    TOOLKIT_STYLES,
    apply_chrome,
    chrome_page,
    theme_format,
    write_theme,
)
from docforge.site.template import QUARTO

SRC = Path(__file__).resolve().parents[1] / "src" / "docforge"


def test_every_pair_meets_wcag_aa_in_light_and_dark():
    assert contrast_problems() == []


def test_a_pair_under_its_minimum_is_named():
    tokens = handbook_tokens()
    tokens["color"]["muted"]["dark"] = tokens["color"]["canvas"]["dark"]
    problems = contrast_problems(tokens)
    assert any(problem.startswith("muted on canvas (dark)") for problem in problems)


def test_the_tokens_are_the_toolkits_and_no_copy_is_kept():
    assert handbook_tokens() == toolkit.load_tokens()
    handbook = SRC / "design" / "handbook"
    assert not (handbook / "tokens.json").exists() and not (handbook / "portal.css").exists()


def test_the_theme_is_the_toolkits_generators_verbatim(tmp_path):
    written = write_theme(tmp_path, "_theme")
    theme = tmp_path / "_theme"
    for name in TOOLKIT_STYLES:
        assert (theme / "html" / name).read_text(encoding="utf-8") == quarto.STYLES[name]()
    for scheme in ("light", "dark"):
        assert (theme / f"handbook-{scheme}.scss").read_text(encoding="utf-8") == toolkit.book_scss(scheme)
    for relative in toolkit.font_assets():
        assert (theme / "fonts" / relative).is_file()
    names = {path.name for path in written}
    assert {"favicon.svg", "og-docforge.png", "og-examples.png", "docforge.css"} <= names


def test_docforge_adds_only_its_own_layer(tmp_path):
    write_theme(tmp_path, "_theme")
    css = (tmp_path / "_theme" / "html" / "docforge.css").read_text(encoding="utf-8")
    assert "--callout-caution-accent" in css and "div.callout.callout-caution" in css
    assert ".df-pack-architecture" in css
    # The Handbook draws these; DocForge must not restyle them.
    for selector in ("#quarto-sidebar", "main table", ".nav-footer", "@font-face", "div.callout.callout-note"):
        assert selector not in css, selector


def test_the_format_loads_tokens_first_and_the_reading_scripts():
    html = theme_format("site/_theme", "hub")
    assert html["css"][0] == "site/_theme/html/design-tokens.css"
    assert html["css"][-1] == "site/_theme/html/docforge.css"
    assert html["theme"]["dark"] == ["cosmo", "site/_theme/handbook-dark.scss"]
    scripts = " ".join(item["text"][:60] for item in html["include-after-body"])
    for script in ("handbook-search-palette", "handbook-reading-nav", "handbook-theme-transition",
                   "handbook-page-transition", "handbook-table-scrollers"):
        assert f'id="{script}"' in scripts
    assert html["respect-user-color-scheme"] is True


def test_example_sites_load_the_theme_and_the_chrome(tmp_path):
    starter = yaml.safe_load(QUARTO)
    for config in (starter,):
        html = config["format"]["html"]
        assert html["theme"]["light"] == ["cosmo", "site/_theme/handbook-light.scss"]
        assert "site/_theme/html/handbook.css" in html["css"]
        assert config["project"]["post-render"] == ["docforge site chrome"]
        assert "index.qmd" in config["project"]["render"]


SIDEBAR_PAGE = """<html><head><title>Page – T</title></head><body>
<header id="quarto-header"><nav class="navbar"><a class="navbar-brand" href="./index.html">
<span class="navbar-title">DocForge</span></a><ul class="navbar-nav navbar-nav-scroll ms-auto">
<li class="nav-item"><a class="nav-link" href="./guide.html"><span class="menu-text">Guides</span></a></li></ul></nav></header>
<div id="quarto-content" class="page-columns"><nav id="quarto-sidebar" class="sidebar collapse">
<div class="sidebar-menu-container"><ul class="list-unstyled mt-1">
<li class="sidebar-item sidebar-item-section"><div class="sidebar-item-container">
<a class="sidebar-item-text sidebar-link text-start" data-bs-toggle="collapse" role="navigation" aria-expanded="true">
<span class="menu-text" id="s1">Get started</span></a>
<a class="sidebar-item-toggle text-start" aria-expanded="true"><i class="bi bi-chevron-right ms-2"></i></a></div>
<ul id="quarto-sidebar-section-1" class="collapse list-unstyled sidebar-section depth1 show">
<li class="sidebar-item"><div class="sidebar-item-container">
<a href="./a.html" class="sidebar-item-text sidebar-link active"><span class="menu-text">A</span></a></div></li>
</ul></li></ul></div></nav>
<main id="quarto-document-content"><h1 class="title">A</h1><table><tr><td>x</td></tr></table></main></div>
</body></html>"""


def test_the_chrome_marks_the_sidebar_and_names_the_site_in_the_drawer(tmp_path):
    html = chrome_page(SIDEBAR_PAGE)
    assert 'id="handbook-phone-bar"' in html
    assert 'class="handbook-nav sidebar' in html
    assert '<p class="handbook-site-links-label">DocForge</p>' in html
    assert chrome_page(html) == html
    (tmp_path / "a.html").write_text(SIDEBAR_PAGE, encoding="utf-8")
    (tmp_path / "search.json").write_text("[]", encoding="utf-8")
    assert apply_chrome(tmp_path) == 1
    page = (tmp_path / "a.html").read_text(encoding="utf-8")
    assert "handbook-table-scroller" in page
    assert (tmp_path / "search-index.js").read_text(encoding="utf-8").startswith("window.handbookSearchIndex")


def test_a_page_without_a_sidebar_gets_the_drawer_with_the_navbar_links():
    page = SIDEBAR_PAGE.replace('<nav id="quarto-sidebar"', '<nav id="not-a-sidebar"')
    html = chrome_page(page)
    assert 'id="handbook-phone-bar"' in html and 'id="handbook-guide-sidebar"' in html
    assert "Handbook Hub" not in html and ">Guides</span>" in html
    assert '<p class="handbook-guide-heading">Guides</p>' not in html


def test_every_callout_kind_reads_on_its_tint_and_on_the_canvas():
    from docforge.design import contrast_ratio
    from docforge.design.handbook import CALLOUT_KINDS, callout_tokens

    tokens = handbook_tokens()
    callouts = callout_tokens()
    assert tuple(callouts) == CALLOUT_KINDS
    for kind, colours in callouts.items():
        for scheme in ("light", "dark"):
            accent, tint = colours["accent"][scheme], colours["tint"][scheme]
            assert contrast_ratio(accent, tint) >= 4.5, (kind, scheme)
            assert contrast_ratio(tokens["color"]["text"][scheme], tint) >= 4.5, (kind, scheme)


SWITCHER_PAGE = SIDEBAR_PAGE.replace(
    '<ul class="navbar-nav navbar-nav-scroll ms-auto">',
    '<ul class="navbar-nav navbar-nav-scroll me-auto"><li class="nav-item"><a class="nav-link" href="https://hub.example/">'
    '<span class="menu-text">Hub</span></a></li></ul><ul class="navbar-nav navbar-nav-scroll ms-auto">',
)


def test_the_drawer_lists_the_sites_own_links_before_the_switcher():
    for page in (SWITCHER_PAGE, SWITCHER_PAGE.replace('<nav id="quarto-sidebar"', '<nav id="none"')):
        html = chrome_page(page)
        drawer = html.split('<div class="handbook-site-links">', 1)[1].split("</div>", 1)[0]
        assert drawer.index("Guides") < drawer.index("Hub")
        # The switcher stays text only; the toolkit would give "Hub" a house.
        switcher = html.split("me-auto", 1)[1].split("</ul>", 1)[0]
        assert "bi-house" not in switcher


def test_a_package_section_takes_its_package_colour():
    from docforge.packs import load_packs

    pack = next(p for p in load_packs() if p.name == "architecture")
    page = SIDEBAR_PAGE.replace(">Get started<", f">{pack.display_title}<")
    assert f"--handbook-nav-mark: {pack.site.colour}" in chrome_page(page)
    assert "--handbook-nav-mark: var(--callout-" in chrome_page(SIDEBAR_PAGE)


def test_the_phone_drawer_of_a_page_without_sidebar_lists_every_menu():
    from docforge.design.web import drawer_menus

    html = ('<ul class="navbar-nav navbar-nav-scroll ms-auto"><li class="nav-item dropdown">'
            '<a class="nav-link dropdown-toggle" href="#" id="nav-menu-a"><span class="menu-text">Get started</span>\n</a>'
            '<ul class="dropdown-menu"><li><a class="dropdown-item" href="./install.html"><i class="bi"></i> '
            '<span class="dropdown-text">Install</span></a></li></ul></li>'
            '<li class="nav-item"><a class="nav-link" href="./examples.html"><span class="menu-text">Examples</span></a></li></ul>')
    assert drawer_menus(html) == [("Get started", [("Install", "./install.html")])]


def test_the_phone_drawer_follows_the_bar_order():
    from docforge.design.web import drawer_entries

    html = ('<ul class="navbar-nav navbar-nav-scroll ms-auto"><li class="nav-item dropdown">'
            '<a class="nav-link dropdown-toggle" href="#" id="nav-menu-a"><span class="menu-text">Get started</span>\n</a>'
            '<ul class="dropdown-menu"><li><a class="dropdown-item" href="./install.html"><i class="bi"></i> '
            '<span class="dropdown-text">Install</span></a></li></ul></li>'
            '<li class="nav-item"><a class="nav-link" href="./examples.html"><span class="menu-text">Examples</span></a></li>'
            '<li class="nav-item dropdown"><a class="nav-link dropdown-toggle" href="#" id="nav-menu-b">'
            '<span class="menu-text">Reference</span></a><ul class="dropdown-menu"><li><a class="dropdown-item" '
            'href="./glossary.html"><span class="dropdown-text">Glossary</span></a></li></ul></li></ul>')
    assert drawer_entries(html) == [("Get started", [("Install", "./install.html")]),
                                    ("", [("Examples", "./examples.html")]),
                                    ("Reference", [("Glossary", "./glossary.html")])]


def test_a_menu_heading_is_a_sub_group_of_the_drawer():
    from docforge.design.web import drawer_block

    top = drawer_block("Get started", [("Overview", "./index.html")])
    sub = drawer_block("Get started · First steps", [("Install", "./install.html")])
    assert '<p class="handbook-site-links-label">Get started</p>' in top
    assert sub.startswith('<div class="handbook-site-links site-drawer-sub"><p class="handbook-site-links-label">First steps</p>')
    assert "Get started" not in sub


def test_the_phone_drawer_scrolls():
    from designforge.sitetheme import quartosite_css

    # The common template's stylesheet (DesignForge DF-DEC-014), which DocForge's site loads.
    assert ".handbook-guide-sidebar { overflow-y: auto;" in quartosite_css()


def test_a_menu_that_opens_on_a_heading_is_named_once_in_the_drawer():
    from docforge.design.web import drawer_blocks

    html = drawer_blocks([("Project · Status", [("Status", "./s.html")]), ("Project · Changes", [("Releases", "./r.html")])])
    assert html.count(">Project</p>") == 1 and html.index(">Project</p>") < html.index(">Status</p>")
