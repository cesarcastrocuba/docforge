"""Example repositories: init-repo, site build and site check (platform O R1–R3b).

All content is invented.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest
import yaml

from docforge.site.build import SiteError, discover, site_build
from docforge.site.check import site_check
from docforge.site.template import init_repo

ROOT = Path(__file__).resolve().parents[1]
ADR = ROOT / "tests" / "fixtures" / "exchange" / "orders-adr"
RELEASE = "https://example.org/releases/download/v1.0.0/"


def _repo(path: Path) -> Path:
    init_repo(path, title="Bakery examples", summary="Invented bakery cases.")
    case = path / "cases" / "bakery"
    design = case / "design"
    shutil.copytree(ADR, design / "adr" / "0001-queue")
    (design / "draft.md").write_text(
        "---\ntitle: \"Bakery design\"\nlanguage: \"en\"\n---\n\n# Bakery design\n\n"
        "Orders wait in a queue; see [the decision](adr/0001-queue/draft.md).\n"
    )
    # A stale output from an earlier, different build must not be offered.
    (design / "adr" / "0001-queue" / "draft.pptx").write_bytes(b"stale")
    (case / "case.md").write_text("---\ntitle: Bakery orders\nsummary: A bakery at peak.\nsource:\n  title: Invented bakery book\n  url: https://example.org/bakery-book\n  section: '2'\n---\n\n# Bakery orders\n\nOrders time out on Saturdays.\n")
    (case / "assumptions.yaml").write_text(
        "case: bakery\nassumptions:\n  - id: peak\n    value: \"40 orders a minute | Saturdays\"\n"
        "    used_in: [design, adr]\n    why: \"The book gives no rate.\"\n    status: approved\n"
    )
    (design / "adr" / "0001-queue" / "site.yaml").write_text("summary: A queue absorbs the peak.\nsection: '2.3'\nshows:\n  - A decision with a container diagram\n")
    return path


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    repo = _repo(tmp_path_factory.mktemp("site") / "examples")
    summary = site_build(repo, release_url=RELEASE, log=lambda line: None)
    return repo, summary


def test_init_repo_writes_the_template(tmp_path):
    written = {p.relative_to(tmp_path).as_posix() for p in init_repo(tmp_path / "r")}
    for name in ("README.md", "NOTICE.md", "LICENSE", "LICENSE-CODE", "docforge.lock",
                 "catalog-entry.json", "_quarto.yml", "Makefile", ".gitignore",
                 ".github/workflows/ci.yml", ".github/workflows/release.yml"):
        assert f"r/{name}" in written, name
    assert "Attribution-ShareAlike 4.0 International" in (tmp_path / "r" / "LICENSE").read_text()
    assert "MIT License" in (tmp_path / "r" / "LICENSE-CODE").read_text()


def test_release_workflow_calls_docforge_reusable_release_at_the_lock_commit(tmp_path):
    sha = "a" * 40
    init_repo(tmp_path / "r", ref=sha)
    text = (tmp_path / "r" / ".github" / "workflows" / "release.yml").read_text()
    workflow = yaml.safe_load(text)
    job = workflow["jobs"]["release"]
    assert job["uses"] == f"cesarcastrocuba/docforge/.github/workflows/reusable-cases-release.yml@{sha}"
    assert job["with"]["tag"] == "${{ inputs.tag || github.ref_name }}"
    assert job["permissions"] == {"contents": "write", "pages": "write", "id-token": "write", "attestations": "write"}
    assert "tag" in workflow[True]["workflow_dispatch"]["inputs"]
    ci = yaml.safe_load((tmp_path / "r" / ".github" / "workflows" / "ci.yml").read_text())
    steps = ci["jobs"]["documents"]["steps"]
    assert steps[0]["with"] == {"persist-credentials": False}
    assert steps[-1]["run"] == 'docforge site read-edition . "$RUNNER_TEMP/read"'


def test_ci_site_job_runs_the_release_site_steps(tmp_path):
    # CoreForge CF-DEC-015: a pull request runs the site build, check, render and audit that the
    # release runs, so a site that would fail to release fails before the merge.
    init_repo(tmp_path / "r", ref="a" * 40)
    ci = yaml.safe_load((tmp_path / "r" / ".github" / "workflows" / "ci.yml").read_text())
    job = ci["jobs"]["site"]
    assert job["name"] == "Site build"
    runs = "\n".join(step.get("run", "") for step in job["steps"])
    release = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "reusable-cases-release.yml"
    release_runs = "\n".join(
        step.get("run", "") for step in yaml.safe_load(release.read_text())["jobs"]["release"]["steps"]
    )
    for command in ("docforge site build . --release-url", "docforge site check .", "quarto render",
                    "docforge site audit _site"):
        assert command in runs and command in release_runs, command


def test_reusable_release_uploads_one_by_one_and_publishes_when_complete():
    # A release of ~470 downloads hit GitHub's secondary rate limit in one
    # `gh release create` and was left a draft without two files.
    path = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "reusable-cases-release.yml"
    text = path.read_text()
    workflow = yaml.safe_load(text)
    steps = workflow["jobs"]["release"]["steps"]
    attach = next(step for step in steps if step.get("name") == "Attach the downloads to the release")
    assert "--draft" in attach["run"]
    assert 'gh release upload "$TAG" "$1" --clobber' in attach["run"]
    assert attach["run"].rstrip().endswith('gh release edit "$TAG" --draft=false --latest')
    assert "site/downloads/*" not in attach["run"].split("gh release create")[1].splitlines()[0]
    assert "releases/download/${TAG}/" in text
    assert any(step.get("run", "").startswith("docforge site read-edition") for step in steps)
    assert workflow["jobs"]["deploy"]["needs"] == "release"


def test_lock_pin_moves_the_release_workflow_too(tmp_path):
    from docforge.lock import pin_lock, read_lock

    repo = tmp_path / "r"
    init_repo(repo, ref="b" * 40)
    sha = "c" * 40
    pin_lock(repo, "v9.8.7", sha=sha)
    assert read_lock(repo / "docforge.lock")["ref"] == sha
    text = (repo / ".github" / "workflows" / "release.yml").read_text()
    assert f"reusable-cases-release.yml@{sha} # v9.8.7\n" in text
    assert "b" * 40 not in text



def test_lock_pin_grants_the_origin_seal_to_an_older_caller(tmp_path):
    # DOC-DEC-004: a caller written before 0.17.0 lacks attestations: write; the pin adds it once.
    from docforge.lock import pin_lock

    repo = tmp_path / "r"
    init_repo(repo, ref="b" * 40)
    path = repo / ".github" / "workflows" / "release.yml"
    old = "\n".join(line for line in path.read_text().splitlines() if "attestations:" not in line) + "\n"
    path.write_text(old)
    pin_lock(repo, "v9.8.7", sha="c" * 40)
    pin_lock(repo, "v9.8.8", sha="d" * 40)
    text = path.read_text()
    assert text.count("attestations: write") == 1
    job = yaml.safe_load(text)["jobs"]["release"]
    assert job["permissions"]["attestations"] == "write"
    assert job["permissions"]["id-token"] == "write"

def test_read_edition_writes_documents_and_readmes(built, tmp_path):
    from docforge.site.read_edition import ReadEditionError, site_url, write_edition

    repo, _ = built
    output = tmp_path / "read"
    pages = write_edition(repo, output, "v1.0.0", "https://example.org/")
    assert pages == 2
    assert (output / "README.md").read_text().count("v1.0.0") == 1
    case_readmes = list((output / "cases").glob("*/README.md"))
    assert len(case_readmes) == 1 and "## Documents" in case_readmes[0].read_text()
    drafts = sorted(output.rglob("draft.md"))
    assert len(drafts) == 2 and all(d.read_text().startswith("# ") for d in drafts)
    with pytest.raises(ReadEditionError):
        write_edition(repo, output)
    assert site_url("Owner/name") == "https://owner.github.io/name/"
    assert site_url("") == ""


def test_init_repo_refuses_a_folder_that_is_not_empty(tmp_path):
    (tmp_path / "keep.txt").write_text("mine")
    with pytest.raises(ValueError):
        init_repo(tmp_path)


def test_discover_skips_build_output_folders(built):
    repo, _ = built
    documents = discover(repo)[0].documents
    # The ADR under the design drops the parent's folder from its slug.
    assert sorted(d.slug for d in documents) == ["adr-0001-queue", "design"]


def test_every_format_and_figure_is_a_download(built):
    repo, summary = built
    manifest = json.loads((repo / "site" / "downloads" / "downloads.json").read_text())
    names = {item["file"] for item in manifest["files"]}
    key = "bakery--adr-0001-queue"
    for suffix in (".docx", ".pdf", ".txt", ".html", "--md.zip", "--qmd.zip", "--source.md",
                   "--figure-1.svg", "--figure-1.png", "--figure-1.pdf", "--figure-1.mmd", "--figure-1.yaml"):
        assert key + suffix in names, suffix
    assert {"bakery.zip", "all-cases.zip"} <= names
    assert all(len(item["sha256"]) == 64 and item["size"] > 0 for item in manifest["files"])


def test_a_case_zip_carries_its_licences_and_sources(built):
    import zipfile

    repo, _ = built
    expected = {name for name in ("NOTICE.md", "LICENSE", "LICENSE-CODE", "resources/sources.yaml") if (repo / name).is_file()}
    with zipfile.ZipFile(repo / "site" / "downloads" / "bakery.zip") as archive:
        names = set(archive.namelist())

    assert "NOTICE.md" in expected and "LICENSE" in expected  # the template writes them
    assert expected <= names
    assert "bakery/case.md" in names


def test_pages_link_the_release_and_pass_the_check(built):
    repo, _ = built
    page = (repo / "site" / "bakery" / "adr-0001-queue.qmd").read_text()
    # One Download menu in the header card: the document's formats, then the diagram files by figure.
    menu = page.split('<details class="df-download">', 1)[1].split("</details>", 1)[0]
    assert page.count('class="df-download"') == 1
    assert f'href="{RELEASE}bakery--adr-0001-queue.docx"' in menu
    assert f'href="{RELEASE}bakery--adr-0001-queue--figure-1.mmd"' in menu and "Figure 1" in menu
    # No row of buttons under the figure (owner review, round 3).
    assert "btn-outline-primary" not in page and "::: {.downloads}" not in page
    assert "](adr-0001-queue_files/diagram-1.svg)" in page
    assert (repo / "site" / "bakery" / "adr-0001-queue_files" / "diagram-1.svg").is_file()
    # The drawn diagram shows as Preview | YAML tabs on the page.
    tabs = page[page.index("::: {.panel-tabset .df-example}"):]
    assert tabs.index("###### Preview") < tabs.index("diagram-1.svg") < tabs.index("###### YAML")
    assert "```yaml\n" in tabs
    assert site_check(repo, release_url=RELEASE) == []
    catalog = json.loads((repo / "site" / "catalog-entry.json").read_text())
    assert catalog["cases"][0]["download"] == RELEASE + "bakery.zip"


def test_the_check_catches_a_changed_download(built, tmp_path):
    repo, _ = built
    copy = tmp_path / "copy"
    shutil.copytree(repo, copy)
    (copy / "site" / "downloads" / "bakery--adr-0001-queue.txt").write_text("changed")
    problems = site_check(copy, release_url=RELEASE)
    assert any("SHA-256" in problem for problem in problems)


def test_zips_are_reproducible(built):
    repo, _ = built
    before = (repo / "site" / "downloads" / "SHA256SUMS").read_text()
    site_build(repo, release_url=RELEASE, log=lambda line: None)
    after = (repo / "site" / "downloads" / "SHA256SUMS").read_text()
    def sums(text):
        return {line.split("  ")[1]: line.split("  ")[0] for line in text.splitlines()}

    changed = sorted(name for name, digest in sums(after).items() if sums(before).get(name) != digest)
    assert changed == []


def test_a_validation_error_stops_the_site(tmp_path):
    repo = _repo(tmp_path / "r")
    draft = repo / "cases" / "bakery" / "design" / "adr" / "0001-queue" / "draft.md"
    draft.write_text(draft.read_text().replace("## Follow-up", "## Follow-up\n\n[TODO: owner]"))
    with pytest.raises(SiteError):
        site_build(repo, documents_only=True, log=lambda line: None)


def test_links_between_documents_point_to_their_pages_and_stale_outputs_stay_out(built):
    repo, _ = built
    page = (repo / "site" / "bakery" / "design.qmd").read_text()
    assert "](adr-0001-queue.qmd)" in page and not re.search(r"\]\([^)]*draft\.md\)", page)
    manifest = json.loads((repo / "site" / "downloads" / "downloads.json").read_text())
    assert not any(item["file"].endswith(".pptx") for item in manifest["files"])


def test_pages_link_back_to_the_section_they_come_from(built):
    repo, _ = built
    case_page = (repo / "site" / "bakery" / "index.qmd").read_text()
    assert 'Derived from <a href="https://example.org/bakery-book"><i>Invented bakery book</i></a>, section 2.' in case_page
    adr_page = next((repo / "site" / "bakery").glob("adr-0001*.qmd")).read_text()
    assert "section 2.3." in adr_page


def test_the_site_root_is_the_home_page(built):
    # The root is the home itself, not a redirect; the old site/index.html redirects to it.
    repo, _ = built
    home = (repo / "index.qmd").read_text()
    assert yaml.safe_load(home.split("---")[1])["aliases"] == ["site/index.html"]
    assert not (repo / "site" / "index.qmd").exists()
    config = yaml.safe_load((repo / "_quarto.yml").read_text())
    assert config["project"]["render"][0] == "index.qmd"


def test_the_case_page_lists_its_assumptions(built):
    repo, _ = built
    case_page = (repo / "site" / "bakery" / "index.qmd").read_text()
    assert "## Assumptions" in case_page
    assert "| 40 orders a minute \\| Saturdays | The book gives no rate. | design, adr |" in case_page


def test_a_figure_without_a_mermaid_export_still_ships(tmp_path):
    repo = tmp_path / "examples"
    init_repo(repo, title="Unit examples", summary="Invented unit charts.")
    doc = repo / "cases" / "rollout" / "plan"
    doc.mkdir(parents=True)
    (doc / "draft.md").write_text(
        "---\ntitle: \"Rollout\"\nlanguage: \"en\"\n---\n\n# Rollout\n\n"
        "A release reaches the internal stamp first and the pooled stamps after it.\n\n"
        "```diagram\ntype: units\nid: fig-rings\ntitle: \"Stamps per ring\"\n"
        "alt: \"One stamp, then two.\"\nunit: \"one stamp\"\nsteps: [\"1\", \"2\"]\n"
        "series:\n  - {label: \"Pooled\", counts: [1, 2]}\n```\n"
    )
    site_build(repo, release_url=RELEASE, log=lambda line: None)
    manifest = json.loads((repo / "site" / "downloads" / "downloads.json").read_text())
    figures = {item["format"] for item in manifest["files"] if item["kind"] == "diagram"}
    assert {"svg", "png", "pdf", "yaml"} <= figures
    assert "mermaid" not in figures


def test_a_document_page_says_which_standards_its_type_follows(tmp_path):
    from types import SimpleNamespace

    from docforge.site.build import _standards_line

    assert _standards_line(tmp_path, SimpleNamespace(doc_type="adr")) == (
        "**Follows** [MADR 4.0.0](https://adr.github.io/madr/) (alignment, not a certification)."
    )
    assert _standards_line(tmp_path, SimpleNamespace(doc_type="generic")) == ""


def test_the_home_page_shows_each_case_as_a_card(built):
    repo, _ = built
    home = (repo / "index.qmd").read_text()
    assert '<article class="book df-card" data-types=' in home and 'href="site/bakery/index.html"' in home
    assert '<div class="cover' in home and 'class="df-cover"' not in home
    # The README's opening is on the Overview page, not repeated on the home.
    assert "## Overview" not in home
    # Each card says its phases and each type chip its phase, for the phase filter; a package
    # without phases (generic) has none, and with fewer than two phases there is no phase filter.
    assert 'data-phases=""' in home and 'data-type="generic" data-phase-of=""' in home
    assert 'class="df-chips df-phase-filter"' not in home


def test_the_standards_table_says_the_phase_and_the_usual_role():
    from docforge.packs import load_packs
    from docforge.site.build import phase_of, type_role

    architecture = next(p for p in load_packs() if p.name == "architecture")
    # Every architecture type names the role that usually writes it (owner review, round 3).
    assert set(architecture.site.roles) == set(architecture.doc_types)
    assert type_role("adr") == "Software or application architect" and phase_of("adr") == "Design" and phase_of("generic") == ""
    assert type_role("arch-review") == "Architecture board"


def test_the_standards_table_has_phase_and_role_columns(built):
    repo, _ = built
    home = (repo / "index.qmd").read_text()
    assert "| Document type | Phase | Usually written by | Standard | Cases |" in home
    assert "`generic` | — | — | DocForge's own structure | Bakery orders |" in home


def test_a_case_page_has_one_documents_section(built):
    repo, _ = built
    case_page = (repo / "site" / "bakery" / "index.qmd").read_text()
    assert case_page.count("## Documents") == 1


def test_the_catalog_entry_names_the_docforge_that_built_it(built):
    from docforge.site.template import docforge_version

    repo, _ = built
    entry = json.loads((repo / "site" / "catalog-entry.json").read_text(encoding="utf-8"))
    assert entry["docforge"] == docforge_version()


def test_the_site_writes_robots_and_an_llms_guide_of_its_cases(built):
    repo, _ = built
    assert "Sitemap: " in (repo / "robots.txt").read_text(encoding="utf-8")
    guide = (repo / "llms.txt").read_text(encoding="utf-8")
    assert guide.startswith("# ") and "## Cases" in guide and "/site/bakery/index.html" in guide
    config = yaml.safe_load((repo / "_quarto.yml").read_text(encoding="utf-8"))
    assert config["website"]["open-graph"]["image"].endswith("og-examples.png")


def test_the_case_page_has_the_brief_and_the_document_map(built):
    repo, _ = built
    case_page = (repo / "site" / "bakery" / "index.qmd").read_text()
    assert 'class="df-case-hero"' in case_page and "## Documents {#documents}" in case_page
    assert case_page.count('class="df-doc"') == len(list((repo / "site" / "bakery").glob("*.qmd"))) - 1
    adr = next((repo / "site" / "bakery").glob("adr-0001*.qmd")).read_text()
    assert 'class="df-doc-head"' in adr and "document 1 of" in adr or "document 2 of" in adr


def test_the_home_opens_with_the_shared_hero_and_doors(built):
    repo, _ = built
    home = (repo / "index.qmd").read_text()
    # DF-DEC-005: the case sites' home uses DesignForge's full-width hero, as the books' web home.
    assert 'class="site-hero site-hero-home"' in home and 'class="site-doors"' in home
    assert 'class="home-hero"' not in home and 'class="paths"' not in home


def test_the_home_filters_cases_by_document_type(built):
    repo, _ = built
    home = (repo / "index.qmd").read_text()
    # The fixture's documents are generic: a type outside the packs' order still gets its chip.
    assert 'data-type="generic"' in home and 'data-types="generic"' in home


def test_the_sidebar_holds_the_cases_in_one_collapsible_section(built):
    repo, _ = built
    sidebar = yaml.safe_load((repo / "_quarto.yml").read_text())["website"]["sidebar"]["contents"]
    cases = next(entry for entry in sidebar if entry.get("section") == "Cases")
    assert cases["contents"][0]["contents"][0]["text"] == "The case"
    # Overview opens the menu, as on the other sites, and is a page of its own: the toolkit's
    # chrome drops a first entry that links the home.
    assert sidebar[0] == {"href": "site/overview.qmd", "text": "Overview"}
    overview = (repo / "site" / "overview.qmd").read_text()
    assert overview.startswith("---\ntitle: Overview\n") and "## The cases" in overview and "(bakery/index.qmd)" in overview


def test_a_case_page_offers_its_download_once_and_document_pages_keep_one_h1(built):
    # Owner review 2026-12-06: the hero holds the download; a document's sections are h2.
    repo, _ = built
    case_page = (repo / "site" / "bakery" / "index.qmd").read_text()
    assert "{#download}" not in case_page
    for page in (repo / "site" / "bakery").glob("*.qmd"):
        if page.name != "index.qmd":
            assert not re.search(r"^# ", page.read_text(), re.M), page.name


def test_a_long_case_summary_is_cut_for_the_meta_description(tmp_path):
    from docforge.docsite.build import page_description

    summary = "A bakery " + "sells bread every morning and " * 10 + "closes at noon."
    short = page_description(summary)
    assert len(short) <= 160 and short.endswith("…")


def test_a_document_links_its_markdown_on_the_read_branch(tmp_path, monkeypatch):
    from docforge.site import build as site_build

    repo = tmp_path / "docforge-enterprise-architecture"
    folder = repo / "cases" / "stock" / "adr" / "0001-x"
    folder.mkdir(parents=True)
    document = site_build.Document(case="stock", slug="adr-0001-x", folder=folder, doc_type="adr", title="X", meta={})
    url = site_build.read_url(repo, document)
    assert url == ("https://github.com/cesarcastrocuba/docforge-enterprise-architecture/blob/read/"
                   "cases/stock/adr/0001-x/draft.md")
    document.downloads.append(site_build.Download("x.pdf", "stock", "adr-0001-x", "document", "pdf", "PDF"))
    menu = site_build._download_menu(document, None, url)
    assert menu.index("Read on GitHub") < menu.index(">PDF<")
    # A document outside the repository gets no link.
    assert site_build.read_url(tmp_path / "elsewhere", document) == ""


def test_the_download_labels_say_what_each_file_is():
    from docforge.site.build import FORMAT_LABELS, ZIP_LABELS

    assert FORMAT_LABELS["source"] == "DocForge source (draft.md)"
    assert ZIP_LABELS == {"md": "Markdown with figures (zip)", "qmd": "Quarto project (zip)"}


def test_the_cases_index_maps_each_case_to_its_source_sections(built):
    from docforge.site.build import CASES_INDEX_SCHEMA, case_sections

    repo, _ = built
    index = json.loads((repo / "site" / "cases-index.json").read_text(encoding="utf-8"))
    # The same file is a release asset, so a book's toolkit can read the latest one.
    assert (repo / "site" / "downloads" / "cases-index.json").read_text(encoding="utf-8") == json.dumps(index, indent=2) + "\n"
    assert index["schema"] == CASES_INDEX_SCHEMA and index["release_url"] == RELEASE
    case = index["cases"][0]
    assert case["slug"] == "bakery" and case["title"] == "Bakery orders"
    assert case["url"].endswith("site/bakery/index.html")
    assert case["source"] == {"title": "Invented bakery book", "url": "https://example.org/bakery-book", "sections": ["2"]}
    assert case_sections({"section": "18.1.4, 18.2.3; 18.2.4"}) == ["18.1.4", "18.2.3", "18.2.4"]
    assert case_sections({"section": ["A.1", 12]}) == ["A.1", "12"]
    assert case_sections({}) == []


def test_the_site_lists_what_dates_each_page(built):
    repo, _ = built
    sources = json.loads((repo / "_lastmod.json").read_text(encoding="utf-8"))
    assert sources["site/bakery/index.html"] == ["cases/bakery"]
    assert sources["site/bakery/design.html"] == ["cases/bakery/design"]
    assert sources["index.html"] == ["README.md", "cases/bakery"]
    for page in sources:
        assert (repo / page.replace(".html", ".qmd")).is_file()
    assert "_lastmod.json" in (repo / ".gitignore").read_text(encoding="utf-8")


def test_a_case_source_links_the_book_web_edition_not_github():
    from docforge.site.build import source_web_url

    blob = {"url": "https://github.com/o/handbook-x/blob/v1.0.0/manuscript/chapters/ch1-intro.qmd"}
    assert source_web_url(blob) == "https://o.github.io/handbook-x/manuscript/chapters/ch1-intro.html"
    assert source_web_url(blob, page=False) == "https://o.github.io/handbook-x/"
    anchored = {**blob, "site_url": "https://o.github.io/handbook-x/manuscript/chapters/ch1-intro.html#sec-a"}
    assert source_web_url(anchored).endswith("#sec-a")
    assert source_web_url({"url": "https://example.com/report"}) == "https://example.com/report"
    assert source_web_url({}) == ""


def test_a_document_page_has_no_page_viewer(built):
    # DesignForge DF-DEC-008: the document's page is its web page; no pictures of its PDF beside it.
    repo, _ = built
    assert not list((repo / "site" / "bakery").glob("*.viewer"))
    page = next((repo / "site" / "bakery").glob("*.qmd")).read_text(encoding="utf-8")
    assert "df-view-pages" not in page

def test_reusable_release_seals_every_download_before_attaching_it():
    # DOC-DEC-004: an origin seal (GitHub build-provenance attestation) for every download.
    path = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "reusable-cases-release.yml"
    job = yaml.safe_load(path.read_text())["jobs"]["release"]
    assert job["permissions"]["id-token"] == "write"
    assert job["permissions"]["attestations"] == "write"
    names = [step.get("name") for step in job["steps"]]
    seal = names.index("Seal the origin of every download")
    assert names.index("Build documents, downloads and pages") < seal
    assert names[seal + 1] == "Attach the downloads to the release"
    step = job["steps"][seal]
    assert step["uses"].startswith("actions/attest@")
    assert step["with"]["subject-path"] == "site/downloads/*"
