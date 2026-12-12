"""Phase 10c: the icon model, the packs as data and ``docforge icons``."""

from __future__ import annotations

import json
import shutil
import urllib.request
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from diagramforge import (
    check_diagram_source,
    diagram_to_yaml,
    parse_diagram,
)
from diagramforge.icons import (
    IconTermsError,
    available_packs,
    cache_root,
    catalog,
    clear_caches,
    icon_problems,
    icons_used,
    load_index,
    load_pack,
    resolve_icon,
    sync_pack,
)
from typer.testing import CliRunner

from docforge.cli import app
from docforge.provenance import verify_release, write_release_manifest
from docforge.renderers.base import parse_draft_markdown

REPO_ROOT = Path(__file__).resolve().parent.parent
PACKS = Path(catalog.__file__).resolve().parent / "packs"
VENDOR_PACKS = {"azure", "aws", "gcp", "k8s"}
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


def test_an_unknown_name_is_an_error_with_suggestions(demo):
    problems = icon_problems("demo/alpah")
    assert [problem.severity for problem in problems] == ["error"]
    assert "unknown icon 'demo/alpah'" in problems[0].message
    assert "did you mean" in problems[0].message
    assert "'demo/alpha'" in problems[0].message


def test_an_alias_or_the_vendor_file_stem_resolves_to_the_canonical_id(demo):
    sync_pack("demo", source=demo.archive, accept_terms=True)

    assert icon_problems("demo/alpha-service") == []
    assert resolve_icon("demo/alpha-service").id == "demo/alpha"
    assert resolve_icon("demo/vendor-beta").id == "demo/beta"
    assert resolve_icon("demo/beta-service").id == "demo/beta"

    shown = runner.invoke(app, ["icons", "show", "demo/beta-service", "--json"])
    assert shown.exit_code == 0
    assert json.loads(shown.output)["data"]["id"] == "demo/beta"


def test_an_exact_name_from_another_pack_is_named(demo):
    problems = icon_problems("demo/gke")
    assert problems[0].severity == "error"
    assert "'gke' is a Google Cloud icon: gcp/gke" in problems[0].message


def test_yaml_keeps_the_spelling_the_author_used(demo):
    diagram = parse_diagram(diagram_yaml(icon="demo/alpha-service"))
    assert diagram.elements[0].icon == "demo/alpha-service"
    printed = diagram_to_yaml(diagram, include_layout=False)
    assert "icon: demo/alpha-service" in printed


def test_an_unknown_pack_names_the_known_packs(demo):
    problems = icon_problems("nope/alpha")
    assert problems[0].severity == "error"
    assert "unknown icon pack 'nope'" in problems[0].message
    assert "demo" in problems[0].message


def test_a_malformed_icon_is_rejected_by_the_model(demo):
    with pytest.raises(Exception) as error:
        parse_diagram(diagram_yaml(icon="demo/Alpha"))
    assert "icon" in str(error.value).lower()

    with pytest.raises(Exception) as error:
        parse_diagram(diagram_yaml().replace("type: c4-container", "type: c4-container\nicons: {Demo: '2.0'}"))
    assert "icon pack" in str(error.value)


def test_a_known_icon_without_a_synced_pack_is_a_warning(demo):
    problems = check_diagram_source(diagram_yaml())
    warnings = [p for p in problems if p.rule == "diagram_icon_not_synced"]
    assert len(warnings) == 1
    assert warnings[0].severity == "warning"
    assert "icon pack demo is not installed" in warnings[0].message
    assert "diagramforge icons sync demo" in warnings[0].message
    assert resolve_icon("demo/alpha") is None


def test_a_pin_to_an_unsynced_release_warns_and_resolves_to_nothing(demo):
    sync_pack("demo", source=demo.archive, accept_terms=True)

    assert icon_problems("demo/alpha", {"demo": "2.0"}) == []
    pinned = icon_problems("demo/alpha", {"demo": "9.9"})
    assert len(pinned) == 1
    assert pinned[0].severity == "warning"
    assert "pins release '9.9'" in pinned[0].message
    assert resolve_icon("demo/alpha", {"demo": "9.9"}) is None

    problems = check_diagram_source(diagram_yaml(pins='demo: "9.9"'))
    assert any("pins release '9.9'" in p.message for p in problems)


def test_the_newest_synced_release_is_used_without_a_pin(demo):
    sync_pack("demo", source=demo.archive, accept_terms=True)
    icon = resolve_icon("demo/alpha")
    assert icon is not None
    assert icon.release == "2.0"


# 2. YAML round trip


def test_yaml_round_trip_keeps_icon_and_pins_in_a_stable_order(demo):
    source = diagram_yaml(pins='demo: "2.0"').replace(
        "relations:", "boundaries:\n  - {id: zone, label: Zone, contains: [api], icon: demo/beta}\nrelations:"
    )
    diagram = parse_diagram(source)
    text = diagram_to_yaml(diagram)
    assert "icon: demo/alpha" in text
    assert "icon: demo/beta" in text
    assert 'icons: {demo: "2.0"}' in text or "icons:\n  demo: '2.0'" in text
    assert text.index("icons:") < text.index("layout:")

    again = parse_diagram(text)
    assert again.elements[0].icon == "demo/alpha"
    assert again.boundaries[0].icon == "demo/beta"
    assert again.icons == {"demo": "2.0"}

    frozen = diagram_to_yaml(diagram, include_layout=False)
    assert "layout:" not in frozen
    assert "icon: demo/alpha" in frozen
    assert "icons:" in frozen


def test_icons_do_not_change_the_drawn_scene(demo):
    """Phase 10c resolves the icon; drawing it belongs to phase 10d."""
    from diagramforge import build_scene, scene_to_svg

    with_icon = parse_diagram(diagram_yaml())
    without_icon = parse_diagram(diagram_yaml().replace(', icon: "demo/alpha"', ""))
    assert scene_to_svg(build_scene(with_icon)) == scene_to_svg(build_scene(without_icon))


def test_deployment_yaml_keeps_node_icons_and_pins(demo):
    source = """
type: deployment
title: Production
icons: {demo: "2.0"}
nodes:
  - {id: cloud, label: Cloud, technology: EU, contains: [api], icon: demo/beta}
elements:
  - {id: api, kind: container, label: API, technology: Go, description: Serves, icon: demo/alpha}
relations: []
"""
    diagram = parse_diagram(source)
    text = diagram_to_yaml(diagram)
    assert "icon: demo/alpha" in text
    assert "icon: demo/beta" in text
    assert "icons:" in text
    again = parse_diagram(text)
    assert again.nodes[0].icon == "demo/beta"
    assert again.elements[0].icon == "demo/alpha"
    assert again.icons == {"demo": "2.0"}


# 3. Sync and the cache


def test_sync_extracts_only_indexed_icons_and_writes_a_manifest(demo):
    result = sync_pack("demo", source=demo.archive, accept_terms=True)
    assert result.changed
    release_dir = demo.cache / "demo" / "2.0"
    assert (release_dir / "alpha.svg").read_bytes() == ALPHA_SVG
    assert (release_dir / "beta.svg").read_bytes() == BETA_SVG
    assert not (release_dir / "unindexed.svg").exists()

    manifest = json.loads((release_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["pack"] == "demo"
    assert manifest["release"] == "2.0"
    assert len(manifest["archive_sha256"]) == 64
    assert manifest["icons"]["alpha"]["svg_sha256"]
    assert (demo.cache / "demo" / "terms.json").is_file()

    if shutil.which("pdftocairo"):
        try:
            import weasyprint  # noqa: F401
        except ImportError:
            weasyprint_available = False
        else:
            weasyprint_available = True
    else:
        weasyprint_available = False
    if weasyprint_available:
        png = (release_dir / "alpha@2x.png").read_bytes()
        assert png[:8] == b"\x89PNG\r\n\x1a\n"
        assert manifest["icons"]["alpha"]["png_sha256"]
    else:
        assert any("PNG" in warning for warning in result.warnings)


def test_sync_requires_accepting_the_terms_once(demo):
    with pytest.raises(IconTermsError) as error:
        sync_pack("demo", source=demo.archive)
    assert DEMO_TERMS in str(error.value)
    assert not (demo.cache / "demo" / "terms.json").exists()

    first = sync_pack("demo", source=demo.archive, accept_terms=True)
    assert first.changed
    manifest_path = demo.cache / "demo" / "2.0" / "manifest.json"
    before = manifest_path.read_bytes()

    again = sync_pack("demo", source=demo.archive)
    assert not again.changed
    assert manifest_path.read_bytes() == before


def test_sync_with_an_archive_that_does_not_match_the_index_fails(demo, tmp_path):
    broken = tmp_path / "broken.zip"
    with zipfile.ZipFile(broken, "w") as zipped:
        zipped.writestr("demo/alpha.svg", ALPHA_SVG)
    with pytest.raises(Exception) as error:
        sync_pack("demo", source=broken, accept_terms=True)
    assert "does not contain" in str(error.value)
    assert "demo/Beta-Service.svg" in str(error.value)


def test_syncing_the_committed_generic_pack_is_a_no_op():
    result = sync_pack("generic")
    assert result.committed
    assert not result.changed
    icon = resolve_icon("generic/user")
    assert icon is not None
    assert icon.svg.startswith(b"<svg")


def test_resolution_reads_the_intrinsic_aspect_ratio_and_keeps_the_bytes(demo):
    sync_pack("demo", source=demo.archive, accept_terms=True)
    alpha = resolve_icon("demo/alpha")
    beta = resolve_icon("demo/beta")
    assert alpha is not None and beta is not None
    assert (alpha.width, alpha.height) == (24.0, 24.0)
    assert (beta.width, beta.height) == (32.0, 16.0)
    assert alpha.svg == ALPHA_SVG
    assert alpha.title == "Alpha Service"
    assert len(alpha.sha256) == 64


def test_cache_root_prefers_the_documented_variables(tmp_path, monkeypatch):
    monkeypatch.delenv("DIAGRAMFORGE_ICON_DIR", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("DOCFORGE_ICON_DIR", str(tmp_path / "explicit"))
    assert cache_root() == tmp_path / "explicit"
    monkeypatch.delenv("DOCFORGE_ICON_DIR")
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "xdg"))
    assert cache_root() == tmp_path / "xdg" / "diagramforge" / "icons"
    monkeypatch.delenv("XDG_CACHE_HOME")
    assert cache_root().as_posix().endswith("/.cache/diagramforge/icons")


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


def test_icons_used_ignores_diagrams_that_do_not_parse(demo):
    sync_pack("demo", source=demo.archive, accept_terms=True)
    markdown = (
        "```diagram\n" + diagram_yaml() + "```\n\n"
        "```diagram\ntype: nope\n```\n"
    )
    used = icons_used(markdown)
    assert [icon.id for icon in used] == ["demo/alpha"]


# 6. The committed packs and the licensing rule


def test_the_committed_packs_are_complete_and_well_formed():
    for pack in ("azure", "aws", "gcp", "k8s", "generic"):
        assert pack in available_packs()
        info = load_pack(pack)
        assert info is not None
        entries = load_index(pack)
        ids = [entry.id for entry in entries]
        files = [entry.file for entry in entries]
        assert len(ids) == len(set(ids))
        assert len(files) == len(set(files))
        for entry in entries:
            assert entry.id.startswith(f"{pack}/")
            assert entry.title
            assert entry.file
        if pack in VENDOR_PACKS:
            assert {path.name for path in (PACKS / pack).iterdir()} == {
                "pack.yaml",
                "index.yaml",
                "SOURCE.md",
            }
    for pack in ("azure", "aws", "gcp"):
        assert len(load_index(pack)) >= 60, f"{pack} needs at least 60 indexed icons"


def test_every_indexed_icon_is_either_resolvable_or_a_not_synced_warning(tmp_path, monkeypatch):
    monkeypatch.setenv("DOCFORGE_ICON_DIR", str(tmp_path / "empty-cache"))
    for pack in ("azure", "aws", "gcp", "k8s"):
        for entry in load_index(pack):
            problems = icon_problems(entry.id)
            assert not any(problem.severity == "error" for problem in problems), (
                entry.id,
                problems,
            )


def test_no_vendor_icon_file_is_committed():
    offenders = []
    for base in (REPO_ROOT / "src", REPO_ROOT / "tests"):
        for path in base.rglob("*"):
            if not path.is_file():
                continue
            parts = [part.lower() for part in path.relative_to(base).parts]
            if "packs" not in parts:
                continue
            after = parts[parts.index("packs") + 1 :]
            if not after or after[0] not in VENDOR_PACKS:
                continue
            if path.suffix.lower() in {
                ".svg",
                ".png",
                ".zip",
                ".jpg",
                ".jpeg",
                ".gif",
                ".pdf",
                ".vsdx",
                ".pptx",
            }:
                offenders.append(str(path.relative_to(REPO_ROOT)))
    assert not offenders, "Vendor icon files must never be committed:\n" + "\n".join(offenders)


def test_the_generic_icons_are_original_24x24_drawings():
    svgs = sorted((PACKS / "generic" / "svg").glob("*.svg"))
    assert len(svgs) >= 8
    for path in svgs:
        text = path.read_text(encoding="utf-8")
        assert 'viewBox="0 0 24 24"' in text
        assert "http://www.w3.org/2000/svg" in text
        assert "<title>" in text


# 7. Opt-in network checks


def _download(url, destination):
    request = urllib.request.Request(url, headers={"User-Agent": "docforge-tests"})
    with urllib.request.urlopen(request, timeout=120) as response:
        destination.write_bytes(response.read())


@pytest.mark.network
def test_the_real_azure_archive_syncs(tmp_path, monkeypatch):
    monkeypatch.setenv("DOCFORGE_ICON_DIR", str(tmp_path / "cache"))
    result = sync_pack("azure", accept_terms=True)
    assert result.changed
    assert result.icon_count == len(load_index("azure"))
    assert result.png_count == result.icon_count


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
