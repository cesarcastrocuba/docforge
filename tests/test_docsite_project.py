"""The generated Project pages of the DocForge site (DOC-DEC-001)."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import yaml
from coreforge import projectsite as ps

from docforge.design.portal import project_menu
from docforge.docsite import project

REGISTER = """# Decisions

| ID | Status | Decision | Rationale |
| --- | --- | --- | --- |
| XF-DEC-001 | Approved | Owner decision 2026-12-01: DocForge draws with it ([testing](testing.md)). More text. | Why. |
| XF-DEC-002 | Approved | Owner decision 2026-12-02: nothing about the document tool. | Why. |
"""


def _fake(url, token=None):
    if url == f"{project.API}/docforge":
        return {"has_discussions": True}
    if url.startswith(project.GISCUS_API):
        return {"repositoryId": "R_1", "categories": [{"id": "C_9", "name": "Announcements"}]}
    if url.endswith("/releases?per_page=100"):
        return [{"tag_name": "v0.12.0", "name": "DocForge 0.12.0", "published_at": "2026-12-18T10:02:28Z",
                 "html_url": "https://github.com/x/docforge/releases/tag/v0.12.0", "body": "# Notes\\n\\nA 404 page.",
                 "draft": False},
                {"tag_name": "v0.13.0", "draft": True}]
    if "/compare/" in url:
        return {"ahead_by": 3}
    if "/pulls?" in url:
        return [{"number": 100, "title": "feat: menu", "html_url": "https://github.com/x/docforge/pull/100", "draft": False}]
    if "/actions/runs" in url:
        run = {"status": "completed", "event": "push", "updated_at": "2026-12-20T10:00:00Z"}
        return {"workflow_runs": [
            run | {"name": "CI", "conclusion": "success", "path": ".github/workflows/ci.yml", "html_url": "https://r/1"},
            run | {"name": "CI", "conclusion": "failure", "path": ".github/workflows/ci.yml", "html_url": "https://r/0"},
            run | {"name": "Dependency graph", "conclusion": "success", "path": "dynamic/graph", "html_url": "https://r/2"},
        ]}
    if url == project.ROADMAP_JSON:
        return {"schema": "forge-platform.roadmap/1", "rows": [
            {"work": "Pack pages", "repositories": "DocForge, this site", "column": "In progress", "state": "Open."},
            {"work": "Books", "repositories": "The books", "column": "Planned", "state": "Waiting."}]}
    if url == project.REGISTRY:
        return {"stack": {"forges": {"coreforge": {"version": "v9.0.0", "sha": "abc"}}},
                "repos": [{"name": "docforge-cases", "title": "Cases", "site": "https://x/cases/", "uses": ["docforge"]},
                          {"name": "other", "uses": ["python"]}]}
    if url.endswith("/coreforge/main/docs/decisions.md"):
        return REGISTER
    raise OSError("offline")


def _facts(tmp_path):
    now = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)
    return project.fetch_project(tmp_path, fetch=_fake, token="", now=now, log=lambda *_: None)


def test_fetch_project_keeps_what_answered_and_names_what_did_not(tmp_path):
    facts = _facts(tmp_path)
    assert json.loads((tmp_path / "project.json").read_text())["gathered"] == "2026-12-20 12:00 UTC"
    assert [r["tag"] for r in facts["releases"]] == ["v0.12.0"]
    assert facts["since_release"] == {"tag": "v0.12.0", "commits": 3}
    # The latest run of each of the repository's own workflows, not GitHub's dynamic ones.
    assert facts["runs"] == [{"workflow": "CI", "conclusion": "success", "date": "2026-12-20", "url": "https://r/1"}]
    assert facts["registry"]["used_by"] == [{"name": "docforge-cases", "title": "Cases", "site": "https://x/cases/"}]
    assert facts["decisions"]["coreforge"] == [
        {"id": "XF-DEC-001", "status": "Approved", "summary": "DocForge draws with it ([testing](testing.md))."}]
    assert "decisions designforge: OSError" in facts["missing"]
    assert project.load_facts(tmp_path) == facts


def test_the_pages_show_the_gathered_facts(tmp_path):
    pages = project.project_pages(tmp_path, _facts(tmp_path))
    text = {path.relative_to(tmp_path).as_posix(): page for path, page in pages.items()}
    assert set(text) == {"project/roadmap.qmd", "project/releases.qmd", "project/status.qmd",
                         "project/changelog.qmd", "project/decisions.qmd", "project/security.qmd",
                         "project/licences.qmd", "reference/dependencies.qmd"}
    for page in text.values():
        assert yaml.safe_load(page.split("---\n")[1])["title"]
    # The platform's roadmap look (CoreForge 0.26.0): an open row is a card, its repositories under it.
    assert '<h3>Pack pages</h3><p class="site-note">DocForge, this site</p>' in text["project/roadmap.qmd"]
    assert "Books" not in text["project/roadmap.qmd"]
    # A release date keeps to one line (non-breaking hyphens, CoreForge 0.26.0).
    assert "[v0.12.0](https://github.com/x/docforge/releases/tag/v0.12.0) | 2026\u201112\u201118 |" in text["project/releases.qmd"]
    status = text["project/status.qmd"]
    assert f"| Version in `main` | {project.version()} |" in status and "| Commits on `main` since v0.12.0 | 3 |" in status
    # The workflows are health lights (CoreForge 0.26.0).
    assert '<a href="https://r/1">CI</a> passing' in status and "[#100]" in status
    assert "newer release: v9.0.0" in status
    # Release notes keep their text, their headings below the page's own.
    assert "### Notes" in text["project/changelog.qmd"] and "A 404 page." in text["project/changelog.qmd"]
    decisions = text["project/decisions.qmd"]
    assert "DOC-DEC-001" in decisions and "XF-DEC-001" in decisions and "XF-DEC-002" not in decisions
    # A register's relative link points at its own repository, so the site has no broken link.
    assert "[testing](https://github.com/cesarcastrocuba/coreforge/blob/main/docs/testing.md)" in decisions
    assert "Not checked in this build: [its register](https://github.com/cesarcastrocuba/designforge/" in decisions
    assert "/security)" in text["project/security.qmd"]
    assert "| CoreForge |" not in text["project/licences.qmd"] and "| coreforge |" in text["project/licences.qmd"]
    assert "[Cases](https://x/cases/)" in text["reference/dependencies.qmd"]


def test_offline_pages_say_what_was_not_checked(tmp_path):
    pages = project.project_pages(tmp_path, {})
    status = pages[tmp_path / "project" / "status.qmd"]
    assert "Not checked in this build" in status
    assert "newer release" not in status and "the latest releases were not checked" in status
    assert "Not checked in this build" in pages[tmp_path / "project" / "releases.qmd"]


def test_every_forge_pin_shows_its_commit():
    deps = project.dependencies()
    forges = {d["name"]: d for d in deps if d["name"] in project.FORGES}
    assert set(forges) == set(project.FORGES)
    assert all(d["direct"] and d["commit"] and len(d["commit"]) == 40 for d in forges.values())
    assert all(d["licence"] for d in deps)


def test_the_project_menu_links_the_eight_pages_on_the_site():
    menu = project_menu("https://github.com/x/docforge")
    links = [i for i in menu["menu"] if "href" in i]
    assert [i["text"] for i in links] == [
        "Status", "Roadmap", "Releases", "Changelog", "Decisions", "Contributing", "Onboarding", "Architecture",
        "Codebase guide", "Security", "Licences"]
    assert all(not i["href"].startswith("http") and i["icon"] for i in links)


def test_the_hand_written_part_of_the_status_is_whats_next():
    assert project.whats_next()


def test_reactions_come_with_the_repositorys_discussions(tmp_path):
    facts = _facts(tmp_path)
    assert facts["discussions"] is True
    giscus = project.giscus(facts)["comments"]["giscus"]
    assert giscus["repo"] == "cesarcastrocuba/docforge" and giscus["reactions-enabled"] is True
    assert giscus["mapping"] == "pathname" and giscus["repo-id"] == "R_1" and giscus["category-id"] == "C_9"
    assert project.giscus({}) == {} and project.giscus({"discussions": False}) == {}
    # Discussions on but the giscus app not answering: no widget, the build does not depend on it.
    assert project.giscus({"discussions": True}) == {}


def test_headings_read_from_files_never_skip_a_level():
    assert ps.demote("## Notes\n\n#### Detail\n", 3) == "### Notes\n\n##### Detail\n"
    assert ps.demote("# A\n\n## B\n", 3) == "### A\n\n#### B\n"
    assert ps.demote("No heading.", 3) == "No heading."


def test_roadmap_rows_link_to_the_platform_site():
    facts = {"gathered": "2026-12-20 12:00 UTC", "roadmap": {"rows": [{
        "work": "Builds on PRs ([Delivery](delivery.md#a-pull-request), [Testing](testing.md), "
                "[DF](https://example.org/x.md))",
        "repositories": "DocForge", "column": "Done", "state": "Done 2026-12-17"}]}}
    page = ps.roadmap_page(project.PROJECT, facts)
    assert f'<a href="{project.PLATFORM}delivery.html#a-pull-request">Delivery</a>' in page
    assert f'<a href="{project.PLATFORM}testing.html">Testing</a>' in page
    assert '<a href="https://example.org/x.md">DF</a>' in page
