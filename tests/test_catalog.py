"""The catalog of example repositories (R9) and the DocForge site's Examples page."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from docforge.catalog.catalog import CatalogError, add_entry, check_catalog
from docforge.catalog.page import examples_page
from docforge.catalog.reference import build_reference, load_reference

DOCS = Path(__file__).resolve().parents[1] / "docs"

ENTRY = {
    "name": "docforge-example-library",
    "title": "Library examples",
    "family": "architecture",
    "summary": "An invented library system, with its records.",
    "licence": "CC-BY-SA-4.0",
    "docforge": "0.1.0",
    "cases": [
        {
            "slug": "loans",
            "title": "Loans",
            "summary": "Borrowing books.",
            "documents": [{"slug": "adr-0001", "title": "Record loans in one service", "type": "adr", "figures": 0}],
        }
    ],
}


def _hub(tmp_path: Path) -> Path:
    (tmp_path / "catalog").mkdir()
    entry = tmp_path / "catalog-entry.json"
    entry.write_text(json.dumps(ENTRY), encoding="utf-8")
    return entry


def _released(tmp_path: Path, entry: Path) -> None:
    add_entry(
        tmp_path / "catalog" / "catalog.json",
        entry,
        repository="https://github.com/example/library",
        site_url="https://example.github.io/library/",
        version="v1.0.0",
        release_url="https://github.com/example/library/releases/tag/v1.0.0",
        published_at="2026-12-01",
        known_types=set(load_reference()["types"]),
    )


def test_an_unreleased_entry_is_refused(tmp_path):
    entry = _hub(tmp_path)
    with pytest.raises(CatalogError, match="release"):
        add_entry(tmp_path / "catalog" / "catalog.json", entry)
    assert not (tmp_path / "catalog" / "catalog.json").exists()


def test_a_released_entry_is_listed_once_and_the_catalog_checks(tmp_path):
    entry = _hub(tmp_path)
    _released(tmp_path, entry)
    _released(tmp_path, entry)  # a new release replaces the entry
    catalog = json.loads((tmp_path / "catalog" / "catalog.json").read_text(encoding="utf-8"))
    assert [item["name"] for item in catalog["repositories"]] == [ENTRY["name"]]
    assert check_catalog(tmp_path / "catalog" / "catalog.json", set(load_reference()["types"])) == []


def test_the_catalog_check_names_an_unknown_type_and_a_duplicate(tmp_path):
    entry = _hub(tmp_path)
    _released(tmp_path, entry)
    path = tmp_path / "catalog" / "catalog.json"
    catalog = json.loads(path.read_text(encoding="utf-8"))
    catalog["repositories"][0]["cases"][0]["documents"][0]["type"] = "memo"
    catalog["repositories"].append(catalog["repositories"][0])
    path.write_text(json.dumps(catalog), encoding="utf-8")
    problems = check_catalog(path, set(load_reference()["types"]))
    assert any("'memo'" in problem for problem in problems)
    assert any("listed 2 times" in problem for problem in problems)


def test_the_packaged_reference_matches_the_docs():
    assert build_reference(DOCS) == load_reference(), "run `docforge catalog reference --write`"


def test_every_architecture_type_has_a_purpose_sections_and_standards():
    types = load_reference()["types"]
    architecture = [name for name, item in types.items() if item["family"] == "architecture"]
    security = [name for name, item in types.items() if item["family"] == "security"]
    assert len(architecture) == 30
    ai = [name for name, item in types.items() if item["family"] == "ai"]
    assert len(security) == 8
    assert len(ai) == 2
    for name in architecture + security + ai:
        item = types[name]
        assert item["purpose"] and item["sections"] and item["standards"], name
    assert any(check["code"] == "adr_option_chosen" for check in types["adr"]["checks"])
    assert any(check["code"] == "mandate_enforced_by_model" for check in types["agent-mandate"]["checks"])
    assert any(check["code"] == "control_id_invalid" for check in types["control-matrix"]["checks"])


def test_the_guidance_names_the_vendor_advice_and_the_icon_terms():
    guidance = load_reference()["guidance"]
    assert "Well-Architected" in guidance["vendor"]
    assert "diagramforge/writing.html#vendor-diagram-guidance" in guidance["vendor"]
    assert {item["pack"] for item in guidance["icon_terms"]} >= {"aws", "azure", "gcp"}
    assert "](" not in guidance["vendor"].replace("](https://", "")  # no link into the private repository


def test_the_examples_page_names_each_site_by_its_package(tmp_path):
    _released(tmp_path, _hub(tmp_path))
    catalog = json.loads((tmp_path / "catalog" / "catalog.json").read_text(encoding="utf-8"))
    page = examples_page(catalog)
    header = yaml.safe_load(page.split("---")[1])
    assert header["title"] == "Examples" and len(header["description"]) <= 160
    # The section is the site's name: package, then "examples" (owner review, round 3).
    assert "## Architecture examples {#architecture}" in page
    assert 'class="site-card site-book df-pack-architecture"' in page and '<div class="site-shelf">' in page
    assert '<a class="site-book-cover"' in page and 'class="df-cover"' not in page
    # The package link sits inside the card, not beside the section title.
    card = page.split('class="site-card site-book', 1)[1].split("</article>", 1)[0]
    assert 'href="packs/architecture/index.html">The Architecture pack</a>' in card
    assert 'href="https://example.github.io/library/"' in card and 'class="site-chips"' in card
    assert "Career" in page.split("## Other packs", 1)[1]


def test_an_empty_catalog_says_nothing_is_released():
    assert "No example site has been released yet." in examples_page({"repositories": []})


def test_the_sites_are_docforge_and_the_examples():
    from docforge.design.portal import SITE_KEYS

    assert SITE_KEYS == ("docforge", "examples")


def test_docforge_keeps_the_catalog_and_it_checks():
    catalog = Path(__file__).resolve().parents[1] / "catalog" / "catalog.json"
    assert check_catalog(catalog, known_types=set(load_reference()["types"])) == []


def _hub_catalog(*sites):
    return {"schema_version": "1.4", "books": [], "case_sites": list(sites)}


def _hub_site(slug, tag="v1.0.1"):
    repository = f"https://github.com/example/{slug}"
    return {
        "slug": slug, "title": slug, "companion_of": "book", "status": "published",
        "site_url": f"https://example.github.io/{slug}/", "repository": repository,
        "latest_release": {"version": tag[1:], "tag": tag, "published_at": "2026-12-16",
                           "url": f"{repository}/releases/tag/{tag}"},
    }


def _released_entry(name):
    catalog = json.loads((Path(__file__).resolve().parents[1] / "catalog" / "catalog.json").read_text(encoding="utf-8"))
    entry = dict(catalog["repositories"][0])
    for key in ("repository", "site_url", "release"):
        entry.pop(key, None)
    entry["name"] = name
    return entry


def test_the_catalog_follows_the_hubs_published_case_sites(tmp_path):
    from docforge.catalog.catalog import sync_from_hub

    path = tmp_path / "catalog.json"
    asked = []

    def fetch(url):
        asked.append(url)
        return _released_entry("cases-one-examples")

    lines = sync_from_hub(path, _hub_catalog(_hub_site("cases-one", "v2.0.0")), fetch=fetch, known_types=set(load_reference()["types"]))
    assert asked == ["https://github.com/example/cases-one/releases/download/v2.0.0/catalog-entry.json"]
    assert lines == ["cases-one: v2.0.0"]
    catalog = json.loads(path.read_text(encoding="utf-8"))
    (entry,) = catalog["repositories"]
    assert entry["release"]["version"] == "v2.0.0" and entry["site_url"] == "https://example.github.io/cases-one/"
    assert check_catalog(path, known_types=set(load_reference()["types"])) == []


def test_an_unreadable_release_keeps_the_current_entry(tmp_path):
    from docforge.catalog.catalog import sync_from_hub

    path = tmp_path / "catalog.json"
    known = set(load_reference()["types"])
    sync_from_hub(path, _hub_catalog(_hub_site("cases-one")), fetch=lambda url: _released_entry("cases-one-examples"), known_types=known)

    def broken(url):
        raise OSError("offline")

    lines = sync_from_hub(path, _hub_catalog(_hub_site("cases-one", "v1.0.2")), fetch=broken, known_types=known)
    assert "kept the current entry" in lines[0]
    assert json.loads(path.read_text(encoding="utf-8"))["repositories"][0]["release"]["version"] == "v1.0.1"


def test_a_hub_without_case_sites_leaves_the_catalog_alone(tmp_path):
    from docforge.catalog.catalog import sync_from_hub

    path = tmp_path / "catalog.json"
    assert sync_from_hub(path, {"schema_version": "1.3", "books": []}) == ["the hub lists no case site: the catalog is unchanged"]
    assert not path.exists()
