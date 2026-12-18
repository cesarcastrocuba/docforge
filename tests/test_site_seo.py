"""Search metadata after Quarto renders (docforge.design.seo). All content is invented."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from xml.etree import ElementTree

from docforge.design.seo import apply_seo, write_lastmod_sources

NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
URL = "https://example.org/bakery/"


def _page(title: str, canonical: str) -> str:
    return (
        "<!DOCTYPE html>\n<html lang=\"en\"><head>\n"
        f"<title>{title}</title>\n<link rel=\"canonical\" href=\"{canonical}\">\n"
        "</head><body><h1>x</h1></body></html>\n"
    )


def _project(tmp_path: Path) -> Path:
    project = tmp_path / "project"
    site = project / "_site"
    (site / "site").mkdir(parents=True)
    (site / "site_libs").mkdir()
    (project / "_quarto.yml").write_text(
        "website:\n  title: Bakery\n  site-url: https://example.org/bakery\n  description: Invented cases.\n",
        encoding="utf-8",
    )
    (site / "index.html").write_text(_page("Bakery", URL), encoding="utf-8")
    (site / "site" / "orders.html").write_text(_page("Orders – Bakery", URL + "site/orders.html"), encoding="utf-8")
    (site / "site" / "moved.html").write_text(
        '<html><head><meta http-equiv="refresh" content="0; url=orders.html">'
        f'<link rel="canonical" href="{URL}site/orders.html"></head></html>',
        encoding="utf-8",
    )
    (site / "site_libs" / "x.html").write_text("<html><head></head></html>", encoding="utf-8")
    (site / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        f"<url><loc>{URL}index.html</loc><lastmod>2030-01-01T10:00:00.000Z</lastmod></url>"
        f"<url><loc>{URL}site/orders.html</loc><lastmod>2030-01-01T10:00:00.000Z</lastmod></url>"
        "</urlset>\n",
        encoding="utf-8",
    )
    return project


def _commit(repo: Path, date: str) -> None:
    env = {"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date, "HOME": str(repo), "PATH": "/usr/bin:/bin"}
    for args in (["init", "-q"], ["add", "cases"], ["commit", "-q", "-m", "cases"]):
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.org", "-C", str(repo), *args],
            check=True,
            capture_output=True,
            env=env,
        )


def test_pages_get_og_url_og_type_and_json_ld(tmp_path):
    project = _project(tmp_path)
    site = project / "_site"
    assert apply_seo(site) == 2

    home = (site / "index.html").read_text(encoding="utf-8")
    assert f'<meta property="og:url" content="{URL}">' in home
    assert '<meta property="og:type" content="website">' in home
    ld = json.loads(home.split('<script type="application/ld+json">')[1].split("</script>")[0])
    assert ld["@type"] == "WebSite" and ld["name"] == "Bakery" and ld["url"] == URL

    page = (site / "site" / "orders.html").read_text(encoding="utf-8")
    ld = json.loads(page.split('<script type="application/ld+json">')[1].split("</script>")[0])
    assert ld["@type"] == "BreadcrumbList"
    assert [item["name"] for item in ld["itemListElement"]] == ["Bakery", "Orders"]

    assert "og:url" not in (site / "site" / "moved.html").read_text(encoding="utf-8")
    assert "og:url" not in (site / "site_libs" / "x.html").read_text(encoding="utf-8")
    assert apply_seo(site) == 0  # a second run changes nothing


def test_the_sitemap_is_dated_by_the_sources_not_the_render(tmp_path):
    project = _project(tmp_path)
    (project / "cases" / "orders").mkdir(parents=True)
    (project / "cases" / "orders" / "case.md").write_text("# Orders\n", encoding="utf-8")
    _commit(project, "2026-03-04T12:00:00")
    write_lastmod_sources(project, {"site/orders.html": ["cases/orders"], "index.html": []})
    apply_seo(project / "_site")

    root = ElementTree.parse(project / "_site" / "sitemap.xml").getroot()
    dates = {url.findtext(f"{NS}loc"): url.findtext(f"{NS}lastmod") for url in root}
    assert dates == {URL: None, URL + "site/orders.html": "2026-03-04"}


def test_a_site_without_site_url_is_left_alone(tmp_path):
    project = _project(tmp_path)
    (project / "_quarto.yml").write_text("website:\n  title: Bakery\n", encoding="utf-8")
    before = (project / "_site" / "index.html").read_text(encoding="utf-8")
    assert apply_seo(project / "_site") == 0
    assert (project / "_site" / "index.html").read_text(encoding="utf-8") == before


def test_the_404_page_gets_no_metadata_and_leaves_the_sitemap(tmp_path):
    project = _project(tmp_path)
    site = project / "_site"
    (site / "404.html").write_text(_page("Page not found – Bakery", URL + "404.html"), encoding="utf-8")
    sitemap = (site / "sitemap.xml").read_text(encoding="utf-8")
    (site / "sitemap.xml").write_text(
        sitemap.replace("</urlset>", f"<url><loc>{URL}404.html</loc></url></urlset>"), encoding="utf-8"
    )
    assert apply_seo(site) == 2
    assert "og:url" not in (site / "404.html").read_text(encoding="utf-8")
    root = ElementTree.parse(site / "sitemap.xml").getroot()
    assert URL + "404.html" not in {url.findtext(f"{NS}loc") for url in root}
