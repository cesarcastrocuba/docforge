"""The chrome the three sites share, the package colours and the architecture phases."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from docforge.design.handbook import CALLOUT_KINDS, pack_colour_css
from docforge.design.portal import Footer, licence_fact, quarto_config, sites, switcher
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


def test_every_site_has_the_switcher_on_the_left_and_its_own_items_on_the_right():
    for current in ("docforge", "hub", "examples"):
        config = _config(current)
        navbar = config["website"]["navbar"]
        assert [item["text"] for item in navbar["left"]] == ["DocForge", "Hub", "Examples"]
        assert navbar["right"][0]["icon"] == "briefcase"
        assert navbar["right"][-1]["icon"] == "github"
        assert any(f'dfSite = "{current}"' in item["text"] for item in config["format"]["html"]["include-in-header"])


def test_the_footer_links_the_other_two_sites_and_the_fonts():
    footer = _config("hub")["website"]["page-footer"]["center"]
    assert ">DocForge</a>" in footer and ">Examples</a>" in footer and ">Hub</a>" not in footer
    assert "Inter OFL" in footer and "Report an issue" in footer


def test_the_switcher_urls_come_from_sites_yaml():
    data = sites()
    hrefs = [item.get("href") for item in switcher()]
    assert data["docforge"]["url"] in hrefs and data["hub"]["url"] in hrefs


def test_a_licence_is_printed_only_when_the_repository_has_one(tmp_path):
    assert licence_fact(tmp_path) is None
    (tmp_path / "LICENSE").write_text("MIT License\n\nCopyright", encoding="utf-8")
    assert licence_fact(tmp_path, "Code") == "Code: MIT"


def test_the_theme_carries_the_callout_colours_for_both_schemes():
    from handbook_toolkit import design as toolkit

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
    section = text.split("## Document types by phase", 1)[1].split("\n## ", 1)[0]
    documented = []
    for block in re.split(r"^### ", section, flags=re.M)[1:]:
        title, _, body = block.partition("\n")
        documented.append((title.strip(), re.findall(r"^\| \[`([a-z-]+)`\]", body, flags=re.M)))
    pack = next(p for p in load_packs() if p.name == "architecture")
    assert [(phase.title, list(phase.types)) for phase in pack.site.phases] == documented
    assert sorted(t for _, types in documented for t in types) == sorted(pack.doc_types)


def test_every_site_has_the_search_and_social_metadata():
    for current in ("docforge", "hub", "examples"):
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


def test_robots_names_the_sitemap_and_llms_lists_linked_sections():
    from docforge.design.portal import llms_txt, robots_txt

    assert robots_txt("https://example.github.io/t/").endswith("Sitemap: https://example.github.io/t/sitemap.xml\n")
    text = llms_txt("T", "Summary.", [("Pages", [("A", "https://x/a.html", "first")]), ("Empty", [])])
    assert text.startswith("# T\n\n> Summary.\n") and "- [A](https://x/a.html): first" in text
    assert "## Empty" not in text


def test_the_social_images_are_1200_by_630():
    import struct

    from docforge.design.portal import SOCIAL

    for name in ("docforge", "hub", "examples"):
        head = (SOCIAL / f"og-{name}.png").read_bytes()[:24]
        assert struct.unpack(">II", head[16:24]) == (1200, 630)
