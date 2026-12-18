"""Phase 10c: the icon model, the packs as data and ``docforge icons``."""

from __future__ import annotations

import json
import shutil
import urllib.request
import zipfile
from types import SimpleNamespace

import pytest
import yaml
from diagramforge.icons import (
    catalog,
    clear_caches,
    icon_problems,
    load_index,
    load_pack,
    resolve_icon,
    sync_pack,
)
from typer.testing import CliRunner

from docforge.cli import app
from docforge.provenance import verify_release, write_release_manifest
from docforge.renderers.base import parse_draft_markdown

runner = CliRunner()

ALPHA_SVG = (
    b'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" '
    b'viewBox="0 0 24 24"><rect x="2" y="2" width="20" height="20" '
    b'fill="#4477aa"/></svg>'
)
BETA_SVG = (
    b'<svg xmlns="http://www.w3.org/2000/svg" width="32" height="16" '
    b'viewBox="0 0 32 16"><rect width="32" height="16" fill="#aa4477"/></svg>'
)

DEMO_TERMS = "Demo icons are synthetic artwork written for this test suite."


@pytest.fixture
def demo(tmp_path, monkeypatch):
    """A synthetic pack, a synthetic zip and a temporary cache."""
    packs = tmp_path / "packs"
    pack = packs / "demo"
    (pack / "svg").mkdir(parents=True)
    (pack / "svg" / "alpha.svg").write_bytes(ALPHA_SVG)
    (pack / "svg" / "beta.svg").write_bytes(BETA_SVG)
    (pack / "pack.yaml").write_text(
        yaml.safe_dump(
            {
                "name": "demo",
                "title": "Demo icons",
                "release": "2.0",
                "source_url": "",
                "archive": "zip",
                "archive_layout": "demo/<name>.svg",
                "terms": DEMO_TERMS,
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    (pack / "index.yaml").write_text(
        yaml.safe_dump(
            {
                "pack": "demo",
                "release": "2.0",
                "icons": [
                    {
                        "id": "demo/alpha",
                        "file": "demo/alpha.svg",
                        "title": "Alpha Service",
                        "aliases": ["alpha", "alpha-service"],
                        "category": "compute",
                        "technologies": ["Kubernetes"],
                    },
                    {
                        "id": "demo/beta",
                        "file": "demo/Beta-Service.svg",
                        "title": "Beta Service",
                        "aliases": ["beta", "vendor-beta"],
                        "category": "data",
                        "technologies": ["PostgreSQL"],
                    },
                ],
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    (pack / "SOURCE.md").write_text(
        f"# Demo terms\n\n{DEMO_TERMS}\n", encoding="utf-8"
    )
    other = packs / "gcp"
    (other / "svg").mkdir(parents=True)
    (other / "pack.yaml").write_text(
        yaml.safe_dump(
            {
                "name": "gcp",
                "title": "Google Cloud icons",
                "release": "1.0",
                "source_url": "",
                "archive": "zip",
                "archive_layout": "svg/<name>.svg",
                "terms": "Synthetic test pack.",
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    (other / "index.yaml").write_text(
        yaml.safe_dump(
            {
                "pack": "gcp",
                "release": "1.0",
                "icons": [
                    {
                        "id": "gcp/gke",
                        "file": "svg/gke.svg",
                        "title": "Google Kubernetes Engine",
                        "aliases": ["gke"],
                        "category": "compute",
                        "technologies": ["Kubernetes"],
                    }
                ],
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    (other / "SOURCE.md").write_text("# Other terms\n", encoding="utf-8")
    archive = tmp_path / "demo.zip"
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.writestr("demo/alpha.svg", ALPHA_SVG)
        zipped.writestr("demo/Beta-Service.svg", BETA_SVG)
        zipped.writestr("demo/unindexed.svg", ALPHA_SVG)

    monkeypatch.setattr(catalog, "PACKS_DIR", packs)
    cache = tmp_path / "cache"
    monkeypatch.setenv("DOCFORGE_ICON_DIR", str(cache))
    clear_caches()
    yield SimpleNamespace(packs=packs, cache=cache, archive=archive)
    clear_caches()


def diagram_yaml(icon: str = "demo/alpha", pins: str = "") -> str:
    pins_line = f"icons: {{{pins}}}\n" if pins else ""
    return f"""
type: c4-container
title: Orders
{pins_line}elements:
  - {{id: api, kind: container, label: API, technology: Go, description: Serves, at: [0, 0], icon: "{icon}"}}
  - {{id: db, kind: database, label: DB, technology: SQL, description: Stores, at: [1, 0]}}
relations:
  - {{from: api, to: db, label: Reads and writes, technology: SQL}}
"""


# 1. Model and validation


def test_an_alias_or_the_vendor_file_stem_resolves_to_the_canonical_id(demo):
    sync_pack("demo", source=demo.archive, accept_terms=True)

    assert icon_problems("demo/alpha-service") == []
    assert resolve_icon("demo/alpha-service").id == "demo/alpha"
    assert resolve_icon("demo/vendor-beta").id == "demo/beta"
    assert resolve_icon("demo/beta-service").id == "demo/beta"

    shown = runner.invoke(app, ["icons", "show", "demo/beta-service", "--json"])
    assert shown.exit_code == 0
    assert json.loads(shown.output)["data"]["id"] == "demo/beta"


# 2. YAML round trip


# 3. Sync and the cache


# 4. CLI envelopes


def test_list_status_and_show_work_with_json(demo):
    sync_pack("demo", source=demo.archive, accept_terms=True)

    listed = runner.invoke(app, ["icons", "list", "demo", "--json"])
    assert listed.exit_code == 0
    payload = json.loads(listed.output)
    assert payload["command"] == "icons-list"
    assert {row["id"] for row in payload["data"]["icons"]} == {"demo/alpha", "demo/beta"}
    assert all(row["synced"] for row in payload["data"]["icons"])

    searched = runner.invoke(app, ["icons", "list", "--search", "postgresql", "--json"])
    assert searched.exit_code == 0
    assert [row["id"] for row in json.loads(searched.output)["data"]["icons"]] == ["demo/beta"]

    status = runner.invoke(app, ["icons", "status", "--json"])
    assert status.exit_code == 0
    data = json.loads(status.output)["data"]
    assert data["cache"] == str(demo.cache)
    row = next(item for item in data["packs"] if item["name"] == "demo")
    assert row["releases"] == ["2.0"]
    assert row["icon_count"] == 2
    assert row["terms_accepted"] is True

    shown = runner.invoke(app, ["icons", "show", "demo/alpha", "--json"])
    assert shown.exit_code == 0
    data = json.loads(shown.output)["data"]
    assert data["title"] == "Alpha Service"
    assert data["release"] == "2.0"
    assert data["svg"].endswith("alpha.svg")
    assert data["width"] == 24.0


def test_show_reports_an_unknown_or_unsynced_icon(demo):
    unknown = runner.invoke(app, ["icons", "show", "demo/alpah", "--json"])
    assert unknown.exit_code == 1
    payload = json.loads(unknown.output)
    assert payload["problems"][0]["code"] == "icon_unknown"
    assert "did you mean" in payload["problems"][0]["message"]

    unsynced = runner.invoke(app, ["icons", "show", "demo/alpha", "--json"])
    assert unsynced.exit_code == 1
    payload = json.loads(unsynced.output)
    assert payload["problems"][0]["code"] == "icon_not_synced"


def test_the_api_diagram_reports_icon_problems(demo, tmp_path):
    from docforge import api

    good = tmp_path / "good.yaml"
    good.write_text(diagram_yaml(), encoding="utf-8")
    result = api.diagram(good)
    assert result.ok
    assert any(
        problem.code == "diagram_icon_not_synced" and problem.severity == "warning"
        for problem in result.problems
    )

    bad = tmp_path / "bad.yaml"
    bad.write_text(diagram_yaml(icon="demo/alpah"), encoding="utf-8")
    result = api.diagram(bad)
    assert not result.ok
    assert any(
        problem.code == "diagram_icon_unknown" and problem.severity == "error"
        for problem in result.problems
    )


def test_sync_refuses_without_accepting_the_terms(demo):
    refused = runner.invoke(app, ["icons", "sync", "demo", "--from", str(demo.archive), "--json"])
    assert refused.exit_code == 1
    payload = json.loads(refused.output)
    assert payload["problems"][0]["code"] == "icons_terms_not_accepted"
    assert DEMO_TERMS in payload["problems"][0]["message"]


# 5. Provenance


def _icon_project(tmp_path):
    root = tmp_path / "project"
    folder = root / "workspace" / "generic" / "icons"
    folder.mkdir(parents=True)
    draft = folder / "draft.md"
    draft.write_text(
        "---\n"
        "title: Icon provenance\n"
        "doc_type: generic\n"
        "language: en\n"
        "---\n\n"
        "# Architecture\n\n"
        "```diagram\n" + diagram_yaml() + "```\n",
        encoding="utf-8",
    )
    return root, draft


def test_the_release_manifest_records_the_icon_release_and_hash(demo, tmp_path):
    sync_pack("demo", source=demo.archive, accept_terms=True)
    root, draft = _icon_project(tmp_path)
    release_dir = tmp_path / "release"
    release_dir.mkdir()

    ir = parse_draft_markdown(draft, root=root)
    manifest_path = write_release_manifest(release_dir, draft, ir, root=root)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["icons"] == [
        {
            "id": "demo/alpha",
            "pack": "demo",
            "release": "2.0",
            "sha256": resolve_icon("demo/alpha").sha256,
        }
    ]

    shutil.copy2(draft, release_dir / "draft.md")
    assert verify_release(release_dir, root=root).icons[0].status == "ok"
    (demo.cache / "demo" / "2.0" / "alpha.svg").write_bytes(
        ALPHA_SVG.replace(b"#4477aa", b"#000000")
    )
    checked = verify_release(release_dir, root=root)
    assert checked.icons[0].status == "changed"
    assert checked.icons[0].path == "demo/alpha@2.0"


# 6. The committed packs and the licensing rule


# 7. Opt-in network checks


def _download(url, destination):
    request = urllib.request.Request(url, headers={"User-Agent": "docforge-tests"})
    with urllib.request.urlopen(request, timeout=120) as response:
        destination.write_bytes(response.read())


@pytest.mark.network
@pytest.mark.parametrize("pack", ["azure", "aws", "gcp", "k8s"])
def test_every_indexed_file_exists_in_the_real_archive(pack, tmp_path):
    info = load_pack(pack)
    archive = tmp_path / f"{pack}.zip"
    _download(info.source_url, archive)
    with zipfile.ZipFile(archive) as zipped:
        names = set(zipped.namelist())
    missing = [entry.file for entry in load_index(pack) if entry.file not in names]
    assert missing == []
