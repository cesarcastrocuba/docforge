"""The chrome the three sites share, the package colours and the architecture phases."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from docforge.design.handbook import CALLOUT_KINDS, pack_colour_css
from docforge.design.portal import (
    Footer,
    licence_fact,
    quarto_config,
    site_links,
    sites,
)
from docforge.packs import load_packs

DOCS = Path(__file__).resolve().parents[1] / "docs"


def _config(current: str) -> dict:
    return yaml.safe_load(
        quarto_config(
            current=current,
            title="T",
            render=["site/**/*.qmd"],
            resources=[],
            nav=[{"text": "Cases", "href": "site/index.qmd", "icon": "briefcase"}],
            footer=Footer("About.", ["Fact"], "https://github.com/example/repo"),
            repository="https://github.com/example/repo",
            site_url="https://example.github.io/t/",
            description="What the site holds.",
        )
    )


def test_no_site_switcher_and_example_sites_link_docforge_on_the_right():
    for current in ("docforge", "examples"):
        config = _config(current)
        navbar = config["website"]["navbar"]
        assert "left" not in navbar
        assert navbar["right"][0]["icon"] == "briefcase"
        assert "source-link" in navbar["right"][-1]["text"]
        assert any(f'dfSite = "{current}"' in item["text"] for item in config["format"]["html"]["include-in-header"])
    assert [item["text"] for item in _config("docforge")["website"]["navbar"]["right"][:-1]] == [
        "Cases", "Project", "Forges"]
    assert _config("docforge")["website"]["navbar"]["pinned"] is True
    assert "pinned" not in _config("examples")["website"]["navbar"]
    assert [item["text"] for item in _config("examples")["website"]["navbar"]["right"][:-1]] == [
        "Cases", "More examples", "DocForge", "Forge Platform"]


def test_the_footer_links_the_other_sites_and_the_fonts():
    footer, family = _config("docforge")["website"]["page-footer"]["center"].split('<span class="site-footer-family">')
    assert '<span aria-current="page">DocForge</span>' in family and ">MediaForge</a>" in family
    assert "site-footer-family" not in _config("examples")["website"]["page-footer"]["center"]
    assert ">Solutions architecture cases</a>" in footer and ">Enterprise architecture cases</a>" in footer
    assert ">DocForge</a>" not in footer and "Hub" not in footer
    assert ">DocForge</a>" in _config("examples")["website"]["page-footer"]["center"]
    assert "Inter OFL" in footer and "Report an issue" in footer
    assert footer.startswith('<strong class="footer-lead">')


def test_the_links_to_docforge_come_from_the_registry():
    url = sites()["docforge"]["url"].rstrip("/")
    platform = "https://cesarcastrocuba.github.io/forge-platform/"
    project, forges = site_links("docforge")
    assert project["text"] == "Project" and [i["text"] for i in project["menu"]] == [
        "Status", "Status", "Roadmap", "---", "Changes", "Releases", "Changelog", "Decisions", "---",
        "Contribute", "Contributing", "Onboarding", "Architecture", "Codebase guide", "---",
        "Policies", "Security", "Licences"]
    assert forges["text"] == "Forges" and forges["menu"][0]["href"] == platform
    assert [item["href"] for item in site_links("examples")] == [
        f"{url}/examples.html", f"{url}/", platform]


def test_each_example_repository_finds_its_own_site(tmp_path):
    from docforge.site.build import site_url_of

    for name in ("docforge-enterprise-architecture", "docforge-software-architecture"):
        repo = tmp_path / name
        repo.mkdir()
        assert site_url_of(repo) == f"https://cesarcastrocuba.github.io/{name}/"


def test_a_case_site_missing_from_the_registry_keeps_its_own_address(tmp_path):
    """An unlisted site must not borrow the address of the first site of its package."""
    import json

    from docforge.site.build import cases_index, site_url_of

    name = "docforge-not-in-the-registry"
    repo = tmp_path / name
    repo.mkdir()
    own = f"https://cesarcastrocuba.github.io/{name}/"
    (repo / "catalog-entry.json").write_text(
        json.dumps({"title": "Unlisted cases", "family": "architecture", "site_url": own}), encoding="utf-8")
    assert site_url_of(repo) == own
    assert cases_index(repo, [], None)["site_url"] == own

    # A checkout under another folder name still finds a listed site by its address.
    listed = "https://cesarcastrocuba.github.io/docforge-software-architecture/"
    other = tmp_path / "checkout"
    other.mkdir()
    (other / "catalog-entry.json").write_text(
        json.dumps({"family": "architecture", "site_url": listed}), encoding="utf-8")
    assert site_url_of(other) == listed


def test_a_licence_is_printed_only_when_the_repository_has_one(tmp_path):
    assert licence_fact(tmp_path) is None
    (tmp_path / "LICENSE").write_text("MIT License\n\nCopyright", encoding="utf-8")
    assert licence_fact(tmp_path, "Code") == "Code: MIT"


def test_the_theme_carries_the_callout_colours_for_both_schemes():
    from designforge import design as toolkit

    from docforge.design.web import extension_css

    css = toolkit.book_theme_css() + extension_css()
    for kind in CALLOUT_KINDS:
        assert f"--callout-{kind}-accent" in css and f"--callout-{kind}-tint" in css


def test_each_package_has_a_name_and_a_colour_class():
    css = pack_colour_css()
    for pack in load_packs():
        assert pack.site and pack.site.title and pack.site.colour, pack.name
        assert f".df-pack-{pack.name} {{ --pack: {pack.site.colour}; }}" in css


def test_the_architecture_phases_match_the_docs():
    text = (DOCS / "packs" / "architecture" / "index.md").read_text(encoding="utf-8")
    section = text.split("## Phases", 1)[1].split("\n## ", 1)[0]
    documented = [
        (title, re.findall(r"`([a-z-]+)`", types))
        for title, types in re.findall(r"^- \*\*(.+?)\*\*: .*?\(([^()]*)\)\.$", section, flags=re.M)
    ]
    pack = next(p for p in load_packs() if p.name == "architecture")
    assert [(phase.title, list(phase.types)) for phase in pack.site.phases] == documented
    assert sorted(t for _, types in documented for t in types) == sorted(pack.doc_types)


def test_every_site_has_the_search_and_social_metadata():
    for current in ("docforge", "examples"):
        config = _config(current)
        website = config["website"]
        assert website["site-url"] == "https://example.github.io/t/"
        assert website["description"] == "What the site holds."
        assert website["favicon"].endswith("favicon.svg")
        assert website["open-graph"]["image"].endswith(f"og-{current}.png")
        assert website["open-graph"]["image-width"] == 1200 and website["open-graph"]["image-height"] == 630
        assert website["twitter-card"]["card-style"] == "summary_large_image"
        assert config["format"]["html"]["canonical-url"] is True
        assert {"robots.txt", "llms.txt"} <= set(config["project"]["resources"])


def test_root_files_name_the_sitemap_and_list_linked_sections(tmp_path):
    from coreforge.site import Link, llms_txt

    from docforge.design.portal import write_root_files

    text = llms_txt("T", "Summary.", [("Pages", [Link("A", "https://x/a.html", "first")]), ("Empty", [])])
    robots, guide = write_root_files(tmp_path, "https://example.github.io/t/", text)
    assert robots.read_text().endswith("Sitemap: https://example.github.io/t/sitemap.xml\n")
    assert guide.read_text().startswith("# T\n\n> Summary.\n") and "- [A](https://x/a.html): first" in guide.read_text()
    assert "## Empty" not in guide.read_text()


def test_the_social_images_are_1200_by_630():
    import struct

    from docforge.design.portal import SOCIAL

    for name in ("docforge", "examples"):
        head = (SOCIAL / f"og-{name}.png").read_bytes()[:24]
        assert struct.unpack(">II", head[16:24]) == (1200, 630)


def _luminance(colour: str) -> float:
    channels = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def test_cover_hues_are_distinct_and_keep_white_text_readable():
    from docforge.design.home import COVER_HUES, cover_hue

    assert len(set(COVER_HUES)) == len(COVER_HUES) >= 6
    for hue in COVER_HUES:
        assert (1.05) / (_luminance(hue) + 0.05) >= 4.5, hue
    assert cover_hue(0) != cover_hue(1) != cover_hue(2) and cover_hue(len(COVER_HUES)) == cover_hue(0)


def test_a_cover_card_draws_its_text_outside_the_link_colour():
    from docforge.design.home import cover_card

    card = cover_card(href="a.html", kicker="Case 1", title="T", foot="3 documents", body="<h3>T</h3>",
                      colour="#1F5F8B")
    assert card.startswith('<article class="book df-card">')
    assert '<a class="cover-link" href="a.html" tabindex="-1" aria-hidden="true"><div class="cover" style="--cover: #1F5F8B; background: #1F5F8B">' in card
    assert "spine" not in card and "--pack" not in card


def test_every_card_hovers_neutral_and_no_cover_has_a_spine():
    from pathlib import Path

    import docforge.design.handbook as handbook

    css = (Path(handbook.__file__).parent / "docforge.css").read_text(encoding="utf-8")
    assert "df-spine" not in css and "--df-hue" not in css
    # Round 3: every card hovers as the Handbooks Hub's book card: neutral border, a shadow.
    cards = (".df-card", ".df-type", ".df-tile", ".df-pack", ".df-sample", ".df-doc")
    hover = [line for line in css.splitlines() if ":hover" in line and "border-color" in line
             and line.lstrip().startswith(cards)]
    assert hover and all("var(--border)" in line for line in hover), hover


def test_the_navbar_source_link_is_the_handbook_hub_one():
    import yaml

    from docforge.design.portal import Footer, quarto_config

    config = yaml.safe_load(quarto_config(current="docforge", title="DocForge", render=["index.qmd"],
                                          resources=[], nav=[], footer=Footer(about="About."),
                                          repository="https://github.com/acme/docforge"))
    right = config["website"]["navbar"]["right"]
    assert right[-1] == {"text": "[Source]{.source-link}[ on GitHub]{.visually-hidden}",
                         "href": "https://github.com/acme/docforge"}
    assert not any(item.get("icon") == "github" for item in right)


def test_the_source_link_gets_the_github_mark_once():
    from docforge.design.web import _source_icon

    html = '<a class="nav-link" href="x"><span class="menu-text"><span class="source-link">Source</span></span></a>'
    once = _source_icon(html)
    assert once.count("bi-github") == 1 and _source_icon(once) == once


def test_a_case_hero_page_keeps_one_h1():
    from docforge.design.web import _one_title

    html = ('<header id="title-block-header" class="quarto-title-block"><nav>crumbs</nav>'
            '<h1 class="title display-7">Case</h1></header><section><h1 class="df-case-title">Case</h1></section>')
    once = _one_title(html)
    assert once.count("<h1") == 1 and "<nav>crumbs</nav>" in once and 'class="df-case-title"' in once
    assert _one_title('<header id="title-block-header"><h1 class="title">T</h1></header>').count("<h1") == 1


def test_docforge_site_uses_the_shared_hero_and_the_case_sites_keep_theirs():
    """DF-DEC-005 on the DocForge site only: guide pages get the shared hero; case sites do not."""
    from docforge.design import web

    page = (
        '<script>document.documentElement.dataset.dfSite = "{site}";</script>'
        '<a class="navbar-brand" href="./index.html">DocForge</a>'
        '<div id="quarto-content" class="page-columns"><main class="content" id="quarto-document-content">'
        '<header id="title-block-header" class="quarto-title-block default">'
        '<div class="quarto-title"><h1 class="title">Getting started</h1></div>'
        '<div><div class="description"><p>Install it and build a first document.</p></div></div></header>\n'
        "<p>Install it and build a first document.</p>\n<p>More.</p></main></div>"
    )
    docforge = web._site_hero(page.format(site="docforge"))
    assert 'class="site-hero"' in docforge
    assert '<a href="./index.html">Home</a>' in docforge
    assert docforge.count("Install it and build a first document.") == 1  # the hero's lead only
    assert web._site_hero(page.format(site="examples")) == page.format(site="examples")
    sample = page.format(site="docforge") + '<section class="df-doc-head">'
    assert web._site_hero(sample) == sample
    assert "components.css" in str(web.theme_format("_theme", "docforge"))
    assert "components.css" in str(web.theme_format("_theme", "examples"))  # the home's hero
    assert "components.css" not in str(web.theme_format("_theme", "hub"))


def test_docforge_home_draws_doors_and_feature_cards():
    from docforge.design.home import Door, doors, feature_cards

    row = doors([Door("a.html", "Authors", "Write", "Text.", "Go", "pencil"),
                 Door("b.html", "Teams", "Pick", "Text.", "Go", "layout"),
                 Door("c.html", "Readers", "Read", "Text.", "Go", "chapter")])
    assert row.count('class="site-card site-door') == 3
    assert row.count("site-card-dark") == 1
    assert row.count("<h2>") == 3  # titles right under the page h1
    cards = feature_cards("One core", "What it does", [("check", "Checked", "Text.")])
    assert '<ul class="site-cards home-features"' in cards and "<h3>Checked</h3>" in cards
