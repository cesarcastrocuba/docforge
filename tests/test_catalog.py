"""The catalog of example repositories (R9) and the DocForge site's Examples page."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from docforge.diagrams.model import parse_diagram
from docforge.diagrams.validate import check_diagram
from docforge.docsite.build import GALLERY_FILE
from docforge.catalog.page import examples_page
from docforge.catalog.catalog import CatalogError, add_entry, check_catalog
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
    assert len(architecture) == 24
    for name in architecture:
        item = types[name]
        assert item["purpose"] and item["sections"] and item["standards"], name
    assert any(check["code"] == "adr_option_chosen" for check in types["adr"]["checks"])


def test_the_guidance_names_the_vendor_advice_and_the_icon_terms():
    guidance = load_reference()["guidance"]
    assert "Well-Architected" in guidance["vendor"]
    assert {item["pack"] for item in guidance["icon_terms"]} >= {"aws", "azure", "gcp"}
    assert "](" not in guidance["vendor"].replace("](https://", "")  # no link into the private repository


@pytest.mark.parametrize("card", yaml.safe_load(GALLERY_FILE.read_text(encoding="utf-8"))["cards"], ids=lambda c: c["id"])
def test_every_gallery_card_draws_without_a_problem(card):
    # Vendor icons are synced in CI under their terms, never committed; without
    # them a cloud card draws generic shapes and only warns.
    allowed = {"diagram_icon_not_synced"} if card.get("family") == "Cloud" else set()
    problems = [
        p for p in check_diagram(parse_diagram(card["source"])) if p.severity != "info" and p.rule not in allowed
    ]
    assert problems == []


def test_the_examples_page_names_each_site_by_its_package(tmp_path):
    _released(tmp_path, _hub(tmp_path))
    catalog = json.loads((tmp_path / "catalog" / "catalog.json").read_text(encoding="utf-8"))
    page = examples_page(catalog)
    header = yaml.safe_load(page.split("---")[1])
    assert header["title"] == "Examples" and len(header["description"]) <= 160
    # The section is the site's name: package, then "examples" (owner review, round 3).
    assert "## Architecture examples {#architecture}" in page
    assert 'class="book df-card df-pack-architecture"' in page
    assert '<a class="cover-link"' in page and 'class="df-cover"' not in page
    # The package link sits inside the card, not beside the section title.
    card = page.split('class="book df-card', 1)[1].split("</article>", 1)[0]
    assert 'href="packs/architecture/index.html">What the Architecture package does</a>' in card
    assert "Loans" in card and 'href="https://example.github.io/library/"' in card
    assert "Career" in page.split("## Other packages", 1)[1]


def test_an_empty_catalog_says_nothing_is_released():
    assert "No example site has been released yet." in examples_page({"repositories": []})


def test_the_switcher_has_no_hub_and_names_the_example_site():
    from docforge.design.portal import SITE_KEYS, switcher

    assert SITE_KEYS == ("docforge", "examples")
    assert [item["text"] for item in switcher()] == ["DocForge", "Architecture examples"]


def test_docforge_keeps_the_catalog_and_it_checks():
    catalog = Path(__file__).resolve().parents[1] / "catalog" / "catalog.json"
    assert check_catalog(catalog, known_types=set(load_reference()["types"])) == []
