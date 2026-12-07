"""The DocForge site generator: pages per package and type, links, samples."""

from __future__ import annotations

import json

import pytest
import yaml

from docforge.docsite.build import all_types, build_site, check_site, type_path
from docforge.docsite.links import github_url, rewrite
from docforge.docsite.samples import discover
from docforge.packs import load_packs


def _published(path: str):
    return None if path.startswith("specs/") else path


def test_links_between_docs_stay_relative_and_others_go_to_github():
    text = "[a](../guides/sharing.md#top) [b](../../src/docforge/cli/app.py) [c](https://x.org) [d](../specs/x.md)"
    out = rewrite(text, "concepts/core.md", _published)
    assert "[a](../guides/sharing.md#top)" in out
    assert f"[b]({github_url('src/docforge/cli/app.py')})" in out and "/blob/main/src/docforge/cli/app.py" in out
    assert "[c](https://x.org)" in out
    assert "[d](" + github_url("docs/specs/x.md") + ")" in out


def test_links_inside_code_fences_are_left_alone():
    text = "```\n[b](../../src/x.py)\n```\n"
    assert rewrite(text, "concepts/core.md", _published) == text


def test_every_sample_has_a_package_and_a_known_type():
    known = {name for pack in load_packs() for name in pack.doc_types}
    samples = discover()
    packages = {p.name for p in load_packs()} | {"core"}
    assert samples and all(s.package in packages and s.doc_type in known for s in samples)
    for pack in load_packs():
        assert any(s.package == pack.name for s in samples), pack.name


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("docsite")
    samples = []
    for sample in discover():
        folder = out / "samples" / sample.path
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "draft.pdf").write_bytes(b"%PDF")
        (folder / "page-1.png").write_bytes(b"png")
        (folder / "document.qmd.src").write_text(
            "---\n" + yaml.safe_dump({"title": sample.title}, sort_keys=False) + "---\n\nBody.\n",
            encoding="utf-8",
        )
        item = sample.__dict__ | {
            "files": {"PDF": f"samples/{sample.path}/draft.pdf"},
            "previews": [f"samples/{sample.path}/page-1.png"],
            "page": f"samples/{sample.path}/document.qmd.src",
        }
        samples.append(item)
    (out / "samples" / "samples.json").write_text(json.dumps(samples), encoding="utf-8")
    build_site(out, log=lambda line: None)
    return out


def test_the_site_has_a_page_per_package_and_per_type(site):
    for pack in load_packs():
        assert (site / "packs" / pack.name / "index.md").is_file()
    for doc_type in all_types():
        page = (site / type_path(doc_type)).read_text(encoding="utf-8")
        assert page.startswith("---\ntitle:") and 'class="df-chiprow' in page
    assert not (site / "specs").exists()


def test_the_architecture_overview_links_a_page_per_phase_and_lists_no_type(site):
    page = (site / "packs" / "architecture" / "index.md").read_text(encoding="utf-8")
    assert "- **[Define](phases/define.qmd)**:" in page and "- **[Across every phase](phases/across-every-phase.qmd)**:" in page
    # The overview orients: no phase grid, no templates table, no sample list (they live one level down).
    assert 'class="df-phases' not in page and "## Templates" not in page and 'class="df-samples' not in page
    design = (site / "packs" / "architecture" / "phases" / "design.qmd").read_text(encoding="utf-8")
    assert design.startswith("---\ntitle: Design\n") and "types/sad.html" in design and "types/rfc.html" not in design
    types = (site / "types" / "index.qmd").read_text(encoding="utf-8")
    assert types.index('id="architecture"') < types.index(">Operate</a></b>") < types.index('id="curriculum"')
    assert "df-dot" not in types


def test_the_config_has_the_switcher_and_the_package_menu(site):
    config = yaml.safe_load((site / "_quarto.yml").read_text(encoding="utf-8"))
    navbar = config["website"]["navbar"]
    assert [item["text"] for item in navbar["left"]] == ["DocForge", "Architecture examples"]
    menu = next(item for item in navbar["right"] if item.get("text") == "Packages")["menu"]
    assert menu[0] == {"text": "All packages", "href": "concepts/packages.md"} and len(menu) == len(load_packs()) + 1
    # Get started, Packages, Examples (the example sites, round 3), Reference.
    assert [item.get("text") for item in navbar["right"][:4]] == ["Get started", "Packages", "Examples", "Reference"]
    assert navbar["right"][2]["href"] == "examples.qmd"
    reference = navbar["right"][3]["menu"]
    assert [item["text"] for item in reference] == ["Document types", "Diagrams", "Guides", "Automation", "Commands"]
    sidebar = config["website"]["sidebar"]
    assert sidebar["style"] == "floating"
    titles = [entry["section"] for entry in sidebar["contents"]]
    assert titles == ["Get started", "Packages", "Reference"]
    packages = sidebar["contents"][1]
    assert packages["contents"][0] == {"href": "concepts/packages.md", "text": "All packages"}
    order = sorted(load_packs(), key=lambda p: (p.family is None, -len(p.doc_types), p.name))
    assert [entry["section"] for entry in packages["contents"][1:]] == [p.display_title for p in order]


def test_samples_live_in_the_sidebar_under_their_package(site):
    config = yaml.safe_load((site / "_quarto.yml").read_text(encoding="utf-8"))
    sidebar = config["website"]["sidebar"]["contents"]
    get_started, packages, reference = sidebar
    assert "samples.qmd" not in get_started["contents"]

    ref_samples = next(item for item in reference["contents"] if item.get("section") == "Samples")
    core_samples = [s for s in discover() if s.package == "core"]
    assert ref_samples["contents"][0] == "samples.qmd"
    assert ref_samples["contents"][1:] == [
        {"href": f"samples/{s.path}/index.qmd", "text": s.title} for s in core_samples
    ]

    listed_hrefs = [item["href"] for item in ref_samples["contents"][1:]]
    for pack_entry in packages["contents"][1:]:
        samples_sec = [item for item in pack_entry["contents"] if isinstance(item, dict) and item.get("section") == "Samples"]
        assert len(samples_sec) == 1
        assert pack_entry["contents"][-1] == samples_sec[0]
        listed_hrefs.extend(item["href"] for item in samples_sec[0]["contents"])

    expected = [f"samples/{s.path}/index.qmd" for s in discover()]
    assert sorted(listed_hrefs) == sorted(expected)
    assert len(listed_hrefs) == len(set(listed_hrefs))


def test_guides_and_automation_have_an_index_of_their_pages(site):
    guides = (site / "guides" / "index.qmd").read_text(encoding="utf-8")
    assert 'href="callouts.html"' in guides and "<b>Callouts</b>" in guides
    assert 'href="mcp.html"' in (site / "automation" / "index.qmd").read_text(encoding="utf-8")


def test_the_gallery_has_the_c4_component_card(site):
    assert (site / "diagrams" / "c4-component.svg").read_text(encoding="utf-8").startswith("<svg")
    assert "{#c4-component}" in (site / "diagrams" / "gallery.qmd").read_text(encoding="utf-8")


def test_every_link_resolves_and_a_broken_one_is_reported(site):
    assert check_site(site) == []
    broken = site / "guides" / "broken.md"
    broken.write_text("---\ntitle: x\n---\n[nowhere](missing.md)\n", encoding="utf-8")
    try:
        assert check_site(site) == ["guides/broken.md: missing.md"]
    finally:
        broken.unlink()


def test_the_site_writes_robots_and_an_llms_guide(site):
    assert (site / "robots.txt").read_text(encoding="utf-8").endswith("/docforge/sitemap.xml\n")
    guide = (site / "llms.txt").read_text(encoding="utf-8")
    assert guide.startswith("# DocForge\n") and "## Packages" in guide and "/packs/architecture/types/adr.html" in guide


def test_diagram_pages_draw_each_example_beside_its_yaml(site):
    types = (site / "diagrams" / "types.md").read_text(encoding="utf-8")
    assert "::: {.panel-tabset .df-example}\n\n###### Preview\n\n![](types-diagram-1.svg)" in types
    assert ".df-split" not in types
    assert (site / "diagrams" / "types-diagram-1.svg").read_text(encoding="utf-8").startswith("<svg")
    for heading in ("## C4 context", "## C4 container", "## C4 component", "## Deployment", "## Sequence",
                    "## The 4+1 view model", "## Swimlanes", "## Data flow", "## Capability maps",
                    "## Unit charts", "## Cloud styles", "### AWS", "### Azure", "### Google Cloud", "### Kubernetes"):
        assert heading in types
    assert types.count("::: {.panel-tabset .df-example}") == 13


def test_diagram_docs_log_no_unrendered_examples(tmp_path):
    from docforge.docsite.build import DOCS, draw_examples

    logs = []
    for source in sorted((DOCS / "diagrams").glob("*.md")):
        draw_examples(source.read_text(encoding="utf-8"), tmp_path / source.name, log=logs.append)
    assert not [line for line in logs if "not drawn" in line], logs


def test_the_gallery_groups_diagrams_by_owner_and_packages_link_theirs(site):
    gallery = (site / "diagrams" / "gallery.qmd").read_text(encoding="utf-8")
    assert gallery.index('id="owner-core"') < gallery.index('id="owner-architecture"')
    package = (site / "packs" / "architecture" / "index.md").read_text(encoding="utf-8")
    assert "## Diagrams of this package" in package and "gallery.html#c4-context" in package


def test_samples_page_filters_by_package_and_type_and_cards_open_a_page(site):
    page = (site / "samples.qmd").read_text(encoding="utf-8")
    assert 'data-package=""' in page and 'id="df-sample-type"' in page
    assert '<option value="adr" data-packages="architecture">adr</option>' in page
    assert '<option value="generic" data-packages="architecture,core,generic">generic</option>' in page
    assert 'draft.pdf#page=1"><img src="samples/' in page
    assert ', opens the PDF" loading="lazy">' in page


def test_sample_images_link_to_pdf_when_present_and_keep_fallback_when_absent(tmp_path):
    from docforge.docsite.build import _sample_card, sample_page
    from docforge.docsite.samples import Sample

    target = tmp_path / "samples" / "core" / "x"
    target.mkdir(parents=True)
    (target / "document.qmd.src").write_text("---\ntitle: Sample X\n---\n\nBody.\n", encoding="utf-8")
    with_pdf = Sample(
        path="core/x",
        package="core",
        doc_type="generic",
        title="Sample X",
        files={"PDF": "samples/core/x/draft.pdf"},
        previews=["samples/core/x/page-1.png", "samples/core/x/page-2.png"],
        page="samples/core/x/document.qmd.src",
    )
    card_pdf = _sample_card(with_pdf)
    assert '<a href="samples/core/x/draft.pdf#page=1"><img src="samples/core/x/page-1.png" alt="First page of Sample X, opens the PDF"' in card_pdf
    page_pdf = sample_page(with_pdf, tmp_path)
    assert '<a href="draft.pdf#page=1"><img src="page-1.png" alt="Page 1 of Sample X, opens the PDF"' in page_pdf
    assert '<a href="draft.pdf#page=2"><img src="page-2.png" alt="Page 2 of Sample X, opens the PDF"' in page_pdf

    without_pdf = Sample(
        path="core/x",
        package="core",
        doc_type="generic",
        title="Sample X",
        files={"Word": "samples/core/x/draft.docx"},
        previews=["samples/core/x/page-1.png"],
        page="samples/core/x/document.qmd.src",
    )
    card_no_pdf = _sample_card(without_pdf)
    assert '<a href="samples/core/x/index.html" tabindex="-1" aria-hidden="true"><img src="samples/core/x/page-1.png" alt="First page of Sample X"' in card_no_pdf
    page_no_pdf = sample_page(without_pdf, tmp_path)
    assert 'draft.pdf#page=' not in page_no_pdf
    assert '<img src="page-1.png" alt="Page 1 of Sample X"' in page_no_pdf


def test_sample_page_has_header_card_and_section_headings_below_the_title(tmp_path):
    from docforge.docsite.build import sample_page
    from docforge.docsite.samples import Sample

    target = tmp_path / "samples" / "architecture" / "adr" / "x"
    target.mkdir(parents=True)
    (target / "document.qmd.src").write_text(
        "---\ntitle: Use a queue\n---\n\n# Context\n\nSee [the other](../y/draft.md).\n", encoding="utf-8")
    sample = Sample(path="architecture/adr/x", package="architecture", doc_type="adr", title="Use a queue",
                    template="", page="samples/architecture/adr/x/document.qmd.src")
    page = sample_page(sample, tmp_path)
    assert 'class="df-doc-head"' in page and "\n## Context\n" in page and "(../y/index.qmd)" in page


def test_sample_page_wraps_drawn_diagrams_in_preview_and_yaml_tabs(tmp_path):
    from docforge.docsite.build import sample_page
    from docforge.docsite.samples import Sample

    examples_dir = tmp_path / "examples"
    sample_src = examples_dir / "architecture" / "adr" / "x"
    sample_src.mkdir(parents=True)
    (sample_src / "draft.md").write_text(
        "---\n"
        "title: Use a queue\n"
        "doc_type: adr\n"
        "adr_id: 1\n"
        "status: Accepted\n"
        "date: 2026-11-20\n"
        "language: en\n"
        "---\n\n"
        "# Context\n\n"
        "```diagram\n"
        "id: orders-flow\n"
        "type: c4-container\n"
        "title: Orders\n"
        "elements:\n"
        "  - {id: app, kind: container, label: Ordering app, technology: Python, at: [0, 0]}\n"
        "```\n",
        encoding="utf-8",
    )
    target = tmp_path / "site" / "samples" / "architecture" / "adr" / "x"
    target.mkdir(parents=True)
    (target / "document.qmd.src").write_text(
        "---\ntitle: Use a queue\n---\n\n"
        "## Context\n\n"
        '![Container diagram: Orders](draft_files/diagram-1.svg){#fig-orders-flow fig-alt="Orders"}\n',
        encoding="utf-8",
    )
    sample = Sample(
        path="architecture/adr/x",
        package="architecture",
        doc_type="adr",
        title="Use a queue",
        page="samples/architecture/adr/x/document.qmd.src",
    )
    page = sample_page(sample, tmp_path / "site", examples=examples_dir)
    assert "::: {.panel-tabset .df-example}\n\n###### Preview\n\n" in page
    assert '![Container diagram: Orders](draft_files/diagram-1.svg){#fig-orders-flow fig-alt="Orders"}' in page
    assert "###### YAML\n\n```yaml\nid: orders-flow\ntype: c4-container" in page


def test_the_packages_page_shows_each_package_as_a_card(site):
    page = (site / "concepts" / "packages.md").read_text(encoding="utf-8")
    assert page.count('<article class="book df-card df-pack-') == len(load_packs())
    assert "| Architecture | `architecture` |" not in page
    home = (site / "index.qmd").read_text(encoding="utf-8")
    assert home.count('<article class="book df-card df-pack-') == len(load_packs())


def test_frontmatter_blocks_are_labelled_on_the_site():
    from docforge.docsite.build import label_frontmatter

    text = "```yaml\n---\ntitle: A\n---\n```\n\n```yaml\ntype: sequence\n```\n"
    labelled = label_frontmatter(text)
    assert labelled.count('{.yaml filename="draft.md · frontmatter"}') == 1 and "```yaml\ntype: sequence" in labelled


def test_a_site_title_drops_the_code_name_and_keeps_one_h1():
    from docforge.docsite.build import _title_header

    page = _title_header("# Architecture package (`architecture`)\n\nIntro.\n\n# Phases\n\nText.\n")
    assert "title: Architecture package\n" in page
    assert "## Phases" in page and "\n# Phases" not in page
