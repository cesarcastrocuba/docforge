"""The DocForge site generator: pages per package and type, links, samples."""

from __future__ import annotations

import json

import pytest
import yaml

from docforge.docsite.build import DOCS, all_types, build_site, check_site, type_path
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


def test_the_site_has_a_404_page_with_search_and_home(site):
    page = (site / "404.qmd").read_text(encoding="utf-8")
    assert page.startswith('---\ntitle: "Page not found"\n')
    assert "search: false" in page and "data-handbook-search" in page and "[Home](index.qmd)" in page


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


def test_the_config_has_no_switcher_and_has_the_package_menu(site):
    config = yaml.safe_load((site / "_quarto.yml").read_text(encoding="utf-8"))
    navbar = config["website"]["navbar"]
    assert "left" not in navbar
    menu = next(item for item in navbar["right"] if item.get("text") == "Packs")["menu"]
    assert menu[0]["text"] == "All packs" and menu[0]["href"] == "concepts/packages.md"
    assert menu[1] == {"text": "All document types", "href": "types/index.qmd", "icon": "file-earmark-text"}
    assert len(menu) == len(load_packs()) + 3
    # The common template's order: Get started, Packs, Guides, Examples, Reference, then Project and Forges.
    texts = [item.get("text") for item in navbar["right"]]
    assert texts[:7] == ["Get started", "Packs", "Guides", "Examples", "Reference", "Project", "Forges"]
    assert [i["href"] for i in navbar["right"][3]["menu"]] == [
        "concepts/samples-and-cases.md", "samples/index.qmd", "examples.qmd"]
    reference = navbar["right"][4]["menu"]
    assert [item["text"] for item in reference] == ["Commands", "Pack API", "Dependencies and versions", "Glossary"]
    sidebar = config["website"]["sidebar"]
    assert sidebar["style"] == "floating"
    titles = [entry["section"] for entry in sidebar["contents"]]
    assert titles == ["Get started", "Packs", "Guides", "Examples", "Reference", "Project"]
    packages = sidebar["contents"][1]
    assert packages["contents"][0] == {"href": "concepts/packages.md", "text": "All packs"}
    assert packages["contents"][1] == {"href": "types/index.qmd", "text": "All document types"}
    order = sorted(load_packs(), key=lambda p: (p.family is None, -len(p.doc_types), p.name))
    assert [entry["section"] for entry in packages["contents"][2:]] == [p.display_title for p in order]


def test_sidebar_has_no_samples_page_and_no_gallery(site):
    config = yaml.safe_load((site / "_quarto.yml").read_text(encoding="utf-8"))
    sidebar = config["website"]["sidebar"]["contents"]
    get_started, packages = sidebar[0], sidebar[1]
    assert "samples.qmd" not in get_started["contents"]
    assert not (site / "samples.qmd").exists() and not (site / "diagrams" / "gallery.qmd").exists()

    def _walk_hrefs(items):
        for item in items:
            if isinstance(item, str):
                yield item
            elif isinstance(item, dict):
                if "href" in item:
                    yield item["href"]
                if "contents" in item:
                    yield from _walk_hrefs(item["contents"])

    hrefs = list(_walk_hrefs(sidebar))
    assert "samples.qmd" not in hrefs and "diagrams/gallery.qmd" not in hrefs
    for pack_entry in packages["contents"][2:]:
        assert not [item for item in pack_entry["contents"] if isinstance(item, dict) and item.get("section") == "Samples"]


def test_guides_and_automation_have_an_index_of_their_pages(site):
    guides = (site / "guides" / "index.qmd").read_text(encoding="utf-8")
    assert 'href="callouts.html"' in guides and "<b>Callouts</b>" in guides
    # The guides follow the sidebar's groups and order.
    heads = [guides.index(f"## {g}") for g in ("Writing", "Publishing", "Automation", "Extending")]
    assert heads == sorted(heads) and 'href="../automation/mcp.html"' in guides
    assert 'href="mcp.html"' in (site / "automation" / "index.qmd").read_text(encoding="utf-8")


def test_the_old_samples_and_gallery_urls_redirect():
    from docforge.docsite.build import types_index

    assert "aliases:\n  - ../samples.html\n" in types_index()


def test_the_diagram_pages_redirect_to_diagramforge(site):
    from docforge.docsite.build import DIAGRAMFORGE_SITE, MOVED_DIAGRAM_PAGES

    assert not list((site / "diagrams").glob("*.md"))
    for old, new in MOVED_DIAGRAM_PAGES.items():
        page = (site / "diagrams" / old).read_text(encoding="utf-8")
        assert f'content="0; url={DIAGRAMFORGE_SITE}{new}"' in page, old
        assert f'<link rel="canonical" href="{DIAGRAMFORGE_SITE}{new}">' in page, old
    assert "diagrams/*.html" in (site / "_quarto.yml").read_text(encoding="utf-8")


def test_diagrams_are_left_to_diagramforge_and_not_in_the_menus(site):
    # Diagrams are DiagramForge's product: no DocForge menu lists them; pack pages link there.
    config = (site / "_quarto.yml").read_text(encoding="utf-8")
    assert "diagramforge/in-documents.html" not in config
    assert "diagrams/index.md" not in config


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
    assert guide.startswith("# DocForge\n") and "## Packs" in guide and "/packs/architecture/types/adr.html" in guide


def test_the_architecture_overview_shows_every_diagram_kind(site):
    package = (site / "packs" / "architecture" / "index.md").read_text(encoding="utf-8")
    assert "## Diagrams" in package and "diagramforge/types.html" in package
    assert "`context-map`" in package and "diagramforge/in-documents.html" in package
    assert "gallery.html" not in package


def test_samples_live_on_their_type_page_only(site):
    curriculum = (site / "packs" / "curriculum" / "index.md").read_text(encoding="utf-8")
    assert "## Samples" not in curriculum and 'class="df-samples' not in curriculum

    decide = (site / "packs" / "architecture" / "phases" / "decide.qmd").read_text(encoding="utf-8")
    assert "## Samples" not in decide and "types/rfc.html" in decide

    core = (site / "concepts" / "core.md").read_text(encoding="utf-8")
    assert "## Core samples" in core and "samples/data-report/index.html" in core

    adr = (site / "packs" / "architecture" / "types" / "adr.md").read_text(encoding="utf-8")
    assert "## Sample" in adr and 'samples/architecture/adr/0001-use-postgresql/index.html"' in adr


def test_sample_card_links_thumbnail_and_title_to_sample_page(tmp_path):
    from docforge.docsite.build import _sample_card
    from docforge.docsite.samples import Sample

    with_pdf = Sample(
        path="core/x",
        package="core",
        doc_type="generic",
        title="Sample X",
        files={"PDF": "samples/core/x/draft.pdf"},
        previews=["samples/core/x/page-1.png"],
        page="samples/core/x/document.qmd.src",
    )
    card = _sample_card(with_pdf)
    assert '<a href="samples/core/x/index.html" tabindex="-1" aria-hidden="true"><img src="samples/core/x/page-1.png" alt="First page of Sample X"' in card
    assert '<b><a href="samples/core/x/index.html">Sample X</a></b>' in card
    assert '<a href="samples/core/x/draft.pdf">PDF</a>' in card
    assert 'draft.pdf#page=' not in card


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


def test_sample_page_breadcrumb_for_phased_unphased_and_core(site):
    phased = (site / "samples" / "architecture" / "adr" / "0001-use-postgresql" / "index.qmd").read_text(encoding="utf-8")
    assert '<nav aria-label="Breadcrumb"><ol class="df-breadcrumb">' in phased
    assert 'concepts/packages.html">Packs</a>' in phased
    assert 'packs/architecture/index.html">Architecture</a>' in phased
    assert 'packs/architecture/phases/design.html">Design</a>' in phased
    assert 'packs/architecture/types/adr.html">' in phased

    unphased = (site / "samples" / "curriculum" / "workspace" / "curriculum" / "example-bakeries" / "index.qmd").read_text(encoding="utf-8")
    assert '<nav aria-label="Breadcrumb"><ol class="df-breadcrumb">' in unphased
    assert 'packs/curriculum/index.html">Career</a>' in unphased
    assert 'packs/curriculum/phases/' not in unphased
    assert 'packs/curriculum/types/curriculum.html">' in unphased

    core = (site / "samples" / "data-report" / "index.qmd").read_text(encoding="utf-8")
    assert '<nav aria-label="Breadcrumb"><ol class="df-breadcrumb"><li><a href="' in core
    assert 'samples/index.html#core">Core samples</a>' in core

    index = (site / "samples" / "index.qmd").read_text(encoding="utf-8")
    assert "## Core samples {#core}" in index and "## Architecture {#architecture}" in index
    assert index.index("## Core samples") < index.index("## Architecture")
    assert 'href="../samples/data-report/index.html"' in index


def test_no_two_samples_share_a_displayed_title(site):
    from docforge.docsite.samples import load_samples

    samples = load_samples(site)
    titles = [s.title for s in samples]
    assert len(titles) == len(set(titles))
    assert "CV — Sam Rivera" in titles
    assert "Cover letter — Sam Rivera" in titles
    cv_page = (site / "samples" / "curriculum" / "workspace" / "curriculum" / "example-bakeries" / "index.qmd").read_text(encoding="utf-8")
    assert "title: CV — Sam Rivera\n" in cv_page


def test_sample_page_opens_every_page_in_the_designforge_viewer(tmp_path):
    from docforge.docsite.build import sample_page
    from docforge.docsite.samples import Sample

    target = tmp_path / "samples" / "architecture" / "adr" / "x"
    target.mkdir(parents=True)
    (target / "document.qmd.src").write_text("---\ntitle: Use a queue\n---\n\nBody.\n", encoding="utf-8")
    sample = Sample(
        path="architecture/adr/x",
        package="architecture",
        doc_type="adr",
        title="Use a queue",
        files={"PDF": "samples/architecture/adr/x/draft.pdf"},
        previews=["samples/architecture/adr/x/page-1.png", "samples/architecture/adr/x/page-2.png"],
        page="samples/architecture/adr/x/document.qmd.src",
        pages=5,
    )
    page = sample_page(sample, tmp_path)
    assert 'class="df-doc-head df-has-preview"' in page
    # The sample's page is its web page; the first page opens the PDF (DesignForge DF-DEC-008).
    assert '<a class="df-preview-btn" href="draft.pdf"><img src="page-1.png" alt="Page 1 of Use a queue" loading="lazy">' in page
    assert "5 pages · PDF" in page and "viewer/" not in page
    assert "<dialog" not in page and "<details class=\"df-doc-text\"" not in page
    # The files are in one Download menu, not a row of buttons.
    head = page.split("</section>", 1)[0]
    assert head.count('<details class="df-download">') == 1 and "btn-outline-primary" not in head


def test_cards_quiz_and_deck_samples_show_their_viewer(tmp_path):
    from docforge.docsite.build import _sample_card, sample_page, type_extras
    from docforge.docsite.samples import Sample, collect

    examples = tmp_path / "examples"
    folder = examples / "learning" / "quiz"
    (folder / "draft.viewer").mkdir(parents=True)
    (folder / "draft.viewer" / "index.html").write_text("<!doctype html>", encoding="utf-8")
    (folder / "draft.viewer" / "viewer.json").write_text("{}", encoding="utf-8")
    sample = Sample(path="learning/quiz", package="learning", doc_type="quiz", title="A quiz")
    out = tmp_path / "site"
    collect(sample, out, examples)
    # The viewer is copied beside the sample's files (its downloads point at ../draft.pdf).
    assert sample.viewer == "samples/learning/quiz/viewer/"
    assert (out / "samples" / "learning" / "quiz" / "viewer" / "index.html").is_file()
    assert '<a href="../../../samples/learning/quiz/viewer/">Try it in the viewer</a>' in _sample_card(sample, depth=3)
    # The type page shows the sample inside the viewer, then its card.
    _, after = type_extras("quiz", [sample])
    assert '<iframe src="../../../samples/learning/quiz/viewer/index.html"' in after
    assert after.index("df-viewer-embed") < after.index("df-samples")
    # So does the sample's own page.
    target = out / "samples" / "learning" / "quiz"
    (target / "document.qmd.src").write_text("---\ntitle: A quiz\n---\n\nBody.\n", encoding="utf-8")
    sample.page = "samples/learning/quiz/document.qmd.src"
    page = sample_page(sample, out, examples)
    assert '<iframe src="../../../samples/learning/quiz/viewer/index.html"' in page
    # The document's text stays in the page, folded under the viewer.
    assert '<details class="df-doc-text"><summary>The document as text</summary>' in page
    start = page.index("<details class=\"df-doc-text\"")
    assert start < page.index("Body.", start) < page.index("</details>", start)


def test_a_sample_without_a_built_viewer_has_none(tmp_path):
    from docforge.docsite.samples import Sample, collect

    examples = tmp_path / "examples"
    (examples / "learning" / "briefing").mkdir(parents=True)
    sample = Sample(path="learning/briefing", package="learning", doc_type="briefing", title="A briefing")
    collect(sample, tmp_path / "site", examples)
    assert sample.viewer == ""


def test_sample_page_count_reads_the_pdf(tmp_path):
    import pypdf

    from docforge.docsite.samples import page_count

    writer = pypdf.PdfWriter()
    for _ in range(3):
        writer.add_blank_page(width=595, height=842)
    with open(tmp_path / "draft.pdf", "wb") as handle:
        writer.write(handle)
    assert page_count(tmp_path / "draft.pdf") == 3
    (tmp_path / "bad.pdf").write_bytes(b"not a pdf")
    assert page_count(tmp_path / "bad.pdf") == 0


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
    assert page.count('<article class="site-card site-book df-pack-') == len(load_packs())
    assert "| Architecture | `architecture` |" not in page
    home = (site / "index.qmd").read_text(encoding="utf-8")
    assert home.count('<article class="site-card site-book df-pack-') == len(load_packs())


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


def test_mermaid_blocks_are_drawn_on_the_site():
    from docforge.docsite.build import mermaid_blocks

    page = "Text.\n\n```mermaid\nflowchart LR\n  a --> b\n```\n\n```yaml\nkey: value\n```\n"
    out = mermaid_blocks(page)
    assert "```{mermaid}\nflowchart LR" in out and "```yaml\nkey: value" in out


def test_the_project_section_has_four_groups_as_the_top_bar(site):
    config = yaml.safe_load((site / "_quarto.yml").read_text(encoding="utf-8"))
    project = config["website"]["sidebar"]["contents"][5]
    assert project["section"] == "Project"
    groups = {g["section"]: [i["href"] for i in g["contents"]] for g in project["contents"]}
    assert groups == {
        "Status": ["project/status.qmd", "project/roadmap.qmd"],
        "Changes": ["project/releases.qmd", "project/changelog.qmd", "project/decisions.qmd"],
        "Contribute": ["contributing.md", "onboarding.md", "architecture.qmd", "codebase-guide.md"],
        "Policies": ["project/security.qmd", "project/licences.qmd"],
    }
    assert all((site / href).is_file() for hrefs in groups.values() for href in hrefs)
    # The top bar's Project menu lists the same pages in the same order.
    menu = next(i for i in config["website"]["navbar"]["right"] if i.get("text") == "Project")["menu"]
    assert [i["href"] for i in menu if "href" in i] == [h for hrefs in groups.values() for h in hrefs]
    reference = config["website"]["sidebar"]["contents"][4]["contents"]
    assert reference == ["reference/commands.md", "packs/pack-api.md", "reference/dependencies.qmd", "glossary.md"]
    assert "```{mermaid}" in (site / "architecture.qmd").read_text(encoding="utf-8")


def test_every_type_page_has_the_common_outline_and_is_up_to_date():
    import runpy
    from pathlib import Path

    script = Path(__file__).resolve().parents[1] / "scripts" / "generate_type_pages.py"
    main = runpy.run_path(str(script))["main"]
    assert main(["--check"]) == 0
    order = ["Standards", "Frontmatter", "Data file", "Data files", "Sections", "Generated content", "Checks", "Commands"]
    for page in sorted((script.parents[1] / "docs" / "packs" / "architecture" / "types").glob("*.md")):
        headings = [h for h in __import__("re").findall(r"^## (.+?)\s*$", page.read_text(encoding="utf-8"), __import__("re").M)
                    if h in order]
        assert headings == sorted(headings, key=order.index), page.name
        assert {"Standards", "Frontmatter", "Sections", "Checks", "Commands"} <= set(headings), page.name


def test_docs_pages_with_mermaid_are_published_as_qmd():
    from docforge.docsite.build import _sidebar, published

    assert published("architecture.md") == "architecture.qmd"
    assert published("glossary.md") == "glossary.md"
    assert "architecture.qmd" in json.dumps(_sidebar())


def test_every_sample_page_is_in_the_examples_section(site):
    config = yaml.safe_load((site / "_quarto.yml").read_text(encoding="utf-8"))
    examples = config["website"]["sidebar"]["contents"][3]
    assert examples["section"] == "Examples"
    # One word per thing (owner review, 2026-12-21): Overview, Samples by pack, Worked cases.
    overview, samples, worked = examples["contents"]
    assert overview == {"href": "concepts/samples-and-cases.md", "text": "Overview"}
    assert samples["section"] == "Samples" and samples["href"] == "samples/index.qmd"
    assert samples["contents"][0]["section"] == "Core samples"
    assert worked == {"href": "examples.qmd", "text": "Worked cases"}
    hrefs = [page["href"] for group in samples["contents"] for page in group["contents"]]
    pages = sorted(p.relative_to(site).as_posix() for p in (site / "samples").rglob("*/index.qmd"))
    assert sorted(hrefs) == pages


def test_mirrored_docs_pages_are_dated_by_their_source(site):
    sources = json.loads((site / "_lastmod.json").read_text(encoding="utf-8"))
    (core,) = sources["concepts/core.html"]
    assert (site / core).resolve() == (DOCS / "concepts" / "core.md").resolve()
    for page, paths in sources.items():
        assert all((site / path).is_file() for path in paths), page
    assert "index.html" not in sources


def test_every_guide_is_in_one_guides_group_and_every_menu_item_has_an_icon(site):
    config = yaml.safe_load((site / "_quarto.yml").read_text(encoding="utf-8"))
    guides = config["website"]["sidebar"]["contents"][2]
    assert guides["section"] == "Guides"
    assert [group["section"] for group in guides["contents"][1:]] == ["Writing", "Publishing", "Automation", "Extending"]
    listed = [page for group in guides["contents"][1:] for page in group["contents"]]
    assert len(listed) == len(set(listed))
    for folder in ("guides", "automation"):
        for page in (DOCS / folder).glob("*.md"):
            if page.name != "index.md":
                assert any(item.startswith(f"{folder}/{page.stem}.") for item in listed), page.name
    for item in config["website"]["navbar"]["right"]:
        for entry in item.get("menu", []):
            if item.get("text") != "Forges" and "href" in entry:  # Forges: DesignForge's menu (F2)
                assert entry.get("icon"), (item.get("text"), entry.get("text"))


def test_get_started_reads_in_order_and_every_page_is_on_the_site(site):
    config = yaml.safe_load((site / "_quarto.yml").read_text(encoding="utf-8"))
    section = config["website"]["sidebar"]["contents"][0]
    assert section["section"] == "Get started"
    groups = {(g.get("section") or ""): [i["href"] for i in g.get("contents", [g])] for g in section["contents"]}
    assert groups == {
        "": ["getting-started.md"],
        "First steps": ["get-started/what-is-docforge.md", "get-started/install.md", "get-started/quickstart.md"],
        "How it works": ["concepts/core.md", "concepts/document-types.md", "concepts/stack.md"],
        "Help": ["get-started/faq.md", "get-started/troubleshooting.md"],
    }
    assert section["contents"][0]["text"] == "Overview"
    # The top bar's menu lists the same pages in the same order, under the same headings.
    menu = config["website"]["navbar"]["right"][0]["menu"]
    assert [i["text"] for i in menu if "href" not in i and i["text"] != "---"] == ["First steps", "How it works", "Help"]
    assert [i["href"] for i in menu if "href" in i] == [h for hrefs in groups.values() for h in hrefs]
    assert all((site / i["href"]).is_file() and i["icon"] for i in menu if "href" in i)


def test_a_type_page_opens_with_its_actions_and_ends_with_related_types(site):
    page = (site / "packs" / "architecture" / "types" / "adr.md").read_text(encoding="utf-8")
    assert 'href="#commands"><i class="bi bi-pencil-square" aria-hidden="true"></i>Start a draft</a>' in page
    assert 'href="#sample"><i class="bi bi-eye" aria-hidden="true"></i>See the sample</a>' in page
    assert "Its Markdown source</a>" in page and 'class="site-btn"' in page
    related = page.split("## Related types", 1)[1]
    assert "Written in the same phase of an initiative." in related
    assert 'href="../../../packs/architecture/types/sad.html"' in related
    assert 'href="../../../packs/architecture/types/adr.html"' not in related


def test_related_types_stay_in_the_phase_and_leave_the_type_out():
    from docforge.docsite.build import related_types

    pack = next(p for p in load_packs() if p.site and p.site.phases)
    phase = pack.site.phases[0]
    for doc_type in phase.types:
        related = related_types(pack, doc_type)
        assert doc_type not in related and set(related) <= set(phase.types) and len(related) <= 6


def test_the_packs_page_lays_the_pack_cards_three_by_three(site):
    page = (site / "concepts" / "packages.md").read_text(encoding="utf-8")
    assert '<div class="site-shelf">' in page and 'class="site-card site-book' in page


def test_every_docs_page_has_its_metadata_line_and_edit_links(site):
    page = (site / "glossary.md").read_text(encoding="utf-8")
    assert '<div class="site-pagemeta">' in page and "min read" in page
    assert "/edit/main/docs/glossary.md" in page and "Report an issue" in page
    assert page.index("site-pagemeta") < page.index("site-pagetools")
