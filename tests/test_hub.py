"""docforge-hub: catalog (R9), portal pages (R8) and footer (R10)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from docforge.diagrams.model import parse_diagram
from docforge.diagrams.validate import check_diagram
from docforge.hub.build import GALLERY_FILE, hub_build
from docforge.hub.catalog import CatalogError, add_entry, check_catalog
from docforge.hub.reference import build_reference, load_reference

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
    assert build_reference(DOCS) == load_reference(), "run `docforge hub reference --write`"


def test_every_architecture_type_has_a_purpose_sections_and_standards():
    types = load_reference()["types"]
    architecture = [name for name, item in types.items() if item["family"] == "architecture"]
    assert len(architecture) == 22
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


def test_the_build_writes_every_page_with_examples_and_the_footer(tmp_path):
    _released(tmp_path, _hub(tmp_path))
    summary = hub_build(tmp_path, log=lambda line: None)
    site = tmp_path / "site"
    assert summary["repositories"] == 1
    adr = (site / "types" / "adr.qmd").read_text(encoding="utf-8")
    assert "https://example.github.io/library/site/loans/adr-0001.html" in adr
    assert "MADR 4.0.0" in adr
    assert "_No released example yet._" in (site / "types" / "sad.qmd").read_text(encoding="utf-8")
    assert (site / "gallery" / "c4-context.svg").read_text(encoding="utf-8").startswith("<svg")
    quarto = (tmp_path / "_quarto.yml").read_text(encoding="utf-8")
    assert "Built with DocForge" in quarto and "catalog of " in quarto
    home = (site / "index.qmd").read_text(encoding="utf-8")
    assert 'href="https://github.com/example/library/releases/tag/v1.0.0">Release notes</a>' in home
    assert 'class="df-card" data-family="architecture"' in home and "class=\"df-hero\"" in home


def test_an_empty_catalog_builds_and_says_nothing_is_released(tmp_path):
    (tmp_path / "catalog").mkdir()
    hub_build(tmp_path, log=lambda line: None)
    assert "No example repository has been released yet" in (tmp_path / "site" / "index.qmd").read_text(encoding="utf-8")


def test_the_hub_root_url_opens_the_home_page(tmp_path):
    # Quarto points a website's root at the last index page it renders unless a
    # page claims the root with an alias; the hub root opened the gallery.
    (tmp_path / "catalog").mkdir()
    hub_build(tmp_path, log=lambda line: None)
    home = (tmp_path / "site" / "index.qmd").read_text(encoding="utf-8")
    header = yaml.safe_load(home.split("---")[1])
    assert header["aliases"] == ["../index.html"]
